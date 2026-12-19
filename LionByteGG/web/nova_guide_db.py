"""
Nova Guide Notes — SQLite-backed storage for staff notes left on Guide pages.

Replaces the earlier flat JSON file. Notes aren't personal data (they're staff
tips/reminders, not student PII), so no field-level encryption is needed here —
the win over JSON is a real transactional store: WAL mode, no risk of a crash
mid-write corrupting the whole file, and indexed lookups by page.
"""

import os
import uuid
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DB_PATH = os.path.join(DB_DIR, "nova_guide.db")
# Pictures and video clips added to guide pages (files named <random hex>.<ext>; never in git).
MEDIA_DIR = os.path.join(DB_DIR, "guide_media")


@contextmanager
def get_db():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_guide_db():
    """Create the schema, and one-time migrate any legacy nova_guide_notes.json."""
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS guide_notes (
                id         TEXT PRIMARY KEY,
                page_id    TEXT NOT NULL,
                author     TEXT,
                author_id  TEXT,
                text       TEXT NOT NULL,
                created_at TEXT,
                updated_at TEXT,
                edited_by  TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_guide_notes_page ON guide_notes(page_id);

            CREATE TABLE IF NOT EXISTS guide_folders (
                id         TEXT PRIMARY KEY,
                title      TEXT NOT NULL,
                icon       TEXT,
                admin_only INTEGER NOT NULL DEFAULT 0,
                created_by TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS guide_pages (
                folder_id  TEXT NOT NULL,
                id         TEXT NOT NULL,
                title      TEXT NOT NULL,
                icon       TEXT,
                content    TEXT NOT NULL,
                created_by TEXT,
                created_at TEXT,
                updated_by TEXT,
                updated_at TEXT,
                PRIMARY KEY (folder_id, id)
            );
            CREATE INDEX IF NOT EXISTS idx_guide_pages_folder ON guide_pages(folder_id);

            CREATE TABLE IF NOT EXISTS page_overrides (
                page_id    TEXT PRIMARY KEY,
                title      TEXT NOT NULL,
                icon       TEXT,
                content    TEXT NOT NULL,
                updated_by TEXT,
                updated_at TEXT
            );

            -- Pictures and short videos shown on a page. They sit beside the page text, so
            -- editing a page (or an update to a built-in page) never removes them.
            CREATE TABLE IF NOT EXISTS guide_media (
                id          TEXT PRIMARY KEY,
                page_id     TEXT NOT NULL,             -- full id, "section/page"
                anchor      TEXT NOT NULL DEFAULT '',  -- heading it sits under ('' = top of the page)
                kind        TEXT NOT NULL,             -- 'image' | 'video'
                file        TEXT NOT NULL,             -- file name in MEDIA_DIR
                poster      TEXT,                      -- still frame for a video, in MEDIA_DIR
                mime        TEXT NOT NULL,
                size        INTEGER,
                duration    REAL,                      -- seconds, videos only
                caption     TEXT NOT NULL,
                recorded_on TEXT,                      -- YYYY-MM-DD
                sort        INTEGER NOT NULL DEFAULT 0,
                uploaded_by TEXT,
                uploaded_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_guide_media_page ON guide_media(page_id);
        """)
    _migrate_legacy_json()


def _migrate_legacy_json():
    """One-time import from the old data/nova_guide_notes.json, then rename it
    out of the way so it never gets read again and never grows further."""
    legacy_path = os.path.join(DB_DIR, "nova_guide_notes.json")
    if not os.path.exists(legacy_path):
        return
    with get_db() as conn:
        already = conn.execute("SELECT COUNT(*) AS c FROM guide_notes").fetchone()["c"]
        if already:
            os.replace(legacy_path, legacy_path + ".migrated")
            return
        try:
            import json
            with open(legacy_path, "r", encoding="utf-8") as f:
                data = json.load(f) or {}
        except Exception:
            data = {}
        for page_id, notes in (data.get("notes") or {}).items():
            for n in notes:
                conn.execute(
                    "INSERT OR IGNORE INTO guide_notes (id, page_id, author, author_id, text, created_at, updated_at, edited_by) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (n.get("id") or f"ngnote_{uuid.uuid4().hex[:10]}", page_id, n.get("author"),
                     n.get("author_id"), n.get("text", ""), n.get("created_at"), n.get("updated_at"),
                     n.get("edited_by"))
                )
    os.replace(legacy_path, legacy_path + ".migrated")


def notes_for_page(page_id):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM guide_notes WHERE page_id = ? ORDER BY created_at ASC", (page_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def note_counts():
    """Returns {page_id: count} for every page with at least one note."""
    with get_db() as conn:
        rows = conn.execute("SELECT page_id, COUNT(*) AS c FROM guide_notes GROUP BY page_id").fetchall()
        return {r["page_id"]: r["c"] for r in rows}


def add_note(page_id, author, author_id, text):
    now = datetime.now(timezone.utc).isoformat()
    note = {
        "id": f"ngnote_{uuid.uuid4().hex[:10]}", "page_id": page_id,
        "author": author, "author_id": author_id, "text": text,
        "created_at": now, "updated_at": now, "edited_by": None,
    }
    with get_db() as conn:
        conn.execute(
            "INSERT INTO guide_notes (id, page_id, author, author_id, text, created_at, updated_at, edited_by) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (note["id"], page_id, author, author_id, text, now, now, None)
        )
    return note


def edit_note(note_id, text, editor):
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM guide_notes WHERE id = ?", (note_id,)).fetchone()
        if not row:
            return None
        edited_by = editor if editor != row["author"] else row["edited_by"]
        conn.execute(
            "UPDATE guide_notes SET text = ?, updated_at = ?, edited_by = ? WHERE id = ?",
            (text, now, edited_by, note_id)
        )
        row = conn.execute("SELECT * FROM guide_notes WHERE id = ?", (note_id,)).fetchone()
        return dict(row)


def delete_note(note_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM guide_notes WHERE id = ?", (note_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Admin-created folders & pages — the "open source" part of the guide: any
# full-access/settings.manage admin can add whole new folders and manuals
# through the UI, on top of the built-in hand-written content in app.py.
# ---------------------------------------------------------------------------

def list_folders():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM guide_folders ORDER BY created_at ASC").fetchall()
        return [dict(r) for r in rows]


def get_folder(folder_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM guide_folders WHERE id = ?", (folder_id,)).fetchone()
        return dict(row) if row else None


def add_folder(folder_id, title, icon, admin_only, author):
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        if conn.execute("SELECT 1 FROM guide_folders WHERE id = ?", (folder_id,)).fetchone():
            return None
        conn.execute(
            "INSERT INTO guide_folders (id, title, icon, admin_only, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (folder_id, title, icon, 1 if admin_only else 0, author, now)
        )
    return {"id": folder_id, "title": title, "icon": icon, "admin_only": bool(admin_only), "created_by": author, "created_at": now}


def delete_folder(folder_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM guide_folders WHERE id = ?", (folder_id,))
        found = cur.rowcount > 0
        conn.execute("DELETE FROM guide_pages WHERE folder_id = ?", (folder_id,))
        return found


def list_pages(folder_id):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM guide_pages WHERE folder_id = ? ORDER BY created_at ASC", (folder_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_page(folder_id, page_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM guide_pages WHERE folder_id = ? AND id = ?", (folder_id, page_id)).fetchone()
        return dict(row) if row else None


def add_page(folder_id, page_id, title, icon, content, author):
    """folder_id may be a built-in (static) folder or an admin-created one —
    the caller (app.py) is responsible for validating the folder actually
    exists, since static folders aren't rows in guide_folders."""
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        if conn.execute("SELECT 1 FROM guide_pages WHERE folder_id = ? AND id = ?", (folder_id, page_id)).fetchone():
            return None
        conn.execute(
            "INSERT INTO guide_pages (folder_id, id, title, icon, content, created_by, created_at, updated_by, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (folder_id, page_id, title, icon, content, author, now, author, now)
        )
    return {"folder_id": folder_id, "id": page_id, "title": title, "icon": icon, "content": content,
            "created_by": author, "created_at": now, "updated_by": author, "updated_at": now}


def edit_page(folder_id, page_id, title, icon, content, editor):
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM guide_pages WHERE folder_id = ? AND id = ?", (folder_id, page_id)).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE guide_pages SET title = ?, icon = ?, content = ?, updated_by = ?, updated_at = ? "
            "WHERE folder_id = ? AND id = ?",
            (title, icon, content, editor, now, folder_id, page_id)
        )
        row = conn.execute("SELECT * FROM guide_pages WHERE folder_id = ? AND id = ?", (folder_id, page_id)).fetchone()
        return dict(row)


def delete_page(folder_id, page_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM guide_pages WHERE folder_id = ? AND id = ?", (folder_id, page_id))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Overrides — lets an admin edit a BUILT-IN (hand-written in app.py) manual
# too, without touching the source: the override's title/icon/content simply
# takes precedence whenever that page is served. Clearing the override
# reverts to the original built-in content.
# ---------------------------------------------------------------------------

def all_overrides():
    """Returns {full_page_id: override_dict} for every overridden page."""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM page_overrides").fetchall()
        return {r["page_id"]: dict(r) for r in rows}


def get_override(full_page_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM page_overrides WHERE page_id = ?", (full_page_id,)).fetchone()
        return dict(row) if row else None


def set_override(full_page_id, title, icon, content, editor):
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO page_overrides (page_id, title, icon, content, updated_by, updated_at) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(page_id) DO UPDATE SET title=excluded.title, icon=excluded.icon, content=excluded.content, "
            "updated_by=excluded.updated_by, updated_at=excluded.updated_at",
            (full_page_id, title, icon, content, editor, now)
        )
    return {"page_id": full_page_id, "title": title, "icon": icon, "content": content, "updated_by": editor, "updated_at": now}


def clear_override(full_page_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM page_overrides WHERE page_id = ?", (full_page_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Pictures & videos on pages. Rows only: the caller saves and deletes the files
# in MEDIA_DIR, and checks who may see a page before serving one of its files.
# ---------------------------------------------------------------------------

def media_for_page(page_id):
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM guide_media WHERE page_id = ? ORDER BY sort ASC, uploaded_at ASC",
                            (page_id,)).fetchall()
        return [dict(r) for r in rows]


def get_media(media_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM guide_media WHERE id = ?", (media_id,)).fetchone()
        return dict(row) if row else None


def add_media(page_id, anchor, kind, file, poster, mime, size, duration, caption, recorded_on, author):
    media_id = uuid.uuid4().hex[:16]
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        top = conn.execute("SELECT COALESCE(MAX(sort), 0) FROM guide_media WHERE page_id = ?", (page_id,)).fetchone()[0]
        conn.execute(
            "INSERT INTO guide_media (id, page_id, anchor, kind, file, poster, mime, size, duration, caption, recorded_on, "
            "sort, uploaded_by, uploaded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (media_id, page_id, anchor or "", kind, file, poster, mime, size, duration, caption, recorded_on,
             (top or 0) + 1, author, now)
        )
    return get_media(media_id)


def update_media(media_id, caption, anchor, recorded_on):
    with get_db() as conn:
        cur = conn.execute("UPDATE guide_media SET caption = ?, anchor = ?, recorded_on = ? WHERE id = ?",
                           (caption, anchor or "", recorded_on, media_id))
        if not cur.rowcount:
            return None
    return get_media(media_id)


def replace_media_file(media_id, kind, file, poster, mime, size, duration, recorded_on, author):
    """Swaps in a new file (a re-recorded clip). Returns (new_row, old_row) so the
    caller can delete the old files, or (None, None) if the item is gone."""
    old = get_media(media_id)
    if not old:
        return None, None
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute(
            "UPDATE guide_media SET kind = ?, file = ?, poster = ?, mime = ?, size = ?, duration = ?, recorded_on = ?, "
            "uploaded_by = ?, uploaded_at = ? WHERE id = ?",
            (kind, file, poster, mime, size, duration, recorded_on, author, now, media_id)
        )
    return get_media(media_id), old


def delete_media(media_id):
    """Deletes the row and returns it (so the caller can delete its files), or None."""
    row = get_media(media_id)
    if not row:
        return None
    with get_db() as conn:
        conn.execute("DELETE FROM guide_media WHERE id = ?", (media_id,))
    return row


def delete_media_for_pages(page_ids=(), folder_id=None):
    """Removes the media rows of deleted pages (or a whole deleted folder) and returns them."""
    with get_db() as conn:
        rows = []
        for pid in page_ids:
            rows += [dict(r) for r in conn.execute("SELECT * FROM guide_media WHERE page_id = ?", (pid,)).fetchall()]
            conn.execute("DELETE FROM guide_media WHERE page_id = ?", (pid,))
        if folder_id:
            like = folder_id.replace("%", "").replace("_", "\\_") + "/%"
            rows += [dict(r) for r in conn.execute("SELECT * FROM guide_media WHERE page_id LIKE ? ESCAPE '\\'", (like,)).fetchall()]
            conn.execute("DELETE FROM guide_media WHERE page_id LIKE ? ESCAPE '\\'", (like,))
        return rows
