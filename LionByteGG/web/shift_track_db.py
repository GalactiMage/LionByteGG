"""Shift tracking for student workers.

Every shift a linked worker works becomes a *session* with a snapshot of the tasks
they were given (their role's start/end tasks from LionShift's Shift Tasks editor,
plus any one-off tasks a director assigned to them). Workers tick tasks off on the
My Shift page; Nova won't let them clock out while any are left. Directors see it
all on LionShift -> Student Workers.

Times are stored as UTC ISO strings ending in "Z".
"""
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "shift_tracking.db")


def utcnow():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_utc_iso(ts):
    """Any stored timestamp (naive = UTC, or aware) -> 'YYYY-MM-DDTHH:MM:SSZ'."""
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None


def _parse(ts):
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return None


@contextmanager
def get_db():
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


def init_db():
    os.makedirs(DB_DIR, exist_ok=True)
    with get_db() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id            TEXT PRIMARY KEY,
                discord_id    TEXT NOT NULL,
                worker_name   TEXT DEFAULT '',
                nova_user_id  INTEGER,
                nova_username TEXT DEFAULT '',
                shift_type    TEXT DEFAULT '',
                shift_label   TEXT DEFAULT '',
                room          TEXT DEFAULT '',
                room_label    TEXT DEFAULT '',
                shift_date    TEXT DEFAULT '',
                sched_start   TEXT DEFAULT '',
                sched_end     TEXT DEFAULT '',
                clock_in_at   TEXT NOT NULL,
                clock_out_at  TEXT,
                in_source     TEXT DEFAULT '',
                out_source    TEXT DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_sess_worker ON sessions(discord_id, clock_in_at);
            CREATE INDEX IF NOT EXISTS idx_sess_open ON sessions(discord_id, clock_out_at);

            CREATE TABLE IF NOT EXISTS task_checks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id  TEXT NOT NULL,
                phase       TEXT NOT NULL,          -- start | end | assigned
                text        TEXT NOT NULL,
                required    INTEGER DEFAULT 0,
                position    INTEGER DEFAULT 0,
                assigned_id INTEGER,
                checkout_id TEXT,                   -- set on "equipment still out" tasks (closing_equipment.py)
                done        INTEGER DEFAULT 0,
                done_at     TEXT,
                done_by     TEXT DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_tc_session ON task_checks(session_id);

            CREATE TABLE IF NOT EXISTS assigned_tasks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_id  TEXT NOT NULL,
                text        TEXT NOT NULL,
                for_date    TEXT,                   -- NULL = their next shift
                created_by  TEXT DEFAULT '',
                created_at  TEXT,
                status      TEXT DEFAULT 'open',    -- open | done | cancelled
                done_at     TEXT,
                session_id  TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_at_worker ON assigned_tasks(discord_id, status);

            CREATE TABLE IF NOT EXISTS handoff_notes (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                text          TEXT NOT NULL,
                category      TEXT DEFAULT 'general',   -- general | pc | equipment | event | heads_up
                important     INTEGER DEFAULT 0,
                author_user   INTEGER,                  -- Nova account id
                author_name   TEXT DEFAULT '',
                author_did    TEXT,                     -- LionShift/Discord id when linked (for the avatar)
                created_at    TEXT NOT NULL,
                expires_at    TEXT,                     -- NULL = stays until someone resolves it
                resolved_at   TEXT,
                resolved_by   TEXT DEFAULT '',
                resolve_note  TEXT DEFAULT '',
                deleted       INTEGER DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_handoff_active ON handoff_notes(deleted, resolved_at, created_at);

            CREATE TABLE IF NOT EXISTS handoff_seen (
                note_id   INTEGER NOT NULL,
                user_id   INTEGER NOT NULL,
                user_name TEXT DEFAULT '',
                user_did  TEXT,
                seen_at   TEXT NOT NULL,
                PRIMARY KEY (note_id, user_id)
            );
        """)
        if "checkout_id" not in [r[1] for r in c.execute("PRAGMA table_info(task_checks)").fetchall()]:
            c.execute("ALTER TABLE task_checks ADD COLUMN checkout_id TEXT")
        c.execute("CREATE INDEX IF NOT EXISTS idx_tc_checkout ON task_checks(checkout_id)")


# ---------------------------------------------------------------- sessions

def _session_dict(r):
    return dict(r) if r else None


def open_session(discord_id):
    with get_db() as c:
        return _session_dict(c.execute(
            "SELECT * FROM sessions WHERE discord_id=? AND clock_out_at IS NULL ORDER BY clock_in_at DESC LIMIT 1",
            (str(discord_id),)).fetchone())


def get_session(sid):
    with get_db() as c:
        return _session_dict(c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone())


def _attach_assigned(c, sid, discord_id, shift_date):
    rows = c.execute("SELECT * FROM assigned_tasks WHERE discord_id=? AND status='open' AND (session_id IS NULL OR session_id='') "
                     "AND (for_date IS NULL OR for_date='' OR for_date<=?) ORDER BY id", (str(discord_id), shift_date)).fetchall()
    base = c.execute("SELECT COALESCE(MAX(position),0) FROM task_checks WHERE session_id=?", (sid,)).fetchone()[0]
    for i, a in enumerate(rows, 1):
        c.execute("INSERT INTO task_checks(session_id, phase, text, required, position, assigned_id) VALUES (?,?,?,?,?,?)",
                  (sid, "assigned", a["text"], 1, base + i, a["id"]))
        c.execute("UPDATE assigned_tasks SET session_id=? WHERE id=?", (sid, a["id"]))


def start_session(discord_id, worker_name, nova_user_id, nova_username, shift, clock_in_at, source, tasks):
    """tasks: [(phase, text, required)]. Closes any session left open first."""
    sid = uuid.uuid4().hex
    shift = shift or {}
    with get_db() as c:
        c.execute("UPDATE sessions SET clock_out_at=?, out_source='superseded' WHERE discord_id=? AND clock_out_at IS NULL",
                  (to_utc_iso(clock_in_at) or utcnow(), str(discord_id)))
        c.execute("""INSERT INTO sessions(id, discord_id, worker_name, nova_user_id, nova_username, shift_type, shift_label, room,
                     room_label, shift_date, sched_start, sched_end, clock_in_at, in_source) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (sid, str(discord_id), worker_name or "", nova_user_id, nova_username or "", shift.get("type") or "",
                   shift.get("type_label") or "", shift.get("room") or "", shift.get("room_label") or "",
                   shift.get("date") or "", shift.get("start_label") or "", shift.get("end_label") or "",
                   to_utc_iso(clock_in_at) or utcnow(), source))
        for i, (phase, text, req) in enumerate(tasks or [], 1):
            c.execute("INSERT INTO task_checks(session_id, phase, text, required, position) VALUES (?,?,?,?,?)",
                      (sid, phase, text, 1 if req else 0, i))
        _attach_assigned(c, sid, discord_id, shift.get("date") or datetime.now().date().isoformat())
    return sid


def end_session(sid, clock_out_at=None, source=""):
    with get_db() as c:
        c.execute("UPDATE sessions SET clock_out_at=?, out_source=? WHERE id=? AND clock_out_at IS NULL",
                  (to_utc_iso(clock_out_at) or utcnow(), source, sid))
        # Assigned tasks that weren't finished go back to the worker's list for next time.
        for r in c.execute("SELECT assigned_id FROM task_checks WHERE session_id=? AND assigned_id IS NOT NULL AND done=0", (sid,)).fetchall():
            c.execute("UPDATE assigned_tasks SET session_id=NULL WHERE id=? AND status='open'", (r["assigned_id"],))


def session_tasks(sid):
    with get_db() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM task_checks WHERE session_id=? ORDER BY CASE phase WHEN 'assigned' THEN 0 WHEN 'start' THEN 1 ELSE 2 END, position",
            (sid,)).fetchall()]


def tasks_left(sid):
    with get_db() as c:
        return c.execute("SELECT COUNT(*) FROM task_checks WHERE session_id=? AND done=0", (sid,)).fetchone()[0]


def set_task(sid, task_id, done, by):
    """Tick or untick a task on an OPEN session. Returns the updated task or None."""
    with get_db() as c:
        s = c.execute("SELECT clock_out_at FROM sessions WHERE id=?", (sid,)).fetchone()
        t = c.execute("SELECT * FROM task_checks WHERE id=? AND session_id=?", (int(task_id), sid)).fetchone()
        if not s or s["clock_out_at"] or not t:
            return None
        now = utcnow()
        c.execute("UPDATE task_checks SET done=?, done_at=?, done_by=? WHERE id=?",
                  (1 if done else 0, now if done else None, by if done else "", t["id"]))
        if t["assigned_id"]:
            c.execute("UPDATE assigned_tasks SET status=?, done_at=? WHERE id=?",
                      ("done" if done else "open", now if done else None, t["assigned_id"]))
        return dict(c.execute("SELECT * FROM task_checks WHERE id=?", (t["id"],)).fetchone())


def list_sessions(discord_id=None, since=None, limit=50):
    q, args = "SELECT s.*, (SELECT COUNT(*) FROM task_checks t WHERE t.session_id=s.id) AS task_total, " \
              "(SELECT COUNT(*) FROM task_checks t WHERE t.session_id=s.id AND t.done=1) AS task_done FROM sessions s WHERE 1=1", []
    if discord_id:
        q += " AND s.discord_id=?"; args.append(str(discord_id))
    if since:
        q += " AND s.clock_in_at>=?"; args.append(since)
    q += " ORDER BY s.clock_in_at DESC LIMIT ?"; args.append(int(limit))
    with get_db() as c:
        return [dict(r) for r in c.execute(q, args).fetchall()]


def session_hours(s, now=None):
    a, b = _parse(s.get("clock_in_at")), _parse(s.get("clock_out_at")) or (now or datetime.now(timezone.utc))
    if not a:
        return 0.0
    return max(0.0, min(16.0, (b - a).total_seconds() / 3600.0))


def worker_stats(discord_id, days=30):
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = list_sessions(discord_id, since, 500)
    closed = [r for r in rows if r.get("clock_out_at")]
    total = sum(r["task_total"] for r in closed)
    done = sum(r["task_done"] for r in closed)
    return {"shifts": len(rows), "hours": round(sum(session_hours(r) for r in rows), 1),
            "task_total": total, "task_done": done,
            "task_rate": (round(100 * done / total) if total else None),
            "last_shift": rows[0]["clock_in_at"] if rows else None}


def recent_completions(limit=25, discord_id=None):
    """Newest ticked-off tasks across every worker (the 'tasks being done' feed)."""
    q = ("SELECT t.id, t.text, t.phase, t.done_at, t.done_by, s.discord_id, s.worker_name, s.shift_label, s.id AS session_id "
         "FROM task_checks t JOIN sessions s ON s.id=t.session_id WHERE t.done=1")
    args = []
    if discord_id:
        q += " AND s.discord_id=?"; args.append(str(discord_id))
    q += " ORDER BY t.done_at DESC LIMIT ?"; args.append(int(limit))
    with get_db() as c:
        return [dict(r) for r in c.execute(q, args).fetchall()]


# ---------------------------------------------------------------- equipment still out at closing
# One task per open checkout on each closer's list (see closing_equipment.py).

def open_sessions_for(shift_type, shift_date, max_hours=16):
    """Open sessions of one shift type for a day. A session with no scheduled date counts
    if it started in the last max_hours."""
    since = (datetime.now(timezone.utc) - timedelta(hours=max_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with get_db() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM sessions WHERE clock_out_at IS NULL AND shift_type=? AND "
            "(shift_date=? OR ((shift_date IS NULL OR shift_date='') AND clock_in_at>=?))",
            (shift_type, shift_date, since)).fetchall()]


def add_equipment_tasks(sid, items):
    """items: [(checkout_id, text)]. Adds the missing ones to the end of the session's
    "Before you clock out" list and refreshes the wording of ones not done yet
    (a partial return changes the count). Returns how many were added."""
    added = 0
    with get_db() as c:
        s = c.execute("SELECT clock_out_at FROM sessions WHERE id=?", (sid,)).fetchone()
        if not s or s["clock_out_at"]:
            return 0
        have = {r["checkout_id"]: r for r in c.execute(
            "SELECT id, checkout_id, text, done FROM task_checks WHERE session_id=? AND checkout_id IS NOT NULL", (sid,)).fetchall()}
        pos = c.execute("SELECT COALESCE(MAX(position),0) FROM task_checks WHERE session_id=?", (sid,)).fetchone()[0]
        for co_id, text in items:
            row = have.get(co_id)
            if row is None:
                pos += 1
                c.execute("INSERT INTO task_checks(session_id, phase, text, required, position, checkout_id) VALUES (?,?,?,?,?,?)",
                          (sid, "end", text, 1, pos, co_id))
                added += 1
            elif not row["done"] and row["text"] != text:
                c.execute("UPDATE task_checks SET text=? WHERE id=?", (text, row["id"]))
    return added


def open_equipment_tasks():
    """Unchecked equipment tasks on open sessions: [{id, session_id, checkout_id}]."""
    with get_db() as c:
        return [dict(r) for r in c.execute(
            "SELECT t.id, t.session_id, t.checkout_id FROM task_checks t JOIN sessions s ON s.id=t.session_id "
            "WHERE t.checkout_id IS NOT NULL AND t.done=0 AND s.clock_out_at IS NULL").fetchall()]


def finish_checkout_tasks(checkout_id, by, except_task_id=None):
    """Ticks every unchecked task for one checkout on open sessions (it came back, or
    another closer dealt with it). Returns how many were ticked."""
    now = utcnow()
    with get_db() as c:
        cur = c.execute(
            "UPDATE task_checks SET done=1, done_at=?, done_by=? WHERE checkout_id=? AND done=0 AND id<>? "
            "AND session_id IN (SELECT id FROM sessions WHERE clock_out_at IS NULL)",
            (now, by, checkout_id, int(except_task_id or 0)))
        return cur.rowcount


# ---------------------------------------------------------------- assigned tasks

def add_assigned(discord_id, text, created_by, for_date=None):
    with get_db() as c:
        cur = c.execute("INSERT INTO assigned_tasks(discord_id, text, for_date, created_by, created_at) VALUES (?,?,?,?,?)",
                        (str(discord_id), text, for_date or None, created_by, utcnow()))
        aid = cur.lastrowid
        # Already on shift and it's for today (or no date)? Put it on their list right now.
        s = c.execute("SELECT * FROM sessions WHERE discord_id=? AND clock_out_at IS NULL ORDER BY clock_in_at DESC LIMIT 1",
                      (str(discord_id),)).fetchone()
        if s and (not for_date or for_date <= (s["shift_date"] or for_date)):
            _attach_assigned(c, s["id"], discord_id, s["shift_date"] or for_date or "9999-12-31")
        return aid


def cancel_assigned(aid):
    with get_db() as c:
        a = c.execute("SELECT * FROM assigned_tasks WHERE id=?", (int(aid),)).fetchone()
        if not a or a["status"] != "open":
            return False
        c.execute("UPDATE assigned_tasks SET status='cancelled' WHERE id=?", (a["id"],))
        c.execute("DELETE FROM task_checks WHERE assigned_id=? AND done=0", (a["id"],))
        return True


def list_assigned(discord_id=None, include_closed=False, limit=100):
    q, args = "SELECT * FROM assigned_tasks WHERE 1=1", []
    if discord_id:
        q += " AND discord_id=?"; args.append(str(discord_id))
    if not include_closed:
        q += " AND status='open'"
    q += " ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, id DESC LIMIT ?"; args.append(int(limit))
    with get_db() as c:
        return [dict(r) for r in c.execute(q, args).fetchall()]


# ---------------------------------------------------------------- handoff notes
# Notes the outgoing worker leaves for the next shift ("PC 12's mouse is broken").
# Shown at the top of My Shift until they expire or someone marks them resolved.

HANDOFF_CATEGORIES = ("general", "pc", "equipment", "event", "heads_up")


def add_handoff(text, category, important, author_user, author_name, author_did, keep_hours=None):
    now = datetime.now(timezone.utc)
    exp = (now + timedelta(hours=keep_hours)).strftime("%Y-%m-%dT%H:%M:%SZ") if keep_hours else None
    with get_db() as c:
        cur = c.execute("""INSERT INTO handoff_notes(text, category, important, author_user, author_name, author_did, created_at, expires_at)
                           VALUES (?,?,?,?,?,?,?,?)""",
                        (text, category if category in HANDOFF_CATEGORIES else "general", 1 if important else 0,
                         author_user, author_name or "", author_did, now.strftime("%Y-%m-%dT%H:%M:%SZ"), exp))
        nid = cur.lastrowid
        if author_user:   # you've obviously seen your own note
            c.execute("INSERT OR IGNORE INTO handoff_seen(note_id, user_id, user_name, user_did, seen_at) VALUES (?,?,?,?,?)",
                      (nid, author_user, author_name or "", author_did, utcnow()))
        return nid


def get_handoff(nid):
    with get_db() as c:
        r = c.execute("SELECT * FROM handoff_notes WHERE id=? AND deleted=0", (int(nid),)).fetchone()
        return dict(r) if r else None


def mark_handoff_seen(nid, user_id, user_name, user_did):
    with get_db() as c:
        c.execute("INSERT OR IGNORE INTO handoff_seen(note_id, user_id, user_name, user_did, seen_at) VALUES (?,?,?,?,?)",
                  (int(nid), user_id, user_name or "", user_did, utcnow()))


def resolve_handoff(nid, by, note=""):
    with get_db() as c:
        cur = c.execute("UPDATE handoff_notes SET resolved_at=?, resolved_by=?, resolve_note=? WHERE id=? AND deleted=0 AND resolved_at IS NULL",
                        (utcnow(), by or "", (note or "")[:200], int(nid)))
        return cur.rowcount > 0


def reopen_handoff(nid):
    with get_db() as c:
        return c.execute("UPDATE handoff_notes SET resolved_at=NULL, resolved_by='', resolve_note='' WHERE id=? AND deleted=0",
                         (int(nid),)).rowcount > 0


def delete_handoff(nid):
    with get_db() as c:
        return c.execute("UPDATE handoff_notes SET deleted=1 WHERE id=? AND deleted=0", (int(nid),)).rowcount > 0


def list_handoff(resolved_hours=48, resolved_limit=12):
    """Active notes (newest first, important on top) + recently resolved ones, each with who has seen it."""
    now = utcnow()
    since = (datetime.now(timezone.utc) - timedelta(hours=resolved_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with get_db() as c:
        active = [dict(r) for r in c.execute(
            "SELECT * FROM handoff_notes WHERE deleted=0 AND resolved_at IS NULL AND (expires_at IS NULL OR expires_at > ?) "
            "ORDER BY important DESC, created_at DESC LIMIT 60", (now,)).fetchall()]
        resolved = [dict(r) for r in c.execute(
            "SELECT * FROM handoff_notes WHERE deleted=0 AND resolved_at IS NOT NULL AND resolved_at >= ? ORDER BY resolved_at DESC LIMIT ?",
            (since, int(resolved_limit))).fetchall()]
        ids = [n["id"] for n in active + resolved]
        seen = {}
        if ids:
            q = "SELECT * FROM handoff_seen WHERE note_id IN (%s) ORDER BY seen_at" % ",".join("?" * len(ids))
            for r in c.execute(q, ids).fetchall():
                seen.setdefault(r["note_id"], []).append(dict(r))
    for n in active + resolved:
        n["seen"] = seen.get(n["id"], [])
    return active, resolved
