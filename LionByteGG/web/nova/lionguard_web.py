"""LionGuardGG inside Nova: the student-data watcher, the daily backup, and its alerts.

Part of Nova (see app.py). The guard itself is LionByteGG/suite/lionguard.py, shared with
the Update Manager. While Nova runs, a background thread here:
  - every 15 minutes compares the protected data with the last check (sizes and record
    counts only) and alerts Directors in the bell if a file vanished, was emptied, or lost
    a big share of its records without Nova deleting them (Nova's own deletes are announced
    to the guard with lionguard.note_delete, so they never raise an alert);
  - once a day (around 4 AM, or any time the last backup is over a day old) makes a backup;
  - passes on anything the guard or the Update Manager queued (update applied, update
    blocked or rolled back, backup trouble) to the bell, for Directors.
GET /api/lionguard/status shows what's protected, the last check, backups and recent
updates (Settings permission). Nothing here ever sends data anywhere."""

import json
import os
import threading
import time
from datetime import datetime

from flask import jsonify

from .core import api_perm_required, app, logger
from .site_hooks import add_live_notification

try:
    from suite import lionguard as lg
except Exception as _e:              # the suite folder is missing: Nova still runs, unguarded
    lg = None
    logger.warning(f"[LIONGUARD] not available: {_e}")

CHECK_EVERY = 15 * 60
_started = False


def _deliver_alerts():
    if not lg:
        return
    for a in lg.take_alerts():
        try:
            kind = {"high": "warning", "normal": "info"}.get(a.get("level"), "info")
            add_live_notification(kind, a.get("title") or "LionGuardGG", a.get("message") or "",
                                  audience="directors", dedupe_key="lionguard:" + (a.get("at") or "") + (a.get("title") or ""))
        except Exception as e:
            logger.warning(f"[LIONGUARD] couldn't post an alert: {e}")


def _worker():
    time.sleep(45)                                     # let Nova settle first
    last_check = 0.0
    while True:
        try:
            _deliver_alerts()
            now = time.time()
            if now - last_check >= CHECK_EVERY:
                last_check = now
                lg.check(save=True, where="Nova watcher")
                age = lg.last_backup_age_hours()
                hour = datetime.now().hour
                if age is None or age > 26 or (age > 20 and hour == int(lg.config().get("daily_backup_hour", 4))):
                    lg.backup("daily")
                _deliver_alerts()
        except Exception as e:
            logger.warning(f"[LIONGUARD] watcher error: {e}")
        time.sleep(60)


def start():
    global _started
    if _started or not lg or os.environ.get("LIONGUARD_OFF") == "1":
        return
    _started = True
    threading.Thread(target=_worker, daemon=True, name="lionguard").start()


def _recent_updates(limit=10):
    path = os.path.join(lg.REPO, "backups", "update_manager", "update_log.jsonl")
    try:
        with open(path, encoding="utf-8") as f:
            rows = [json.loads(x) for x in f.readlines()[-200:] if x.strip()]
    except Exception:
        return []
    keep = ("applied", "healthy", "blocked", "rolled_back", "skipped", "offline", "up_to_date", "merge_failed")
    return [r for r in rows if r.get("event") in keep][-limit:][::-1]


@app.route("/api/lionguard/status")
@api_perm_required("settings.manage")
def api_lionguard_status():
    if not lg:
        return jsonify({"success": False, "error": "LionGuardGG isn't installed on this server."}), 503
    s = lg.status()
    s["recent"] = [r for r in lg.read_log(60) if r.get("event") != "nova_delete"][-20:][::-1]
    s["updates"] = _recent_updates()
    s["success"] = True
    return jsonify(s)


start()
