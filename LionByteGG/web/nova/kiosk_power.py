"""Kiosk shutdown timer: each kiosk PC can turn itself off at a set time.

Part of Nova (see app.py). The kiosk's launcher (launcher/kiosk_watchdog.ps1, running on the
kiosk PC) does the work: it asks Nova for the schedule, keeps its own copy in case Nova is down,
runs the last-minute countdown and shuts Windows down. Nova holds the setting, passes the
countdown on to the kiosk page so students can see it, and lets staff call it off for the night.

A PC that says it is this server is never given a shutdown time."""

from datetime import datetime, timedelta
from flask import jsonify, request
import platform
import secrets
import time

from .core import app, has_perm, _is_full_access_user, log_activity
from .arena_kiosk import (
    _arena_kiosk_cfg, _arena_pin_attempt, _clean_str, _fmt_hhmm, _norm_hhmm, load_arena_config,
    save_arena_config,
)
from .arena_pages import _arena_normalize_kid

WARN_SECONDS = 60            # length of the full-screen countdown
LATE_SECONDS = 30 * 60       # a shutdown missed by more than this (PC asleep) waits for the next day
LIVE_SECONDS = 45            # the launcher checks in every 10 s; quiet for this long = not running
BUSY_SECONDS = 9             # the kiosk page reports every 5 s while a student is using it
_STATES = ("idle", "hold", "count", "off", "skip", "failed")

_launchers = {}              # kiosk id -> {"seen", "pc", "server", "state", "end"}; memory only
_busy_at = {}                # kiosk id -> when its page last said a student was using it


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
    state = state if state in _STATES else "idle"
    try:
        left = max(0.0, min(600.0, float(request.args.get("left", 0))))
    except (ValueError, TypeError):
        left = 0.0
    before = (_launchers.get(kid) or {}).get("state")
    _launchers[kid] = {"seen": time.time(), "pc": pc, "server": server, "state": state, "end": time.time() + left}
    if state != before and state == "off":
        log_activity("kiosk_power_off", "arena", f"{kcfg.get('label') or kid} turned itself off for the night")
    elif state != before and state == "failed":
        log_activity("kiosk_power_off", "arena", f"{kcfg.get('label') or kid} could not turn itself off", success=False)
    p = clean_power_off(kcfg.get("power_off"))
    if server or not pc:
        p["on"] = False          # never this server
    return jsonify({"success": True, "now": datetime.now().isoformat(timespec="seconds"), "on": p["on"],
                    "week": power_week(p), "skip": kcfg.get("power_skip") or "", "busy": kiosk_busy(kid),
                    "warn": WARN_SECONDS, "server": server, "label": kcfg.get("label") or kid})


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
    log_activity("kiosk_power_skip", "arena", f"{label}: {'staying on' if keep_on else 'turning off as usual'} {t.strftime('%A')} ({_fmt_hhmm(t.strftime('%H:%M'))} shutdown{' skipped' if keep_on else ''})")
    return jsonify({"success": True, "power": kiosk_power_public(cfg, kid)})
