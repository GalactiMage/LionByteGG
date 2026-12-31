"""Kiosk Admin Panel extras: the per-kiosk admin log, and Restart / Shut down / Pause watchdog from the kiosk itself.

Part of Nova (see app.py). Everything here needs the kiosk staff passcode (or a Nova staff
session), exactly like the other on-kiosk admin actions."""

from datetime import datetime
from flask import jsonify, request, session
import os
import secrets
import threading
import time

from .core import app, DATA_DIR, has_perm, _is_full_access_user, load_json_file, log_activity, save_json_file
from .arena_kiosk import _arena_kiosk_cfg, _arena_pin_attempt, load_arena_config

ADMIN_LOG_FILE = os.path.join(DATA_DIR, "arena_kiosk_admin_log.json")
ADMIN_LOG_MAX = 1500          # oldest entries drop off after this many (all kiosks together)
_log_lock = threading.Lock()

# What the kiosk page itself may report (everything else is logged by the endpoint that did it).
_PAGE_ACTIONS = {
    "opened": "Opened the Admin Panel",
    "closed": "Closed the Admin Panel",
    "auto_closed": "Admin Panel closed itself (no one touched it)",
    "cleared_attempts": "Cleared failed sign-in attempts",
    "reloaded": "Reloaded the kiosk screen",
    "released": "Released the kiosk (left kiosk mode)",        # older kiosk pages; Pause watchdog replaced it
    "maint_late": "Pause watchdog: the kiosk PC didn't answer",
}


def _who():
    """'Staff passcode' at the kiosk, or the Nova user's name when done from a staff session."""
    if _is_full_access_user() or has_perm('arena.manage'):
        u = session.get("dashboard_user") or {}
        return u.get("display_name") or u.get("username") or "Nova staff"
    try:
        from flask import g
        if getattr(g, "staff_card_label", None):
            return g.staff_card_label           # opened with a staff card
    except Exception:
        pass
    return "Staff passcode"


def kiosk_admin_note(kid, action, text, who=None):
    """Add one line to a kiosk's admin log (and Nova's Activity log). Never raises."""
    try:
        cfg = load_arena_config()
        label = _arena_kiosk_cfg(cfg, kid).get("label") or kid
        who = who or _who()
        entry = {"at": datetime.now().isoformat(timespec="seconds"), "kid": kid, "action": action,
                 "text": str(text)[:200], "who": str(who)[:60]}
        with _log_lock:
            log = load_json_file(ADMIN_LOG_FILE, []) or []
            if not isinstance(log, list):
                log = []
            log.append(entry)
            save_json_file(ADMIN_LOG_FILE, log[-ADMIN_LOG_MAX:])
        log_activity("kiosk_admin", "arena", f"{label}: {entry['text']} ({entry['who']})")
    except Exception:
        pass


def _gate(cfg, data):
    """None when allowed (staff session or correct passcode), else the error response."""
    if _is_full_access_user() or has_perm('arena.manage'):
        return None
    return _arena_pin_attempt(cfg, data.get("pin", ""))


def _known(cfg, kid):
    return kid in (cfg.get("kiosks") or {})


@app.route('/api/arena/kiosk/<kid>/admin/note', methods=['POST'])
def api_kiosk_admin_note(kid):
    """The kiosk page reports an admin action that has no endpoint of its own (opened, reloaded...)."""
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    denied = _gate(cfg, data)
    if denied:
        return denied
    if not _known(cfg, kid):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    action = str(data.get("action") or "")
    if action not in _PAGE_ACTIONS:
        return jsonify({"success": False, "error": "Unknown action"}), 400
    kiosk_admin_note(kid, action, _PAGE_ACTIONS[action])
    return jsonify({"success": True})


@app.route('/api/arena/kiosk/<kid>/admin/log', methods=['POST'])
def api_kiosk_admin_log(kid):
    """The newest admin-log lines for this kiosk (POST so the passcode isn't in the URL)."""
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    denied = _gate(cfg, data)
    if denied:
        return denied
    if not _known(cfg, kid):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    try:
        limit = max(1, min(100, int(data.get("limit", 30))))
    except (TypeError, ValueError):
        limit = 30
    with _log_lock:
        log = load_json_file(ADMIN_LOG_FILE, []) or []
    mine = [e for e in log if isinstance(e, dict) and e.get("kid") == kid][-limit:]
    mine.reverse()
    return jsonify({"success": True, "entries": mine, "now": datetime.now().isoformat(timespec="seconds")})


@app.route('/api/arena/kiosk/<kid>/admin/pc', methods=['POST'])
def api_kiosk_admin_pc(kid):
    """Restart or shut down THIS kiosk's PC from its own Admin Panel, or pause its watchdog (Maintenance Mode):
    {"do": "restart" | "shutdown" | "maintenance" | "cancel"}. Uses the same order system as Settings > Arena >
    Kiosks (the kiosk's launcher does the real work)."""
    from . import kiosk_power as KP   # imported here: kiosk_power imports this module
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    denied = _gate(cfg, data)
    if denied:
        return denied
    if not _known(cfg, kid):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    do = data.get("do")
    if do not in ("restart", "shutdown", "maintenance", "cancel"):
        return jsonify({"success": False, "error": "Unknown action"}), 400
    label = _arena_kiosk_cfg(cfg, kid).get("label") or kid
    if do == "cancel":
        if KP._orders.pop(kid, None):
            kiosk_admin_note(kid, "pc_cancel", "Called off the restart / shut down")
            return jsonify({"success": True})
        return jsonify({"success": False, "error": "It's too late to call it off."}), 409
    why = KP.why_no_order(kid, do)
    if why:
        return jsonify({"success": False, "error": f"This kiosk's PC {why}"}), 409
    KP._orders[kid] = {"id": secrets.token_hex(6), "do": do, "until": time.time() + KP.ORDER_SECONDS}
    if do == "maintenance":
        kiosk_admin_note(kid, "maint_on", "Paused the watchdog (Maintenance Mode)")
        return jsonify({"success": True, "do": do, "label": label})
    kiosk_admin_note(kid, "pc_" + do, "Restarted the kiosk PC" if do == "restart" else "Shut down the kiosk PC")
    return jsonify({"success": True, "do": do, "label": label, "countdown": KP.ORDER_COUNT})
