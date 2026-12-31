"""Restart notice: "the server is about to go down", for Nova's pages and the arena TVs.

Whatever restarts or stops the server (Settings, the Master Console, the Master Terminal)
calls announce() a few seconds before it happens. Nova passes the notice on at /pulse and
/api/signage/data, so open Nova pages and the TVs put up "Be right back" before the
connection drops, instead of freezing.

It's a small file (data/.restart_notice.json, never in git) because the Master Terminal is a
separate program from Nova. A notice runs out by itself, so a restart that never happens can't
leave the screens stuck. Standard library only."""
import json
import os
import time

NOTICE_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", ".restart_notice.json")
KINDS = ("reboot",      # the whole server restarts (a few minutes)
         "nova",        # only Nova restarts (seconds)
         "stop",        # Stop Server: stays off until someone starts it
         "shutdown")    # the server PC turns off: stays off until someone turns it on
LEAD_S = 15             # warning before a restart: TVs check in every 3 to 10 seconds
SHORT_LEAD_S = 6        # warning before Nova restarts or stops: Nova pages check every 5 seconds
GRACE_S = 20            # still showing this long after it was due = it isn't happening


def announce(kind, seconds):
    """Tell every screen that `kind` happens in `seconds`. Never raises: a restart must go ahead anyway."""
    try:
        if kind not in KINDS:
            raise ValueError(kind)
        os.makedirs(os.path.dirname(NOTICE_FILE), exist_ok=True)
        tmp = f"{NOTICE_FILE}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"kind": kind, "at": time.time() + max(0, float(seconds))}, f)
        os.replace(tmp, NOTICE_FILE)
        return True
    except Exception:
        return False


def clear():
    """The restart was cancelled."""
    try:
        os.remove(NOTICE_FILE)
    except OSError:
        pass


def clear_if_due():
    """Nova just started: a restart that was due has happened. One still counting down is kept."""
    n = _read()
    if n and n["at"] <= time.time():
        clear()


def _read():
    try:
        with open(NOTICE_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return {"kind": d["kind"], "at": float(d["at"])} if d.get("kind") in KINDS else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def current():
    """{"kind", "in_s"} while a restart is coming up, else None."""
    n = _read()
    if not n:
        return None
    left = n["at"] - time.time()
    if left < -GRACE_S or left > 3600:
        return None
    return {"kind": n["kind"], "in_s": max(0, round(left, 1))}
