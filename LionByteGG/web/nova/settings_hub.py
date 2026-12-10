"""The Settings page backend and settings change history.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime
from flask import abort, g, jsonify, redirect, render_template, request, session
import copy
import json
import os
import sqlite3

from .core import (
    api_auth_required, app, DATA_DIR, has_perm, _is_full_access_user, load_json_file, logger,
    login_required,
)
from .music import MUSIC_BOT_API_URL, _music_http
from .lionshift import load_shift_settings
from .boilercraft import BOILERCRAFT_DEFAULT_CONFIG, load_boilercraft_config
from .bot_control import BOT_ACTIVITY_FILE, DEFAULT_ESPORTS_GAMES, ESPORTS_GAMES_FILE, TEAM_ROLE_SETTINGS_FILE
from .ggleap import load_ggleap_groupsync_settings
from .rosters import load_notification_settings
from .discord_admin import load_watchlist
from .arena_kiosk import DEFAULT_ARENA_CONFIG, load_arena_config
from .bookings import BOOKING_DEFAULTS
from .arena_pages import NOVA_WEBCLOCK_URL
from . import ggleap as _ggleap_module


# ============ Settings Hub ============
# One page (/settings) for every setting across Nova, the arena and all the bots.
# Each section still saves through its own existing API (one source of validation),
# and every save to those APIs - from the hub OR an older page - is diffed and
# written to a change history so staff can see who changed what, and when.

SETTINGS_HISTORY_DB = os.path.join(DATA_DIR, "settings_history.db")
_SH_SECRET_KEYS = {"staff_passcode", "status_token", "games_token", "discord_webhook_url"}
_SH_IGNORE_KEYS = {"updated_at", "updated_by", "added_at", "_seen_count", "watchlist", "created_at"}

LIONSHIFT_SETTINGS_DEFAULTS = {"dm_shift_reminders": True, "dm_late_alerts": True, "reminder_minutes_before": 60,
                               "late_alert_minutes": 10, "dm_new_schedule": True, "allow_shift_trading": True,
                               "clockin_enforce_schedule": True, "clockin_require_link": True, "max_weekly_hours": 20}
MUSIC_SETTINGS_DEFAULTS = {"activityText": "LionBeatsGG \U0001F3B5", "activityType": "listening", "defaultVolume": 100,
                           "maxVolume": 150, "autoDisconnectMinutes": 20, "djRoleId": None}
WATCHLIST_SETTINGS_DEFAULTS = {"alert_on_join": True, "alert_on_message": True, "alert_on_voice_join": True,
                               "alert_on_role_change": False, "alert_channel_id": None, "dm_alerts_to": []}
NOTIFICATION_SETTINGS_DEFAULTS = {"discord_webhook_url": "", "roster_change_notifications": True,
                                  "match_notifications": True, "announcement_notifications": True}
GROUPSYNC_SETTINGS_DEFAULTS = {"enabled": False, "varsity_group_name": "Esports", "default_group_name": "Default"}


def _sh_db():
    conn = sqlite3.connect(SETTINGS_HISTORY_DB, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS settings_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, user TEXT, area TEXT NOT NULL,
        path TEXT NOT NULL, old TEXT, new TEXT, source TEXT)""")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_sh_at ON settings_history(at)")
    return conn


def _sh_flatten(obj, prefix="", out=None):
    """Dict -> {dotted.path: value}. Lists are kept whole (compared as one value)."""
    out = {} if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in _SH_IGNORE_KEYS:
                continue
            p = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict) and v:
                _sh_flatten(v, p, out)
            else:
                out[p] = v
    return out


def _sh_fmt(path, v):
    if path.split(".")[-1] in _SH_SECRET_KEYS:
        return "(hidden)" if v else "(blank)"
    try:
        s = json.dumps(v, ensure_ascii=False, default=str)
    except Exception:
        s = str(v)
    return s if len(s) <= 400 else s[:397] + "..."


def _sh_diff(before, after):
    a, b = _sh_flatten(before or {}), _sh_flatten(after or {})
    changes = []
    for p in sorted(set(a) | set(b)):
        if a.get(p) != b.get(p):
            changes.append((p, _sh_fmt(p, a.get(p)), _sh_fmt(p, b.get(p))))
    return changes


def _sh_record(area, changes, source=""):
    if not changes:
        return 0
    try:
        u = session.get('dashboard_user') or {}
        who = u.get('display_name') or u.get('username') or 'Unknown'
    except Exception:
        who = "System"
    at = datetime.now().isoformat(timespec="seconds")
    try:
        with _sh_db() as conn:
            conn.executemany("INSERT INTO settings_history(at,user,area,path,old,new,source) VALUES(?,?,?,?,?,?,?)",
                             [(at, who, area, p, o, n, source) for p, o, n in changes[:200]])
            conn.execute("DELETE FROM settings_history WHERE id NOT IN (SELECT id FROM settings_history ORDER BY id DESC LIMIT 20000)")
    except Exception as e:
        logger.warning(f"settings history write failed: {e}")
    return len(changes)


def _sh_music_snapshot():
    try:
        r = _music_http.get(f"{MUSIC_BOT_API_URL}/api/settings", timeout=3)
        d = r.json() if r.ok else {}
        return d if isinstance(d, dict) and not d.get("error") else None
    except Exception:
        return None


def _sh_ggleap_keys_snapshot():
    out = {}
    for name, var in (("status_key", "GGLEAP_AUTH_TOKEN"), ("games_key", "GGLEAP_GAMES_AUTH_TOKEN")):
        v = getattr(_ggleap_module, var, "") or ""   # live value (keys can change without a restart)
        out[name] = ("set, ends ..." + v[-4:]) if v else "not set"
    return out


def _sh_watchlist_snapshot():
    try:
        return dict(load_watchlist().get("settings") or {})
    except Exception:
        return {}


def _sh_games_snapshot():
    data = load_json_file(ESPORTS_GAMES_FILE, DEFAULT_ESPORTS_GAMES)
    return {"games": sorted((g["name"] if isinstance(g, dict) else str(g)) for g in data.get("games", []))}


def _sh_arena_snapshot():
    c = copy.deepcopy(load_arena_config())
    c.pop("booking", None)  # tracked by its own endpoint
    c["disclaimers"] = [{k: v for k, v in d.items() if k not in _SH_IGNORE_KEYS} for d in (c.get("disclaimers") or [])]
    return c


# endpoint -> (area label, snapshot function)
_SH_TRACKED = {
    "api_arena_save_config": ("Arena", _sh_arena_snapshot),
    "api_arena_booking_settings": ("Booking", lambda: copy.deepcopy(load_arena_config().get("booking") or {})),
    "api_lionshift_bot_settings_post": ("LionShift", lambda: dict(load_shift_settings())),
    "api_boilercraft_settings_save": ("BoilerCraft", load_boilercraft_config),
    "api_music_settings": ("LionBeats", _sh_music_snapshot),
    "api_arena_hours": ("LionByteGG", lambda: {"discord_hours": load_json_file(os.path.join(DATA_DIR, "arena_hours.json"), {})}),
    "api_team_role_settings": ("LionByteGG", lambda: {"team_roles": load_json_file(TEAM_ROLE_SETTINGS_FILE, {})}),
    "api_esports_games": ("LionByteGG", _sh_games_snapshot),
    "api_settings_ggleap_groupsync": ("Nova", lambda: {"groupsync": load_ggleap_groupsync_settings()}),
    "api_settings_ggleap_keys": ("Nova", lambda: {"ggleap_keys": _sh_ggleap_keys_snapshot()}),
    "api_settings_email": ("Nova", lambda: {"email": __import__("mailer").email_settings()}),
    "api_update_notification_settings": ("LionByteGG", lambda: {"roster_notifications": load_notification_settings()}),
    "api_update_watchlist_settings": ("LionByteGG", lambda: {"watchlist_alerts": _sh_watchlist_snapshot()}),
    "api_bot_activity": ("LionByteGG", lambda: {"bot_activity": (load_json_file(BOT_ACTIVITY_FILE, {}) or {}).get("activity")}),
}


# The dashboard's "bot activity" quick control keeps its own permission.
_SH_ADMIN_EXEMPT = {"api_bot_activity"}
# Settings actions that change config but aren't snapshot-diffed.
_SH_ADMIN_ONLY_EXTRA = {"api_arena_kiosk_add", "api_arena_kiosk_remove", "api_arena_disclaimer_reset_acks", "api_settings_ggleap_keys_test"}


@app.before_request
def _sh_before():
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return
    ep = request.endpoint or ""
    if ep in _SH_ADMIN_ONLY_EXTRA and not _is_full_access_user():
        return jsonify({"success": False, "error": "Only admins can change settings."}), 403
    t = _SH_TRACKED.get(ep)
    if not t:
        return
    if ep not in _SH_ADMIN_EXEMPT and not _is_full_access_user():
        return jsonify({"success": False, "error": "Only admins can change settings."}), 403
    try:
        g._sh_before = (t[0], t[1]())
    except Exception:
        g._sh_before = None


@app.after_request
def _sh_after(resp):
    snap = getattr(g, "_sh_before", None)
    if not snap or resp.status_code >= 400:
        return resp
    area, before = snap
    g._sh_before = None
    try:
        if resp.is_json:
            body = resp.get_json(silent=True)
            if isinstance(body, dict) and (body.get("success") is False or body.get("error")):
                return resp
        after = _SH_TRACKED[request.endpoint][1]()
        if before is None or after is None:
            return resp
        src = (request.headers.get("X-Settings-Source") or "page")[:20]
        _sh_record(area, _sh_diff(before, after), src)
    except Exception as e:
        logger.warning(f"settings history diff failed: {e}")
    return resp


def _hub_perm_flags():
    full = _is_full_access_user()
    hp = lambda p: full or has_perm(p)
    return {
        "full": full,
        "nova": hp("settings.manage"),
        "admin_users": full,
        "arena_view": hp("arena.settings") or hp("page.arena_controls"),
        "arena_edit": hp("arena.settings"),
        "booking_view": hp("arena.booking_settings") or hp("page.arena_bookings"),
        "booking_edit": hp("arena.booking_settings"),
        "signage": hp("arena.signage"),
        "lbg_view": hp("page.settings"),
        "lbg_hours": hp("settings.arena_hours"),
        "lbg_games": hp("settings.games"),
        "lbg_roles": hp("settings.team_roles"),
        "lbg_activity": hp("dashboard.bot_activity"),
        "lbg_notif_view": hp("rosters.notification_settings") or hp("page.settings"),
        "lbg_notif": hp("rosters.notification_settings"),
        "lbg_watch": hp("moderation.watchlist"),
        "bot_restart": hp("dashboard.bot_restart"),
        "bot_stop": hp("dashboard.bot_stop"),
        "music_view": hp("music.settings") or hp("page.music_features"),
        "music_edit": hp("music.settings"),
        "shift_view": hp("page.shift_dashboard") or hp("page.shift_settings"),
        "shift_edit": hp("page.shift_settings"),
        "bc_view": hp("boilercraft.settings"),
        "bc_edit": hp("boilercraft.settings"),
    }


def _hub_can_view():
    """Settings (every bot + Nova) is admins only."""
    try:
        return _is_full_access_user()
    except Exception:
        return False


app.jinja_env.globals['can_view_settings'] = _hub_can_view



@app.route('/settings')
@login_required
def settings():
    if not _hub_can_view():
        abort(403)
    return render_template('settings.html', hub_perms=_hub_perm_flags())


@app.route('/api/settings/hub/meta')
@api_auth_required
def api_settings_hub_meta():
    from .console import _console_heartbeats, _console_services
    if not _hub_can_view():
        return jsonify({"success": False, "error": "Permission denied"}), 403
    arena_def = copy.deepcopy(DEFAULT_ARENA_CONFIG)
    for k in ("kiosks", "disclaimers", "booking", "disabled_machines", "ggleap_paused"):
        arena_def.pop(k, None)
    try:
        services = [{"id": s["id"], "name": s["name"], "running": bool(s.get("running"))} for s in _console_services()]
    except Exception:
        services = []
    try:
        beat = _console_heartbeats().get("bot", {})
    except Exception:
        beat = {}
    return jsonify({
        "success": True,
        "defaults": {
            "arena": arena_def, "booking": copy.deepcopy(BOOKING_DEFAULTS), "lionshift": LIONSHIFT_SETTINGS_DEFAULTS,
            "boilercraft": copy.deepcopy(BOILERCRAFT_DEFAULT_CONFIG), "music": MUSIC_SETTINGS_DEFAULTS,
            "notif": NOTIFICATION_SETTINGS_DEFAULTS, "watch": WATCHLIST_SETTINGS_DEFAULTS, "groupsync": GROUPSYNC_SETTINGS_DEFAULTS,
        },
        "services": services, "bot_heartbeat_age": beat.get("age_s"),
        "perms": _hub_perm_flags(), "webclock_url": NOVA_WEBCLOCK_URL,
    })


@app.route('/api/settings/hub/history')
@api_auth_required
def api_settings_hub_history():
    if not _hub_can_view():
        return jsonify({"success": False, "error": "Permission denied"}), 403
    area = (request.args.get("area") or "").strip()
    q = (request.args.get("q") or "").strip().lower()
    try:
        limit = max(1, min(2000, int(request.args.get("limit", 300))))
    except ValueError:
        limit = 300
    sql, args = "SELECT * FROM settings_history", []
    if area:
        sql += " WHERE area=?"
        args.append(area)
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(limit if not q else 5000)
    try:
        with _sh_db() as conn:
            rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
    if q:
        rows = [r for r in rows if q in " ".join(str(r.get(k) or "") for k in ("user", "area", "path", "old", "new")).lower()][:limit]
    return jsonify({"success": True, "rows": rows})


@app.route('/lionshift/bot-settings')
@login_required
def lionshift_bot_settings():
    return redirect('/settings#lionshift')
