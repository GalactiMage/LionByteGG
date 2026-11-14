"""
Equipment Database Module for Worker On Duty
SQLite-backed inventory management with atomic operations.
"""

import sqlite3
import os
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "equipment.db")


@contextmanager
def get_db():
    """Context manager for database connections with WAL mode."""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_equipment_db():
    """Initialize equipment tables and seed default items if empty."""
    os.makedirs(DB_DIR, exist_ok=True)

    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS equipment (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'other',
                expected_quantity INTEGER NOT NULL DEFAULT 0,
                current_quantity INTEGER NOT NULL DEFAULT 0,
                checked_out INTEGER NOT NULL DEFAULT 0,
                missing INTEGER NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                added_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY,
                item_id TEXT NOT NULL,
                item_name TEXT NOT NULL,
                type TEXT NOT NULL DEFAULT 'missing',
                quantity INTEGER NOT NULL DEFAULT 1,
                reported_by TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                notes TEXT DEFAULT '',
                resolved INTEGER NOT NULL DEFAULT 0,
                resolved_at TEXT,
                resolution TEXT DEFAULT '',
                FOREIGN KEY (item_id) REFERENCES equipment(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS activity_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id TEXT,
                action TEXT NOT NULL,
                item_name TEXT NOT NULL,
                quantity INTEGER,
                performed_by TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                details TEXT DEFAULT '',
                checked_out_to TEXT DEFAULT '',
                notes TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS active_checkouts (
                id TEXT PRIMARY KEY,
                item_id TEXT NOT NULL,
                item_name TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                checked_out_to TEXT NOT NULL,
                person_id TEXT NOT NULL DEFAULT '',
                id_type TEXT NOT NULL DEFAULT '',
                purpose TEXT NOT NULL DEFAULT '',
                checked_out_by TEXT NOT NULL,
                checked_out_at TEXT NOT NULL,
                checked_in_at TEXT,
                checked_in_by TEXT,
                status TEXT NOT NULL DEFAULT 'out',
                notes TEXT DEFAULT '',
                FOREIGN KEY (item_id) REFERENCES equipment(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS qr_codes (
                id TEXT PRIMARY KEY,
                item_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                created_by TEXT NOT NULL,
                FOREIGN KEY (item_id) REFERENCES equipment(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT
            );
        """)

        # Seed default items ONLY on first-ever init (not every time the table
        # is empty) so an intentionally-cleared inventory stays empty on restart.
        already_seeded = conn.execute(
            "SELECT value FROM meta WHERE key = 'seeded'"
        ).fetchone()
        count = conn.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]
        if not already_seeded and count == 0:
            now = datetime.now(timezone.utc).isoformat()
            defaults = [
                ("eq_001", "Headphones", "headset", 32, 32, now),
                ("eq_002", "Keyboards", "keyboard", 32, 32, now),
                ("eq_003", "Mice", "mouse", 32, 32, now),
                ("eq_004", "Nintendo Switch", "console", 1, 1, now),
                ("eq_005", "Pro Controllers", "controller", 4, 4, now),
            ]
            conn.executemany(
                "INSERT INTO equipment (id, name, category, expected_quantity, current_quantity, added_at) VALUES (?, ?, ?, ?, ?, ?)",
                defaults,
            )
        # Mark as seeded regardless, so we never auto-seed again.
        conn.execute(
            "INSERT OR IGNORE INTO meta (key, value) VALUES ('seeded', ?)",
            (datetime.now(timezone.utc).isoformat(),),
        )

        # Distinguishes a person checkout from an "Arena Use" entry (equipment
        # pulled for arena purposes — no ID/named person required).
        co_cols = [r[1] for r in conn.execute("PRAGMA table_info(active_checkouts)").fetchall()]
        if "checkout_type" not in co_cols:
            conn.execute("ALTER TABLE active_checkouts ADD COLUMN checkout_type TEXT NOT NULL DEFAULT 'person'")
        # Links a checkout to an arena student profile (normalized email); '' = not linked.
        if "student_email" not in co_cols:
            conn.execute("ALTER TABLE active_checkouts ADD COLUMN student_email TEXT NOT NULL DEFAULT ''")
        # The borrower's physical ID is held at the desk until everything comes back.
        if "id_held" not in co_cols:
            conn.execute("ALTER TABLE active_checkouts ADD COLUMN id_held INTEGER NOT NULL DEFAULT 0")
        if "id_returned_at" not in co_cols:
            conn.execute("ALTER TABLE active_checkouts ADD COLUMN id_returned_at TEXT NOT NULL DEFAULT ''")
        if "id_returned_by" not in co_cols:
            conn.execute("ALTER TABLE active_checkouts ADD COLUMN id_returned_by TEXT NOT NULL DEFAULT ''")
        # Notes thread: any worker can add a note to a checkout or arena-use record.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS checkout_notes (
                id TEXT PRIMARY KEY,
                checkout_id TEXT NOT NULL,
                author TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_checkout_notes_co ON checkout_notes(checkout_id, created_at)")


# ---- Item CRUD ----

def get_all_items():
    """Return all equipment items as list of dicts."""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM equipment ORDER BY name").fetchall()
        return [dict(r) for r in rows]


def get_item(item_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM equipment WHERE id = ?", (item_id,)).fetchone()
        return dict(row) if row else None


def add_item(name, category, expected_quantity, current_quantity, notes, performed_by):
    item_id = f"eq_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO equipment (id, name, category, expected_quantity, current_quantity, notes, added_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (item_id, name, category, expected_quantity, current_quantity, notes, now),
        )
        conn.execute(
            "INSERT INTO activity_log (item_id, action, item_name, performed_by, timestamp, details) VALUES (?, 'added', ?, ?, ?, ?)",
            (item_id, name, performed_by, now, f"Added {expected_quantity}x {name}"),
        )
    return get_item(item_id)


def update_item(item_id, name, category, expected_quantity, current_quantity, notes, performed_by):
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE equipment SET name=?, category=?, expected_quantity=?, current_quantity=?, notes=? WHERE id=?",
            (name, category, expected_quantity, current_quantity, notes, item_id),
        )
        if cur.rowcount == 0:
            return None
        conn.execute(
            "INSERT INTO activity_log (item_id, action, item_name, performed_by, timestamp, details) VALUES (?, 'updated', ?, ?, ?, ?)",
            (item_id, name, performed_by, now, f"Updated {name}"),
        )
    return get_item(item_id)


def delete_item(item_id, performed_by):
    """Remove an item. Returns (ok, error). Refuses while any of it is still
    checked out — the FK cascade would otherwise silently erase those active
    checkout records (and who has the equipment)."""
    with get_db() as conn:
        row = conn.execute("SELECT name FROM equipment WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return False, "Item not found"
        out = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(quantity), 0) FROM active_checkouts WHERE item_id = ? AND status = 'out'",
            (item_id,),
        ).fetchone()
        if out[0]:
            return False, (f"{out[1]}x {row['name']} still checked out ({out[0]} active record"
                           f"{'s' if out[0] != 1 else ''}). Check it back in before removing the item.")
        name = row["name"]
        conn.execute("DELETE FROM equipment WHERE id = ?", (item_id,))
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO activity_log (item_id, action, item_name, performed_by, timestamp, details) VALUES (?, 'removed', ?, ?, ?, ?)",
            (item_id, name, performed_by, now, f"Removed {name} from inventory"),
        )
    return True, None


# ---- Checkout / Checkin ----

def checkout_item(item_id, quantity, checked_out_to, notes, performed_by, person_id="", id_type="", purpose="", student_email="", id_held=False):
    if quantity < 1:
        return None, "Quantity must be at least 1"
    now = datetime.now(timezone.utc).isoformat()
    checkout_id = f"co_{uuid.uuid4().hex[:12]}"
    with get_db() as conn:
        row = conn.execute("SELECT * FROM equipment WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return None, "Item not found"
        if row["current_quantity"] < quantity:
            return None, "Not enough available"
        conn.execute(
            "UPDATE equipment SET current_quantity = current_quantity - ?, checked_out = checked_out + ? WHERE id = ?",
            (quantity, quantity, item_id),
        )
        conn.execute(
            "INSERT INTO active_checkouts (id, item_id, item_name, quantity, checked_out_to, person_id, id_type, purpose, checked_out_by, checked_out_at, notes, student_email, id_held) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (checkout_id, item_id, row["name"], quantity, checked_out_to, person_id, id_type, purpose, performed_by, now, notes, student_email or "", 1 if id_held else 0),
        )
        if notes:
            _add_note(conn, checkout_id, performed_by, notes, now)
        details = f"{quantity}x {row['name']} to {checked_out_to}"
        if person_id:
            details += f" (ID: {id_type} {person_id})"
        if id_held:
            details += " — ID held at desk"
        if purpose:
            details += f" — {purpose}"
        conn.execute(
            "INSERT INTO activity_log (item_id, action, item_name, quantity, checked_out_to, performed_by, timestamp, notes, details) VALUES (?, 'checkout', ?, ?, ?, ?, ?, ?, ?)",
            (item_id, row["name"], quantity, checked_out_to, performed_by, now, notes, details),
        )
    return get_item(item_id), None


def arena_use_item(item_id, quantity, reason, performed_by, notes=""):
    """Pull equipment for arena purposes (event setup, staff use, etc.) instead
    of a named person's checkout — no ID verification needed, just a reason."""
    if quantity < 1:
        return None, "Quantity must be at least 1"
    now = datetime.now(timezone.utc).isoformat()
    checkout_id = f"au_{uuid.uuid4().hex[:12]}"
    with get_db() as conn:
        row = conn.execute("SELECT * FROM equipment WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return None, "Item not found"
        if row["current_quantity"] < quantity:
            return None, "Not enough available"
        conn.execute(
            "UPDATE equipment SET current_quantity = current_quantity - ?, checked_out = checked_out + ? WHERE id = ?",
            (quantity, quantity, item_id),
        )
        conn.execute(
            "INSERT INTO active_checkouts (id, item_id, item_name, quantity, checked_out_to, checkout_type, purpose, checked_out_by, checked_out_at, notes) "
            "VALUES (?, ?, ?, ?, 'Arena Use', 'arena', ?, ?, ?, ?)",
            (checkout_id, item_id, row["name"], quantity, reason, performed_by, now, notes),
        )
        if notes:
            _add_note(conn, checkout_id, performed_by, notes, now)
        details = f"{quantity}x {row['name']} for arena use — {reason}"
        conn.execute(
            "INSERT INTO activity_log (item_id, action, item_name, quantity, checked_out_to, performed_by, timestamp, notes, details) VALUES (?, 'arena_use', ?, ?, 'Arena Use', ?, ?, ?, ?)",
            (item_id, row["name"], quantity, performed_by, now, notes, details),
        )
    return get_item(item_id), None


def checkin_item(item_id, quantity, notes, performed_by, checkout_id="", condition="good", id_returned=False):
    """Return equipment against a specific active checkout record.

    - Partial returns keep the record ACTIVE with the remaining quantity, so the
      person still shows on the Checked Out list until everything is back.
    - Without a checkout_id we only auto-pick when the item has exactly one
      active record; with several we refuse rather than close the wrong person's.
    - Already-returned records are rejected, so a double-click can't add stock twice.
    """
    if quantity < 1:
        return None, "Quantity must be at least 1"
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM equipment WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return None, "Item not found"
        if row["checked_out"] < quantity:
            return None, "Cannot check in more than checked out"

        record = None
        if checkout_id:
            record = conn.execute("SELECT * FROM active_checkouts WHERE id = ? AND item_id = ?",
                                  (checkout_id, item_id)).fetchone()
            if not record:
                return None, "Checkout record not found"
            if record["status"] != "out":
                return None, "This checkout was already returned"
        else:
            open_recs = conn.execute(
                "SELECT * FROM active_checkouts WHERE item_id = ? AND status = 'out' ORDER BY checked_out_at ASC",
                (item_id,),
            ).fetchall()
            if len(open_recs) > 1:
                return None, "This item is checked out to more than one person — choose whose return this is"
            record = open_recs[0] if open_recs else None

        if record and quantity > record["quantity"]:
            return None, f"Only {record['quantity']} checked out on this record"
        full_return = bool(record) and quantity >= record["quantity"]
        if full_return and record["id_held"] and not record["id_returned_at"] and not id_returned:
            return None, "Hand their ID back and confirm it before checking this in"

        conn.execute(
            "UPDATE equipment SET current_quantity = current_quantity + ?, checked_out = checked_out - ? WHERE id = ?",
            (quantity, quantity, item_id),
        )
        note_sql = "notes = CASE WHEN COALESCE(notes, '') = '' THEN ? ELSE notes || ' | Return: ' || ? END"
        partial = bool(record) and quantity < record["quantity"]
        if record and partial:
            ret_note = f"Returned {quantity} of {record['quantity']}" + (f" — {notes}" if notes else "")
            conn.execute(
                f"UPDATE active_checkouts SET quantity = quantity - ?, {note_sql} WHERE id = ?",
                (quantity, ret_note, ret_note, record["id"]),
            )
        elif record:
            conn.execute(
                f"UPDATE active_checkouts SET status = 'returned', checked_in_at = ?, checked_in_by = ?, {note_sql} WHERE id = ?",
                (now, performed_by, notes, notes, record["id"]),
            )
            if record["id_held"] and not record["id_returned_at"]:
                conn.execute("UPDATE active_checkouts SET id_returned_at = ?, id_returned_by = ? WHERE id = ?",
                             (now, performed_by, record["id"]))
        if record and notes:
            _add_note(conn, record["id"], performed_by, ("Return: " if not partial else f"Partial return ({quantity}): ") + notes, now)
        details = f"{quantity}x {row['name']} returned"
        if record and record["checked_out_to"]:
            details += f" by {record['checked_out_to']}" if record["checkout_type"] != "arena" else " from arena use"
        if partial:
            details += f" ({record['quantity'] - quantity} still out)"
        if condition != "good":
            details += f" (condition: {condition})"
        if record and record["id_held"] and not partial:
            details += " — ID handed back"
        conn.execute(
            "INSERT INTO activity_log (item_id, action, item_name, quantity, performed_by, timestamp, notes, details, checked_out_to) VALUES (?, 'checkin', ?, ?, ?, ?, ?, ?, ?)",
            (item_id, row["name"], quantity, performed_by, now, notes, details, record["checked_out_to"] if record else ""),
        )
    return get_item(item_id), None


# ---- Active Checkouts ----

def get_active_checkouts():
    """Return all currently checked-out items, each with its notes thread (oldest first)."""
    with get_db() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT * FROM active_checkouts WHERE status = 'out' ORDER BY checked_out_at DESC"
        ).fetchall()]
        notes = _notes_for(conn, [r["id"] for r in rows])
    for r in rows:
        r["note_log"] = notes.get(r["id"], [])
    return rows


def _notes_for(conn, checkout_ids):
    if not checkout_ids:
        return {}
    out = {}
    for i in range(0, len(checkout_ids), 500):
        chunk = checkout_ids[i:i + 500]
        q = "SELECT * FROM checkout_notes WHERE checkout_id IN (%s) ORDER BY created_at ASC" % ",".join("?" * len(chunk))
        for n in conn.execute(q, chunk).fetchall():
            out.setdefault(n["checkout_id"], []).append(dict(n))
    return out


def _add_note(conn, checkout_id, author, text, now=None):
    note = {"id": f"cn_{uuid.uuid4().hex[:12]}", "checkout_id": checkout_id, "author": author,
            "text": text, "created_at": now or datetime.now(timezone.utc).isoformat()}
    conn.execute("INSERT INTO checkout_notes (id, checkout_id, author, text, created_at) VALUES (?, ?, ?, ?, ?)",
                 (note["id"], checkout_id, author, text, note["created_at"]))
    return note


def add_checkout_note(checkout_id, text, author):
    """Add a worker's note to a checkout / arena-use record (active or returned)."""
    text = (text or "").strip()
    if not text:
        return None, "Write a note first"
    if len(text) > 500:
        return None, "Notes can be up to 500 characters"
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        rec = conn.execute("SELECT * FROM active_checkouts WHERE id = ?", (checkout_id,)).fetchone()
        if not rec:
            return None, "Checkout not found"
        note = _add_note(conn, checkout_id, author, text, now)
        who = "arena use" if rec["checkout_type"] == "arena" else f"{rec['checked_out_to']}'s checkout"
        conn.execute(
            "INSERT INTO activity_log (item_id, action, item_name, quantity, performed_by, timestamp, notes, details, checked_out_to) VALUES (?, 'note', ?, NULL, ?, ?, ?, ?, ?)",
            (rec["item_id"], rec["item_name"], author, now, text, f"Note on {who}: {text}", rec["checked_out_to"]),
        )
    return note, None


def get_checkout_notes(checkout_id):
    with get_db() as conn:
        return _notes_for(conn, [checkout_id]).get(checkout_id, [])


def get_after_close_flag():
    with get_db() as conn:
        r = conn.execute("SELECT value FROM meta WHERE key = 'after_close_notified'").fetchone()
        return r["value"] if r else ""


def set_after_close_flag(value):
    with get_db() as conn:
        conn.execute("INSERT INTO meta (key, value) VALUES ('after_close_notified', ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (value,))


def get_checkouts_for_student(email, name="", limit=500):
    """Person checkouts linked to this student's email, plus older unlinked records
    whose name matches exactly (from before checkouts could be linked)."""
    email = (email or "").strip().lower()
    name = (name or "").strip().lower()
    if not email and not name:
        return []
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM active_checkouts WHERE checkout_type != 'arena' AND "
            "((? != '' AND student_email = ?) OR (student_email = '' AND ? != '' AND LOWER(TRIM(checked_out_to)) = ?)) "
            "ORDER BY checked_out_at DESC LIMIT ?",
            (email, email, name, name, limit),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["match"] = "linked" if d.get("student_email") else "name"
        out.append(d)
    return out


def get_all_checkouts(limit=200):
    """Return all checkout records (active and returned)."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM active_checkouts ORDER BY checked_out_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


# ---- Reports ----

def report_item(item_id, report_type, quantity, notes, performed_by):
    if quantity < 1:
        return None, None, "Quantity must be at least 1"
    now = datetime.now(timezone.utc).isoformat()
    report_id = f"rpt_{uuid.uuid4().hex[:12]}"
    with get_db() as conn:
        row = conn.execute("SELECT * FROM equipment WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return None, None, "Item not found"
        conn.execute(
            "UPDATE equipment SET missing = missing + ?, current_quantity = MAX(0, current_quantity - ?) WHERE id = ?",
            (quantity, quantity, item_id),
        )
        conn.execute(
            "INSERT INTO reports (id, item_id, item_name, type, quantity, reported_by, timestamp, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (report_id, item_id, row["name"], report_type, quantity, performed_by, now, notes),
        )
        conn.execute(
            "INSERT INTO activity_log (item_id, action, item_name, quantity, performed_by, timestamp, details) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (item_id, f"reported_{report_type}", row["name"], quantity, performed_by, now, f"{quantity}x {row['name']} reported as {report_type}"),
        )
    report = get_report(report_id)
    item = get_item(item_id)
    return report, item, None


def get_report(report_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return dict(row) if row else None


def get_all_reports():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM reports ORDER BY timestamp DESC").fetchall()
        return [dict(r) for r in rows]


def resolve_report(report_id, resolution, recovered, performed_by):
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not row:
            return False
        conn.execute(
            "UPDATE reports SET resolved = 1, resolved_at = ?, resolution = ? WHERE id = ?",
            (now, resolution, report_id),
        )
        if recovered:
            conn.execute(
                "UPDATE equipment SET missing = MAX(0, missing - ?), current_quantity = current_quantity + ? WHERE id = ?",
                (row["quantity"], row["quantity"], row["item_id"]),
            )
        conn.execute(
            "INSERT INTO activity_log (item_id, action, item_name, performed_by, timestamp, details) VALUES (?, 'report_resolved', ?, ?, ?, ?)",
            (row["item_id"], row["item_name"], performed_by, now, f"Resolved: {resolution}, Recovered: {recovered}"),
        )
    return True


# ---- Activity Log ----

def get_activity_log(limit=200):
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM activity_log ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


# ---- Export helpers ----

def get_full_export():
    """Return items, reports, checkouts, and log for CSV export."""
    return {
        "items": get_all_items(),
        "reports": get_all_reports(),
        "checkouts": get_all_checkouts(500),
        "log": get_activity_log(500),
    }


# ---- QR Code helpers ----

def create_qr_code(item_id, created_by):
    """Create a persistent QR code record for an equipment item."""
    qr_id = f"qr_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO qr_codes (id, item_id, created_at, created_by) VALUES (?, ?, ?, ?)",
            (qr_id, item_id, now, created_by),
        )
    return {"id": qr_id, "item_id": item_id, "created_at": now, "created_by": created_by}


def get_qr_code(qr_id):
    """Get a QR code record by its ID."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM qr_codes WHERE id = ?", (qr_id,)).fetchone()
        return dict(row) if row else None


def get_qr_codes_for_item(item_id):
    """Get all QR codes for an equipment item."""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM qr_codes WHERE item_id = ? ORDER BY created_at DESC", (item_id,)).fetchall()
        return [dict(r) for r in rows]


def get_all_qr_codes():
    """Get all QR codes."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT qr_codes.*, equipment.name as item_name FROM qr_codes "
            "LEFT JOIN equipment ON qr_codes.item_id = equipment.id ORDER BY qr_codes.created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def delete_qr_code(qr_id):
    """Delete a QR code (makes it stop working)."""
    with get_db() as conn:
        conn.execute("DELETE FROM qr_codes WHERE id = ?", (qr_id,))
    return True
