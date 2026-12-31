"""LionGuardGG: keeps student data safe on the LionByteGG server.

What it does
  * Update guard: an update from GitHub may never add, change or delete a private file
    (student data, databases, .env files, keys) and may never weaken .gitignore.
  * Commit / push guard (git hooks): blocks a commit or push that contains a private file,
    a key or token, a staff card number, or a real-looking school email or student ID.
  * Data watcher: remembers each protected file's size and record counts (never the
    contents) and raises an alert when one disappears, is emptied, or loses a big share of
    its records without Nova saying it deleted them (see note_delete).
  * Backups: zips the protected data to backups/lionguard/ on this PC only (git-ignored,
    never sent anywhere), checks each backup opens, and keeps the number and total size
    under the limits in suite_config.json so the disk never fills up.
  * Restore: puts a backup back, only while Nova is stopped, and never overwrites an
    existing .env or key file.

Nothing here ever uploads anything or reads data into a log: logs and alerts hold file
names and counts only.

    python lionguard.py --status            what's protected, last check, backups
    python lionguard.py --check             compare the data with the last check now
    python lionguard.py --backup            make a backup now
    python lionguard.py --restore NAME      put a backup back (Nova must be stopped)
    python lionguard.py --install-hooks     turn on the commit / push guard for this clone
"""
import fnmatch
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))                 # C:\LionByteGG (the git repo)
STATE_DIR = os.path.join(REPO, "backups", "lionguard")        # git-ignored, this PC only
BACKUP_DIR = os.path.join(STATE_DIR, "snapshots")
STATE_FILE = os.path.join(STATE_DIR, "state.json")            # last fingerprint (sizes and counts only)
EXPECT_FILE = os.path.join(STATE_DIR, "expected.json")        # deletes Nova announced
ALERTS_FILE = os.path.join(STATE_DIR, "alerts.json")          # waiting for Nova's bell
LOG_FILE = os.path.join(STATE_DIR, "lionguard_log.jsonl")
CONFIG_FILE = os.path.join(HERE, "suite_config.json")
_lock = threading.RLock()

# ---- What is protected ---------------------------------------------------------------
# Folders and files that hold student / staff data or secrets (paths from the repo root).
PROTECTED_DIRS = ["LionByteGG/data", "LionByteGG/user_records", "LionByteGG/web/data",
                  "BoilerCraftGG/data", "LionBeatsGG/bot/data", "data"]
PROTECTED_FILES = ["LionShiftGG/workers_cache.json", "LionShiftGG/trades.json", "LionShiftGG/timeoff_requests.json",
                   "LionShiftGG/shift_logs.json", "LionShiftGG/shift_board.json", "LionShiftGG/schedules.json",
                   "schedules.json", "shift_board.json"]
SECRET_FILES = ["LionByteGG/.env", "LionByteGG/web/.env", "LionShiftGG/.env", "BoilerCraftGG/.env",
                "LionBeatsGG/bot/.env", "LionBeatsGG/lavalink/application-secrets.yml"]
SECRET_NAMES = {".env", ".puid_pepper", ".flask_secret_key", ".roster_encrypt_key", "application-secrets.yml"}

# Any path like these is private: an update or commit may never touch it.
PRIVATE_GLOBS = [d + "/*" for d in PROTECTED_DIRS] + PROTECTED_FILES + SECRET_FILES + [
    "*/.env", ".env", "*.env", "*/.env.*", "*.db", "*.db-*", "*.sqlite", "*.sqlite3", "*/.puid_pepper",
    "*/.flask_secret_key", "*/.roster_encrypt_key", "*application-secrets.yml", "backups/*",
    "*/rosters.json", "*/teams.json", "*/members_cache.json", "*/kiosk_staff_cards.json"]
PRIVATE_ALLOW = ["*.env.example", "*/.env.example", "*application-secrets.example.yml"]

# Left out of backups: not student data, and big or regenerated (TV media, temp files,
# old recovery copies, logs, caches). Keeps each backup small.
BACKUP_SKIP = ["*/signage_media/*", "*.tmp", "*.lgtmp", "*.part", "*/_recovery_*", "*.bak-*", "*/console/*", "*.log",
               "*/__pycache__/*", "*/bot.pid", "*/ggleap_pc_cache.json", "*/ggleap_games_cache.json",
               "*/signage_games/*", "*/guide_media/*"]

# Files whose record counts are watched (a big drop raises an alert). Every other protected
# file is still watched for being deleted or emptied.
WATCH_COUNTS = ["*/arena.db", "*/puid.db", "*/auth.db", "*/settings_history.db", "*/nova_guide.db", "*/shift_track*.db",
                "*/rosters.json", "*/teams.json", "*/equipment.json", "*/pending_varsity_registrations.json",
                "*/kiosk_staff_cards.json", "LionShiftGG/*.json", "*/user_records/*"]
NOT_WATCHED = BACKUP_SKIP + ["*cache*.json", "*/live_notifications.json", "*/discord_notification_queue.json",
                             "*/lionshift_notification_queue.json", "*/job_progress.json", "*/bot_status.json",
                             "*/arena_kiosk_state.json", "*/arena_pc_occupants.json", "*.db-wal", "*.db-shm",
                             "*.db-journal", "*/activity_archive/*", "*.pid", "*.lock"]
SETTLE_HOURS = 1           # a file must have been there this long before "deleted" / "emptied" alerts (temp files come and go)


def _watched(rel):
    """Files the watcher fingerprints. Hidden files (.restart_notice.json, .launch_started...) are
    short-lived flags, except the secret key files, which are always watched."""
    if _match(rel, NOT_WATCHED):
        return False
    name = os.path.basename(rel)
    return not name.startswith(".") or name in SECRET_NAMES
DROP_SHARE = 0.25          # alert when a watched count falls by a quarter or more...
DROP_MIN = 20              # ...and by at least this many records

DEFAULTS = {"backup_keep": 8, "backup_max_gb": 3.0, "min_free_gb": 10.0, "daily_backup_hour": 4, "nova_port": 5000}


def config():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            cfg.update((json.load(f) or {}).get("lionguard", {}))
    except Exception:
        pass
    return cfg


def _posix(p):
    return p.replace("\\", "/").lstrip("./")


def _match(path, globs):
    p = _posix(path)
    return any(fnmatch.fnmatch(p, g) or fnmatch.fnmatch("/" + p, "*/" + g.lstrip("*/")) for g in globs)


def is_private(path):
    """True if a repo path holds student data or a secret."""
    p = _posix(path)
    if _match(p, PRIVATE_ALLOW):
        return False
    return _match(p, PRIVATE_GLOBS) or os.path.basename(p) in SECRET_NAMES


# ---- Small helpers -------------------------------------------------------------------
def _ensure_dirs():
    os.makedirs(BACKUP_DIR, exist_ok=True)


def _read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _write_json(path, data):
    _ensure_dirs()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def log(event, **info):
    """One line in the LionGuardGG log (names and counts only, never data)."""
    try:
        _ensure_dirs()
        rec = {"at": datetime.now().isoformat(timespec="seconds"), "event": event}
        rec.update(info)
        with _lock:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            if os.path.getsize(LOG_FILE) > 2_000_000:          # keep the last ~half
                with open(LOG_FILE, encoding="utf-8") as f:
                    lines = f.readlines()
                with open(LOG_FILE, "w", encoding="utf-8") as f:
                    f.writelines(lines[len(lines) // 2:])
    except Exception:
        pass


def read_log(limit=100):
    try:
        with open(LOG_FILE, encoding="utf-8") as f:
            lines = f.readlines()[-limit:]
        return [json.loads(x) for x in lines if x.strip()]
    except Exception:
        return []


def alert(level, title, message):
    """Queue an alert for Nova's bell (Nova picks it up within a minute) and log it."""
    log("alert", level=level, title=title, message=message)
    with _lock:
        items = _read_json(ALERTS_FILE, [])
        items.append({"at": datetime.now().isoformat(timespec="seconds"), "level": level,
                      "title": title, "message": message})
        _write_json(ALERTS_FILE, items[-50:])


def take_alerts():
    """Alerts waiting for the bell (and clear them)."""
    with _lock:
        items = _read_json(ALERTS_FILE, [])
        if items:
            _write_json(ALERTS_FILE, [])
        return items


def nova_running(port=None):
    port = int(port or config().get("nova_port", 5000))
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False
    finally:
        s.close()


def git(*args, timeout=60):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")   # never wait on a login prompt
    r = subprocess.run(["git", "-C", REPO] + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, env=env)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


# ---- Protected files: list, fingerprint, compare -------------------------------------
def protected_files(for_backup=False):
    """Every protected file that exists, as repo-relative posix paths."""
    out = []
    for d in PROTECTED_DIRS:
        root = os.path.join(REPO, d)
        if not os.path.isdir(root):
            continue
        for base, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x != "__pycache__"]
            for name in files:
                rel = _posix(os.path.relpath(os.path.join(base, name), REPO))
                if for_backup and _match(rel, BACKUP_SKIP):
                    continue
                out.append(rel)
    for f in PROTECTED_FILES + SECRET_FILES:
        if os.path.isfile(os.path.join(REPO, f)):
            out.append(f)
    return sorted(set(out))


def _db_counts(path):
    counts = {}
    try:
        uri = "file:" + path.replace("\\", "/") + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=5)
        try:
            for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                counts[t] = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        finally:
            conn.close()
    except Exception:
        return None
    return counts


def _json_count(path):
    try:
        if os.path.getsize(path) > 25_000_000:
            return None
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    if isinstance(d, list):
        return {"items": len(d)}
    if isinstance(d, dict):
        lists = {k: len(v) for k, v in d.items() if isinstance(v, (list, dict))}
        out = {"keys": len(d)}
        out.update({k: n for k, n in lists.items()})
        return out
    return None


def snapshot():
    """Size and record counts of every protected file (never the contents)."""
    snap = {}
    for rel in protected_files():
        if not _watched(rel):
            continue
        full = os.path.join(REPO, rel)
        try:
            size = os.path.getsize(full)
        except OSError:
            continue
        entry = {"size": size}
        if _match(rel, WATCH_COUNTS):
            if rel.endswith(".db"):
                c = _db_counts(full)
            elif rel.endswith(".json"):
                c = _json_count(full)
            else:
                c = None
            if c:
                entry["counts"] = c
        snap[rel] = entry
    return snap


def note_delete(file_hint, table, n, reason):
    """Nova calls this when it deletes records on purpose (a retention trim, a director
    deleting a student, "clear all"), so the watcher doesn't treat it as a problem."""
    try:
        if not n:
            return
        with _lock:
            items = _read_json(EXPECT_FILE, [])
            items.append({"at": datetime.now().isoformat(timespec="seconds"), "file": file_hint,
                          "table": table, "n": int(n) if n != "all" else "all", "reason": str(reason)[:80]})
            _write_json(EXPECT_FILE, items[-500:])
        log("nova_delete", file=file_hint, table=table, n=n if n == "all" else int(n), reason=str(reason)[:80])
    except Exception:
        pass


def _expected_drop(expected, rel, table):
    total = 0
    for e in expected:
        if (e.get("file") and rel.endswith(e["file"])) and e.get("table") in (table, "*"):
            if e.get("n") == "all":
                return float("inf")
            total += int(e.get("n") or 0)
    return total


def compare(old, new, expected=()):
    """Problems between two fingerprints: list of (level, message)."""
    problems = []
    settled = (datetime.now() - timedelta(hours=SETTLE_HOURS)).isoformat(timespec="seconds")
    for rel, o in (old or {}).items():
        if not _watched(rel):
            continue
        n = new.get(rel)
        young = (o.get("since") or "") > settled           # only just appeared: a temp file, not data
        if n is None:
            if o.get("size", 0) > 0 and not young and not os.path.exists(os.path.join(REPO, rel)):
                problems.append(("high", f"{rel} was deleted"))
            continue
        if o.get("size", 0) > 64 and n.get("size", 0) == 0 and not young:
            problems.append(("high", f"{rel} was emptied"))
            continue
        oc, nc = o.get("counts") or {}, n.get("counts") or {}
        for k, before in oc.items():
            after = nc.get(k)
            if after is None or not isinstance(before, int):
                continue
            lost = before - after
            if lost >= DROP_MIN and lost >= before * DROP_SHARE:
                if lost <= _expected_drop(expected, rel, k):
                    continue
                problems.append(("high", f"{rel}: {k} dropped from {before} to {after} records"))
    return problems


def check(save=True, where="check"):
    """Compare the protected data with the last check. Queues alerts for real problems.
    Returns (problems, snapshot)."""
    with _lock:
        state = _read_json(STATE_FILE, {})
        old = state.get("files")
        new = snapshot()
        now = datetime.now().isoformat(timespec="seconds")
        for rel, entry in new.items():                    # remember when each file was first seen
            entry["since"] = ((old or {}).get(rel) or {}).get("since") or ("2000-01-01T00:00:00" if rel in (old or {}) else now)
        # Nova's deletes since the last check (plus a 2-minute overlap) explain drops; older ones don't
        since = state.get("at") or ""
        if since:
            since = (datetime.fromisoformat(since) - timedelta(minutes=2)).isoformat(timespec="seconds")
        expected = [e for e in _read_json(EXPECT_FILE, []) if (e.get("at") or "") >= since]
        problems = compare(old, new, expected) if old else []
        if problems:
            for level, msg in problems:
                log("data_problem", level=level, message=msg, where=where)
            alert("high", "LionGuardGG: student data changed unexpectedly",
                  "; ".join(m for _, m in problems[:6]) + (" (and more)" if len(problems) > 6 else "")
                  + ". This was not done through Nova. Check the LionGuardGG log and the latest backup.")
        if save:
            _write_json(STATE_FILE, {"at": datetime.now().isoformat(timespec="seconds"), "files": new})
            # keep the last 2 minutes of Nova's deletes, in case one finished after this check
            cutoff = (datetime.now() - timedelta(minutes=2)).isoformat(timespec="seconds")
            _write_json(EXPECT_FILE, [e for e in expected if (e.get("at") or "") >= cutoff])
        return problems, new


# ---- Backups -------------------------------------------------------------------------
def _free_gb(path):
    try:
        return shutil.disk_usage(path).free / 1e9
    except Exception:
        return 0.0


def list_backups():
    _ensure_dirs()
    out = []
    for name in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if name.endswith(".zip"):
            p = os.path.join(BACKUP_DIR, name)
            out.append({"name": name, "size": os.path.getsize(p),
                        "at": datetime.fromtimestamp(os.path.getmtime(p)).isoformat(timespec="seconds")})
    return out


def _rotate(cfg):
    keep = max(1, int(cfg.get("backup_keep", 8)))
    cap = float(cfg.get("backup_max_gb", 3.0)) * 1e9
    items = list_backups()                       # newest first
    total, removed = 0, []
    for i, b in enumerate(items):
        total += b["size"]
        if i >= 1 and (i >= keep or total > cap):  # always keep the newest
            try:
                os.remove(os.path.join(BACKUP_DIR, b["name"]))
                removed.append(b["name"])
            except OSError:
                pass
    if removed:
        log("backups_rotated", removed=len(removed))
    return removed


def _copy_db(src, dst):
    """Consistent copy of a SQLite database, even while Nova is using it."""
    s = sqlite3.connect("file:" + src.replace("\\", "/") + "?mode=ro", uri=True, timeout=10)
    d = sqlite3.connect(dst)
    try:
        s.backup(d)
        ok = d.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    finally:
        d.close()
        s.close()
    return ok


def backup(reason="manual"):
    """Zip the protected data into backups/lionguard/snapshots. Returns (ok, name or reason)."""
    cfg = config()
    _ensure_dirs()
    files = protected_files(for_backup=True)
    est = sum(os.path.getsize(os.path.join(REPO, f)) for f in files if os.path.exists(os.path.join(REPO, f)))
    need_gb = float(cfg.get("min_free_gb", 10.0)) + est * 2 / 1e9
    if _free_gb(STATE_DIR) < need_gb:
        log("backup_skipped", reason="low disk space", free_gb=round(_free_gb(STATE_DIR), 1))
        alert("high", "LionGuardGG: backup skipped", "Not enough free disk space for a safe backup. Free up space on the server.")
        return False, "low disk space"
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe_reason = re.sub(r"[^a-z0-9-]+", "-", str(reason).lower())[:40].strip("-") or "manual"
    name = f"{stamp}-{safe_reason}.zip"
    final = os.path.join(BACKUP_DIR, name)
    part = final + ".part"
    tmpdir = tempfile.mkdtemp(prefix="lg_", dir=STATE_DIR)
    bad = []
    try:
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for rel in files:
                src = os.path.join(REPO, rel)
                if not os.path.isfile(src) or _match(rel, ["*.db-wal", "*.db-shm", "*.db-journal"]):
                    continue
                try:
                    if rel.endswith((".db", ".sqlite", ".sqlite3")):
                        tmp = os.path.join(tmpdir, "copy.db")
                        if os.path.exists(tmp):
                            os.remove(tmp)
                        if not _copy_db(src, tmp):
                            bad.append(rel)
                        z.write(tmp, rel)
                    else:
                        z.write(src, rel)
                except Exception:
                    bad.append(rel)
            z.writestr("LIONGUARD_BACKUP.json", json.dumps(
                {"at": datetime.now().isoformat(timespec="seconds"), "reason": reason, "files": len(files)}))
        with zipfile.ZipFile(part) as z:                      # make sure it opens and every file reads back
            if z.testzip() is not None:
                raise IOError("backup failed its read-back check")
        os.replace(part, final)
    except Exception as e:
        try:
            os.remove(part)
        except OSError:
            pass
        log("backup_failed", reason=reason, error=type(e).__name__)
        alert("high", "LionGuardGG: backup failed", f"The {reason} backup could not be made ({type(e).__name__}).")
        return False, type(e).__name__
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    size = os.path.getsize(final)
    log("backup_made", name=name, reason=reason, files=len(files), mb=round(size / 1e6, 1), unreadable=len(bad))
    if bad:
        alert("high", "LionGuardGG: some files couldn't be backed up", ", ".join(bad[:5]))
    _rotate(cfg)
    return True, name


def last_backup_age_hours():
    items = list_backups()
    if not items:
        return None
    return (datetime.now() - datetime.fromisoformat(items[0]["at"])).total_seconds() / 3600


def restore(name, yes=False, out=print):
    """Put a backup back. Nova must be stopped. Existing .env / key files are never
    overwritten (only put back if they're missing)."""
    if nova_running():
        out("Nova is running. Stop the LionByteGG services first (Nova > Stop Server), then restore.")
        return False
    path = os.path.join(BACKUP_DIR, os.path.basename(name))
    if not os.path.isfile(path):
        out(f"No backup called {name}. See: python lionguard.py --status")
        return False
    with zipfile.ZipFile(path) as z:
        members = [m for m in z.namelist() if m != "LIONGUARD_BACKUP.json" and is_private(m)
                   and ".." not in m.split("/") and not m.startswith("/")]
        changes = []
        for m in members:
            dest = os.path.join(REPO, m)
            secret = os.path.basename(m) in SECRET_NAMES or m in SECRET_FILES
            if secret and os.path.exists(dest):
                continue
            changes.append(m)
        out(f"{len(changes)} file(s) will be put back from {name}.")
        if not yes:
            ans = input("Type RESTORE to continue: ").strip()
            if ans != "RESTORE":
                out("Cancelled. Nothing was changed.")
                return False
        ok, pre = backup("before-restore")            # so a restore can be undone too
        if not ok:
            out("Couldn't make a safety backup first, so nothing was restored.")
            return False
        failed = []
        for m in changes:
            dest = os.path.join(REPO, m)
            tmp = dest + ".lgtmp"
            try:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(m) as src, open(tmp, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                for attempt in range(5):                # a program may still be closing the file
                    try:
                        os.replace(tmp, dest)
                        break
                    except PermissionError:
                        if attempt == 4:
                            raise
                        time.sleep(1)
            except Exception:
                failed.append(m)
                try:
                    os.remove(tmp)
                except OSError:
                    pass
    done = len(changes) - len(failed)
    log("restored", name=name, files=done, failed=len(failed), safety_backup=pre)
    out(f"Restored {done} file(s). A safety backup of the data before this restore is {pre}.")
    if failed:
        out(f"{len(failed)} file(s) are in use by another program and were NOT restored:")
        for m in failed[:10]:
            out("   - " + m)
        out("Close every LionByteGG window (bots too), then run the same restore again.")
    check(save=True, where="after restore")
    return not failed


# ---- Update guard --------------------------------------------------------------------
def check_update(old, new):
    """Can the update from commit `old` to `new` be applied? Returns (ok, problems)."""
    problems = []
    rc, out, err = git("diff", "--name-status", "--no-renames", old, new)
    if rc != 0:
        return False, ["couldn't read the update's file list"]
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status, path = parts[0], parts[-1]
        if is_private(path):
            problems.append(f"it would {'delete' if status.startswith('D') else 'change'} a private file: {path}")
            continue
        rc2, _, _ = git("check-ignore", "-q", "--no-index", path)
        if rc2 == 0 and not status.startswith("D"):
            problems.append(f"it adds a file the privacy rules keep out of git: {path}")
    rc, diff, _ = git("diff", "--unified=0", old, new, "--", ".gitignore", "*/.gitignore")
    for line in diff.splitlines():
        if line.startswith("---") or line.startswith("+++"):
            continue
        body = line[1:].strip()
        if line.startswith("-") and body and not body.startswith("#"):
            problems.append(f"it removes a privacy rule from .gitignore: {body}")
        if line.startswith("+") and body.startswith("!") and not _match(body[1:], PRIVATE_ALLOW):
            problems.append(f"it adds an exception to the privacy rules: {body}")
    return (not problems), problems


# ---- Commit / push guard -------------------------------------------------------------
_SECRET_RX = [
    ("a GitHub token", r"gh[pousr]_[A-Za-z0-9]{20,}"),
    ("a Discord bot token", r"[MNO][A-Za-z\d_-]{23,25}\.[A-Za-z\d_-]{6}\.[A-Za-z\d_-]{27,}"),
    ("a private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("a staff card number", r"(?<!\d)\d{39}(?!\d)"),
    ("an API key or password", r"(?i)\b(api[_-]?key|secret|token|password)\b\s*[=:]\s*[\"'][A-Za-z0-9_\-+/=]{20,}[\"']"),
]
_EMAIL_RX = r"[A-Za-z0-9._%+-]+@(?:purdue|pnw)\.edu"
_PUID_RX = r"(?<![\d.\w])00\d{6,8}(?![\d.\w])"
# Example values used in forms, docs and the guide (not real people).
_ALLOW_VALUES = {"0012345678", "00000000", "pnwesports@purdue.edu", "rivera24@purdue.edu", "smith123@pnw.edu",
                 "asmith@purdue.edu", "jordan.test@purdue.edu", "morgan.r@purdue.edu", "alex.tester@purdue.edu",
                 "sky.s@purdue.edu", "ban.t@purdue.edu", "sam.recent@purdue.edu", "taylor.new@pnw.edu",
                 "riley.b@purdue.edu", "casey.typed@purdue.edu"}


# Made-up names used as examples (placeholders in forms and the manual). A line can also be
# marked "lionguard-ok" to say "this is an example, not a real person".
_EXAMPLE_LOCAL = (r"^(?:(?:you|your|name|first|email|student|some|any|example|user|test|jdoe|jsmith)"
                  r"|(?:smith\d*|jordan|alex|jlee|sam|taylor|riley|casey|morgan|sky|\d{1,3})(?:@|[._+-]))")


def scan_text(added_lines):
    """Problems in added lines of a commit: secrets block; real-looking emails / IDs block."""
    problems = []
    for name, rx in _SECRET_RX:
        if any(re.search(rx, l) for l in added_lines):
            problems.append(f"it contains {name}")
    found = set()
    for l in added_lines:
        for m in re.findall(_EMAIL_RX, l):
            low = m.lower()
            if low in _ALLOW_VALUES or "•" in l or "lionguard-ok" in l or re.match(_EXAMPLE_LOCAL, low):
                continue
            found.add("a school email (" + low[:2] + "...)")
        for m in re.findall(_PUID_RX, l):
            if m not in _ALLOW_VALUES and "lionguard-ok" not in l:
                found.add("a student ID number (" + m[:3] + "...)")
    problems += sorted("it contains " + f for f in found)
    return problems


def _added_lines(diff_text):
    return [l[1:] for l in diff_text.splitlines() if l.startswith("+") and not l.startswith("+++")]


def pre_commit():
    rc, names, _ = git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    problems = [f"{p} is a private file" for p in names.splitlines() if p and is_private(p)]
    rc, diff, _ = git("diff", "--cached", "--unified=0", "--no-color")
    problems += scan_text(_added_lines(diff))
    return problems


def pre_push(stdin_text):
    """Checks everything a push would send that GitHub doesn't have yet."""
    problems = []
    for line in stdin_text.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        local_sha, remote_sha = parts[1], parts[3]
        if set(local_sha) == {"0"}:
            continue                                   # deleting a branch: nothing is sent
        base = remote_sha
        if set(remote_sha) == {"0"} or git("cat-file", "-e", remote_sha)[0] != 0:
            rc, base, _ = git("merge-base", local_sha, "origin/main")
            if rc != 0 or not base:
                base = None
        if base:
            _, names, _ = git("diff", "--name-only", "--diff-filter=ACMR", base, local_sha)
            _, diff, _ = git("diff", "--unified=0", "--no-color", base, local_sha)
        else:                                          # brand new history: check every file in it
            _, names, _ = git("ls-tree", "-r", "--name-only", local_sha)
            diff = ""
        problems += [f"{p} is a private file" for p in names.splitlines() if p and is_private(p)]
        problems += scan_text(_added_lines(diff))
    return sorted(set(problems))


def install_hooks():
    """Point this clone's git hooks at suite/hooks (a local setting, not part of the repo)."""
    rc, _, err = git("config", "core.hooksPath", "LionByteGG/suite/hooks")
    return rc == 0


def hooks_installed():
    rc, out, _ = git("config", "--get", "core.hooksPath")
    return rc == 0 and out.strip().replace("\\", "/") == "LionByteGG/suite/hooks"


# ---- Status --------------------------------------------------------------------------
def status():
    state = _read_json(STATE_FILE, {})
    files = protected_files()
    size = 0
    for f in files:
        try:
            size += os.path.getsize(os.path.join(REPO, f))
        except OSError:
            pass
    return {"protected_files": len(files), "protected_mb": round(size / 1e6, 1), "last_check": state.get("at"),
            "backups": list_backups()[:10], "hooks": hooks_installed(),
            "free_gb": round(_free_gb(STATE_DIR if os.path.isdir(STATE_DIR) else REPO), 1), "config": config()}


def _main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="LionGuardGG")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--backup", action="store_true")
    ap.add_argument("--restore")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--install-hooks", action="store_true")
    ap.add_argument("--pre-commit", action="store_true")
    ap.add_argument("--pre-push", action="store_true")
    a = ap.parse_args(argv)
    if a.pre_commit:
        problems = pre_commit()
        if problems:
            print("\n LionGuardGG stopped this commit to protect student data:")
            for p in problems:
                print("   - " + p)
            print(" Remove it from the commit (git restore --staged <file>) and try again.\n")
            return 1
        return 0
    if a.pre_push:
        problems = pre_push(sys.stdin.read())
        if problems:
            print("\n LionGuardGG stopped this push to protect student data:")
            for p in problems:
                print("   - " + p)
            print()
            return 1
        return 0
    if a.install_hooks:
        print("Commit / push guard on." if install_hooks() else "Couldn't set it up (is git installed?).")
        return 0
    if a.backup:
        ok, info = backup("manual")
        print(("Backup made: " if ok else "Backup failed: ") + info)
        return 0 if ok else 1
    if a.check:
        problems, snap = check(save=True, where="manual check")
        print(f"Checked {len(snap)} protected files. " + ("All good." if not problems else f"{len(problems)} problem(s):"))
        for _, m in problems:
            print("   - " + m)
        return 0
    if a.restore:
        return 0 if restore(a.restore, yes=a.yes) else 1
    s = status()
    print(f"LionGuardGG protects {s['protected_files']} files ({s['protected_mb']} MB). Last check: {s['last_check'] or 'never'}.")
    print(f"Commit / push guard: {'on' if s['hooks'] else 'off'}. Free disk: {s['free_gb']} GB.")
    for b in s["backups"]:
        print(f"   {b['name']}  {round(b['size'] / 1e6, 1)} MB")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
