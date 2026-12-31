"""
Arena Sign-in Database — SQLite-backed, PII-encrypted.

Stores kiosk / manual arena check-ins in a real database instead of a flat
JSON file. Student PII (name, first, last, email) is encrypted at rest with the
same Fernet key Nova uses for roster PII, so the database file is useless
without the key. Non-identifying fields (kiosk, room, reason, staff, times) are
stored in the clear so they can be indexed and filtered quickly.
"""

import os
import re
import json
import uuid
import hashlib
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta

from cryptography.fernet import Fernet

# Same data dir as app.py's DATA_DIR (repo-root/data) so we share the PII key.
DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DB_PATH = os.path.join(DB_DIR, "arena.db")
KEY_FILE = os.path.join(DB_DIR, ".roster_encrypt_key")

_fernet = None


def _guard(table, n, reason):
    """Tell LionGuardGG this delete was Nova's own (so its data watcher doesn't alert)."""
    try:
        from suite import lionguard
        lionguard.note_delete("arena.db", table, n, reason)
    except Exception:
        pass


def _key():
    """Load (or create) the shared Fernet PII key."""
    global _fernet
    if _fernet is not None:
        return _fernet
    os.makedirs(DB_DIR, exist_ok=True)
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as f:
            key = f.read().strip()
    else:
        key = Fernet.generate_key()
        with open(KEY_FILE, "wb") as f:
            f.write(key)
    _fernet = Fernet(key)
    return _fernet


def _enc(value):
    """Encrypt a string to a Fernet token; empty stays empty (nothing to hide)."""
    value = value or ""
    if value == "":
        return ""
    return _key().encrypt(value.encode("utf-8")).decode("utf-8")


def _dec(token):
    if not token:
        return ""
    try:
        return _key().decrypt(token.encode("utf-8")).decode("utf-8")
    except Exception:
        return ""


def _email_hash(email):
    """Non-reversible lookup key for an email (so returning guests can be found
    without storing or scanning plaintext emails)."""
    norm = (email or "").strip().lower()
    if not norm:
        return ""
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")     # concurrent reads, fast writes
    conn.execute("PRAGMA synchronous=NORMAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_arena_db(legacy_json=None):
    """Create the schema, migrate a legacy JSON file once (if the DB is empty),
    and prune anything past retention."""
    os.makedirs(DB_DIR, exist_ok=True)
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS signins (
                id            TEXT PRIMARY KEY,
                name_enc      TEXT,
                first_enc     TEXT,
                last_enc      TEXT,
                email_enc     TEXT,
                kiosk_id      TEXT,
                kiosk_label   TEXT,
                room          TEXT,
                reason        TEXT DEFAULT '',
                checked_in_by TEXT DEFAULT '',
                accepted_rules INTEGER DEFAULT 1,
                manual        INTEGER DEFAULT 0,
                signed_in_at  TEXT,
                day           TEXT,
                kind          TEXT DEFAULT 'guest',
                machine       TEXT DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_signins_day ON signins(day);
            CREATE INDEX IF NOT EXISTS idx_signins_at  ON signins(signed_in_at);
            CREATE INDEX IF NOT EXISTS idx_signins_kiosk ON signins(kiosk_id);

            CREATE TABLE IF NOT EXISTS student_notes (
                id          TEXT PRIMARY KEY,
                email_hash  TEXT,
                email_enc   TEXT,
                name_enc    TEXT,
                note_enc    TEXT,
                note_type   TEXT DEFAULT 'general',
                author      TEXT DEFAULT '',
                created_at  TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_notes_emailhash ON student_notes(email_hash);

            CREATE TABLE IF NOT EXISTS incident_reports (
                id            TEXT PRIMARY KEY,
                title         TEXT,
                type          TEXT DEFAULT 'other',
                severity      TEXT DEFAULT 'low',
                status        TEXT DEFAULT 'open',
                involved_hash TEXT DEFAULT '',
                involved_name_enc  TEXT,
                involved_email_enc TEXT,
                description_enc TEXT,
                author        TEXT DEFAULT '',
                created_at    TEXT,
                resolved_at   TEXT,
                resolved_by   TEXT DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_incidents_at ON incident_reports(created_at);

            CREATE TABLE IF NOT EXISTS watchlist (
                email_hash  TEXT PRIMARY KEY,
                email_enc   TEXT,
                mode        TEXT DEFAULT 'watch',
                reason_enc  TEXT,
                added_by    TEXT DEFAULT '',
                added_at    TEXT
            );

            CREATE TABLE IF NOT EXISTS signin_flags (
                id          TEXT PRIMARY KEY,
                at          TEXT,
                kind        TEXT,
                severity    TEXT,
                email_hash  TEXT,
                email_enc   TEXT,
                name_enc    TEXT,
                kiosk_id    TEXT,
                kiosk_label TEXT,
                reason_enc  TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_flags_at ON signin_flags(at);
        """)
        # Add the returning-guest lookup column to older databases, then backfill.
        cols = [r[1] for r in conn.execute("PRAGMA table_info(signins)").fetchall()]
        if "email_hash" not in cols:
            conn.execute("ALTER TABLE signins ADD COLUMN email_hash TEXT DEFAULT ''")
            for r in conn.execute("SELECT id, email_enc FROM signins").fetchall():
                h = _email_hash(_dec(r["email_enc"]))
                if h:
                    conn.execute("UPDATE signins SET email_hash=? WHERE id=?", (h, r["id"]))
        conn.execute("CREATE INDEX IF NOT EXISTS idx_signins_emailhash ON signins(email_hash)")
        if "kind" not in cols:
            conn.execute("ALTER TABLE signins ADD COLUMN kind TEXT DEFAULT 'guest'")
        if "machine" not in cols:
            conn.execute("ALTER TABLE signins ADD COLUMN machine TEXT DEFAULT ''")
        if "method" not in cols:      # 'scan' = checked in with a Pride Card; '' = typed in
            conn.execute("ALTER TABLE signins ADD COLUMN method TEXT DEFAULT ''")

        # Incident reports — richer fields added after the original launch;
        # add them to any pre-existing database without losing old reports.
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS incident_attachments (
                id             TEXT PRIMARY KEY,
                incident_id    TEXT NOT NULL,
                stored_name    TEXT NOT NULL,
                original_name_enc TEXT,
                content_type   TEXT,
                size_bytes     INTEGER DEFAULT 0,
                uploaded_by    TEXT DEFAULT '',
                uploaded_at    TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_incident_attach ON incident_attachments(incident_id);

            -- Comments + activity timeline on a report. kind: 'comment' (staff wrote it)
            -- or 'system' (status / field changes recorded automatically).
            CREATE TABLE IF NOT EXISTS incident_comments (
                id          TEXT PRIMARY KEY,
                incident_id TEXT NOT NULL,
                kind        TEXT DEFAULT 'comment',
                body_enc    TEXT,
                author      TEXT DEFAULT '',
                created_at  TEXT,
                edited_at   TEXT DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_incident_comments ON incident_comments(incident_id, created_at);
        """)
        inc_cols = [r[1] for r in conn.execute("PRAGMA table_info(incident_reports)").fetchall()]
        for col_def in [
            ("incident_date", "TEXT DEFAULT ''"),
            ("location", "TEXT DEFAULT ''"),
            ("priority", "TEXT DEFAULT 'normal'"),
            ("second_name_enc", "TEXT"),
            ("second_email_enc", "TEXT"),
            ("witnesses_enc", "TEXT"),
            ("staff_assisted_enc", "TEXT"),
            ("action_taken", "TEXT DEFAULT ''"),
            ("follow_up_needed", "INTEGER DEFAULT 0"),
            ("follow_up_notes_enc", "TEXT"),
            ("follow_up_due", "TEXT DEFAULT ''"),
            ("injury_involved", "INTEGER DEFAULT 0"),
            ("weapon_involved", "INTEGER DEFAULT 0"),
            ("police_notified", "INTEGER DEFAULT 0"),
            ("police_case_number", "TEXT DEFAULT ''"),
            ("related_equipment", "TEXT DEFAULT ''"),
            ("estimated_cost", "TEXT DEFAULT ''"),
            ("stolen_items_enc", "TEXT"),
            ("tags", "TEXT DEFAULT ''"),
            ("confirmed_accurate", "INTEGER DEFAULT 0"),
        ]:
            if col_def[0] not in inc_cols:
                conn.execute(f"ALTER TABLE incident_reports ADD COLUMN {col_def[0]} {col_def[1]}")

        # Wellness check timers + staff activity log — both brand new tables.
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS wellness_checks (
                id             TEXT PRIMARY KEY,
                machine_uuid   TEXT,
                machine_name   TEXT,
                student_hash   TEXT DEFAULT '',
                student_name_enc  TEXT,
                student_email_enc TEXT,
                tier           TEXT DEFAULT 'general',
                session_started_at TEXT,
                due_at         TEXT,
                grace_deadline TEXT,
                status         TEXT DEFAULT 'pending',
                description_enc TEXT,
                resolved_at    TEXT,
                resolved_by    TEXT DEFAULT '',
                created_at     TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_wellness_status ON wellness_checks(status);
            CREATE INDEX IF NOT EXISTS idx_wellness_hash ON wellness_checks(student_hash);
            CREATE INDEX IF NOT EXISTS idx_wellness_machine ON wellness_checks(machine_uuid);

            CREATE TABLE IF NOT EXISTS wellness_events (
                id          TEXT PRIMARY KEY,
                check_id    TEXT NOT NULL,
                event_type  TEXT NOT NULL,
                staff_name  TEXT DEFAULT '',
                note_enc    TEXT,
                created_at  TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_wellness_events_check ON wellness_events(check_id);

            CREATE TABLE IF NOT EXISTS wellness_resets (
                student_hash TEXT PRIMARY KEY,
                reset_at     TEXT,
                reset_by     TEXT DEFAULT '',
                reason_enc   TEXT
            );

            CREATE TABLE IF NOT EXISTS staff_activity_log (
                id          TEXT PRIMARY KEY,
                staff_name  TEXT DEFAULT '',
                action_type TEXT NOT NULL,
                target      TEXT DEFAULT '',
                details_enc TEXT,
                created_at  TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_staff_log_at ON staff_activity_log(created_at);
            CREATE INDEX IF NOT EXISTS idx_staff_log_type ON staff_activity_log(action_type);

            CREATE TABLE IF NOT EXISTS session_times (
                id             TEXT PRIMARY KEY,
                student_hash   TEXT DEFAULT '',
                student_name_enc  TEXT,
                student_email_enc TEXT,
                machine_name   TEXT,
                started_at     TEXT,
                ended_at       TEXT,
                seconds        INTEGER DEFAULT 0,
                created_at     TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_session_times_hash ON session_times(student_hash);
            CREATE INDEX IF NOT EXISTS idx_session_times_created ON session_times(created_at);

            CREATE TABLE IF NOT EXISTS disclaimer_acks (
                id             TEXT PRIMARY KEY,
                disclaimer_id  TEXT NOT NULL,
                student_hash   TEXT DEFAULT '',
                student_email_enc TEXT,
                kiosk_id       TEXT DEFAULT '',
                required       INTEGER DEFAULT 0,
                created_at     TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_disclaimer_ack_hash ON disclaimer_acks(student_hash);
            CREATE INDEX IF NOT EXISTS idx_disclaimer_ack_disc ON disclaimer_acks(disclaimer_id);

            -- Check-ins that happened but were never recorded in Nova (e.g. before the kiosks
            -- went live), entered as a number per day. Not tied to any person: they only add
            -- to Activity's totals and daily chart, never to profiles, leaderboards or exports.
            CREATE TABLE IF NOT EXISTS signin_adjustments (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                day       TEXT NOT NULL,
                count     INTEGER NOT NULL,
                note      TEXT DEFAULT '',
                added_by  TEXT DEFAULT '',
                added_at  TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_signin_adj_day ON signin_adjustments(day);
        """)
        conn.executescript(_SUSPENSIONS_SQL)
        wc_cols = [r[1] for r in conn.execute("PRAGMA table_info(wellness_checks)").fetchall()]
        if "pushback_used" not in wc_cols:
            conn.execute("ALTER TABLE wellness_checks ADD COLUMN pushback_used INTEGER DEFAULT 0")
        for col in ("hold_reason", "hold_until", "hold_started_at", "hold_by"):
            if col not in wc_cols:
                conn.execute(f"ALTER TABLE wellness_checks ADD COLUMN {col} TEXT DEFAULT ''")
    if legacy_json and os.path.exists(legacy_json) and count() == 0:
        migrate_json(legacy_json)


def _insert(conn, rec):
    sid = rec.get("id") or uuid.uuid4().hex
    signed = rec.get("signed_in_at") or datetime.now().isoformat(timespec="seconds")
    conn.execute(
        """INSERT OR REPLACE INTO signins
           (id, name_enc, first_enc, last_enc, email_enc, kiosk_id, kiosk_label,
            room, reason, checked_in_by, accepted_rules, manual, signed_in_at, day, email_hash, kind, machine, method)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            sid,
            _enc(rec.get("name")), _enc(rec.get("first_name")),
            _enc(rec.get("last_name")), _enc(rec.get("email")),
            rec.get("kiosk_id"), rec.get("kiosk_label"), rec.get("room"),
            rec.get("reason", "") or "", rec.get("checked_in_by", "") or "",
            1 if rec.get("accepted_rules") else 0,
            1 if rec.get("manual") else 0,
            signed, (signed or "")[:10],
            _email_hash(rec.get("email")),
            rec.get("kind") or "guest",
            rec.get("machine") or "",
            "scan" if rec.get("method") == "scan" else "",
        ),
    )
    return sid


def signin_adjustments(dfrom="", dto=""):
    """{day: total uncounted check-ins} for days in [dfrom, dto] (blank = open-ended)."""
    q, args = "SELECT day, SUM(count) AS n FROM signin_adjustments WHERE 1=1", []
    if dfrom:
        q += " AND day>=?"; args.append(dfrom)
    if dto:
        q += " AND day<=?"; args.append(dto)
    try:
        with get_db() as conn:
            return {r["day"]: int(r["n"] or 0) for r in conn.execute(q + " GROUP BY day", args).fetchall()}
    except sqlite3.OperationalError:      # table not made yet (init_arena_db hasn't run)
        return {}


def add_signin_adjustment(day, count, note, added_by):
    with get_db() as conn:
        conn.execute("INSERT INTO signin_adjustments(day, count, note, added_by, added_at) VALUES (?,?,?,?,?)",
                     (day, int(count), note or "", added_by or "", datetime.now().isoformat(timespec="seconds")))


def add_signin(rec):
    """Insert one sign-in (single indexed write). Returns the record id.
    Name capitals are tidied ('alex rivera' -> 'Alex Rivera'), see tidy_name()."""
    rec = dict(rec)
    for k in ("name", "first_name", "last_name"):
        if rec.get(k):
            rec[k] = tidy_name(rec[k])
    with get_db() as conn:
        return _insert(conn, rec)


def _row_to_dict(r):
    rec = {
        "id": r["id"],
        "name": _dec(r["name_enc"]),
        "first_name": _dec(r["first_enc"]),
        "last_name": _dec(r["last_enc"]),
        "email": _dec(r["email_enc"]),
        "kiosk_id": r["kiosk_id"],
        "kiosk_label": r["kiosk_label"],
        "room": r["room"],
        "reason": r["reason"] or "",
        "checked_in_by": r["checked_in_by"] or "",
        "accepted_rules": bool(r["accepted_rules"]),
        "signed_in_at": r["signed_in_at"],
    }
    try:
        if r["machine"]:
            rec["machine"] = r["machine"]
    except (IndexError, KeyError):
        pass
    try:
        if r["kind"] and r["kind"] != "guest":
            rec["kind"] = r["kind"]
    except (IndexError, KeyError):
        pass
    if r["manual"]:
        rec["manual"] = True
    try:
        if r["method"] == "scan":
            rec["method"] = "scan"
    except (IndexError, KeyError):
        pass
    return rec


def get_all():
    """Return all sign-ins (decrypted) oldest-first — same shape as the old JSON list."""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM signins ORDER BY signed_in_at ASC").fetchall()
    return [_row_to_dict(r) for r in rows]


def replace_all(records):
    """Replace the whole table with the given list (used by retention prune)."""
    with get_db() as conn:
        before = conn.execute("SELECT COUNT(*) FROM signins").fetchone()[0]
        _guard("signins", max(0, before - len(records)), "retention prune")
        conn.execute("DELETE FROM signins")
        for rec in records:
            _insert(conn, rec)


def prune(days=30):
    """Delete sign-ins older than `days`. Returns rows removed."""
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    with get_db() as conn:
        cur = conn.execute("DELETE FROM signins WHERE day < ?", (cutoff,))
        _guard("signins", cur.rowcount, f"older than {days} days")
        return cur.rowcount


def clear_all():
    """Wipe every sign-in (irreversible)."""
    _guard("signins", "all", "clear all sign-ins")
    with get_db() as conn:
        conn.execute("DELETE FROM signins")


def count():
    with get_db() as conn:
        return conn.execute("SELECT COUNT(*) AS c FROM signins").fetchone()["c"]


def last_signin_at(email):
    """When this email last checked in (ISO time), or ''. Indexed by the email hash."""
    h = _email_hash(email)
    if not h:
        return ""
    with get_db() as conn:
        r = conn.execute("SELECT MAX(signed_in_at) AS t FROM signins WHERE email_hash=?", (h,)).fetchone()
    return (r["t"] if r else "") or ""


def machine_key(name):
    """'Island 4 S2' / 'ISLAND4S2' -> 'i4-2', 'Stage S1' / 'Stage1' -> 's1', else ''.
    Kiosk check-ins and GGLeap name the same PC differently; this matches them up."""
    n = str(name or "")
    m = re.search(r"island\s*(\d+)\s*s?\s*(\d+)", n, re.I)
    if m:
        return f"i{int(m.group(1))}-{int(m.group(2))}"
    m = re.search(r"stage\s*s?\s*(\d+)", n, re.I)
    return f"s{int(m.group(1))}" if m else ""


def usual_machine(email, days=180, min_times=3, min_share=0.3):
    """The PC this student picks at the kiosk most often, if there's a clear favourite:
    picked at least `min_times` times in the last `days` days, at least `min_share` of their
    picks, and more often than any other PC. Returns {"key", "times"} or None."""
    h = _email_hash(email)
    if not h:
        return None
    since = (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")
    with get_db() as conn:
        rows = conn.execute("SELECT machine FROM signins WHERE email_hash=? AND machine!='' AND signed_in_at>=?",
                            (h, since)).fetchall()
    counts = {}
    for r in rows:
        k = machine_key(r["machine"])
        if k:
            counts[k] = counts.get(k, 0) + 1
    if not counts:
        return None
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    key, times = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0
    if times < min_times or times / sum(counts.values()) < min_share or times <= second:
        return None
    return {"key": key, "times": times}


def find_recent_guest(email):
    """Look up a returning guest by email for kiosk fast-check-in.
    Returns {name, first_name, last_name, room, reason, visits, last_at} or None.
    Uses the non-reversible email hash so no plaintext email scan is needed."""
    h = _email_hash(email)
    if not h:
        return None
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM signins WHERE email_hash=? ORDER BY signed_in_at DESC",
            (h,),
        ).fetchall()
    if not rows:
        return None
    latest = rows[0]
    return {
        "name": _dec(latest["name_enc"]),
        "first_name": _dec(latest["first_enc"]),
        "last_name": _dec(latest["last_enc"]),
        "room": latest["room"] or "",
        "reason": latest["reason"] or "",
        "visits": len(rows),
        "last_at": latest["signed_in_at"],
    }


_NAME_PARTICLES = {"de", "del", "della", "da", "das", "di", "dos", "du", "la", "van", "von", "der", "den", "ter", "y"}
_NAME_ROMAN = {"ii", "iii", "iv", "vi", "vii", "viii"}
_NAME_VOWELS = set("aeiouy\u00e1\u00e9\u00ed\u00f3\u00fa\u00e0\u00e8\u00ec\u00f2\u00f9\u00e4\u00eb\u00ef\u00f6\u00fc\u00e2\u00ea\u00ee\u00f4\u00fb\u00e3\u00f5")


def _tidy_part(p):
    """One hyphen-free piece of a word: "o'neil" -> "O'Neil", 'mcdonald' -> 'McDonald'."""
    if not p:
        return p
    q = "'" if "'" in p else ("\u2019" if "\u2019" in p else "")
    if q:
        head, _, rest = p.partition(q)
        if len(head) == 1 and rest:
            return head.upper() + q + _tidy_part(rest)
        return head.capitalize() + q + rest.lower()          # "ja'mar" -> "Ja'mar"
    if p.lower().startswith("mc") and len(p) > 3:
        return "Mc" + p[2:].capitalize()
    return p.capitalize()


def tidy_name(name):
    """Tidy the capitals of a typed name so the Students page stays clean:
    'alex rivera' / 'ALEX RIVERA' -> 'Alex Rivera', "o'neil" -> "O'Neil", 'mcdonald' -> 'McDonald',
    'mary-jane' -> 'Mary-Jane', 'maria de la cruz' -> 'Maria de la Cruz', 'john smith jr' -> 'John Smith Jr',
    'james hill iii' -> 'James Hill III'. Only words typed all-lowercase or ALL-CAPS change; deliberate
    capitals ('DeShawn', 'McKenzie') and initials ('JT') stay exactly as typed. Spaces are collapsed."""
    words = str(name or "").split()
    out = []
    for i, w in enumerate(words):
        letters = [c for c in w if c.isalpha()]
        low, up = w == w.lower(), w == w.upper()
        if not letters or (not low and not up):
            out.append(w)                                  # nothing to fix, or deliberate mixed case
            continue
        core = w.lower().rstrip(".")
        vowel = any(c.lower() in _NAME_VOWELS for c in letters)
        if i > 0 and core in _NAME_ROMAN:
            out.append(w.upper())
        elif i > 0 and core in ("jr", "sr"):
            out.append(core.capitalize() + ("." if w.endswith(".") else ""))
        elif up and (len(letters) <= 2 or not vowel):
            out.append(w)                                  # initials like JT, TJ
        elif 0 < i < len(words) - 1 and core in _NAME_PARTICLES:
            out.append(w.lower())                          # de, la, van... in the middle
        elif low and len(letters) <= 2 and not vowel and "." not in w:
            out.append(w.upper())                          # 'jt' -> 'JT', middle initial 'j' -> 'J'
        else:
            out.append("-".join(_tidy_part(x) for x in w.lower().split("-")))
    return " ".join(out)


_name_index_lock = threading.Lock()
_name_index = {"sig": None, "at": 0.0, "map": {}}


def guests_by_name_key(key, normalize, max_age=120):
    """Returning guests whose name on file (from their latest sign-in) normalises to
    `key`, newest first: [{"email", "name", "last_at", "visits"}]. Used by the kiosk's
    "Is this you?" email autofill.

    Names are encrypted at rest, so this keeps a small in-memory index (name key ->
    guests). It is rebuilt only when the sign-ins table changes, or every couple of
    minutes so name fixes made on the Students page show up. Emails stay encrypted in
    the index and are decrypted only for the matches."""
    if not key:
        return []
    with get_db() as conn:
        sig = tuple(conn.execute("SELECT COUNT(*), MAX(signed_in_at) FROM signins").fetchone())
        with _name_index_lock:
            if _name_index["sig"] != sig or time.monotonic() - _name_index["at"] > max_age:
                rows = conn.execute(
                    "SELECT email_hash, name_enc, email_enc, signed_in_at FROM signins "
                    "WHERE email_hash != '' ORDER BY signed_in_at DESC").fetchall()
                by_hash, index = {}, {}
                for r in rows:
                    g = by_hash.get(r["email_hash"])
                    if g:
                        g["visits"] += 1
                        continue
                    g = by_hash[r["email_hash"]] = {"name": _dec(r["name_enc"]), "email_enc": r["email_enc"],
                                                    "last_at": r["signed_in_at"], "visits": 1}
                    k = normalize(g["name"])
                    if k:
                        index.setdefault(k, []).append(g)
                _name_index.update(sig=sig, at=time.monotonic(), map=index)
            hits = [dict(g) for g in _name_index["map"].get(key, [])]
    return [{"email": _dec(g["email_enc"]), "name": g["name"], "last_at": g["last_at"], "visits": g["visits"]}
            for g in hits]


def migrate_json(json_path):
    """One-time import of a legacy arena_signins.json, then archive the file."""
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = []
    if isinstance(data, list) and data:
        with get_db() as conn:
            for rec in data:
                _insert(conn, rec)
    try:
        os.replace(json_path, json_path + ".migrated")
    except Exception:
        pass
    return len(data) if isinstance(data, list) else 0


# ───────────────────────── Student profiles / notes ─────────────────────────

def get_visits(email, limit=50):
    """All sign-ins for one email (decrypted, most recent first)."""
    h = _email_hash(email)
    if not h:
        return []
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM signins WHERE email_hash=? ORDER BY signed_in_at DESC LIMIT ?",
            (h, limit),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def semester(now=None):
    """(first day "YYYY-MM-DD", label) of the current semester: Spring Jan 1 - May 31,
    Summer Jun 1 - Jul 31, Fall Aug 1 - Dec 31. Shared by the kiosk ranks and the TV leaderboard."""
    now = now or datetime.now()
    name, month = ("Spring", 1) if now.month <= 5 else (("Summer", 6) if now.month <= 7 else ("Fall", 8))
    return f"{now.year}-{month:02d}-01", f"{name} {now.year}"


def visit_stats(email, since=""):
    """Visit count for the kiosk milestones: {"n": days visited since `since`, "total": days ever,
    "today": sign-ins today}. Several sign-ins on one day are one visit. Uses the email hash only
    (nothing decrypted)."""
    h = _email_hash(email)
    if not h:
        return None
    with get_db() as conn:
        r = conn.execute(
            "SELECT COUNT(DISTINCT CASE WHEN day>=? THEN day END) AS n, COUNT(DISTINCT day) AS total,"
            " SUM(CASE WHEN day=? THEN 1 ELSE 0 END) AS today FROM signins WHERE email_hash=?",
            (since or "", datetime.now().strftime("%Y-%m-%d"), h),
        ).fetchone()
    return {"n": r["n"] or 0, "total": r["total"] or 0, "today": r["today"] or 0}


def add_note(email, name, note, note_type="general", author=""):
    """Attach a note to a student (keyed by email)."""
    nid = uuid.uuid4().hex
    with get_db() as conn:
        conn.execute(
            """INSERT INTO student_notes
               (id, email_hash, email_enc, name_enc, note_enc, note_type, author, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (nid, _email_hash(email), _enc(email), _enc(name), _enc(note),
             note_type or "general", author or "",
             datetime.now().isoformat(timespec="seconds")),
        )
    return nid


def get_notes(email):
    """All notes for a student, newest first."""
    h = _email_hash(email)
    if not h:
        return []
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM student_notes WHERE email_hash=? ORDER BY created_at DESC", (h,)
        ).fetchall()
    return [{
        "id": r["id"],
        "note": _dec(r["note_enc"]),
        "type": r["note_type"] or "general",
        "author": r["author"] or "",
        "created_at": r["created_at"],
    } for r in rows]


def delete_note(note_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM student_notes WHERE id=?", (note_id,))
        return cur.rowcount


def _note_counts():
    """Map of email_hash -> note count (for the students list)."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT email_hash, COUNT(*) AS c FROM student_notes GROUP BY email_hash"
        ).fetchall()
    return {r["email_hash"]: r["c"] for r in rows}


def list_students(query="", limit=500):
    """Aggregate every distinct student from the sign-in history (decrypted).
    Returns [{name, email, visits, last_at, first_at, notes}]. Single query."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT email_hash,
                      COUNT(*) AS visits,
                      MAX(signed_in_at) AS last_at,
                      MIN(signed_in_at) AS first_at,
                      (SELECT name_enc  FROM signins x WHERE x.email_hash = s.email_hash ORDER BY signed_in_at DESC LIMIT 1) AS name_enc,
                      (SELECT email_enc FROM signins x WHERE x.email_hash = s.email_hash ORDER BY signed_in_at DESC LIMIT 1) AS email_enc
               FROM signins s WHERE email_hash != '' GROUP BY email_hash
               ORDER BY last_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    notes = _note_counts()
    q = (query or "").strip().lower()
    out = []
    for r in rows:
        name, email = _dec(r["name_enc"]), _dec(r["email_enc"])
        if q and q not in (name or "").lower() and q not in (email or "").lower():
            continue
        out.append({
            "name": name, "email": email,
            "visits": r["visits"], "last_at": r["last_at"], "first_at": r["first_at"],
            "notes": notes.get(r["email_hash"], 0),
        })
    return out


def delete_student(email):
    """Delete a student's entire record: all sign-ins and notes for that email."""
    h = _email_hash(email)
    if not h:
        return (0, 0)
    with get_db() as conn:
        v = conn.execute("DELETE FROM signins WHERE email_hash=?", (h,)).rowcount
        n = conn.execute("DELETE FROM student_notes WHERE email_hash=?", (h,)).rowcount
    _guard("signins", v, "student deleted")
    _guard("student_notes", n, "student deleted")
    return (v, n)


def update_student(email, new_name=None, new_email=None):
    """Rename a student and/or change their email across ALL of their sign-in
    records and notes. Re-encrypts the affected fields and re-indexes the email
    hash so their history stays merged under one identity. Returns rows touched."""
    h = _email_hash(email)
    if not h:
        return 0
    touched = 0
    with get_db() as conn:
        if new_name is not None:
            parts = (new_name or "").strip().split()
            first = parts[0] if parts else ""
            last = " ".join(parts[1:]) if len(parts) > 1 else ""
            touched = conn.execute(
                "UPDATE signins SET name_enc=?, first_enc=?, last_enc=? WHERE email_hash=?",
                (_enc(new_name), _enc(first), _enc(last), h),
            ).rowcount
            conn.execute("UPDATE student_notes SET name_enc=? WHERE email_hash=?", (_enc(new_name), h))
        if new_email:
            nh = _email_hash(new_email)
            conn.execute("UPDATE signins SET email_enc=?, email_hash=? WHERE email_hash=?",
                         (_enc(new_email), nh, h))
            conn.execute("UPDATE student_notes SET email_enc=?, email_hash=? WHERE email_hash=?",
                         (_enc(new_email), nh, h))
    return touched


def clear_students():
    """Wipe ALL sign-in history and student notes (fresh start)."""
    for t in ("signins", "student_notes", "signin_flags"):
        _guard(t, "all", "clear all students")
    with get_db() as conn:
        conn.execute("DELETE FROM signins")
        conn.execute("DELETE FROM student_notes")
        conn.execute("DELETE FROM signin_flags")


# ───────────────────────── Incident reports ─────────────────────────

def add_incident(title, itype, severity, description, author,
                 involved_name="", involved_email="", incident_date="", location="",
                 priority="normal", second_name="", second_email="", witnesses="",
                 staff_assisted="", action_taken="", follow_up_needed=False,
                 follow_up_notes="", follow_up_due="", injury_involved=False,
                 weapon_involved=False, police_notified=False, police_case_number="",
                 related_equipment="", estimated_cost="", stolen_items="", tags="",
                 confirmed_accurate=False):
    rid = uuid.uuid4().hex
    with get_db() as conn:
        conn.execute(
            """INSERT INTO incident_reports
               (id, title, type, severity, status, involved_hash,
                involved_name_enc, involved_email_enc, description_enc,
                author, created_at, incident_date, location, priority,
                second_name_enc, second_email_enc, witnesses_enc, staff_assisted_enc,
                action_taken, follow_up_needed, follow_up_notes_enc, follow_up_due,
                injury_involved, weapon_involved, police_notified, police_case_number,
                related_equipment, estimated_cost, stolen_items_enc, tags, confirmed_accurate)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (rid, title or "Untitled", itype or "other", severity or "low", "open",
             _email_hash(involved_email), _enc(involved_name), _enc(involved_email),
             _enc(description), author or "",
             datetime.now().isoformat(timespec="seconds"),
             incident_date or "", location or "", priority or "normal",
             _enc(second_name), _enc(second_email), _enc(witnesses), _enc(staff_assisted),
             action_taken or "", 1 if follow_up_needed else 0, _enc(follow_up_notes), follow_up_due or "",
             1 if injury_involved else 0, 1 if weapon_involved else 0,
             1 if police_notified else 0, police_case_number or "",
             related_equipment or "", estimated_cost or "", _enc(stolen_items), tags or "",
             1 if confirmed_accurate else 0),
        )
    return rid


def count_prior_incidents(email, exclude_id=None):
    """How many OTHER incident reports already name this person — powers the
    "repeat offense" flag shown when filing a new report."""
    h = _email_hash(email)
    if not h:
        return 0
    with get_db() as conn:
        rows = conn.execute("SELECT id FROM incident_reports WHERE involved_hash=?", (h,)).fetchall()
    return len([r for r in rows if r["id"] != exclude_id])


def add_incident_attachment(incident_id, stored_name, original_name, content_type, size_bytes, uploaded_by):
    aid = uuid.uuid4().hex
    with get_db() as conn:
        existing = conn.execute("SELECT COUNT(*) AS c FROM incident_attachments WHERE incident_id=?", (incident_id,)).fetchone()["c"]
        if existing >= 5:
            return None
        conn.execute(
            """INSERT INTO incident_attachments
               (id, incident_id, stored_name, original_name_enc, content_type, size_bytes, uploaded_by, uploaded_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (aid, incident_id, stored_name, _enc(original_name), content_type or "", size_bytes or 0,
             uploaded_by or "", datetime.now().isoformat(timespec="seconds")),
        )
    return aid


def list_incident_attachments(incident_id):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM incident_attachments WHERE incident_id=? ORDER BY uploaded_at ASC", (incident_id,)
        ).fetchall()
    return [{
        "id": r["id"], "incident_id": r["incident_id"], "stored_name": r["stored_name"],
        "original_name": _dec(r["original_name_enc"]) or r["stored_name"],
        "content_type": r["content_type"] or "", "size_bytes": r["size_bytes"] or 0,
        "uploaded_by": r["uploaded_by"] or "", "uploaded_at": r["uploaded_at"],
    } for r in rows]


def get_incident_attachment(attachment_id):
    with get_db() as conn:
        r = conn.execute("SELECT * FROM incident_attachments WHERE id=?", (attachment_id,)).fetchone()
    if not r:
        return None
    return {
        "id": r["id"], "incident_id": r["incident_id"], "stored_name": r["stored_name"],
        "original_name": _dec(r["original_name_enc"]) or r["stored_name"],
        "content_type": r["content_type"] or "", "size_bytes": r["size_bytes"] or 0,
        "uploaded_by": r["uploaded_by"] or "", "uploaded_at": r["uploaded_at"],
    }


def delete_incident_attachment(attachment_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM incident_attachments WHERE id=?", (attachment_id,))
        return cur.rowcount > 0


def _incident_to_dict(r):
    return {
        "id": r["id"],
        "title": r["title"] or "",
        "type": r["type"] or "other",
        "severity": r["severity"] or "low",
        "status": r["status"] or "open",
        "involved_name": _dec(r["involved_name_enc"]),
        "involved_email": _dec(r["involved_email_enc"]),
        "description": _dec(r["description_enc"]),
        "author": r["author"] or "",
        "created_at": r["created_at"],
        "resolved_at": r["resolved_at"],
        "resolved_by": r["resolved_by"] or "",
        "incident_date": r["incident_date"] or "",
        "location": r["location"] or "",
        "priority": r["priority"] or "normal",
        "second_name": _dec(r["second_name_enc"]),
        "second_email": _dec(r["second_email_enc"]),
        "witnesses": _dec(r["witnesses_enc"]),
        "staff_assisted": _dec(r["staff_assisted_enc"]),
        "action_taken": r["action_taken"] or "",
        "follow_up_needed": bool(r["follow_up_needed"]),
        "follow_up_notes": _dec(r["follow_up_notes_enc"]),
        "follow_up_due": r["follow_up_due"] or "",
        "injury_involved": bool(r["injury_involved"]),
        "weapon_involved": bool(r["weapon_involved"]),
        "police_notified": bool(r["police_notified"]),
        "police_case_number": r["police_case_number"] or "",
        "related_equipment": r["related_equipment"] or "",
        "estimated_cost": r["estimated_cost"] or "",
        "stolen_items": _dec(r["stolen_items_enc"]),
        "tags": r["tags"] or "",
        "confirmed_accurate": bool(r["confirmed_accurate"]),
    }


def _incident_counts(conn, ids=None):
    """attachment counts, comment counts and last-activity time per incident."""
    where, args = "", ()
    if ids is not None:
        where, args = f"WHERE incident_id IN ({','.join('?' * len(ids))})", tuple(ids)
    att = dict(conn.execute(f"SELECT incident_id, COUNT(*) FROM incident_attachments {where} GROUP BY incident_id", args).fetchall())
    com = {r[0]: (r[1], r[2]) for r in conn.execute(
        f"SELECT incident_id, SUM(kind='comment'), MAX(created_at) FROM incident_comments {where} GROUP BY incident_id", args)}
    return att, com


def _incident_decorate(d, att, com):
    d["attachment_count"] = att.get(d["id"], 0)
    c = com.get(d["id"])
    d["comment_count"] = int(c[0] or 0) if c else 0
    d["last_activity"] = max(filter(None, [d.get("created_at"), d.get("resolved_at"), c[1] if c else None]), default=d.get("created_at"))
    return d


def list_incidents(limit=300):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM incident_reports ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        att, com = _incident_counts(conn)
    return [_incident_decorate(_incident_to_dict(r), att, com) for r in rows]


def get_incident(rid):
    """One report (decrypts a single row - use this instead of scanning the list)."""
    with get_db() as conn:
        r = conn.execute("SELECT * FROM incident_reports WHERE id=?", (rid,)).fetchone()
        if not r:
            return None
        att, com = _incident_counts(conn, [rid])
    return _incident_decorate(_incident_to_dict(r), att, com)


def get_incident_author(rid):
    """(exists, author) without decrypting anything - for permission checks."""
    with get_db() as conn:
        r = conn.execute("SELECT author FROM incident_reports WHERE id=?", (rid,)).fetchone()
    return (True, r["author"] or "") if r else (False, "")


INCIDENT_EDITABLE = {"severity", "priority", "type", "action_taken", "follow_up_needed", "follow_up_due", "tags"}


def update_incident_fields(rid, fields):
    """Update a few triage fields. Returns {field: (old, new)} for what actually changed."""
    fields = {k: v for k, v in fields.items() if k in INCIDENT_EDITABLE}
    if not fields:
        return {}
    with get_db() as conn:
        r = conn.execute("SELECT * FROM incident_reports WHERE id=?", (rid,)).fetchone()
        if not r:
            return None
        changed = {}
        for k, v in fields.items():
            old = r[k]
            if k == "follow_up_needed":
                v = 1 if v else 0
            if (old if old is not None else "") != v:
                changed[k] = (old, v)
        if changed:
            conn.execute(f"UPDATE incident_reports SET {', '.join(k + '=?' for k in changed)} WHERE id=?",
                         (*[v for _, v in changed.values()], rid))
    return changed


def _comment_to_dict(r):
    return {"id": r["id"], "incident_id": r["incident_id"], "kind": r["kind"] or "comment",
            "body": _dec(r["body_enc"]), "author": r["author"] or "",
            "created_at": r["created_at"], "edited_at": r["edited_at"] or ""}


def add_incident_comment(incident_id, body, author, kind="comment"):
    cid = uuid.uuid4().hex
    with get_db() as conn:
        conn.execute("INSERT INTO incident_comments (id, incident_id, kind, body_enc, author, created_at) VALUES (?,?,?,?,?,?)",
                     (cid, incident_id, kind, _enc(body), author or "", datetime.now().isoformat(timespec="seconds")))
        return _comment_to_dict(conn.execute("SELECT * FROM incident_comments WHERE id=?", (cid,)).fetchone())


def list_incident_comments(incident_id):
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM incident_comments WHERE incident_id=? ORDER BY created_at ASC, rowid ASC",
                            (incident_id,)).fetchall()
    return [_comment_to_dict(r) for r in rows]


def get_incident_comment(cid):
    with get_db() as conn:
        r = conn.execute("SELECT * FROM incident_comments WHERE id=?", (cid,)).fetchone()
    return _comment_to_dict(r) if r else None


def edit_incident_comment(cid, body):
    with get_db() as conn:
        return conn.execute("UPDATE incident_comments SET body_enc=?, edited_at=? WHERE id=? AND kind='comment'",
                            (_enc(body), datetime.now().isoformat(timespec="seconds"), cid)).rowcount


def delete_incident_comment(cid):
    with get_db() as conn:
        return conn.execute("DELETE FROM incident_comments WHERE id=? AND kind='comment'", (cid,)).rowcount


def related_incidents(email, exclude_id=None, limit=20):
    """Other reports naming the same person (id/title/status only - no decrypting)."""
    h = _email_hash(email)
    if not h:
        return []
    with get_db() as conn:
        rows = conn.execute("SELECT id, title, status, severity, created_at, author FROM incident_reports "
                            "WHERE involved_hash=? AND id<>? ORDER BY created_at DESC LIMIT ?",
                            (h, exclude_id or "", limit)).fetchall()
    return [dict(r) for r in rows]


def get_incidents_for(email):
    """Incident reports that name a given student."""
    h = _email_hash(email)
    if not h:
        return []
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM incident_reports WHERE involved_hash=? ORDER BY created_at DESC", (h,)
        ).fetchall()
    return [_incident_to_dict(r) for r in rows]


def resolve_incident(rid, resolved_by, status="resolved"):
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE incident_reports SET status=?, resolved_at=?, resolved_by=? WHERE id=?",
            (status, datetime.now().isoformat(timespec="seconds"), resolved_by or "", rid),
        )
        return cur.rowcount


def delete_incident(rid):
    """Deletes the report and its attachment rows; returns the stored filenames
    so the caller can also remove the actual files from disk."""
    with get_db() as conn:
        rows = conn.execute("SELECT stored_name FROM incident_attachments WHERE incident_id=?", (rid,)).fetchall()
        stored_names = [r["stored_name"] for r in rows]
        conn.execute("DELETE FROM incident_attachments WHERE incident_id=?", (rid,))
        conn.execute("DELETE FROM incident_comments WHERE incident_id=?", (rid,))
        cur = conn.execute("DELETE FROM incident_reports WHERE id=?", (rid,))
        return cur.rowcount, stored_names


# ───────────────────────── Watch / ban list (encrypted) ─────────────────────────

def watchlist_set(email, mode, reason, added_by):
    """Add or update a ban/watch entry (one per email)."""
    with get_db() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO watchlist
               (email_hash, email_enc, mode, reason_enc, added_by, added_at)
               VALUES (?,?,?,?,?,?)""",
            (_email_hash(email), _enc(email), "ban" if mode == "ban" else "watch",
             _enc(reason or ""), added_by or "", datetime.now().isoformat(timespec="seconds")),
        )


def _watch_to_dict(r):
    return {
        "email": _dec(r["email_enc"]),
        "mode": r["mode"] or "watch",
        "reason": _dec(r["reason_enc"]),
        "added_by": r["added_by"] or "",
        "added_at": r["added_at"],
    }


def watchlist_get(email):
    h = _email_hash(email)
    if not h:
        return None
    with get_db() as conn:
        r = conn.execute("SELECT * FROM watchlist WHERE email_hash=?", (h,)).fetchone()
    return _watch_to_dict(r) if r else None


def watchlist_all():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM watchlist ORDER BY added_at DESC").fetchall()
    return [_watch_to_dict(r) for r in rows]


def watchlist_remove(email):
    h = _email_hash(email)
    if not h:
        return 0
    with get_db() as conn:
        cur = conn.execute("DELETE FROM watchlist WHERE email_hash=?", (h,))
        return cur.rowcount


# ───────────────────────── Suspensions (encrypted) ─────────────────────────
# An admin suspends a student: they can't check in at a kiosk, sign in on a PC or book
# online until an admin lifts it. Every suspension is kept as history; at most one is active
# per email (enforced by the partial unique index).

_SUSPENSIONS_SQL = """
    CREATE TABLE IF NOT EXISTS suspensions (
        id             TEXT PRIMARY KEY,
        email_hash     TEXT NOT NULL,
        email_enc      TEXT,
        name_enc       TEXT,
        reason_enc     TEXT,
        suspended_by   TEXT DEFAULT '',
        suspended_at   TEXT,
        emailed        INTEGER DEFAULT 0,
        bookings_cancelled INTEGER DEFAULT 0,
        lifted_at      TEXT,
        lifted_by      TEXT DEFAULT '',
        lift_note_enc  TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_susp_hash ON suspensions(email_hash);
    CREATE UNIQUE INDEX IF NOT EXISTS idx_susp_one_active ON suspensions(email_hash) WHERE lifted_at IS NULL;
"""
_susp_ready = set()     # DB paths whose table is known to exist


def _susp_conn():
    """get_db() that makes sure the table exists (also works before a restart)."""
    if DB_PATH not in _susp_ready:
        with get_db() as conn:
            conn.executescript(_SUSPENSIONS_SQL)
        _susp_ready.add(DB_PATH)
    return get_db()


def _susp_to_dict(r):
    return {
        "id": r["id"], "email": _dec(r["email_enc"]), "name": _dec(r["name_enc"]),
        "reason": _dec(r["reason_enc"]), "suspended_by": r["suspended_by"] or "",
        "suspended_at": r["suspended_at"], "emailed": bool(r["emailed"]),
        "bookings_cancelled": r["bookings_cancelled"] or 0,
        "lifted_at": r["lifted_at"], "lifted_by": r["lifted_by"] or "",
        "lift_note": _dec(r["lift_note_enc"]) if r["lift_note_enc"] else "",
        "active": r["lifted_at"] is None,
    }


def suspension_active(email):
    """The current suspension for this email, or None."""
    h = _email_hash(email)
    if not h:
        return None
    with _susp_conn() as conn:
        r = conn.execute("SELECT * FROM suspensions WHERE email_hash=? AND lifted_at IS NULL", (h,)).fetchone()
    return _susp_to_dict(r) if r else None


def suspension_add(email, name, reason, by):
    """Suspend. Returns the new record, or None if they're already suspended."""
    h = _email_hash(email)
    if not h:
        return None
    sid = uuid.uuid4().hex
    try:
        with _susp_conn() as conn:
            conn.execute(
                """INSERT INTO suspensions (id, email_hash, email_enc, name_enc, reason_enc, suspended_by, suspended_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (sid, h, _enc(email), _enc(name or ""), _enc(reason or ""), by or "",
                 datetime.now().isoformat(timespec="seconds")))
    except sqlite3.IntegrityError:
        return None
    return suspension_active(email)


def suspension_update(sid, **fields):
    """Record follow-up facts (emailed, bookings_cancelled)."""
    allowed = {k: v for k, v in fields.items() if k in ("emailed", "bookings_cancelled")}
    if not allowed:
        return
    with _susp_conn() as conn:
        conn.execute(f"UPDATE suspensions SET {', '.join(k + '=?' for k in allowed)} WHERE id=?",
                     (*[int(v) for v in allowed.values()], sid))


def suspension_lift(email, by, note=""):
    """Lift the active suspension. Returns the lifted record, or None if there wasn't one."""
    cur = suspension_active(email)
    if not cur:
        return None
    with _susp_conn() as conn:
        conn.execute("UPDATE suspensions SET lifted_at=?, lifted_by=?, lift_note_enc=? WHERE id=? AND lifted_at IS NULL",
                     (datetime.now().isoformat(timespec="seconds"), by or "", _enc(note or ""), cur["id"]))
        r = conn.execute("SELECT * FROM suspensions WHERE id=?", (cur["id"],)).fetchone()
    return _susp_to_dict(r) if r else None


def suspension_history(email, limit=25):
    h = _email_hash(email)
    if not h:
        return []
    with _susp_conn() as conn:
        rows = conn.execute("SELECT * FROM suspensions WHERE email_hash=? ORDER BY suspended_at DESC LIMIT ?",
                            (h, limit)).fetchall()
    return [_susp_to_dict(r) for r in rows]


def suspension_get(sid):
    with _susp_conn() as conn:
        r = conn.execute("SELECT * FROM suspensions WHERE id=?", (sid,)).fetchone()
    return _susp_to_dict(r) if r else None


def suspension_delete(sid):
    """Remove one finished (lifted) suspension from a student's history. An active one must be
    lifted first, so deleting never quietly gives someone their access back. Returns rows removed."""
    with _susp_conn() as conn:
        return conn.execute("DELETE FROM suspensions WHERE id=? AND lifted_at IS NOT NULL", (sid,)).rowcount


STANDING_INCIDENT_DAYS = 60


def standing_for(hashes):
    """Standing for each email hash: {"level": "good" | "warned" | "hold", "why": [...]}.
      hold   = an active suspension, or banned
      warned = an incident report in the last 60 days, a wellness refusal since their last
               reset, or on the watch list
      good   = none of the above
    One query per table, so the Live Feed can ask about everyone at once."""
    hashes = [h for h in dict.fromkeys(hashes or []) if h]
    out = {h: {"level": "good", "why": []} for h in hashes}
    if not hashes:
        return out
    q = ",".join("?" * len(hashes))
    since = (datetime.now() - timedelta(days=STANDING_INCIDENT_DAYS)).isoformat(timespec="seconds")
    with _susp_conn() as conn:
        susp = {r["email_hash"] for r in conn.execute(
            f"SELECT email_hash FROM suspensions WHERE lifted_at IS NULL AND email_hash IN ({q})", hashes)}
        watch = {r["email_hash"]: (r["mode"] or "watch") for r in conn.execute(
            f"SELECT email_hash, mode FROM watchlist WHERE email_hash IN ({q})", hashes)}
        inc = {r["involved_hash"]: r["n"] for r in conn.execute(
            f"SELECT involved_hash, COUNT(*) AS n FROM incident_reports WHERE involved_hash IN ({q}) AND created_at >= ? "
            f"GROUP BY involved_hash", (*hashes, since))}
        ref = {r["student_hash"]: r["n"] for r in conn.execute(
            f"""SELECT w.student_hash, COUNT(*) AS n FROM wellness_checks w
                LEFT JOIN wellness_resets z ON z.student_hash = w.student_hash
                WHERE w.student_hash IN ({q}) AND w.status = 'refused' AND w.created_at > COALESCE(z.reset_at, '')
                GROUP BY w.student_hash""", hashes)}
    for h in hashes:
        o = out[h]
        if h in susp:
            o["why"].append("Suspended")
        if watch.get(h) == "ban":
            o["why"].append("Banned")
        if o["why"]:
            o["level"] = "hold"
            continue
        if inc.get(h):
            o["why"].append(f"{inc[h]} incident report{'s' if inc[h] != 1 else ''} in the last {STANDING_INCIDENT_DAYS} days")
        if ref.get(h):
            o["why"].append(f"{ref[h]} wellness refusal{'s' if ref[h] != 1 else ''}")
        if watch.get(h) == "watch":
            o["why"].append("On the watch list")
        if o["why"]:
            o["level"] = "warned"
    return out


def standing_for_email(email):
    h = _email_hash(email)
    return standing_for([h]).get(h, {"level": "good", "why": []}) if h else {"level": "good", "why": []}


def suspended_hashes():
    """Email hashes of everyone suspended right now (for the Students list)."""
    with _susp_conn() as conn:
        return {r[0] for r in conn.execute("SELECT email_hash FROM suspensions WHERE lifted_at IS NULL")}


# ───────────────────────── Sign-in flags (encrypted) ─────────────────────────

def _flag_to_dict(r):
    return {
        "id": r["id"], "at": r["at"], "kind": r["kind"], "severity": r["severity"],
        "email": _dec(r["email_enc"]), "name": _dec(r["name_enc"]),
        "kiosk_id": r["kiosk_id"] or "", "kiosk_label": r["kiosk_label"] or "",
        "reason": _dec(r["reason_enc"]),
    }


def add_flag(kind, severity, email, name, kiosk_id, kiosk_label, reason, cap=200):
    """Record a sign-in flag; keeps only the newest `cap` rows."""
    fid = uuid.uuid4().hex
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            """INSERT INTO signin_flags
               (id, at, kind, severity, email_hash, email_enc, name_enc, kiosk_id, kiosk_label, reason_enc)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (fid, now, kind, severity, _email_hash(email), _enc(email), _enc(name or ""),
             kiosk_id or "", kiosk_label or "", _enc(reason or "")),
        )
        conn.execute(
            "DELETE FROM signin_flags WHERE id NOT IN (SELECT id FROM signin_flags ORDER BY at DESC LIMIT ?)",
            (cap,),
        )
    return {"id": fid, "at": now, "kind": kind, "severity": severity,
            "email": email, "name": name or "", "kiosk_id": kiosk_id or "",
            "kiosk_label": kiosk_label or "", "reason": reason or ""}


def recent_flags(limit=60, since_minutes=None):
    with get_db() as conn:
        if since_minutes:
            cutoff = (datetime.now() - timedelta(minutes=since_minutes)).isoformat(timespec="seconds")
            rows = conn.execute(
                "SELECT * FROM signin_flags WHERE at >= ? ORDER BY at DESC LIMIT ?", (cutoff, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM signin_flags ORDER BY at DESC LIMIT ?", (limit,)
            ).fetchall()
    return [_flag_to_dict(r) for r in rows]


def clear_flags():
    _guard("signin_flags", "all", "clear flags")
    with get_db() as conn:
        conn.execute("DELETE FROM signin_flags")


def migrate_watchlist(items):
    """One-time import of a legacy watchlist array (from the kiosk config JSON)."""
    n = 0
    for it in (items or []):
        if not isinstance(it, dict):
            continue
        email = (it.get("email") or "").strip().lower()
        if not email or "@" not in email:
            continue
        with get_db() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO watchlist
                   (email_hash, email_enc, mode, reason_enc, added_by, added_at)
                   VALUES (?,?,?,?,?,?)""",
                (_email_hash(email), _enc(email), "ban" if it.get("mode") == "ban" else "watch",
                 _enc(it.get("reason") or ""), it.get("added_by") or "",
                 it.get("added_at") or datetime.now().isoformat(timespec="seconds")),
            )
        n += 1
    return n


def migrate_flags(items):
    """One-time import of a legacy arena_signin_flags.json list."""
    n = 0
    for f in (items or []):
        if not isinstance(f, dict):
            continue
        with get_db() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO signin_flags
                   (id, at, kind, severity, email_hash, email_enc, name_enc, kiosk_id, kiosk_label, reason_enc)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (f.get("id") or uuid.uuid4().hex, f.get("at") or "", f.get("kind") or "",
                 f.get("severity") or "", _email_hash(f.get("email")), _enc(f.get("email") or ""),
                 _enc(f.get("name") or ""), f.get("kiosk_id") or "", f.get("kiosk_label") or "",
                 _enc(f.get("reason") or "")),
            )
        n += 1
    return n


# ───────────────────────── Wellness checks (encrypted) ─────────────────────────

def _wellness_to_dict(r):
    keys = r.keys()
    return {
        "id": r["id"], "machine_uuid": r["machine_uuid"] or "", "machine_name": r["machine_name"] or "",
        "student_name": _dec(r["student_name_enc"]), "student_email": _dec(r["student_email_enc"]),
        "tier": r["tier"] or "general",
        "session_started_at": r["session_started_at"] or "",
        "due_at": r["due_at"] or "", "grace_deadline": r["grace_deadline"] or "",
        "status": r["status"] or "pending",
        "description": _dec(r["description_enc"]),
        "resolved_at": r["resolved_at"], "resolved_by": r["resolved_by"] or "",
        "created_at": r["created_at"],
        "pushback_used": bool(r["pushback_used"]) if "pushback_used" in keys else False,
        "hold_reason": (r["hold_reason"] or "") if "hold_reason" in keys else "",
        "hold_until": (r["hold_until"] or "") if "hold_until" in keys else "",
        "hold_started_at": (r["hold_started_at"] or "") if "hold_started_at" in keys else "",
        "hold_by": (r["hold_by"] or "") if "hold_by" in keys else "",
    }


# Every status that still needs staff action. on_hold = "Unable to Complete"
# countdown running; hold_expired = hold ran out, refusal write-up required.
WELLNESS_ACTIVE_STATUSES = ("pending", "auto_locked", "on_hold", "hold_expired")
_ACTIVE_SQL = "(" + ",".join("'" + s + "'" for s in WELLNESS_ACTIVE_STATUSES) + ")"


def add_wellness_check(machine_uuid, machine_name, student_name, student_email, tier,
                        session_started_at, due_at, grace_deadline):
    wid = uuid.uuid4().hex
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            """INSERT INTO wellness_checks
               (id, machine_uuid, machine_name, student_hash, student_name_enc, student_email_enc,
                tier, session_started_at, due_at, grace_deadline, status, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (wid, machine_uuid, machine_name or "", _email_hash(student_email),
             _enc(student_name), _enc(student_email), tier or "general",
             session_started_at or "", due_at or "", grace_deadline or "", "pending", now),
        )
    return wid


def get_wellness_check(wid):
    with get_db() as conn:
        r = conn.execute("SELECT * FROM wellness_checks WHERE id=?", (wid,)).fetchone()
    return _wellness_to_dict(r) if r else None


def list_active_wellness_checks():
    """Everything not yet resolved — what staff need to act on."""
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT * FROM wellness_checks WHERE status IN {_ACTIVE_SQL} ORDER BY due_at ASC"
        ).fetchall()
    return [_wellness_to_dict(r) for r in rows]


def get_active_wellness_for_machine(machine_uuid):
    with get_db() as conn:
        r = conn.execute(
            f"SELECT * FROM wellness_checks WHERE machine_uuid=? AND status IN {_ACTIVE_SQL} "
            "ORDER BY created_at DESC LIMIT 1", (machine_uuid,)
        ).fetchone()
    return _wellness_to_dict(r) if r else None


def start_wellness_hold(wid, reason, hold_until, staff_name):
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            "UPDATE wellness_checks SET status='on_hold', hold_reason=?, hold_until=?, hold_started_at=?, hold_by=? "
            "WHERE id=? AND status IN ('pending','auto_locked')",
            (reason, hold_until, now, staff_name or "", wid),
        )


def expire_wellness_hold(wid):
    """Hold ran out — becomes a refusal that's locked until staff file the write-up."""
    with get_db() as conn:
        conn.execute("UPDATE wellness_checks SET status='hold_expired' WHERE id=? AND status='on_hold'", (wid,))


def list_wellness_history(limit=300, since_days=None):
    """Resolved/past checks. `since_days` (e.g. 1) limits to checks created within
    the last N days so the tab can auto-declutter daily; None = all-time."""
    query = "SELECT * FROM wellness_checks"
    params = []
    if since_days and since_days > 0:
        cutoff = (datetime.now() - timedelta(days=since_days)).isoformat(timespec="seconds")
        query += " WHERE created_at >= ?"
        params.append(cutoff)
    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_wellness_to_dict(r) for r in rows]


def get_wellness_history_for(email):
    h = _email_hash(email)
    if not h:
        return []
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM wellness_checks WHERE student_hash=? ORDER BY created_at DESC", (h,)
        ).fetchall()
    return [_wellness_to_dict(r) for r in rows]


def delete_wellness_checks(ids):
    """Remove finished wellness checks (and their timelines) from a student's history.
    Checks still in progress (pending / on hold / auto-locked) are never removed: Nova is
    still timing them. Returns how many were removed."""
    ids = [i for i in ids if i]
    if not ids:
        return 0
    q = ",".join("?" * len(ids))
    with get_db() as conn:
        done = [r["id"] for r in conn.execute(
            f"SELECT id FROM wellness_checks WHERE id IN ({q}) AND status NOT IN {_ACTIVE_SQL}", ids).fetchall()]
        if not done:
            return 0
        dq = ",".join("?" * len(done))
        ev = conn.execute(f"DELETE FROM wellness_events WHERE check_id IN ({dq})", done).rowcount
        n = conn.execute(f"DELETE FROM wellness_checks WHERE id IN ({dq})", done).rowcount
        _guard("wellness_events", ev, "wellness cleanup")
        _guard("wellness_checks", n, "wellness cleanup")
        return n


def mark_wellness_auto_locked(wid):
    with get_db() as conn:
        conn.execute("UPDATE wellness_checks SET status='auto_locked' WHERE id=? AND status='pending'", (wid,))


def push_back_wellness(wid, new_due_at, new_grace_deadline):
    """Push-back is one-time per check — the caller must check `pushback_used`
    before calling this; this just records that it's now been used."""
    with get_db() as conn:
        conn.execute(
            "UPDATE wellness_checks SET due_at=?, grace_deadline=?, status='pending', pushback_used=1 WHERE id=?",
            (new_due_at, new_grace_deadline, wid),
        )


def resolve_wellness_check(wid, status, description, resolved_by):
    """status is 'completed' or 'refused'."""
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            "UPDATE wellness_checks SET status=?, description_enc=?, resolved_at=?, resolved_by=? WHERE id=?",
            (status, _enc(description), now, resolved_by or "", wid),
        )


def add_wellness_event(check_id, event_type, staff_name, note=""):
    eid = uuid.uuid4().hex
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            "INSERT INTO wellness_events (id, check_id, event_type, staff_name, note_enc, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (eid, check_id, event_type, staff_name or "", _enc(note or ""), now),
        )
    return eid


def wellness_events_for(check_id):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM wellness_events WHERE check_id=? ORDER BY created_at ASC", (check_id,)
        ).fetchall()
    return [{"id": r["id"], "event_type": r["event_type"], "staff_name": r["staff_name"] or "",
              "note": _dec(r["note_enc"]), "created_at": r["created_at"]} for r in rows]


def count_refusals_since_reset(email):
    """How many 'refused' checks count toward the auto-ban threshold — only those
    since the student's last reset (or all-time if they've never been reset)."""
    h = _email_hash(email)
    if not h:
        return 0
    with get_db() as conn:
        reset_row = conn.execute("SELECT reset_at FROM wellness_resets WHERE student_hash=?", (h,)).fetchone()
        since = reset_row["reset_at"] if reset_row else None
        if since:
            rows = conn.execute(
                "SELECT COUNT(*) AS c FROM wellness_checks WHERE student_hash=? AND status='refused' AND created_at > ?",
                (h, since),
            ).fetchone()
        else:
            rows = conn.execute(
                "SELECT COUNT(*) AS c FROM wellness_checks WHERE student_hash=? AND status='refused'", (h,),
            ).fetchone()
    return rows["c"] if rows else 0


def reset_wellness_record(email, reset_by, reason=""):
    """Clears a student's strike count going forward (history is kept, not deleted)."""
    h = _email_hash(email)
    if not h:
        return False
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO wellness_resets (student_hash, reset_at, reset_by, reason_enc) VALUES (?,?,?,?)",
            (h, now, reset_by or "", _enc(reason or "")),
        )
    return True


def get_wellness_reset_info(email):
    h = _email_hash(email)
    if not h:
        return None
    with get_db() as conn:
        r = conn.execute("SELECT * FROM wellness_resets WHERE student_hash=?", (h,)).fetchone()
    if not r:
        return None
    return {"reset_at": r["reset_at"], "reset_by": r["reset_by"] or "", "reason": _dec(r["reason_enc"])}


# ───────────────────────── Staff activity log (encrypted, admin-only) ─────────────────────────

def log_staff_action(staff_name, action_type, target="", details=""):
    """Append-only record of every notable thing a student worker/admin did in
    Arena Staff. Only ever grows (no delete/edit routes) so it stays a reliable
    audit trail."""
    lid = uuid.uuid4().hex
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            "INSERT INTO staff_activity_log (id, staff_name, action_type, target, details_enc, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (lid, staff_name or "", action_type, target or "", _enc(details or ""), now),
        )
    return lid


def list_staff_log(limit=500, action_type=None, staff_name=None):
    query = "SELECT * FROM staff_activity_log"
    conds = []
    params = []
    if action_type:
        conds.append("action_type=?")
        params.append(action_type)
    if staff_name:
        conds.append("staff_name=?")
        params.append(staff_name)
    if conds:
        query += " WHERE " + " AND ".join(conds)
    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)
    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()
    return [{"id": r["id"], "staff_name": r["staff_name"] or "", "action_type": r["action_type"],
             "target": r["target"] or "", "details": _dec(r["details_enc"]), "created_at": r["created_at"]}
            for r in rows]


# ───────────────────────── Session time tracking (per-student play time) ─────────────────────────

def add_session_time(machine_name, name, email, started_at, ended_at, seconds):
    """Record one completed machine session (login → logout) on a student's history."""
    sid = uuid.uuid4().hex
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            "INSERT INTO session_times (id, student_hash, student_name_enc, student_email_enc, "
            "machine_name, started_at, ended_at, seconds, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (sid, _email_hash(email), _enc(name), _enc(email), machine_name or "",
             started_at, ended_at, int(seconds or 0), now),
        )
    return sid


def get_session_times_for(email, limit=60):
    h = _email_hash(email)
    if not h:
        return []
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM session_times WHERE student_hash=? ORDER BY started_at DESC LIMIT ?", (h, limit)
        ).fetchall()
    return [{"id": r["id"], "machine_name": r["machine_name"] or "", "started_at": r["started_at"],
             "ended_at": r["ended_at"], "seconds": r["seconds"] or 0} for r in rows]


def get_session_time_summary(email):
    """All-time totals for a student (count + total seconds on the systems)."""
    h = _email_hash(email)
    if not h:
        return {"count": 0, "total_seconds": 0}
    with get_db() as conn:
        r = conn.execute(
            "SELECT COUNT(*) AS c, COALESCE(SUM(seconds),0) AS s FROM session_times WHERE student_hash=?", (h,)
        ).fetchone()
    return {"count": r["c"] if r else 0, "total_seconds": r["s"] if r else 0}


def names_for_hashes(hashes):
    """Latest sign-in name for each email hash: {hash: name}."""
    out = {}
    with get_db() as conn:
        for h in hashes:
            r = conn.execute("SELECT name_enc FROM signins WHERE email_hash=? AND name_enc <> '' "
                             "ORDER BY signed_in_at DESC LIMIT 1", (h,)).fetchone()
            if r:
                out[h] = tidy_name(_dec(r[0]))
    return out


def leaderboard_rows(kind, since_day="", limit=12, skip=()):
    """Top students since a day (YYYY-MM-DD, "" = all time), best first: [{"hash", "name", "value"}].
      visits   = different days they signed in (several sign-ins on one day are one visit)
      sessions = their single longest PC session, in seconds. Sessions that ran past midnight are left
                 out: the arena closes every night, so those are PCs nobody logged out of.
    Suspended and banned students never appear, nor does anyone in `skip` (email hashes)."""
    if kind == "visits":
        sql = """SELECT email_hash AS h, COUNT(DISTINCT day) AS v, COUNT(*) AS t FROM signins
                 WHERE email_hash <> '' AND day >= ? GROUP BY email_hash ORDER BY v DESC, t DESC, h"""
    else:
        sql = """SELECT student_hash AS h, MAX(seconds) AS v, COUNT(*) AS t FROM session_times
                 WHERE student_hash <> '' AND started_at >= ? AND substr(started_at,1,10) = substr(ended_at,1,10)
                 GROUP BY student_hash HAVING v >= 60 ORDER BY v DESC, t DESC, h"""
    out = []
    with _susp_conn() as conn:
        blocked = set(skip or ())
        blocked |= {r[0] for r in conn.execute("SELECT email_hash FROM suspensions WHERE lifted_at IS NULL")}
        blocked |= {r[0] for r in conn.execute("SELECT email_hash FROM watchlist WHERE mode='ban'")}
        for r in conn.execute(sql, (since_day or "",)).fetchall():
            if r["h"] in blocked:
                continue
            n = conn.execute("SELECT name_enc FROM signins WHERE email_hash=? AND name_enc <> '' "
                             "ORDER BY signed_in_at DESC LIMIT 1", (r["h"],)).fetchone()
            if not n and kind != "visits":
                n = conn.execute("SELECT student_name_enc FROM session_times WHERE student_hash=? AND student_name_enc <> '' "
                                 "ORDER BY started_at DESC LIMIT 1", (r["h"],)).fetchone()
            name = tidy_name(_dec(n[0])) if n else ""
            if not name or "@" in name:
                continue
            out.append({"hash": r["h"], "name": name, "value": int(r["v"] or 0)})
            if len(out) >= limit:
                break
    return out


def purge_old_session_times(days):
    """Delete session-time rows older than `days` to protect storage. Returns the
    number of rows removed. days<=0 disables purging (keeps everything)."""
    if not days or days <= 0:
        return 0
    cutoff = (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")
    with get_db() as conn:
        cur = conn.execute("DELETE FROM session_times WHERE started_at < ?", (cutoff,))
        _guard("session_times", cur.rowcount or 0, f"older than {days} days")
        return cur.rowcount or 0


# ───────────────────────── Kiosk sign-in disclaimers ─────────────────────────

def record_disclaimer_ack(disclaimer_id, email, kiosk_id, required=False):
    """Log that a student saw/accepted a disclaimer. Used both as an audit trail
    and (for 'once' frequency disclaimers) to avoid showing it again."""
    aid = uuid.uuid4().hex
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            "INSERT INTO disclaimer_acks (id, disclaimer_id, student_hash, student_email_enc, "
            "kiosk_id, required, created_at) VALUES (?,?,?,?,?,?,?)",
            (aid, disclaimer_id, _email_hash(email), _enc(email), kiosk_id or "", 1 if required else 0, now),
        )
    return aid


def has_seen_disclaimer(disclaimer_id, email):
    """Whether this student has already acknowledged this disclaimer (for
    'once'-frequency disclaimers)."""
    h = _email_hash(email)
    if not h:
        return False
    with get_db() as conn:
        r = conn.execute(
            "SELECT 1 FROM disclaimer_acks WHERE disclaimer_id=? AND student_hash=? LIMIT 1",
            (disclaimer_id, h),
        ).fetchone()
    return r is not None


def count_disclaimer_acks(disclaimer_id):
    with get_db() as conn:
        r = conn.execute(
            "SELECT COUNT(*) AS c FROM disclaimer_acks WHERE disclaimer_id=?", (disclaimer_id,)
        ).fetchone()
    return r["c"] if r else 0


def delete_disclaimer_acks(disclaimer_id):
    """Clean up ack history when a disclaimer is deleted from settings."""
    with get_db() as conn:
        conn.execute("DELETE FROM disclaimer_acks WHERE disclaimer_id=?", (disclaimer_id,))

