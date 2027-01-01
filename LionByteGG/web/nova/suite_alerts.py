"""Update Manager notices in Nova's bell.

The LionByteGG Suite Update Manager (LionByteGG/suite/update_manager.py) runs before Nova
starts, so it can't post to the bell itself. It queues its notices (update applied, update
undone, server-only changes saved) in backups/update_manager/alerts.json, and a background
thread here passes them to the Directors' bell once a minute. Part of Nova (see app.py)."""

import json
import os
import threading
import time

from .core import logger
from .site_hooks import add_live_notification

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ALERTS_FILE = os.path.join(REPO, "backups", "update_manager", "alerts.json")
_lock = threading.Lock()
_started = False


def take_alerts():
    """The notices waiting for the bell (and clear them)."""
    with _lock:
        try:
            with open(ALERTS_FILE, encoding="utf-8") as f:
                items = json.load(f) or []
        except Exception:
            return []
        if items:
            try:
                tmp = ALERTS_FILE + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump([], f)
                os.replace(tmp, ALERTS_FILE)
            except Exception:
                return []          # couldn't clear it: leave them for next time rather than post twice
        return items if isinstance(items, list) else []


def deliver():
    for a in take_alerts():
        try:
            kind = {"high": "warning", "normal": "info"}.get(a.get("level"), "info")
            add_live_notification(kind, a.get("title") or "LionByteGG update", a.get("message") or "",
                                  audience="directors", dedupe_key="suite:" + (a.get("at") or "") + (a.get("title") or ""))
        except Exception as e:
            logger.warning(f"[UPDATES] couldn't post an update notice: {e}")


def _worker():
    time.sleep(30)                                     # let Nova settle first
    while True:
        try:
            deliver()
        except Exception as e:
            logger.warning(f"[UPDATES] notice error: {e}")
        time.sleep(60)


def start():
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_worker, daemon=True, name="suite-alerts").start()


start()
