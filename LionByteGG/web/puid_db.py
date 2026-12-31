"""
Pride Card (PUID) store — built so a stolen copy of the database gives nothing away.

A student's PUID is their ID for the whole university, so it is treated like a password:

  * The PUID itself is never stored: not in plain text and not encrypted. A card is
    found by a one-way "card key" only, which cannot be turned back into the number.
  * Card key = scrypt over an HMAC-SHA256 of the PUID. The HMAC is keyed with a secret
    pepper that lives OUTSIDE this database (NOVA_PUID_PEPPER, or data/.puid_pepper), so
    with only puid.db nobody can even test a guess. scrypt is slow and memory-hard on
    purpose (~0.1 s and 32 MB per try), so even someone holding the pepper as well
    would need years to try every possible ID.
  * Names and emails linked to a card are Fernet-encrypted with Nova's PII key, and the
    email is found by a keyed hash.
  * Deleted rows are zeroed on disk (secure_delete), and the old encrypted-PUID column
    from the first version is migrated away and purged from the file.
  * The PUID is never returned, logged or sent back to a kiosk. Callers get a card key
    (from card_key) and the profile linked to it, nothing else.
  * One card per email: linking a new card to an email replaces that email's old card.

A PUID is 10 digits and usually starts with 0 or 00. Some readers drop a leading 0 and
send 9 digits; both forms are the same card (canonical_puid pads to 10).
"""

import os
import sqlite3
import hashlib
import hmac
import secrets
import stat
from contextlib import contextmanager
from datetime import datetime

from arena_db import _enc, _dec, _email_hash  # share the Fernet PII key + email hashing

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DB_PATH = os.path.join(DB_DIR, "puid.db")
PEPPER_FILE = os.path.join(DB_DIR, ".puid_pepper")

SCHEMA_VERSION = 2
# scrypt cost: 128 * r * n bytes of memory (32 MB) and about 0.1 s per card key.
_SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024, "dklen": 32}

_pepper_cache = None


def _pepper():
    """Secret 'pepper' for the keyed PUID hash. Loaded from the NOVA_PUID_PEPPER
    env var if set, otherwise from a dedicated file that is kept SEPARATE from the
    database. An existing pepper is only ever read, never replaced: changing it
    would orphan every saved card."""
    global _pepper_cache
    if _pepper_cache is not None:
        return _pepper_cache
    env = os.environ.get("NOVA_PUID_PEPPER")
    if env:
        _pepper_cache = env.encode("utf-8")
        return _pepper_cache
    os.makedirs(DB_DIR, exist_ok=True)
    if os.path.exists(PEPPER_FILE):
        with open(PEPPER_FILE, "rb") as f:
            _pepper_cache = f.read().strip()
    else:
        _pepper_cache = secrets.token_hex(32).encode("utf-8")
        with open(PEPPER_FILE, "xb") as f:     # 'x': never overwrites a file that appeared meanwhile
            f.write(_pepper_cache)
        try:
            os.chmod(PEPPER_FILE, stat.S_IRUSR | stat.S_IWUSR)  # owner-only (best effort)
        except Exception:
            pass
    return _pepper_cache


def normalize_puid(raw):
    """Keep only digits — barcode scanners can add a prefix, suffix or Enter."""
    return "".join(ch for ch in str(raw or "") if ch.isdigit())


def canonical_puid(raw):
    """The 10-digit form of a scanned or typed PUID, or '' if it can't be one.
    9 digits = the same ID with its leading 0 dropped. All zeros is never valid."""
    d = normalize_puid(raw)
    if len(d) not in (9, 10):
        return ""
    d = d.zfill(10)
    if not d.strip("0"):
        return ""
    return d


def is_valid_puid(raw):
    return bool(canonical_puid(raw))


def _hmac_v1(canon):
    """First-version lookup hash (HMAC-SHA256 with the pepper). Only used as the
    input to scrypt, and to migrate rows saved by the first version."""
    return hmac.new(_pepper(), ("puid:" + canon).encode("utf-8"), hashlib.sha256).hexdigest()


def _scrypt_salt():
    return hmac.new(_pepper(), b"puid-salt-v2", hashlib.sha256).digest()


def _key_from_v1(v1_hex):
    return hashlib.scrypt(bytes.fromhex(v1_hex), salt=_scrypt_salt(), **_SCRYPT).hex()


def card_key(raw):
    """One-way card key for a scanned PUID ('' if the scan isn't a valid PUID).
    Slow on purpose (~0.1 s): compute it once per scan and pass the key around."""
    canon = canonical_puid(raw)
    if not canon:
        return ""
    return _key_from_v1(_hmac_v1(canon))


@contextmanager
def get_db():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA secure_delete=ON")     # removed rows are zeroed, not just unlinked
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


_CREATE = """
    CREATE TABLE IF NOT EXISTS {name} (
        puid_hash   TEXT PRIMARY KEY,   -- card key (scrypt), never the PUID
        name_enc    TEXT,
        first_enc   TEXT,
        last_enc    TEXT,
        email_enc   TEXT,
        email_hash  TEXT,
        created_at  TEXT,
        last_seen   TEXT,
        visits      INTEGER DEFAULT 0
    )
"""
_COLS = "puid_hash, name_enc, first_enc, last_enc, email_enc, email_hash, created_at, last_seen, visits"


def _purge_free_space():
    """Rebuild the file and empty the WAL so nothing deleted is left on disk."""
    conn = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    try:
        conn.execute("PRAGMA secure_delete=ON")
        conn.execute("VACUUM")
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        conn.close()


def init_puid_db():
    """Create the store, or upgrade a first-version one: every saved card keeps
    working (its new key is derived from the old hash, no PUID needed), and the
    old encrypted-PUID column is dropped and purged from the file."""
    migrated = False
    with get_db() as conn:
        ver = conn.execute("PRAGMA user_version").fetchone()[0]
        has_table = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='puids'").fetchone()
        if not has_table:
            conn.execute(_CREATE.format(name="puids"))
        elif ver < SCHEMA_VERSION:
            cols = [r[1] for r in conn.execute("PRAGMA table_info(puids)").fetchall()]
            rows = conn.execute("SELECT * FROM puids ORDER BY COALESCE(last_seen, '')").fetchall()
            if not conn.in_transaction:
                conn.execute("BEGIN IMMEDIATE")     # all-or-nothing: the old table stays if anything fails
            conn.execute("DROP TABLE IF EXISTS puids_v2")
            conn.execute(_CREATE.format(name="puids_v2"))
            for r in rows:
                try:
                    key = _key_from_v1(r["puid_hash"])
                except (ValueError, TypeError):
                    continue        # not a hash we made; drop it
                email = _dec(r["email_enc"])
                eh = (r["email_hash"] if "email_hash" in cols else "") or _email_hash(email)
                if eh:              # one card per email: the most recently used one wins
                    conn.execute("DELETE FROM puids_v2 WHERE email_hash=?", (eh,))
                conn.execute(f"INSERT OR REPLACE INTO puids_v2 ({_COLS}) VALUES (?,?,?,?,?,?,?,?,?)",
                             (key, r["name_enc"], r["first_enc"], r["last_enc"], r["email_enc"], eh,
                              r["created_at"], r["last_seen"], r["visits"] or 0))
            conn.execute("DROP TABLE puids")
            conn.execute("ALTER TABLE puids_v2 RENAME TO puids")
            migrated = True
        conn.execute("CREATE INDEX IF NOT EXISTS idx_puids_email ON puids(email_hash)")
        conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
    if migrated:
        _purge_free_space()


def _row_to_profile(r):
    if not r:
        return None
    return {
        "name": _dec(r["name_enc"]),
        "first_name": _dec(r["first_enc"]),
        "last_name": _dec(r["last_enc"]),
        "email": _dec(r["email_enc"]),
        "created_at": r["created_at"],
        "last_seen": r["last_seen"],
        "visits": r["visits"] or 0,
    }


def lookup_key(key):
    """The student profile linked to a card key, or None."""
    if not key:
        return None
    with get_db() as conn:
        r = conn.execute("SELECT * FROM puids WHERE puid_hash=?", (key,)).fetchone()
    return _row_to_profile(r)


def link(key, first_name="", last_name="", email="", name=""):
    """Link a card to a student. An email has one card: any other card saved for
    this email is removed. Returns the stored profile."""
    if not key or not email:
        return None
    now = datetime.now().isoformat(timespec="seconds")
    full = (name or (first_name + " " + last_name)).strip()
    eh = _email_hash(email)
    with get_db() as conn:
        prev = conn.execute("SELECT created_at, visits FROM puids WHERE puid_hash=?", (key,)).fetchone()
        conn.execute("DELETE FROM puids WHERE email_hash=? AND puid_hash<>?", (eh, key))
        conn.execute(
            f"INSERT OR REPLACE INTO puids ({_COLS}) VALUES (?,?,?,?,?,?,?,?,?)",
            (key, _enc(full), _enc(first_name), _enc(last_name), _enc(email), eh,
             prev["created_at"] if prev else now, now, prev["visits"] if prev else 0))
    return lookup_key(key)


def touch_key(key):
    """Bump last_seen + scan count for a known card."""
    if not key:
        return
    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute("UPDATE puids SET last_seen=?, visits=visits+1 WHERE puid_hash=?", (now, key))


def has_card(email):
    eh = _email_hash(email)
    if not eh:
        return False
    with get_db() as conn:
        return bool(conn.execute("SELECT 1 FROM puids WHERE email_hash=?", (eh,)).fetchone())


def card_info(email):
    """When this student's card was saved and last scanned, or None if no card is on file.
    Dates only: never the card key or anything about the PUID."""
    eh = _email_hash(email)
    if not eh:
        return None
    with get_db() as conn:
        r = conn.execute("SELECT created_at, last_seen FROM puids WHERE email_hash=?", (eh,)).fetchone()
    return {"saved_at": r["created_at"], "last_scan": r["last_seen"]} if r else None


def delete_by_email(email):
    """Remove the card linked to an email (staff "Reset saved card"), so the
    student links their card again on their next scan. Returns rows removed."""
    eh = _email_hash(email)
    if not eh:
        return 0
    with get_db() as conn:
        return conn.execute("DELETE FROM puids WHERE email_hash=?", (eh,)).rowcount


def update_by_email(email, new_name=None, new_email=None):
    """Keep a card's profile in sync when a student's info is edited in Nova."""
    eh = _email_hash(email)
    if not eh:
        return 0
    with get_db() as conn:
        row = conn.execute("SELECT * FROM puids WHERE email_hash=?", (eh,)).fetchone()
        if not row:
            return 0
        name = new_name if new_name is not None else _dec(row["name_enc"])
        parts = (name or "").strip().split()
        first = parts[0] if parts else ""
        last = " ".join(parts[1:]) if len(parts) > 1 else ""
        em = new_email or _dec(row["email_enc"])
        if _email_hash(em) != eh:   # still one card per email after an email change
            conn.execute("DELETE FROM puids WHERE email_hash=? AND puid_hash<>?", (_email_hash(em), row["puid_hash"]))
        conn.execute(
            "UPDATE puids SET name_enc=?, first_enc=?, last_enc=?, email_enc=?, email_hash=? WHERE puid_hash=?",
            (_enc(name), _enc(first), _enc(last), _enc(em), _email_hash(em), row["puid_hash"]))
    return 1


def count():
    with get_db() as conn:
        return conn.execute("SELECT COUNT(*) c FROM puids").fetchone()["c"]
