"""
Arena Bookings - SQLite-backed, PII-encrypted.

Lives in the same arena.db as sign-ins and uses the same Fernet key, so names,
emails, phone numbers and booking codes are never stored in plaintext. Times are
stored as epoch seconds (server clock) so overlap checks are simple integer math.

Booking kinds:
  personal  - one guest, one PC, a fixed time slot (self-serve from /booking)
  event     - a group/event request; staff approve or decline it in Nova

Statuses:
  personal: booked -> checked_in -> completed   (or cancelled / no_show)
  event:    pending -> approved | declined       (or cancelled)
"""

import hashlib
import json
import secrets
import time
import uuid
from datetime import datetime

from arena_db import get_db, _enc, _dec, _email_hash

ACTIVE_STATUSES = ("booked", "checked_in")       # statuses that hold a machine


def _now_iso():
    return datetime.now().isoformat(timespec="seconds")


def _code_hash(code):
    digits = "".join(ch for ch in str(code or "") if ch.isdigit())
    return hashlib.sha256(("arena-booking:" + digits).encode("utf-8")).hexdigest() if digits else ""


def format_code(code):
    """'482917' -> '482-917' for display."""
    c = "".join(ch for ch in str(code or "") if ch.isdigit())
    return f"{c[:3]}-{c[3:]}" if len(c) == 6 else c


def init_booking_db():
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS bookings (
                id            TEXT PRIMARY KEY,
                kind          TEXT NOT NULL DEFAULT 'personal',
                status        TEXT NOT NULL,
                code_hash     TEXT,
                code_enc      TEXT,
                machine_uuid  TEXT DEFAULT '',
                machine_name  TEXT DEFAULT '',
                start_ts      INTEGER NOT NULL,
                end_ts        INTEGER NOT NULL,
                duration_min  INTEGER NOT NULL,
                name_enc      TEXT,
                email_enc     TEXT,
                email_hash    TEXT,
                phone_enc     TEXT,
                details_enc   TEXT,
                group_size    INTEGER DEFAULT 1,
                source        TEXT DEFAULT 'web',
                created_at    TEXT,
                created_ts    INTEGER,
                checked_in_at TEXT DEFAULT '',
                checked_in_kiosk TEXT DEFAULT '',
                cancelled_at  TEXT DEFAULT '',
                cancelled_by  TEXT DEFAULT '',
                cancel_reason TEXT DEFAULT '',
                staff_note_enc TEXT DEFAULT '',
                updated_at    TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_bk_status_start ON bookings (status, start_ts);
            CREATE INDEX IF NOT EXISTS idx_bk_machine ON bookings (machine_uuid, start_ts);
            CREATE INDEX IF NOT EXISTS idx_bk_code ON bookings (code_hash);
            CREATE INDEX IF NOT EXISTS idx_bk_email ON bookings (email_hash);
        """)


def _row(r, include_code=False):
    if r is None:
        return None
    d = {
        "id": r["id"], "kind": r["kind"], "status": r["status"],
        "machine_uuid": r["machine_uuid"], "machine_name": r["machine_name"],
        "start_ts": r["start_ts"], "end_ts": r["end_ts"], "duration_min": r["duration_min"],
        "name": _dec(r["name_enc"]), "email": _dec(r["email_enc"]), "phone": _dec(r["phone_enc"]),
        "group_size": r["group_size"], "source": r["source"],
        "created_at": r["created_at"], "checked_in_at": r["checked_in_at"],
        "checked_in_kiosk": r["checked_in_kiosk"], "cancelled_at": r["cancelled_at"],
        "cancelled_by": r["cancelled_by"], "cancel_reason": r["cancel_reason"],
        "staff_note": _dec(r["staff_note_enc"]),
    }
    try:
        d["details"] = json.loads(_dec(r["details_enc"]) or "{}")
    except ValueError:
        d["details"] = {}
    if include_code:
        d["code"] = format_code(_dec(r["code_enc"]))
    return d


def new_unique_code(conn):
    """A random 6-digit code not used by any booking that could still be redeemed."""
    for _ in range(50):
        code = f"{secrets.randbelow(1_000_000):06d}"
        hit = conn.execute(
            "SELECT 1 FROM bookings WHERE code_hash=? AND status IN ('booked','checked_in','pending','approved')",
            (_code_hash(code),)).fetchone()
        if not hit:
            return code
    raise RuntimeError("Could not generate a unique booking code")


def overlapping(conn, machine_uuid, start_ts, end_ts, exclude_id=None):
    q = ("SELECT * FROM bookings WHERE kind='personal' AND machine_uuid=? AND status IN ('booked','checked_in') "
         "AND start_ts < ? AND end_ts > ?")
    args = [machine_uuid, end_ts, start_ts]
    if exclude_id:
        q += " AND id != ?"
        args.append(exclude_id)
    return conn.execute(q, args).fetchall()


def create(rec, conn=None):
    """Insert a booking. `rec` uses plaintext fields; PII is encrypted here.
    Returns (booking_dict_with_code, plain_code)."""
    def _do(c):
        code = rec.get("code") or new_unique_code(c)
        bid = uuid.uuid4().hex
        now = _now_iso()
        c.execute("""INSERT INTO bookings (id, kind, status, code_hash, code_enc, machine_uuid, machine_name,
                      start_ts, end_ts, duration_min, name_enc, email_enc, email_hash, phone_enc, details_enc,
                      group_size, source, created_at, created_ts, updated_at)
                     VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (bid, rec.get("kind", "personal"), rec["status"], _code_hash(code), _enc(code),
                   rec.get("machine_uuid", ""), rec.get("machine_name", ""),
                   int(rec["start_ts"]), int(rec["end_ts"]), int(rec["duration_min"]),
                   _enc(rec.get("name", "")), _enc((rec.get("email") or "").lower()),
                   _email_hash(rec.get("email")), _enc(rec.get("phone", "")),
                   _enc(json.dumps(rec.get("details") or {})), int(rec.get("group_size") or 1),
                   rec.get("source", "web"), now, int(time.time()), now))
        return _row(c.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone(), include_code=True), code
    if conn is not None:
        return _do(conn)
    with get_db() as c:
        return _do(c)


def get(bid, include_code=False):
    with get_db() as conn:
        return _row(conn.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone(), include_code)


def find_by_code(code, include_code=False):
    """Most recent booking for a code (codes are only unique among live bookings)."""
    h = _code_hash(code)
    if not h:
        return None
    with get_db() as conn:
        r = conn.execute("SELECT * FROM bookings WHERE code_hash=? ORDER BY created_ts DESC LIMIT 1", (h,)).fetchone()
        return _row(r, include_code)


def update(bid, **fields):
    """Update plain columns; *_enc columns are passed as their plaintext name (e.g. staff_note)."""
    enc_map = {"staff_note": "staff_note_enc", "name": "name_enc", "phone": "phone_enc"}
    sets, args = [], []
    for k, v in fields.items():
        if k in enc_map:
            sets.append(f"{enc_map[k]}=?")
            args.append(_enc(v or ""))
        elif k == "email":
            sets += ["email_enc=?", "email_hash=?"]
            args += [_enc((v or "").lower()), _email_hash(v)]
        elif k in ("status", "machine_uuid", "machine_name", "start_ts", "end_ts", "duration_min",
                   "checked_in_at", "checked_in_kiosk", "cancelled_at", "cancelled_by", "cancel_reason"):
            sets.append(f"{k}=?")
            args.append(v)
    if not sets:
        return get(bid)
    sets.append("updated_at=?")
    args.append(_now_iso())
    args.append(bid)
    with get_db() as conn:
        conn.execute(f"UPDATE bookings SET {', '.join(sets)} WHERE id=?", args)
    return get(bid, include_code=True)


def list_range(start_ts, end_ts, kind=None, include_code=True):
    q = "SELECT * FROM bookings WHERE start_ts < ? AND end_ts > ?"
    args = [end_ts, start_ts]
    if kind:
        q += " AND kind=?"
        args.append(kind)
    q += " ORDER BY start_ts"
    with get_db() as conn:
        return [_row(r, include_code) for r in conn.execute(q, args).fetchall()]


def list_active_personal(from_ts, to_ts):
    """Live personal bookings (booked / checked in) touching [from_ts, to_ts)."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM bookings WHERE kind='personal' AND status IN ('booked','checked_in') "
            "AND start_ts < ? AND end_ts > ? ORDER BY start_ts", (to_ts, from_ts)).fetchall()
        return [_row(r) for r in rows]


def busy_intervals(from_ts, to_ts):
    """machine_uuid -> [(start, end)] for live personal bookings (no PII - safe for the public site)."""
    out = {}
    with get_db() as conn:
        for r in conn.execute(
                "SELECT machine_uuid, start_ts, end_ts FROM bookings WHERE kind='personal' "
                "AND status IN ('booked','checked_in') AND start_ts < ? AND end_ts > ?", (to_ts, from_ts)):
            out.setdefault(r["machine_uuid"], []).append((r["start_ts"], r["end_ts"]))
    return out


def count_active_for_email(email, now_ts):
    h = _email_hash(email)
    if not h:
        return 0
    with get_db() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM bookings WHERE email_hash=? AND kind='personal' "
            "AND status IN ('booked','checked_in') AND end_ts > ?", (h, now_ts)).fetchone()[0]


def count_for_email_between(email, start_ts, end_ts):
    """Personal bookings this email has (or had) starting in [start_ts, end_ts):
    booked, checked in or completed. Cancelled / no-show ones don't count."""
    h = _email_hash(email)
    if not h:
        return 0
    with get_db() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM bookings WHERE email_hash=? AND kind='personal' "
            "AND status IN ('booked','checked_in','completed') AND start_ts >= ? AND start_ts < ?",
            (h, start_ts, end_ts)).fetchone()[0]


CLOSED_STATUSES = ("cancelled", "declined", "no_show", "completed")


def delete(bid):
    """Permanently remove a closed booking / request (staff clean-up). Live ones are refused."""
    marks = ",".join("?" * len(CLOSED_STATUSES))
    with get_db() as conn:
        return conn.execute(f"DELETE FROM bookings WHERE id=? AND status IN ({marks})", (bid, *CLOSED_STATUSES)).rowcount


def delete_closed_events():
    """Remove every declined or cancelled event request."""
    with get_db() as conn:
        return conn.execute("DELETE FROM bookings WHERE kind='event' AND status IN ('declined','cancelled')").rowcount


def count_recent_no_shows(email, since_ts):
    h = _email_hash(email)
    if not h:
        return 0
    with get_db() as conn:
        return conn.execute("SELECT COUNT(*) FROM bookings WHERE email_hash=? AND status='no_show' AND start_ts >= ?",
                            (h, since_ts)).fetchone()[0]


def list_events(statuses=("pending", "approved"), limit=200):
    marks = ",".join("?" * len(statuses))
    with get_db() as conn:
        rows = conn.execute(f"SELECT * FROM bookings WHERE kind='event' AND status IN ({marks}) "
                            f"ORDER BY start_ts LIMIT ?", (*statuses, limit)).fetchall()
        return [_row(r, include_code=True) for r in rows]


def history_for_email(email, limit=50):
    h = _email_hash(email)
    if not h:
        return []
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM bookings WHERE email_hash=? ORDER BY start_ts DESC LIMIT ?",
                            (h, limit)).fetchall()
        return [_row(r) for r in rows]


def due_no_shows(now_ts, grace_s):
    """Booked (not checked in) whose start + grace has passed."""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM bookings WHERE kind='personal' AND status='booked' AND start_ts + ? < ?",
                            (grace_s, now_ts)).fetchall()
        return [_row(r) for r in rows]


def complete_finished(now_ts):
    """checked_in -> completed once the booked time is over. Returns how many changed."""
    with get_db() as conn:
        cur = conn.execute("UPDATE bookings SET status='completed', updated_at=? "
                           "WHERE kind='personal' AND status='checked_in' AND end_ts <= ?", (_now_iso(), now_ts))
        return cur.rowcount


def stats(day_start_ts, day_end_ts, since_ts):
    with get_db() as conn:
        def one(q, *a):
            return conn.execute(q, a).fetchone()[0]
        return {
            "today_total": one("SELECT COUNT(*) FROM bookings WHERE kind='personal' AND start_ts>=? AND start_ts<? "
                               "AND status NOT IN ('cancelled')", day_start_ts, day_end_ts),
            "today_checked_in": one("SELECT COUNT(*) FROM bookings WHERE kind='personal' AND start_ts>=? AND start_ts<? "
                                    "AND status IN ('checked_in','completed')", day_start_ts, day_end_ts),
            "upcoming": one("SELECT COUNT(*) FROM bookings WHERE kind='personal' AND status='booked' AND start_ts>=?",
                            int(time.time())),
            "no_shows_7d": one("SELECT COUNT(*) FROM bookings WHERE status='no_show' AND start_ts>=?", since_ts),
            "kept_7d": one("SELECT COUNT(*) FROM bookings WHERE status IN ('checked_in','completed') AND start_ts>=?", since_ts),
            "pending_events": one("SELECT COUNT(*) FROM bookings WHERE kind='event' AND status='pending'"),
        }


def purge_older_than(days):
    if not days or days <= 0:
        return 0
    cutoff = int(time.time()) - int(days) * 86400
    with get_db() as conn:
        return conn.execute("DELETE FROM bookings WHERE end_ts < ? AND status NOT IN ('booked','checked_in','pending')",
                            (cutoff,)).rowcount
