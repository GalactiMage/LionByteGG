"""Kiosk PC power: the shutdown timer, and the Restart / Shut down buttons in Settings.

Part of Nova (see app.py). The kiosk's launcher (launcher/kiosk_watchdog.ps1, running on the
kiosk PC) does the work: it asks Nova for the schedule, keeps its own copy in case Nova is down,
runs the last-minute countdown and shuts Windows down. Nova holds the setting, passes the
countdown on to the kiosk page so students can see it, and lets staff call it off for the night.

The Restart / Shut down buttons leave an order here. The launcher picks it up the next time it
checks in (every 5 seconds), shows a short countdown on the kiosk, and does it. An order nobody
picks up in a minute is dropped, so a PC that was off doesn't restart when someone turns it on.

Pause watchdog (the kiosk's own Admin Panel, kiosk_admin.py) is an order too: "maintenance". The launcher
does it straight away, with no countdown: Maintenance Mode, where staff get the Windows desktop and can start
the watchdog again, restart, shut down or uninstall the kiosk (launcher/kiosk_maint.ps1). While it is in
Maintenance Mode it checks in with state "maint"; when it is uninstalled it says "uninstalled" one last time.

A PC that says it is this server is never given a shutdown time or an order."""

from datetime import datetime, timedelta
from flask import jsonify, request
import platform
import secrets
import time

from .core import api_perm_required, app, has_perm, _is_full_access_user, log_activity
from .arena_kiosk import (
    _arena_kiosk_cfg, _arena_pin_attempt, _clean_str, _fmt_hhmm, _norm_hhmm, load_arena_config,
    save_arena_config,
)
from .arena_pages import _arena_normalize_kid
from .kiosk_admin import kiosk_admin_note
from .kiosk_scanner import launcher_check_in

WARN_SECONDS = 60            # length of the full-screen countdown
LATE_SECONDS = 30 * 60       # a shutdown missed by more than this (PC asleep) waits for the next day
LIVE_SECONDS = 45            # the launcher checks in every 5 s; quiet for this long = not running
BUSY_SECONDS = 9             # the kiosk page reports every 5 s while a student is using it
ORDER_SECONDS = 60           # a Restart / Shut down nobody picks up in this long is dropped
ORDER_COUNT = 15             # length of the countdown on the kiosk before it restarts / shuts down
ORDER_VERSION = 3            # launchers older than this don't know about orders
MAINT_VERSION = 5            # ...or about Maintenance Mode (Pause watchdog)
MAINT_MAX = 4 * 3600         # Maintenance Mode ends by itself after at most this long
_STATES = ("idle", "hold", "count", "off", "skip", "failed", "order", "going", "maint", "uninstalled")

_launchers = {}              # kiosk id -> {"seen", "pc", "server", "state", "end"}; memory only
_busy_at = {}                # kiosk id -> when its page last said a student was using it
_orders = {}                 # kiosk id -> {"id", "do", "until"}: a Restart / Shut down on its way
_went = {}                   # kiosk id -> {"do", "at"}: it did it, and hasn't come back yet


def clean_power_off(raw):
    """A kiosk's shutdown setting, always complete: {"on", "time", "days"} (days: 0 = Sunday)."""
    raw = raw if isinstance(raw, dict) else {}
    days = raw.get("days")
    if isinstance(days, list):
        days = sorted({int(d) for d in days if str(d).isdigit() and int(d) <= 6})
    else:
        days = list(range(7))
    return {"on": bool(raw.get("on")) and bool(days), "time": _norm_hhmm(raw.get("time"), "20:00"), "days": days}


def power_week(p):
    """Minutes after midnight for Sunday..Saturday, -1 on days it stays on."""
    h, m = p["time"].split(":")
    return [int(h) * 60 + int(m) if p["on"] and d in p["days"] else -1 for d in range(7)]


def next_power_off(p, now=None):
    """The next shutdown (or the one happening right now), or None."""
    now = now or datetime.now()
    week = power_week(p)
    for d in range(-1, 8):
        day = (now + timedelta(days=d)).replace(hour=0, minute=0, second=0, microsecond=0)
        mins = week[(day.weekday() + 1) % 7]
        if mins >= 0:
            t = day + timedelta(minutes=mins)
            if (t - now).total_seconds() > -LATE_SECONDS:
                return t
    return None


def kiosk_busy(kid):
    return time.time() - _busy_at.get(kid, 0) < BUSY_SECONDS


def kiosk_page_beat(kid, busy):
    """The kiosk page's 5-second check-in says whether a student is in the middle of something."""
    if busy:
        _busy_at[kid] = time.time()


def _order(kid):
    o = _orders.get(kid)
    if o and time.time() > o["until"]:
        _orders.pop(kid, None)
        o = None
    return o


def _order_public(kid, live, run):
    """The Restart / Shut down in progress on this kiosk, or None."""
    if live and run.get("state") == "going":
        return {"do": (_went.get(kid) or {}).get("do", "restart"), "state": "going", "left": 0}
    o = _order(kid)
    if not o:
        return None
    if live and run.get("state") == "order":
        return {"do": o["do"], "state": "count", "left": max(0.0, round(run.get("end", 0) - time.time(), 1))}
    return {"do": o["do"], "state": "sent", "left": None}


def why_no_order(kid, do=None):
    """Why this kiosk's PC can't be restarted or shut down (or, with do="maintenance", have its watchdog
    paused) from Nova right now ("" = it can)."""
    run = _launchers.get(kid) or {}
    if time.time() - run.get("seen", 0) >= LIVE_SECONDS:
        return "can't be reached. The PC is off, or its launcher isn't running."
    if do == "maintenance":
        if run.get("server"):
            return "is running on the Nova server, which has no watchdog to pause."
        if run.get("v", 0) < MAINT_VERSION:
            return ("still has the older launcher, which can't pause its watchdog. Restart the PC to get the "
                    "desktop, or install the new launcher: open Nova on that PC, click Launch Kiosk and run the new file.")
        if run.get("state") == "maint":
            return "is already in Maintenance Mode."
        return ""
    if run.get("server"):
        return "is running on the Nova server, so it can't be restarted or shut down from here."
    if run.get("v", 0) < ORDER_VERSION:
        return "still has the older launcher. On that PC, open Nova, click Launch Kiosk and run the new file."
    return ""


def kiosk_power_public(cfg, kid, now=None):
    """What the kiosk page and the staff pages need to show about the shutdown timer."""
    now = now or datetime.now()
    kcfg = _arena_kiosk_cfg(cfg, kid)
    p = clean_power_off(kcfg.get("power_off"))
    run = _launchers.get(kid) or {}
    ago = time.time() - run.get("seen", 0)
    live = ago < LIVE_SECONDS
    out = {"on": p["on"], "time": _fmt_hhmm(p["time"]), "live": live, "server": live and bool(run.get("server")),
           "state": run.get("state", "") if live else "", "left": None, "in": None, "today": False, "skip": False,
           "turned_off": not live and run.get("state") == "off" and ago < 16 * 3600}
    out["busy"] = kiosk_busy(kid)
    out["old"] = live and run.get("v", 0) < ORDER_VERSION
    out["maint"] = {"left": max(0, round(run.get("end", 0) - time.time()))} if live and run.get("state") == "maint" else None
    out["uninstalled"] = not live and run.get("state") == "uninstalled"
    out["order"] = _order_public(kid, live, run)
    gone = _went.get(kid)
    out["went"] = {"do": gone["do"], "ago": round(time.time() - gone["at"])} if gone and time.time() - gone["at"] < 16 * 3600 else None
    if live and run.get("state") == "count":
        out["left"] = max(0.0, round(run.get("end", 0) - time.time(), 1))
    t = next_power_off(p, now)
    if t:
        secs = (t - now).total_seconds()
        out.update({"in": round(secs, 1), "day": t.strftime("%A"), "skip": kcfg.get("power_skip") == t.date().isoformat(),
                    "today": t.date() == now.date() or secs < 6 * 3600})
    return out


# -- The launcher on the kiosk PC checks in here ---------------------------

@app.route('/api/arena/kiosk/<kid>/launcher')
def api_arena_kiosk_launcher(kid):
    """Public, but only for that kiosk's own launcher (needs the key baked into it)."""
    kid = _arena_normalize_kid(kid)
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    key = str(cfg["kiosks"][kid].get("launch_key") or "")
    given = request.headers.get("X-Kiosk-Key") or ""
    if not key or not secrets.compare_digest(given.encode("utf-8"), key.encode("utf-8")):
        return jsonify({"success": False, "error": "Wrong launcher key"}), 403
    kcfg = _arena_kiosk_cfg(cfg, kid)
    pc = _clean_str(request.args.get("pc"), 60)
    server = pc.split(".")[0].lower() == platform.node().split(".")[0].lower()
    state = request.args.get("state")
    if state == "setup":                     # the set-up window, asking if it can install: not a running kiosk yet
        return jsonify({"success": True, "server": server, "label": kcfg.get("label") or kid})
    state = state if state in _STATES else "idle"
    try:
        left = max(0.0, min(MAINT_MAX if state == "maint" else 600.0, float(request.args.get("left", 0))))
    except (ValueError, TypeError):
        left = 0.0
    try:
        version = int(request.args.get("v", 1))
    except (ValueError, TypeError):
        version = 1
    before = (_launchers.get(kid) or {}).get("state")
    _launchers[kid] = {"seen": time.time(), "pc": pc, "server": server, "state": state, "end": time.time() + left, "v": version}
    order = _order(kid)
    label = kcfg.get('label') or kid
    if state == "maint" and order and order["do"] == "maintenance":
        _orders.pop(kid, None)                # it's in Maintenance Mode: that order is done
        order = None
    if state != before and state == "maint":
        log_activity("kiosk_pc", "arena", f"{label} is in Maintenance Mode (watchdog paused, Windows desktop open)")
    elif before == "maint" and state not in ("maint", "going", "uninstalled"):
        log_activity("kiosk_pc", "arena", f"{label}: watchdog started again (Maintenance Mode over)")
        kiosk_admin_note(kid, "maint_off", "Watchdog started again (Maintenance Mode over)", who="Kiosk PC")
    if state != before and state == "uninstalled":
        log_activity("kiosk_pc", "arena", f"{label} was uninstalled from {pc or 'its PC'} (it's a normal PC again)")
        kiosk_admin_note(kid, "uninstalled", "Uninstalled the kiosk from this PC (Maintenance Mode)", who="Kiosk PC")
    if state == "going":                      # it is restarting / shutting down this second
        _orders.pop(kid, None)
        _went[kid] = {"do": order["do"] if order else (_went.get(kid) or {}).get("do", "restart"), "at": time.time()}
        order = None
    elif state == "failed" and before == "going":
        log_activity("kiosk_pc", "arena", f"{kcfg.get('label') or kid} would not {_ORDER_WORDS[(_went.pop(kid, None) or {}).get('do', 'restart')][0]}", success=False)
    else:
        _went.pop(kid, None)                  # it's back
        if order and state == "order":
            order["until"] = time.time() + 30
    if state != before and state == "off":
        log_activity("kiosk_power_off", "arena", f"{kcfg.get('label') or kid} turned itself off for the night")
    elif state != before and state == "failed" and before != "going":
        log_activity("kiosk_power_off", "arena", f"{kcfg.get('label') or kid} could not turn itself off", success=False)
    p = clean_power_off(kcfg.get("power_off"))
    if server or not pc:
        p["on"] = False          # never this server
    out = {"success": True, "now": datetime.now().isoformat(timespec="seconds"), "on": p["on"],
           "week": power_week(p), "skip": kcfg.get("power_skip") or "", "busy": kiosk_busy(kid),
           "warn": WARN_SECONDS, "server": server, "label": kcfg.get("label") or kid,
           "order": {"id": order["id"], "do": order["do"], "wait": ORDER_COUNT}
                    if order and pc and not server and version >= (MAINT_VERSION if order["do"] == "maintenance" else ORDER_VERSION)
                    else None}
    out.update(launcher_check_in(cfg, kid, request.args, version, server or not pc))   # the card scanner (kiosk_scanner.py)
    return jsonify(out)


# -- The Restart / Shut down buttons (Settings > Arena > Kiosks) -----------

_ORDER_WORDS = {"restart": ("restart", "Restart"), "shutdown": ("shut down", "Shutdown"), "maintenance": ("pause its watchdog", "Pause watchdog")}


@app.route('/api/arena/kiosk/<kid>/pc', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_kiosk_pc(kid):
    """Restart or shut down a kiosk's PC (or "all" of them), or call it off: {"do": "restart" | "shutdown" | "cancel"}."""
    cfg = load_arena_config()
    do = (request.get_json(silent=True) or {}).get("do")
    if do not in ("restart", "shutdown", "cancel"):
        return jsonify({"success": False, "error": "Unknown action"}), 400
    every = kid == "all"
    if not every:
        kid = _arena_normalize_kid(kid)
        if kid not in cfg.get("kiosks", {}):
            return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    sent, problems = [], []
    for k in (list(cfg.get("kiosks", {})) if every else [kid]):
        kcfg = _arena_kiosk_cfg(cfg, k)
        label = kcfg.get("label") or k
        if every and kcfg.get("demo"):
            continue
        if do == "cancel":
            if _orders.pop(k, None):
                sent.append(label)
                log_activity("kiosk_pc", "arena", f"{label}: restart / shutdown called off")
            continue
        why = why_no_order(k)
        if why:
            problems.append(f"{label} {why}")
            continue
        _orders[k] = {"id": secrets.token_hex(6), "do": do, "until": time.time() + ORDER_SECONDS}
        sent.append(label)
        log_activity("kiosk_pc", "arena", f"{_ORDER_WORDS[do][1]} sent to {label}")
        kiosk_admin_note(k, "pc_" + do, ("Restarted" if do == "restart" else "Shut down") + " the kiosk PC from Nova Settings")
    if not sent:
        return jsonify({"success": False, "error": "It's too late to call it off." if do == "cancel"
                        else "None of the kiosk PCs can be reached right now." if every else problems[0]}), 409
    return jsonify({"success": True, "sent": sent, "problems": problems})


@app.route('/api/arena/kiosk/<kid>/power/skip', methods=['POST'])
def api_arena_kiosk_power_skip(kid):
    """Keep a kiosk on tonight only (or undo that). Staff session OR the kiosk passcode."""
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    if not (_is_full_access_user() or has_perm('arena.manage')):
        denied = _arena_pin_attempt(cfg, data.get("pin", ""))
        if denied:
            return denied
    kid = _arena_normalize_kid(kid)
    if kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    t = next_power_off(clean_power_off(_arena_kiosk_cfg(cfg, kid).get("power_off")))
    if not t:
        return jsonify({"success": False, "error": "This kiosk isn't set to turn off."}), 400
    keep_on = bool(data.get("value", True))
    cfg["kiosks"][kid]["power_skip"] = t.date().isoformat() if keep_on else ""
    save_arena_config(cfg)
    label = _arena_kiosk_cfg(cfg, kid).get("label") or kid
    kiosk_admin_note(kid, "keep_on" if keep_on else "keep_on_off", "Kept this kiosk on tonight" if keep_on else "Let this kiosk turn off at its usual time")
    log_activity("kiosk_power_skip", "arena", f"{label}: {'staying on' if keep_on else 'turning off as usual'} {t.strftime('%A')} ({_fmt_hhmm(t.strftime('%H:%M'))} shutdown{' skipped' if keep_on else ''})")
    return jsonify({"success": True, "power": kiosk_power_public(cfg, kid)})
