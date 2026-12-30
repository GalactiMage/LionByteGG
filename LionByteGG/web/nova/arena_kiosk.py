"""Arena kiosk config, hours and sign-in records.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta, timezone
from flask import jsonify, request
import copy
import hashlib
import hmac
import os
import secrets
import threading
import time

import arena_db

from .core import (
    app, DATA_DIR, has_perm, _is_full_access_user, load_json_file, log_activity, logger, save_json_file,
    SERVER_BOOT_ID,
)
from .pages import _login_client_ip, _login_lock_status, _login_register_failure, _login_register_success


# ============ Arena Staff — iPad Kiosk Sign-in System ============

ARENA_SIGNINS_FILE = os.path.join(DATA_DIR, "arena_signins.json")
ARENA_CONFIG_FILE = os.path.join(DATA_DIR, "arena_kiosk_config.json")
ARENA_STATE_FILE = os.path.join(DATA_DIR, "arena_kiosk_state.json")
# The LionByteGG bot reads this file for its Discord status. It is kept in sync with the
# kiosk hours (day_hours) both ways: saving either one updates the other.
ARENA_HOURS_FILE = os.path.join(DATA_DIR, "arena_hours.json")
_HOURS_DAY_KEYS = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]   # JS order 0..6

# Per-kiosk defaults. closed_days uses JS weekday convention (0=Sun … 6=Sat).
# "type": "pc" = GGLeap PC-picker flow (arena_kiosk1.html); "console" = simple visiting/play flow (arena_kiosk2.html).
DEFAULT_ARENA_KIOSKS = {
    "kiosk-1": {"label": "Kiosk 1", "room": "Main Room (PCs)", "enabled": True, "bypass": False, "type": "pc"},
    "kiosk-2": {"label": "Kiosk 2", "room": "Console Room", "enabled": True, "bypass": False, "type": "console"},
    "kiosk-demo": {"label": "Demo Kiosk", "room": "Testing (PCs)", "enabled": True, "bypass": False,
                    "type": "pc", "admin_only": True, "demo": True},
}

DEFAULT_ARENA_CONFIG = {
    "open": True,
    "arena_name": "PNW Esports Arena",
    "welcome_title": "Welcome to the Esports Arena",
    "welcome_sub": "Sign in below before entering.",
    "rules_text": "I agree to follow all Arena Rules and Regulations.",
    "email_domains": ["purdue.edu", "pnw.edu"],
    "require_email": True,
    "staff_passcode": "1234",
    "max_attempts": 5,
    "open_hour": 9,
    "close_hour": 17,
    "closed_days": [6],
    "closing_soon_minutes": 15,
    "pc_lock_enabled": False,
    "pc_hold_minutes": 10,
    "pc_manager_refresh_open": 8,
    "pc_manager_refresh_closed": 45,
    "ggleap_paused": False,
    "varsity_checkin": False,
    "disabled_machines": [],
    "signin_guard": {
        "enabled": True,
        "cooldown_minutes": 0,
        "max_per_day": 0,
        "max_active_pc": 1,
        "name_match": True,
        "autofill": True,            # kiosk "Is this you?" email autofill from the full name
        "ban_message": "Please see the front desk to check in.",
    },
    "wellness": {
        "enabled": False,
        "varsity_hours": 4,
        "jv_hours": 3,
        "general_hours": 2,
        "grace_minutes": 15,
        "pushback_minutes": 30,
        "hold_minutes": 10,
        "away_hold_minutes": 30,     # "Student is not at the machine" hold
        "upcoming_minutes": 30,      # Wellness tab: show checks coming up in the next N minutes
        "refusals_before_ban": 3,
        "history_days": 1,
        "lock_message": "Your Wellness Check is Due. Please see the Student Worker on Duty.",
    },
    "profile_history_days": 0,
    "disclaimers_enabled": True,
    "disclaimers": [],
    "signage": {
        "template": "default",
        "fx_sounds": True,
        "fx_volume": 35,
        "burn_in": True,        # burn-in protection: the picture moves 1 px every 45 s
        "fx_quality": "auto",   # holiday effects: auto | high | lite | off
        "ticker": "Welcome Students & Staff to the PNW Esports Arena · Use the Kiosk at the front door to check in · Hail Purdue!",
        "sponsors": ["ASUS", "LOGITECH G", "HYPERX", "DELL", "MAXNOMIC", "RAZER", "GRAVITY GAMING"],
        "radio_video": "4xDzrJKXOOY",
        "radio_label": "Synthwave Lofi",
        "radio_volume": 70,
        "brand": {"uni": "Purdue Northwest", "name": "Esports Arena", "logo": ""},
        "theme": {"accent": "#CEB888", "bg": "#000000", "card": "#0F0F0F"},
        "show": {"stat_available": True, "stat_in_use": True, "stat_reserved": True, "stat_consoles": True,
                 "stat_offline": True, "stat_total": True, "clock": True, "hours": True, "weather": True,
                 "radio": True, "events": True, "leaderboard": True, "qr": True, "sponsors": True, "ticker": True},
        # Takes turns with Upcoming Events on the TVs. names: first_initial ("Alex R.") | first ("Alex")
        "leaderboard": {"visits": True, "sessions": True, "games": True, "period": "semester", "names": "first_initial",
                        "size": 9, "seconds": 18, "events_seconds": 20},
        # QR codes that take turns with the Weather card. The Discord one shows once its invite link is filled in.
        "qr": {"booking": True, "discord": True, "discord_url": "", "seconds": 15, "weather_seconds": 25},
        # Screens that take turns with the Arena Hours card: closing countdown and how to check in.
        "hours_extra": {"countdown": True, "steps": True, "hours_seconds": 25, "countdown_seconds": 14, "steps_seconds": 16},
        "labels": {"hours": "Arena Hours", "weather": "Weather · Hammond, IN", "radio": "Arena Radio",
                   "events": "Upcoming Events", "sponsors": "Proud Sponsors", "ticker": "PNW Esports News",
                   "powered": "Lionbyte Services"},
        "slide_seconds": 10,
        "slide_dim": 40,
        "ticker_speed": 60,
        "ticker_announcement": True,
        "ticker_events": True,
        "events_max": 6,
        "events_mode": "scroll",
        "events_scroll_speed": 30,
        "weather_lat": 41.5834,
        "weather_lon": -87.5,
        "overlays": {"auto": True, "closed_minutes": 15, "warn_seconds": 60,
                     "closing30_title": "ARENA CLOSING IN 30 MINUTES",
                     "closing_title": "ARENA CLOSING IN 15 MINUTES",
                     "closing_sub": "Please save your games and begin wrapping up your session.",
                     "closed_title": "ARENA CLOSED",
                     "closed_sub": "Thank you for visiting! Have a great {day}."},
        "slides": [
            {"bg": "https://images.unsplash.com/photo-1542751371-adc38448a05e?w=1920&q=80",
             "tag": "PURDUE NORTHWEST ESPORTS", "h": "Welcome to the<br><em>PNW Esports Arena</em>",
             "p": "Please check in at the kiosk at the front door using your student or staff ID to begin your session."},
            {"bg": "https://images.unsplash.com/photo-1593642632559-0c6d3fc62b89?w=1920&q=80",
             "tag": "COMMUNITY", "h": "Join the <em>Discord</em>",
             "p": "Scan the QR code at the desk to find groups, enter giveaways, and stay updated on arena news."},
        ],
    },
    "day_hours": [
        {"open": True,  "start": "09:00", "end": "17:00"},   # Sun (0)
        {"open": True,  "start": "09:00", "end": "17:00"},   # Mon (1)
        {"open": True,  "start": "09:00", "end": "17:00"},   # Tue (2)
        {"open": True,  "start": "09:00", "end": "17:00"},   # Wed (3)
        {"open": True,  "start": "09:00", "end": "17:00"},   # Thu (4)
        {"open": True,  "start": "09:00", "end": "17:00"},   # Fri (5)
        {"open": False, "start": "09:00", "end": "17:00"},   # Sat (6)
    ],
    "announcement": {"enabled": False, "text": "", "color": "#CFB991", "scroll": True},
    "kiosks": DEFAULT_ARENA_KIOSKS,
}


def load_arena_config():
    """Load kiosk config deep-merged over defaults so new keys always exist."""
    cfg = load_json_file(ARENA_CONFIG_FILE, {}) or {}
    merged = copy.deepcopy(DEFAULT_ARENA_CONFIG)
    for k, v in cfg.items():
        if k == "kiosks" and isinstance(v, dict):
            for kid, kv in v.items():
                base = dict(merged["kiosks"].get(kid, {"label": kid, "room": "", "enabled": True, "bypass": False}))
                base.update(kv or {})
                merged["kiosks"][kid] = base
        else:
            merged[k] = v
    merged["day_hours"] = _arena_build_day_hours(merged, had_day_hours=("day_hours" in cfg))
    return merged


def save_arena_config(cfg):
    # Watch/ban list lives in the encrypted DB, never in this JSON.
    cfg.pop("watchlist", None)
    save_json_file(ARENA_CONFIG_FILE, cfg)
    sync_discord_hours(cfg.get("day_hours"))


# ---- Kiosk hours <-> LionByteGG Discord status hours (one schedule) ----

def discord_hours_from_day_hours(day_hours):
    """Kiosk day_hours (Sun..Sat list) -> the bot's {monday: {open, close, closed}} format."""
    out = {}
    for i in (1, 2, 3, 4, 5, 6, 0):                       # Monday first, like the bot file
        e = day_hours[i] if isinstance(day_hours, list) and i < len(day_hours) and isinstance(day_hours[i], dict) else {}
        out[_HOURS_DAY_KEYS[i]] = {"open": _norm_hhmm(e.get("start"), "09:00"), "close": _norm_hhmm(e.get("end"), "17:00"),
                                   "closed": not bool(e.get("open", True))}
    return out


def day_hours_from_discord_hours(hours, fallback=None):
    """The bot's {monday: {open, close, closed}} -> kiosk day_hours (Sun..Sat list).
    Missing days keep their current kiosk value."""
    base = fallback if isinstance(fallback, list) and len(fallback) == ARENA_DAY_COUNT else [{"open": True, "start": "09:00", "end": "17:00"}] * ARENA_DAY_COUNT
    out = []
    for i, key in enumerate(_HOURS_DAY_KEYS):
        e = (hours or {}).get(key)
        if isinstance(e, dict):
            out.append({"open": not bool(e.get("closed", False)), "start": _norm_hhmm(e.get("open"), "09:00"),
                        "end": _norm_hhmm(e.get("close"), "17:00")})
        else:
            out.append(dict(base[i]))
    return out


def clean_discord_hours(data, current=None):
    """Validate hours posted from the LionByteGG settings. Returns (hours, error)."""
    if not isinstance(data, dict):
        return None, "Send the hours as an object of days."
    cur = current if isinstance(current, dict) else {}
    out = {}
    for key in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"):
        e = data.get(key, cur.get(key))
        if not isinstance(e, dict):
            e = {"open": "09:00", "close": "17:00", "closed": True}
        o, c = _norm_hhmm(e.get("open"), ""), _norm_hhmm(e.get("close"), "")
        closed = bool(e.get("closed", False))
        if not o or not c:
            return None, f"{key.title()}: enter both an opening and a closing time."
        if not closed and _parse_hhmm(c, 0) <= _parse_hhmm(o, 0):
            return None, f"{key.title()}: closing time has to be after opening time."
        out[key] = {"open": o, "close": c, "closed": closed}
    return out, None


def sync_discord_hours(day_hours):
    """Write the kiosk hours to the bot's Discord-status file if they differ. Never raises."""
    try:
        if not (isinstance(day_hours, list) and len(day_hours) == ARENA_DAY_COUNT):
            return False
        want = discord_hours_from_day_hours(day_hours)
        if (load_json_file(ARENA_HOURS_FILE, {}) or {}) == want:
            return False
        save_json_file(ARENA_HOURS_FILE, want)
        return True
    except Exception as e:
        logger.warning(f"[HOURS] could not sync the Discord status hours: {e}")
        return False


def load_arena_signins():
    # Backed by the encrypted SQLite store (arena_db); returns decrypted records.
    return arena_db.get_all()


def save_arena_signins(records):
    # Used by the retention prune path; per-sign-in writes use arena_db.add_signin().
    arena_db.replace_all(records)


def load_arena_state():
    """Kiosk runtime state (heartbeat last-seen), separate from settings."""
    return load_json_file(ARENA_STATE_FILE, {}) or {}


def save_arena_state(state):
    save_json_file(ARENA_STATE_FILE, state)


def _arena_kiosk_online(state, kid):
    """A kiosk counts as online if it polled within the last 40 seconds."""
    ls = (state.get(kid) or {}).get("last_seen")
    if not ls:
        return False, None
    try:
        t = datetime.fromisoformat(ls)
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - t).total_seconds() < 40, ls
    except Exception:
        return False, ls


def _arena_kiosk_cfg(cfg, kid):
    """Return a per-kiosk config dict (merged with defaults for that kiosk)."""
    kiosks = cfg.get("kiosks") or {}
    merged = dict(DEFAULT_ARENA_KIOSKS.get(kid, {"label": kid, "room": "", "enabled": True, "bypass": False, "type": "console"}))
    merged.update(kiosks.get(kid) or {})
    return merged


def _arena_kiosk_list(cfg):
    """All kiosks with their merged config, in order — for management UIs."""
    return [{"id": kid, **_arena_kiosk_cfg(cfg, kid)} for kid in (cfg.get("kiosks") or {})]


def _arena_kiosk_launch_key(cfg, kid):
    """The secret baked into that kiosk's launcher .bat. Generated once and
    persisted the first time it's needed (new kiosk, or one created before this
    protection existed) so it never changes under an already-deployed device."""
    kcfg = cfg.get("kiosks", {}).get(kid) or {}
    key = kcfg.get("launch_key")
    if key:
        return key
    key = secrets.token_urlsafe(24)
    cfg.setdefault("kiosks", {}).setdefault(kid, {})["launch_key"] = key
    save_arena_config(cfg)
    return key


def _arena_kiosk_auth_cookie_name(kid):
    return f"kiosk_auth_{kid}"


def _arena_kiosk_auth_cookie_value(kid, launch_key):
    """HMAC of (kid, launch_key) using the app's own secret key — so the cookie
    can't be forged without knowing both the server secret and the per-kiosk
    launch key, but doesn't need to store anything server-side to verify it."""
    msg = f"{kid}:{launch_key}".encode("utf-8")
    return hmac.new(app.secret_key.encode("utf-8") if isinstance(app.secret_key, str) else app.secret_key,
                     msg, hashlib.sha256).hexdigest()


def _arena_kiosk_request_authorized(cfg, kid):
    """True if this request is allowed to see the real kiosk page: either it's a
    staff session with real access (so the admin "Open"/preview link keeps
    working), or it carries the correct one-time launch key / a previously
    -issued cookie proving it was launched from the real .bat launcher."""
    if _is_full_access_user() or has_perm('arena.manage'):
        return True
    launch_key = _arena_kiosk_launch_key(cfg, kid)
    provided = request.args.get('k')
    if provided and secrets.compare_digest(provided, launch_key):
        return True
    cookie = request.cookies.get(_arena_kiosk_auth_cookie_name(kid))
    if cookie and secrets.compare_digest(cookie, _arena_kiosk_auth_cookie_value(kid, launch_key)):
        return True
    return False


ARENA_DAY_COUNT = 7


def _norm_hhmm(value, default="09:00"):
    """Coerce any value to a clean 'HH:MM' 24-hour string."""
    try:
        parts = str(value).split(":")
        h = max(0, min(23, int(parts[0])))
        m = max(0, min(59, int(parts[1]) if len(parts) > 1 else 0))
        return f"{h:02d}:{m:02d}"
    except (ValueError, TypeError, IndexError):
        return default


def _parse_hhmm(value, default=0.0):
    """'HH:MM' -> float hours (e.g. '09:30' -> 9.5)."""
    try:
        parts = str(value).split(":")
        return max(0.0, min(24.0, int(parts[0]) + (int(parts[1]) if len(parts) > 1 else 0) / 60.0))
    except (ValueError, TypeError, IndexError):
        return default


def _fmt_hhmm(value):
    """'HH:MM' (or a numeric hour) -> a friendly '9:30 AM'."""
    if isinstance(value, (int, float)):
        h = int(value)
        m = int(round((value - h) * 60))
    else:
        try:
            parts = str(value).split(":")
            h = int(parts[0])
            m = int(parts[1]) if len(parts) > 1 else 0
        except (ValueError, TypeError, IndexError):
            h, m = 9, 0
    ap = "AM" if (h % 24) < 12 else "PM"
    return f"{(h % 12) or 12}:{m:02d} {ap}"


def _arena_build_day_hours(cfg, had_day_hours):
    """Return a normalized 7-entry day_hours list (JS weekday 0=Sun..6=Sat).
    Migrates from legacy open_hour/close_hour/closed_days when no per-day data."""
    src = cfg.get("day_hours") if had_day_hours else None
    closed = set(cfg.get("closed_days") or [])
    oh, ch = cfg.get("open_hour", 9), cfg.get("close_hour", 17)
    out = []
    for i in range(ARENA_DAY_COUNT):
        if isinstance(src, list) and i < len(src) and isinstance(src[i], dict):
            e = src[i]
            out.append({
                "open": bool(e.get("open", True)),
                "start": _norm_hhmm(e.get("start"), "09:00"),
                "end": _norm_hhmm(e.get("end"), "17:00"),
            })
        else:
            out.append({
                "open": i not in closed,
                "start": _norm_hhmm(f"{int(oh):02d}:00", "09:00"),
                "end": _norm_hhmm(f"{int(ch):02d}:00", "17:00"),
            })
    return out


def _arena_today_entry(cfg, now=None):
    """Return (today's day_hours entry, js_weekday)."""
    now = now or datetime.now()
    js_day = (now.weekday() + 1) % 7  # Python Mon=0..Sun=6 -> JS Sun=0..Sat=6
    hours = cfg.get("day_hours")
    if not (isinstance(hours, list) and len(hours) == ARENA_DAY_COUNT):
        hours = _arena_build_day_hours(cfg, had_day_hours=False)
    return hours[js_day], js_day


def _arena_is_open_now(cfg, kcfg=None):
    """Server-authoritative open state. A kiosk with bypass ON is forced open
    regardless of the master switch or the per-day schedule."""
    if kcfg and kcfg.get("bypass"):
        return True
    if not cfg.get("open", True):
        return False
    now = datetime.now()
    entry, _ = _arena_today_entry(cfg, now)
    if not entry.get("open", True):
        return False
    h = now.hour + now.minute / 60.0
    return _parse_hhmm(entry.get("start"), 0.0) <= h < _parse_hhmm(entry.get("end"), 24.0)


def _arena_closing_soon(cfg, kcfg=None, now=None):
    """True if the arena is open but within `closing_soon_minutes` of today's close.
    Used to restrict the kiosk to 'visiting' sign-ins as closing approaches."""
    if not _arena_is_open_now(cfg, kcfg):
        return False
    try:
        mins = int(cfg.get("closing_soon_minutes", 15) or 0)
    except (ValueError, TypeError):
        mins = 15
    if mins <= 0:
        return False
    now = now or datetime.now()
    entry, _ = _arena_today_entry(cfg, now)
    if not entry.get("open", True):
        return False
    end_h = _parse_hhmm(entry.get("end"), 24.0)
    now_h = now.hour + now.minute / 60.0
    return (end_h - now_h) <= (mins / 60.0)


def _arena_fmt_hour(h):
    h = int(h) % 24
    ap = "AM" if h < 12 else "PM"
    d = h % 12 or 12
    return f"{d}:00 {ap}"


def _arena_hours_label(cfg):
    entry, _ = _arena_today_entry(cfg)
    if not entry.get("open", True):
        return "Closed today"
    return f"{_fmt_hhmm(entry.get('start'))} – {_fmt_hhmm(entry.get('end'))}"


def _arena_closed_message(cfg):
    now = datetime.now()
    entry, _ = _arena_today_entry(cfg, now)
    if not entry.get("open", True):
        return "The arena is closed today."
    h = now.hour + now.minute / 60.0
    if h < _parse_hhmm(entry.get("start"), 0.0):
        return f"The arena opens at {_fmt_hhmm(entry.get('start'))}."
    return f"Today's hours: {_fmt_hhmm(entry.get('start'))} – {_fmt_hhmm(entry.get('end'))}."


def _arena_hours_summary(cfg):
    """Compact weekly schedule, grouping consecutive days with identical hours,
    e.g. 'Mon–Fri 9:00 AM – 5:00 PM · Sat–Sun Closed'."""
    days = cfg.get("day_hours")
    if not (isinstance(days, list) and len(days) == ARENA_DAY_COUNT):
        days = _arena_build_day_hours(cfg, had_day_hours=False)
    names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]

    def label(e):
        if not e.get("open", True):
            return "Closed"
        return f"{_fmt_hhmm(e.get('start'))} – {_fmt_hhmm(e.get('end'))}"

    groups = []
    for i, e in enumerate(days):
        lbl = label(e)
        if groups and groups[-1][2] == lbl:
            groups[-1][1] = i
        else:
            groups.append([i, i, lbl])
    parts = []
    for a, b, lbl in groups:
        d = names[a] if a == b else f"{names[a]}\u2013{names[b]}"
        parts.append(f"{d} {lbl}")
    return " \u00b7 ".join(parts)


def _arena_schedule(cfg):
    """Full weekly schedule for the kiosk closed screen: one entry per day,
    today flagged, hours formatted or 'Closed'."""
    days = cfg.get("day_hours")
    if not (isinstance(days, list) and len(days) == ARENA_DAY_COUNT):
        days = _arena_build_day_hours(cfg, had_day_hours=False)
    names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    today = (datetime.now().weekday() + 1) % 7
    out = []
    for i, e in enumerate(days):
        is_open = bool(e.get("open", True))
        hours = f"{_fmt_hhmm(e.get('start'))} \u2013 {_fmt_hhmm(e.get('end'))}" if is_open else "Closed"
        out.append({"day": names[i], "hours": hours, "open": is_open, "today": i == today})
    return out


def _valid_hex_color(c):
    return isinstance(c, str) and len(c) == 7 and c[0] == "#" and all(ch in "0123456789abcdefABCDEF" for ch in c[1:])


def _arena_announcement(cfg):
    """Normalized announcement banner config exposed to kiosks."""
    a = cfg.get("announcement") or {}
    color = a.get("color", "#CFB991")
    if not _valid_hex_color(color):
        color = "#CFB991"
    color2 = a.get("color2", "#4C6EDC")
    if not _valid_hex_color(color2):
        color2 = "#4C6EDC"
    mode = a.get("mode", "solid")
    if mode not in ("solid", "gradient", "cycle"):
        mode = "solid"
    size = a.get("size", "normal")
    if size not in ("normal", "large"):
        size = "normal"
    try:
        speed = int(a.get("speed", 5))
    except (TypeError, ValueError):
        speed = 5
    speed = max(1, min(10, speed))
    return {
        "enabled": bool(a.get("enabled")),
        "text": _clean_str(a.get("text", ""), 200),
        "color": color,
        "color2": color2,
        "mode": mode,
        "scroll": a.get("scroll", True) is not False,
        "speed": speed,
        "size": size,
        "pulse": bool(a.get("pulse")),
        "uppercase": a.get("uppercase", True) is not False,
    }


def _arena_kiosk_public(cfg, kid):
    """Public config a kiosk needs to render — never includes the passcode."""
    kcfg = _arena_kiosk_cfg(cfg, kid)
    return {
        "kiosk_id": kid,
        "label": kcfg.get("label"),
        "room": kcfg.get("room"),
        "type": kcfg.get("type", "console"),
        "enabled": kcfg.get("enabled", True),
        "bypass": kcfg.get("bypass", False),
        "arena_name": cfg.get("arena_name"),
        "welcome_title": cfg.get("welcome_title"),
        "welcome_sub": cfg.get("welcome_sub"),
        "rules_text": cfg.get("rules_text"),
        "email_domains": cfg.get("email_domains", []),
        "require_email": cfg.get("require_email", True),
        "max_attempts": cfg.get("max_attempts", 5),
        "open": _arena_is_open_now(cfg, kcfg),
        "closing_soon": _arena_closing_soon(cfg, kcfg),
        "closing_soon_minutes": int(cfg.get("closing_soon_minutes", 15) or 0),
        "closed_message": _arena_closed_message(cfg),
        "hours_label": _arena_hours_label(cfg),
        "hours_summary": _arena_hours_summary(cfg),
        "schedule": _arena_schedule(cfg),
        "announcement": _arena_announcement(cfg),
        "reload_token": kcfg.get("reload_token", 0),
        "unlock_token": kcfg.get("unlock_token", 0),
        "boot_id": SERVER_BOOT_ID,
        "varsity_checkin": bool(cfg.get("varsity_checkin", False)),
        "card_scan": kcfg.get("card_scan", True) is not False,   # Pride Card reader (on unless turned off)
        "staff_cards": _staff_cards_any(),                          # hide the staff button once cards exist
        "demo": bool(kcfg.get("demo", False)),
        "admin_only": bool(kcfg.get("admin_only", False)),
    }


def _clean_str(value, max_len=120):
    """Trim and length-limit a user-provided string."""
    if not isinstance(value, str):
        value = "" if value is None else str(value)
    return value.strip()[:max_len]


def _arena_disclaimers_for_kiosk(cfg, kid, tier=None):
    """Enabled disclaimers configured to show at this kiosk, in creation order.
    `tier` is 'varsity'/'jv' for a Team Check-In sign-in, or None for a regular
    visiting/PC sign-in — regular sign-ins are unaffected by the show_varsity/
    show_jv toggles, which only gate Team Check-In."""
    if not cfg.get("disclaimers_enabled", True):
        return []
    out = []
    for d in cfg.get("disclaimers") or []:
        if not d.get("enabled", True):
            continue
        if tier == "varsity" and not d.get("show_varsity", True):
            continue
        if tier == "jv" and not d.get("show_jv", True):
            continue
        kiosks = d.get("kiosks") or ["all"]
        if "all" not in kiosks and kid not in kiosks:
            continue
        out.append(d)
    return out


# -- Staff cards ------------------------------------------------------------------------
# A printed staff card (39-digit barcode, see staff_cards.py) scanned at a kiosk opens its
# staff menu. The scan earns a short-lived "card:<token>" pass that the kiosk uses in place
# of the passcode for the admin actions, until the menu closes or 15 idle minutes pass.
STAFF_PASS_TTL_S = 15 * 60
_staff_passes = {}          # token -> {"kid", "label", "card", "exp"}
_staff_pass_lock = threading.Lock()


def _staff_cards_any():
    try:
        import staff_cards
        return staff_cards.any_active()
    except Exception:
        return False


def _staff_pass_new(kid, label, card_id=""):
    now = time.monotonic()
    tok = secrets.token_urlsafe(24)
    with _staff_pass_lock:
        for t in [t for t, p in _staff_passes.items() if p["exp"] < now]:
            _staff_passes.pop(t, None)
        _staff_passes[tok] = {"kid": kid, "label": label, "card": card_id, "exp": now + STAFF_PASS_TTL_S}
    return "card:" + tok


def staff_card_passes_end(card_id):
    """A card was switched off, deleted or printed again: any kiosk staff menu it opened
    loses its pass now (the next admin action asks again)."""
    with _staff_pass_lock:
        for t in [t for t, p in _staff_passes.items() if p.get("card") == card_id]:
            _staff_passes.pop(t, None)


def _staff_pass_check(entered):
    """The pass behind "card:<token>" (sliding expiry), or None."""
    tok = str(entered or "")[5:69]
    now = time.monotonic()
    with _staff_pass_lock:
        p = _staff_passes.get(tok)
        if not p or p["exp"] < now:
            _staff_passes.pop(tok, None)
            return None
        p["exp"] = now + STAFF_PASS_TTL_S
        return dict(p)


def _staff_pass_end(entered):
    with _staff_pass_lock:
        _staff_passes.pop(str(entered or "")[5:69], None)


def _arena_pin_attempt(cfg, entered):
    """Check a kiosk staff PIN with brute-force protection.

    The PIN is short (4 digits = 10,000 combinations), so wrong guesses lock that
    device out with the same escalating cooldown as the staff login (5 tries, then
    60s, 120s, ... up to 15 min). Returns None when the PIN is correct, otherwise a
    ready-to-return (json, status) error response."""
    if str(entered or "").startswith("card:"):          # a staff card's pass
        p = _staff_pass_check(entered)
        if p:
            try:
                from flask import g
                g.staff_card_label = p["label"]
            except Exception:
                pass
            return None
        return jsonify({"success": False, "reason": "pass_expired",
                        "error": "The staff menu timed out. Scan your staff card again."}), 403
    key = "pin:" + _login_client_ip()
    wait = _login_lock_status(key)
    if wait:
        return jsonify({"success": False, "error": f"Too many wrong passcodes. Try again in {wait} seconds.",
                        "lock_seconds": wait}), 429
    if _arena_check_passcode(cfg, entered):
        _login_register_success(key)
        return None
    left, lock = _login_register_failure(key)
    log_activity("arena_pin_failed", "arena",
                 f"Wrong kiosk staff passcode from {key[4:]}" + (f" - locked out for {lock}s" if lock else ""),
                 success=False)
    if lock:
        return jsonify({"success": False, "error": f"Too many wrong passcodes. Try again in {lock} seconds.",
                        "lock_seconds": lock}), 429
    return jsonify({"success": False, "error": "Incorrect passcode", "attempts_left": left}), 403


@app.route('/api/arena/kiosk/<kid>/staff-card', methods=['POST'])
def api_arena_kiosk_staff_card(kid):
    """Kiosk: a staff card was scanned. Real kiosk devices only; wrong cards count toward
    the same escalating lockout as wrong passcodes."""
    import staff_cards
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    if not _arena_kiosk_request_authorized(cfg, kid):
        return jsonify({"success": False, "error": "This kiosk wasn't started the proper way."}), 403
    key = "staffcard:" + _login_client_ip()
    wait = _login_lock_status(key)
    if wait:
        return jsonify({"success": False, "error": f"Too many unknown cards. Try again in {wait} seconds.",
                        "lock_seconds": wait}), 429
    label = _arena_kiosk_cfg(cfg, kid).get("label") or kid
    card = staff_cards.verify((request.get_json(silent=True) or {}).get("code"), label)
    if not card:
        _left, lock = _login_register_failure(key)
        log_activity("arena_staff_card_failed", "arena",
                     f"Unknown or revoked staff card scanned at {label}" + (f" - locked out for {lock}s" if lock else ""),
                     success=False)
        return jsonify({"success": False, "error": "That staff card isn't active. Ask a director for a new one."}), 403
    _login_register_success(key)
    tok = _staff_pass_new(kid, card["label"], card["id"])
    return jsonify({"success": True, "pass": tok, "label": card["label"], "ttl": STAFF_PASS_TTL_S})


@app.route('/api/arena/kiosk/<kid>/staff-card/end', methods=['POST'])
def api_arena_kiosk_staff_card_end(kid):
    """Kiosk: the staff menu closed, so its card pass ends now."""
    p = (request.get_json(silent=True) or {}).get("pin", "")
    if str(p).startswith("card:"):
        _staff_pass_end(p)
    return jsonify({"success": True})


def _arena_check_passcode(cfg, entered):
    real = str(cfg.get("staff_passcode", "") or "")
    entered = _clean_str(entered, 12)
    return bool(real) and secrets.compare_digest(entered, real)


# Arena entry logs are kept permanently (0 = never auto-delete). They used to be
# pruned at 30 days, which wiped the Activity history — never turn that back on silently.
ARENA_LOG_RETENTION_DAYS = 0


def _arena_parse_dt(s):
    """Parse an entry timestamp to a local-naive datetime (handles old UTC records)."""
    if not s:
        return None
    try:
        t = datetime.fromisoformat(s)
        if t.tzinfo is not None:
            t = t.astimezone().replace(tzinfo=None)
        return t
    except Exception:
        return None


def _arena_prune_signins(records):
    """Drop entry records older than the retention window. Returns (kept, changed).
    With retention 0 (the default) nothing is ever removed."""
    if ARENA_LOG_RETENTION_DAYS <= 0:
        return records, False
    cutoff = datetime.now() - timedelta(days=ARENA_LOG_RETENTION_DAYS)
    kept = []
    changed = False
    for r in records:
        t = _arena_parse_dt(r.get("signed_in_at", ""))
        if t is not None and t < cutoff:
            changed = True
            continue
        kept.append(r)
    return kept, changed


def _arena_today_records(records):
    """Entries whose local date is today (drives the live feed; resets at midnight)."""
    today = datetime.now().strftime("%Y-%m-%d")
    out = []
    for r in records:
        t = _arena_parse_dt(r.get("signed_in_at", ""))
        if t is not None and t.strftime("%Y-%m-%d") == today:
            out.append(r)
    return out


def _arena_live_cutoff(cfg):
    """Datetime after which sign-ins appear on the live feed.
    The later of today's local midnight and the last manual 'clear live feed' time."""
    now = datetime.now()
    cutoff = now.replace(hour=0, minute=0, second=0, microsecond=0)
    cleared = _arena_parse_dt(cfg.get("live_cleared_at", "") or "")
    if cleared and cleared > cutoff:
        cutoff = cleared
    return cutoff


def _arena_live_records(records, cfg):
    """Today's entries that are newer than the last live-feed clear (the current session)."""
    cutoff = _arena_live_cutoff(cfg)
    out = []
    for r in records:
        t = _arena_parse_dt(r.get("signed_in_at", ""))
        if t is not None and t >= cutoff:
            out.append(r)
    return out


def _arena_mark_returning(subset, all_records):
    """Flag each record in `subset` as returning if that email appears in the full
    history on an earlier day (i.e. they've visited before, not just today)."""
    earliest = {}
    for r in all_records:
        em = (r.get("email") or "").strip().lower()
        if not em:
            continue
        day = (r.get("signed_in_at") or "")[:10]
        if not day:
            continue
        if em not in earliest or day < earliest[em]:
            earliest[em] = day
    for r in subset:
        em = (r.get("email") or "").strip().lower()
        if not em:
            continue
        rday = (r.get("signed_in_at") or "")[:10]
        r["returning"] = bool(earliest.get(em) and earliest[em] < rday)
