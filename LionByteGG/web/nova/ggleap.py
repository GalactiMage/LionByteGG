"""GGLeap: API tokens, PC states and usage tracking, PC locks, wellness timers, group sync.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta, timezone
from flask import jsonify, request
import json
import requests
import threading
import time
import uuid

from equipment_db import get_active_checkouts, get_after_close_flag, set_after_close_flag
import arena_db
import puid_db

from .core import (
    api_auth_required, api_perm_required, app, _APP_FILE, DATA_DIR, ENV_FILE_PATH, get_moderator_name,
    has_perm, JOB_PROGRESS_FILE, load_json_file, log_activity, logger, queue_discord_notification,
    save_json_file,
)


# ============ GGLEAP API ENDPOINTS ============

# Import GGLeap utilities at the top of the API section
import sys
import os
import re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE))))

# GGLeap API configuration — the AuthToken is a long-lived secret from
# admin.ggleap.com/settings/api and MUST live only in the gitignored .env file
# (loaded automatically via the utils.constants import above), never hardcoded here.
GGLEAP_AUTH_TOKEN = os.environ.get("GGLEAP_AUTH_TOKEN_STATUS", "")
GGLEAP_GAMES_AUTH_TOKEN = os.environ.get("GGLEAP_AUTH_TOKEN_GAMES", "")
if not GGLEAP_AUTH_TOKEN or not GGLEAP_GAMES_AUTH_TOKEN:
    print("[GGLEAP] WARNING: GGLEAP_AUTH_TOKEN_STATUS / GGLEAP_AUTH_TOKEN_GAMES missing from .env — GGLeap calls will fail until set.")
GGLEAP_BASE_URL = "https://api.ggleap.com/beta"
ggleap_jwt_token = None
ggleap_games_jwt_token = None
# Lazy-refresh expiry tracking (GGLeap's recommended pattern): the JWT is valid
# for 10 minutes; we treat it as due for renewal a couple minutes early so a
# request never gets caught using an about-to-expire token.
ggleap_jwt_expires_at = 0.0
ggleap_games_jwt_expires_at = 0.0
GGLEAP_JWT_TTL_SECONDS = 8 * 60

# -- GGLeap daily API-usage meter --------------------------------------------
# Counts every real request we make to GGLeap so staff can see how close we are
# to the plan's daily cap. Persisted so it survives restarts; rolls over on the
# UTC date (GGLeap's quota resets daily).
GGLEAP_DAILY_LIMIT = 10000
_GGLEAP_USAGE_FILE = os.path.join(DATA_DIR, "ggleap_usage.json")
_ggleap_usage_lock = threading.Lock()
_ggleap_usage = {"date": "", "total": 0, "by_kind": {}}

def _ggleap_usage_today():
    """Current UTC date key for the usage meter."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")

def _ggleap_count(kind="get-all", n=1):
    """Record n GGLeap API request(s) of a given kind toward today's usage."""
    with _ggleap_usage_lock:
        today = _ggleap_usage_today()
        if _ggleap_usage.get("date") != today:
            _ggleap_usage["date"] = today
            _ggleap_usage["total"] = 0
            _ggleap_usage["by_kind"] = {}
        _ggleap_usage["total"] += n
        _ggleap_usage["by_kind"][kind] = _ggleap_usage["by_kind"].get(kind, 0) + n
        try:
            save_json_file(_GGLEAP_USAGE_FILE, _ggleap_usage)
        except Exception:
            pass

def _ggleap_usage_load():
    """Load the persisted usage meter at startup (ignore if it's from a past day)."""
    global _ggleap_usage
    try:
        saved = load_json_file(_GGLEAP_USAGE_FILE, None)
        if isinstance(saved, dict) and saved.get("date") == _ggleap_usage_today():
            _ggleap_usage = {"date": saved["date"], "total": int(saved.get("total", 0)),
                             "by_kind": dict(saved.get("by_kind", {}))}
    except Exception:
        pass

_ggleap_usage_load()

def _ggleap_is_paused():
    """Master kill-switch: when True the server makes NO GGLeap calls at all
    (status, locks, auth). Toggled via the arena config `ggleap_paused`."""
    from .arena_kiosk import load_arena_config
    try:
        return bool(load_arena_config().get("ggleap_paused", False))
    except Exception:
        return False

def get_ggleap_jwt():
    """Refresh JWT token for GGLeap status API"""
    global ggleap_jwt_token, ggleap_jwt_expires_at
    try:
        import requests
        _ggleap_count("auth")
        r = requests.post(
            f"{GGLEAP_BASE_URL}/authorization/public-api/auth",
            headers={"Content-Type": "application/json-patch+json"},
            json={"AuthToken": GGLEAP_AUTH_TOKEN},
            timeout=10
        )
        r.raise_for_status()
        ggleap_jwt_token = r.json().get("Jwt")
        ggleap_jwt_expires_at = time.time() + GGLEAP_JWT_TTL_SECONDS
        return ggleap_jwt_token
    except Exception as e:
        print(f"[GGLEAP] JWT error: {e}")
        return None

def get_ggleap_games_jwt():
    """Refresh JWT token for GGLeap games API"""
    global ggleap_games_jwt_token, ggleap_games_jwt_expires_at
    try:
        import requests
        _ggleap_count("auth")
        r = requests.post(
            f"{GGLEAP_BASE_URL}/authorization/public-api/auth",
            headers={"Content-Type": "application/json-patch+json"},
            json={"AuthToken": GGLEAP_GAMES_AUTH_TOKEN},
            timeout=10
        )
        r.raise_for_status()
        ggleap_games_jwt_token = r.json().get("Jwt")
        ggleap_games_jwt_expires_at = time.time() + GGLEAP_JWT_TTL_SECONDS
        return ggleap_games_jwt_token
    except Exception as e:
        print(f"[GGLEAP_GAMES] JWT error: {e}")
        return None

def _ggleap_enabled_apps(count_kind="signage-games"):
    """One read of the games and apps this center has turned on (GET /apps/get-enabled-apps-summary),
    signed in with the Games key. Returns (apps, error). Paced through the app-wide gate like every
    other call; a 401 signs in again once. Read-only: it never changes anything in GGLeap."""
    if _ggleap_is_paused():
        return [], "GGLeap paused"
    import requests
    if not ggleap_games_jwt_token or time.time() >= ggleap_games_jwt_expires_at:
        get_ggleap_games_jwt()
    r = None
    for attempt in range(2):
        if not ggleap_games_jwt_token:
            return [], "Couldn't sign in to the GGLeap Games API"
        _ggleap_throttle_write()
        _ggleap_count(count_kind)
        try:
            r = requests.get(f"{GGLEAP_BASE_URL}/apps/get-enabled-apps-summary", timeout=20,
                             headers={"Accept": "application/json", "Authorization": f"Bearer {ggleap_games_jwt_token}"})
        except requests.RequestException as e:
            return [], f"Couldn't reach GGLeap: {e}"
        if r.status_code == 401 and attempt == 0:
            get_ggleap_games_jwt()
            continue
        break
    if r.status_code != 200:
        return [], f"GGLeap answered {r.status_code}"
    try:
        apps = (r.json() or {}).get("Apps") or []
    except ValueError:
        return [], "GGLeap's answer wasn't readable"
    return [a for a in apps if isinstance(a, dict)], None

# -- GGLeap API key management (from Nova, no more editing .env by hand) ----
def _env_file_read_lines():
    try:
        with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
            return f.readlines()
    except FileNotFoundError:
        return []

def _env_file_set(key, value):
    """Update (or append) KEY=value in the .env file, preserving every other
    line/comment untouched, then apply it to the live process immediately via
    os.environ so the change takes effect with no server restart required."""
    lines = _env_file_read_lines()
    prefix = f"{key}="
    found = False
    for i, line in enumerate(lines):
        if line.strip().startswith(prefix) or line.split("=", 1)[0].strip() == key:
            lines[i] = f"{key}={value}\n"
            found = True
            break
    if not found:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines.append(f"{key}={value}\n")
    with open(ENV_FILE_PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)
    os.environ[key] = value

def _ggleap_apply_new_tokens(status_token=None, games_token=None):
    """Push freshly-saved tokens into the live in-memory globals and clear any
    cached JWT for that token, so the very next GGLeap call re-authenticates
    with the new key right away — no restart needed."""
    global GGLEAP_AUTH_TOKEN, GGLEAP_GAMES_AUTH_TOKEN
    global ggleap_jwt_token, ggleap_jwt_expires_at, ggleap_games_jwt_token, ggleap_games_jwt_expires_at
    if status_token is not None:
        GGLEAP_AUTH_TOKEN = status_token
        ggleap_jwt_token = None
        ggleap_jwt_expires_at = 0.0
    if games_token is not None:
        GGLEAP_GAMES_AUTH_TOKEN = games_token
        ggleap_games_jwt_token = None
        ggleap_games_jwt_expires_at = 0.0

@app.route('/api/settings/ggleap-keys', methods=['GET', 'POST'])
@api_auth_required
def api_settings_ggleap_keys():
    """View (masked) / update the GGLeap AuthTokens from the Bot Settings page,
    instead of hand-editing .env on the server. Never returns the full secret —
    only whether it's set and its last 4 characters, for identification."""
    if request.method == 'GET':
        def _mask(tok):
            return {"set": bool(tok), "last4": (tok[-4:] if tok and len(tok) >= 4 else "")}
        return jsonify({
            "status_token": _mask(GGLEAP_AUTH_TOKEN),
            "games_token": _mask(GGLEAP_GAMES_AUTH_TOKEN),
        })

    if not has_perm('settings.manage'):
        return jsonify({"success": False, "error": "Permission denied"}), 403
    data = request.json or {}
    status_token = (data.get("status_token") or "").strip()
    games_token = (data.get("games_token") or "").strip()
    if not status_token and not games_token:
        return jsonify({"success": False, "error": "Enter at least one key to update."}), 400
    try:
        if status_token:
            _env_file_set("GGLEAP_AUTH_TOKEN_STATUS", status_token)
        if games_token:
            _env_file_set("GGLEAP_AUTH_TOKEN_GAMES", games_token)
        _ggleap_apply_new_tokens(
            status_token=status_token or None,
            games_token=games_token or None,
        )
    except Exception as e:
        return jsonify({"success": False, "error": f"Could not save to .env: {e}"}), 500
    log_activity("settings_ggleap_keys_updated", "settings",
                  f"{get_moderator_name()} updated the GGLeap API key(s)")
    return jsonify({"success": True, "message": "Saved. Applied immediately — no restart needed."})

@app.route('/api/settings/ggleap-keys/test', methods=['POST'])
@api_auth_required
def api_settings_ggleap_keys_test():
    """Live-verify the currently-configured key(s) actually authenticate against GGLeap."""
    if not has_perm('settings.manage'):
        return jsonify({"success": False, "error": "Permission denied"}), 403
    which = (request.json or {}).get("which", "status")
    if which == "games":
        ok = bool(get_ggleap_games_jwt())
        label = "Games"
    else:
        ok = bool(get_ggleap_jwt())
        label = "Status"
    if ok:
        return jsonify({"success": True, "message": f"{label} key is valid — authenticated with GGLeap."})
    return jsonify({"success": False, "error": f"{label} key failed to authenticate. Check the value and try again."})

def format_pc_name(name):
    """Format PC name like 'Island1S2' to 'Island 1 S2' or 'Stage1' to 'Stage S1'"""
    m = re.match(r"Island(\d+)S(\d+)", name, re.IGNORECASE)
    if m:
        return f"Island {m.group(1)} S{m.group(2)}"
    m = re.match(r"Stage(\d+)", name, re.IGNORECASE)
    if m:
        return f"Stage S{m.group(1)}"
    return name

# ============ Arena PC Usage Tracking ============
ARENA_USAGE_FILE = os.path.join(DATA_DIR, "arena_usage_log.json")
_arena_previous_states = {}  # Track previous PC states for session detection

def _load_arena_usage():
    return load_json_file(ARENA_USAGE_FILE, {"sessions": [], "active_sessions": {}, "event_log": []})

def _save_arena_usage(data):
    save_json_file(ARENA_USAGE_FILE, data)

def _utc_iso_to_local_naive(ts):
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt


def _last_login_event(events, pc_name, user_uuid=None):
    """The most recent GGLeap login on this PC that hasn't been followed by a logout,
    or None. If a GGLeap user is given, the login must belong to that same user."""
    last = None
    for e in events:
        if e.get("pc_name") != pc_name:
            continue
        if e.get("to_state") == "UserLoggedIn" and e.get("from_state") != "UserLoggedIn":
            last = e
        elif last and e.get("to_state") != "UserLoggedIn":
            last = None      # the PC left that login (logout, restart, shutdown, boot...)
    if last and user_uuid and last.get("user_uuid") and last["user_uuid"] != user_uuid:
        return None
    return last


_usage_restart_repaired = False

def _repair_usage_after_restart(usage, current_pcs):
    """Run once per process start. Earlier versions treated every logged-in PC as a brand
    new session after a restart and overwrote its start time with the restart time.
    Put back the real login time when the event log clearly shows it (same user, never
    logged out since). Anything ambiguous is left alone."""
    fixed = reset = 0
    by_name = {pc["name"]: pc for pc in current_pcs}
    events = usage.get("event_log", [])
    now_utc = datetime.now(timezone.utc)
    for name, active in list(usage.get("active_sessions", {}).items()):
        pc = by_name.get(name)
        if not pc or pc.get("status") != "in-use":
            continue
        try:
            cur = datetime.fromisoformat(active["start_time"])
        except (ValueError, TypeError, KeyError):
            continue
        ev = _last_login_event(events, name, active.get("user_uuid") or pc.get("user_uuid"))
        if ev:
            try:
                evt = datetime.fromisoformat(ev["timestamp"])
            except (ValueError, TypeError):
                evt = None
            if evt and evt < cur and (now_utc - evt) < timedelta(hours=16):
                active["start_time"] = ev["timestamp"]
                fixed += 1
            continue
        # No provable login. If the saved start is older than the last time this PC was
        # seen NOT logged in (restarted, shut down, logged out), it can't be this session:
        # show it from now rather than guess.
        leaves = [e["timestamp"] for e in events if e.get("pc_name") == name and e.get("to_state") != "UserLoggedIn"]
        if leaves:
            try:
                last_leave = datetime.fromisoformat(max(leaves))
            except (ValueError, TypeError):
                continue
            if cur < last_leave:
                active["start_time"] = now_utc.isoformat()
                reset += 1
    if reset:
        logger.info(f"[USAGE] {reset} session(s) had an impossible start time and now count from this restart")
    if fixed:
        logger.info(f"[USAGE] restored the real start time of {fixed} session(s) after a restart")
    return fixed + reset


_usage_lock = threading.Lock()


def _track_pc_sessions(current_pcs):
    """Serialized: several web requests can rebuild PC status at the same moment, and each
    one reads, edits and rewrites the usage file. Without the lock a request holding an older
    copy could overwrite newer data (lost events, undone start-time repairs)."""
    with _usage_lock:
        return _track_pc_sessions_locked(current_pcs)


def _track_pc_sessions_locked(current_pcs):
    """Compare current PC states with previous states to detect session start/end and log all state changes."""
    global _arena_previous_states, _usage_restart_repaired
    now = datetime.now(timezone.utc).isoformat()
    usage = _load_arena_usage()
    # Ensure event_log list exists for older data files
    if "event_log" not in usage:
        usage["event_log"] = []
    changed = False
    if not _usage_restart_repaired:
        _usage_restart_repaired = True
        if _repair_usage_after_restart(usage, current_pcs):
            changed = True

    for pc in current_pcs:
        name = pc["name"]
        new_status = pc["status"]
        raw_state = pc.get("state", "Unknown")
        old_status = _arena_previous_states.get(name, {}).get("status") if isinstance(_arena_previous_states.get(name), dict) else _arena_previous_states.get(name)
        old_raw = _arena_previous_states.get(name, {}).get("raw_state", "Unknown") if isinstance(_arena_previous_states.get(name), dict) else None

        # Extract user info from PC data
        user_uuid = pc.get("user_uuid")
        has_guest = pc.get("has_guest", False)
        open_windows = pc.get("open_windows", [])

        # Log every state change as an event
        if old_status is not None and (old_status != new_status or old_raw != raw_state):
            event_entry = {
                "pc_name": name,
                "timestamp": now,
                "event": _classify_event(old_status, new_status, old_raw, raw_state),
                "from_status": old_status,
                "to_status": new_status,
                "from_state": old_raw or "Unknown",
                "to_state": raw_state,
            }
            if user_uuid:
                event_entry["user_uuid"] = user_uuid
            if has_guest:
                event_entry["is_guest"] = True
            usage["event_log"].append(event_entry)
            changed = True

        if old_status is None and new_status == "in-use" and name in usage.get("active_sessions", {}):
            # First look after a restart: keep the saved session and its real start time.
            pass
        elif old_status != "in-use" and new_status == "in-use":
            # Session started
            active_data = {"pc_name": name, "start_time": now, "raw_state": raw_state}
            if user_uuid:
                active_data["user_uuid"] = user_uuid
            if has_guest:
                active_data["is_guest"] = True
            if open_windows:
                active_data["open_windows"] = open_windows
            usage["active_sessions"][name] = active_data
            changed = True
        elif old_status == "in-use" and new_status != "in-use":
            # Session ended
            active = usage["active_sessions"].pop(name, None)
            if active:
                start = datetime.fromisoformat(active["start_time"])
                end = datetime.fromisoformat(now)
                duration = round((end - start).total_seconds() / 60, 1)
                if duration >= 1:  # Only log sessions >= 1 minute
                    session_entry = {
                        "pc_name": name,
                        "start_time": active["start_time"],
                        "end_time": now,
                        "duration_minutes": duration,
                        "end_reason": raw_state,
                    }
                    if active.get("user_uuid"):
                        session_entry["user_uuid"] = active["user_uuid"]
                    if active.get("is_guest"):
                        session_entry["is_guest"] = True
                    if active.get("open_windows"):
                        session_entry["open_windows"] = active["open_windows"]
                    usage["sessions"].append(session_entry)
                changed = True
        elif new_status == "in-use" and name in usage.get("active_sessions", {}):
            # Session still active — update open windows and user if changed
            active = usage["active_sessions"][name]
            updated = False
            if user_uuid and active.get("user_uuid") != user_uuid:
                active["user_uuid"] = user_uuid
                updated = True
            if open_windows and active.get("open_windows") != open_windows:
                active["open_windows"] = open_windows
                updated = True
            if updated:
                changed = True

        _arena_previous_states[name] = {"status": new_status, "raw_state": raw_state}

    # Prune sessions older than 90 days to keep file manageable
    cutoff = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
    before = len(usage["sessions"])
    usage["sessions"] = [s for s in usage["sessions"] if s["end_time"] >= cutoff]
    if len(usage["sessions"]) != before:
        changed = True

    # Prune event log older than 90 days
    before_events = len(usage["event_log"])
    usage["event_log"] = [e for e in usage["event_log"] if e["timestamp"] >= cutoff]
    if len(usage["event_log"]) != before_events:
        changed = True

    if changed:
        _save_arena_usage(usage)

def _classify_event(old_status, new_status, old_raw, new_raw):
    """Classify a state change into a human-readable event type."""
    if new_raw == "Off":
        return "shutdown"
    if new_raw in ("StartingUp", "Restarting"):
        return "boot"
    if new_raw == "UserLoggedIn":
        return "user_login"
    if new_raw == "UserLoggingIn":
        return "user_logging_in"
    if old_raw == "UserLoggedIn" and new_raw in ("ReadyForUser", "IdleShuttingDown"):
        return "user_logout"
    if new_raw == "ReadyForUser":
        return "ready"
    if new_raw == "AdminMode":
        return "admin_mode"
    if new_raw == "ShuttingDown" or new_raw == "IdleShuttingDown":
        return "shutting_down"
    return "state_change"

# -- Shared GGLeap machines cache (protects the 10k/day API budget) ----------
# Every consumer (kiosk status, the lock loop, lock-status, bulk actions) goes
# through _ggleap_get_machines() so we make at most ONE real machines/get-all per
# cache window no matter how many callers/kiosks. The window widens when the arena
# is closed since nobody's using the kiosks then.
_ggleap_machines_cache = {"machines": None, "fetched_at": 0, "ok_at": 0, "error": None}
_ggleap_status_cache = {"data": None, "raw_at": -1}
_ggleap_fetch_lock = threading.Lock()
_ggleap_backoff = {"until": 0.0, "step": 0}
_GGLEAP_STALE_FLOOR = 75   # seconds

# Power commands staff sent that GGLeap hasn't reflected yet. Display-only: the PC
# Manager / signage / kiosk show the station as restarting or shutting down right away
# instead of its pre-command state. Wellness, locking and sessions still read raw data.
_pc_power_pending = {}     # uid -> {"action", "at", "before", "seen"}
_PC_POWER_HOLD = {"restart": 180, "shutdown": 240}
_PC_REBOOT_STATES = {"Restarting", "StartingUp", "ShuttingDown", "Off"}
_PC_FAST_WINDOW = 90       # seconds of open-hours cadence after a power command
_pc_fast_until = [0.0]


def _pc_cached_state(uid):
    for m in (_ggleap_machines_cache["machines"] or []):
        if m.get("Uuid") == uid:
            return m.get("State")
    return None


def _pc_note_power(uid, action, before_state=None):
    now = time.time()
    _pc_power_pending[uid] = {"action": action, "at": now,
                              "before": before_state if before_state is not None else _pc_cached_state(uid), "seen": False}
    _pc_fast_until[0] = max(_pc_fast_until[0], now + _PC_FAST_WINDOW)


def _pc_power_overlay(uid, state):
    """State to display for a station with an unconfirmed power command, else None."""
    p = _pc_power_pending.get(uid)
    if not p:
        return None
    if time.time() - p["at"] > _PC_POWER_HOLD[p["action"]]:
        _pc_power_pending.pop(uid, None)
        return None
    if state != p["before"]:
        p["seen"] = True
    if p["seen"]:
        done = (state == "Off") if p["action"] == "shutdown" else (state not in _PC_REBOOT_STATES)
        if done:
            _pc_power_pending.pop(uid, None)
        return None
    return "Restarting" if p["action"] == "restart" else "ShuttingDown"


def _ggleap_data_age():
    """Seconds since GGLeap last answered successfully (None if it never has)."""
    ok = _ggleap_machines_cache.get("ok_at") or 0
    return (time.time() - ok) if ok else None


def _ggleap_data_fresh():
    """True when the cached PC states are recent enough to act on. Wellness, lock
    and logout decisions are skipped on stale data instead of acting on a
    snapshot that may still show students who have since logged off."""
    age = _ggleap_data_age()
    if age is None:
        return False
    return age <= max(_GGLEAP_STALE_FLOOR, _ggleap_budget_guard(_ggleap_cache_ttl()) * 3)

def _ggleap_cache_ttl():
    """Seconds between real get-all calls. Follows Arena Manager's PC refresh
    settings so the PC Manager, kiosks and signage TVs all see the same data.
    Briefly tightens to the open-hours cadence right after a power command."""
    base = _pc_manager_max_age()
    if time.time() < _pc_fast_until[0]:
        return min(base, 8)
    return base


def _pc_poll_seconds():
    """How often PC Manager / kiosk / signage clients should poll: at most 5 s
    (served from the shared cache, so it costs no extra GGLeap calls)."""
    return max(3, min(5, _pc_manager_max_age()))

def _pc_manager_max_age():
    """Refresh window for the staff PC Manager tab's auto-poll. Configurable in
    Arena Manager settings (`pc_manager_refresh_open` / `pc_manager_refresh_closed`)
    so staff can tune it anytime without a restart — config is reloaded fresh on
    every call, so a saved change takes effect on the very next request. Defaults:
    8s while open (matches the public kiosk cadence exactly, so this adds zero
    incremental GGLeap load for students at the kiosks) and 45s while closed (vs
    the kiosk's own 120s) so an after-hours restart-test isn't stuck waiting two
    minutes. Values are clamped to 3-120s so a bad setting can't create a runaway
    polling rate. The manual Refresh button still bypasses this instantly."""
    from .arena_kiosk import _arena_is_open_now, load_arena_config
    cfg = load_arena_config()
    try:
        is_open = _arena_is_open_now(cfg)
    except Exception:
        return 20
    key = "pc_manager_refresh_open" if is_open else "pc_manager_refresh_closed"
    default = 8 if is_open else 45
    try:
        return max(3, min(120, int(cfg.get(key, default))))
    except (TypeError, ValueError):
        return default

# Daily budget pacing: the remaining allowance is spread evenly over the rest of the
# UTC day, so a busy morning automatically slows later polling instead of breaching
# the cap. Early in the day (plenty left) this never changes anything.
_GGLEAP_DAILY_BUDGET = 10000
_GGLEAP_TARGET_PCT = 0.80        # finish the UTC day under 80% of the cap
_GGLEAP_READ_SHARE = 0.85        # leave headroom for locks / reboots / auth
_GGLEAP_SAFETY_MAX_AGE = 120

def _ggleap_budget_guard(max_age):
    """Raise (never lower) the requested max_age so today's polling can't outrun the budget."""
    with _ggleap_usage_lock:
        used_today = _ggleap_usage.get("total", 0) if _ggleap_usage.get("date") == _ggleap_usage_today() else 0
    now = datetime.now(timezone.utc)
    secs_left = max(60, 86400 - (now.hour * 3600 + now.minute * 60 + now.second))
    remaining = _GGLEAP_DAILY_BUDGET * _GGLEAP_TARGET_PCT - used_today
    if remaining <= 0:
        return max(max_age, _GGLEAP_SAFETY_MAX_AGE)
    pace = secs_left / (remaining * _GGLEAP_READ_SHARE)
    return max(max_age, min(_GGLEAP_SAFETY_MAX_AGE, pace))

def _ggleap_get_machines(max_age=None, force=False):
    """One shared machines/get-all, server-cached. Returns (machines, error).
    On any error (e.g. 429) the last good list is served stale so the kiosks never
    flash '0 machines' and the lock loop keeps its state."""
    if _ggleap_is_paused():
        return (_ggleap_machines_cache["machines"] or []), "GGLeap paused"
    if max_age is None:
        max_age = _ggleap_cache_ttl()
    guarded = _ggleap_budget_guard(max_age)
    if guarded > max_age:
        force = False          # under budget pressure even manual refreshes wait their turn
    max_age = guarded
    c = _ggleap_machines_cache
    # GGLeap said 429 — nobody (not even a forced refresh) calls it again until the back-off ends.
    if time.time() < _ggleap_backoff["until"]:
        return (c["machines"] or []), c["error"]
    # Throttle by last ATTEMPT (success or failure) so a 429 outage backs off to the
    # same cadence instead of hammering every loop tick.
    if not force and (time.time() - c["fetched_at"]) < max_age:
        return (c["machines"] or []), c["error"]
    # Single-flight: web threads + background loops that all find the cache expired
    # at once share ONE GGLeap call instead of each making their own.
    with _ggleap_fetch_lock:
        if (time.time() - c["fetched_at"]) < (2 if force else max_age):
            return (c["machines"] or []), c["error"]
        return _ggleap_fetch_machines_now()


def _ggleap_fetch_machines_now():
    """The real machines/get-all request. Callers hold _ggleap_fetch_lock."""
    global ggleap_jwt_token
    import time as _t, requests as _req
    now = _t.time()
    cached = _ggleap_machines_cache["machines"]
    if not ggleap_jwt_token or _t.time() >= ggleap_jwt_expires_at:
        get_ggleap_jwt()
    if not ggleap_jwt_token:
        _ggleap_machines_cache["fetched_at"] = now
        _ggleap_machines_cache["error"] = "Failed to authenticate with GGLeap API"
        return (cached or []), _ggleap_machines_cache["error"]
    hdrs = {"Accept": "application/json", "Authorization": f"Bearer {ggleap_jwt_token}"}
    try:
        _ggleap_count("get-all")
        r = _req.get(f"{GGLEAP_BASE_URL}/machines/get-all", headers=hdrs, timeout=15)
        if r.status_code == 401:
            get_ggleap_jwt()
            hdrs["Authorization"] = f"Bearer {ggleap_jwt_token}"
            _ggleap_count("get-all")
            r = _req.get(f"{GGLEAP_BASE_URL}/machines/get-all", headers=hdrs, timeout=15)
        r.raise_for_status()
        machines = (r.json() or {}).get("Machines", [])
        _ggleap_machines_cache["machines"] = machines
        _ggleap_machines_cache["fetched_at"] = now
        _ggleap_machines_cache["ok_at"] = now
        _ggleap_machines_cache["error"] = None
        _ggleap_backoff["step"] = 0
        return machines, None
    except _req.exceptions.RequestException as e:
        _ggleap_machines_cache["fetched_at"] = now  # back off retries during an outage
        _ggleap_machines_cache["error"] = str(e)
        resp = getattr(e, "response", None)
        if resp is not None and resp.status_code == 429:
            # 60s, 120s, 240s … capped at 10 min; honour Retry-After when GGLeap sends one.
            try:
                wait = int(resp.headers.get("Retry-After") or 0)
            except ValueError:
                wait = 0
            _ggleap_backoff["step"] = min(_ggleap_backoff["step"] + 1, 5)
            wait = max(wait, min(600, 60 * 2 ** (_ggleap_backoff["step"] - 1)))
            _ggleap_backoff["until"] = now + wait
            logger.warning(f"[GGLEAP] 429 rate limited — pausing machine polling for {wait}s")
        return (cached or []), f"Failed to connect to GGLeap API: {str(e)}"

def _ggleap_patch_machine_lock(machine_uuid, lock, message=None):
    """Optimistically update the cached machine's lock fields after a successful
    set-screen-lock so the lock loop reads a consistent state without an extra fetch."""
    for m in (_ggleap_machines_cache["machines"] or []):
        if m.get("Uuid") == machine_uuid:
            m["IsLocked"] = bool(lock)
            m["LockedByAdmin"] = bool(lock)
            m["AdminLockMessage"] = message if lock else None
            break

def _fetch_ggleap_status(max_age=None):
    """Live PC status + how old it is (`data_age` seconds, `stale` flag)."""
    data = _build_ggleap_status(max_age)
    age = _ggleap_data_age()
    data["data_age"] = None if age is None else int(age)
    data["stale"] = not _ggleap_data_fresh()
    return data


def _build_ggleap_status(max_age=None):
    """Live PC status for the kiosk display, derived from the shared machines
    cache. The transform (and session tracking) only re-runs when the underlying
    get-all actually refreshed. `max_age` lets a specific caller (e.g. the staff
    PC Manager tab) ask for a tighter refresh window than the default kiosk/public
    cadence — it still flows through the ONE shared _ggleap_get_machines() cache,
    so it never adds a second independent polling loop or extra API calls beyond
    whatever the shortest currently-requested window needs."""
    machines, error = _ggleap_get_machines(max_age=max_age)

    # Reuse the last transform unless the raw data changed since we built it.
    if _ggleap_status_cache["data"] is not None and _ggleap_status_cache["raw_at"] == _ggleap_machines_cache["fetched_at"]:
        return _ggleap_status_cache["data"]

    if not machines and error:
        return {
            "error": error,
            "pcs": [], "available": 0, "in_use": 0, "offline": 0,
            "last_updated": datetime.now(timezone.utc).isoformat()
        }

    pcs = []
    available = 0
    in_use = 0
    offline = 0

    for device in machines:
        name = device.get("Name", "Unknown")
        if device.get("GgRockVm", False):
            continue

        state = device.get("State", "Unknown")
        if state in {"ReadyForUser", "IdleShuttingDown"}:
            status = "available"
            available += 1
        elif state == "Off":
            status = "offline"
            offline += 1
        elif state in {"UserLoggedIn", "UserLoggingIn", "AdminMode", "Restarting", "StartingUp", "ShuttingDown"}:
            status = "in-use"
            in_use += 1
        else:
            status = "offline"
            offline += 1

        pcs.append({
            "uuid": device.get("Uuid"),
            "name": format_pc_name(name),
            "status": status,
            "state": state,
            "user_uuid": device.get("UserUuid"),
            "has_guest": device.get("HasGuest", False),
            "locked": bool(device.get("IsLocked")) and bool(device.get("LockedByAdmin")),
            "open_windows": [w.get("Title", "") for w in device.get("OpenedWindows", []) if w.get("Title")],
            "last_state_update": device.get("LastStateUpdate"),
        })

    def pc_sort_key(pc):
        m = re.match(r"Island (\d+) S(\d+)", pc["name"], re.IGNORECASE)
        if m:
            return (0, int(m.group(1)), int(m.group(2)))
        m = re.match(r"Stage S(\d+)", pc["name"], re.IGNORECASE)
        if m:
            return (1, 0, int(m.group(1)))
        return (2, 999, 999)

    pcs.sort(key=pc_sort_key)

    try:
        _track_pc_sessions([p for p in pcs if _is_kiosk_pc(p["name"])])   # student usage only
    except Exception as e:
        logger.warning(f"[ARENA] Session tracking error: {e}")

    result = {
        "pcs": pcs,
        "available": available,
        "in_use": in_use,
        "offline": offline,
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }
    if error:
        result["error"] = error  # serving slightly stale data
    _ggleap_status_cache["data"] = result
    _ggleap_status_cache["raw_at"] = _ggleap_machines_cache["fetched_at"]
    return result

@app.route('/api/ggleap/status')
@api_auth_required
def api_ggleap_status():
    """Get live PC status from GGLeap API (server-cached)."""
    return jsonify(_fetch_ggleap_status())


# -- Kiosk PC picker + booking (public — used by the arena kiosks) ----------

def _pc_area(name):
    """Group label for the kiosk PC picker, derived from the machine name."""
    m = re.match(r"Island\s+(\d+)", name or "", re.IGNORECASE)
    if m:
        return f"Island {m.group(1)}"
    if re.match(r"Stage", name or "", re.IGNORECASE):
        return "Stage"
    return "Other"


def _arena_pcs_full(pcs, stale=False):
    """True when a walk-in can't get a PC because they're all taken (in use, held or
    booked). PCs that are simply off don't count as taken, so a room that hasn't been
    switched on yet isn't called full, and neither is out-of-date GGLeap data."""
    if stale or not pcs:
        return False
    status = [p.get("status") for p in pcs]
    taken = sum(1 for s in status if s in ("in-use", "reserved", "booked"))
    return "available" not in status and taken > len(status) - taken


@app.route('/api/arena/pcs')
def api_arena_pcs_public():
    """Public: live PC availability for the kiosk attract screen + picker.
    Read-only, server-cached. Overlays kiosk-side reservation holds so a
    just-picked PC shows 'reserved' until the guest logs in or the hold lapses.
    Stage (varsity-only) stations are returned in a separate `stage` array so the
    guest picker can show them as locked, and the varsity picker can select them."""
    from .bookings import _booking_kiosk_overlay, _booking_upcoming_today
    data = _fetch_ggleap_status()
    pcs = []
    stage = []
    available = in_use = offline = 0
    disabled_uuids = _arena_disabled_uuids()
    booked_now = _booking_kiosk_overlay()   # online bookings that are about to start / waiting for their guest
    upcoming = _booking_upcoming_today()    # bookings later today - walk-ins get a heads-up before picking
    booked = 0
    for p in data.get("pcs", []):
        name = p.get("name", "")
        uid = p.get("uuid")
        if uid in disabled_uuids:
            continue                   # pulled from rotation by staff — invisible to guests, renders as an empty seat
        if not _is_kiosk_pc(name):
            continue                   # office PC — never offered to students
        status = p.get("status")       # available | in-use | offline
        if _pc_power_overlay(uid, p.get("state")):
            status = "offline"         # restarting / shutting down — not pickable
        if status == "in-use":
            _pc_clear_hold(uid)        # they arrived & logged in — hold is done
        elif status == "available" and _pc_hold_active(uid):
            status = "reserved"        # held for an arriving guest
        elif status == "available" and uid in booked_now:
            status = "booked"          # booked online — only the code holder can check in
        entry = {"uuid": uid, "name": name, "status": status, "area": _pc_area(name)}
        if status == "booked":
            entry["booked_at"] = booked_now[uid]["at"]
            booked += 1
        elif uid in upcoming:
            entry["upcoming_booking"] = {k: upcoming[uid][k] for k in ("at", "restart_at", "restart_minutes")}
        if _is_varsity_pc(name):
            stage.append(entry)        # varsity-only — kept out of the guest counts
            continue
        if status == "available":
            available += 1
        elif status == "in-use":
            in_use += 1
        elif status == "offline":
            offline += 1
        pcs.append(entry)
    return jsonify({
        "available": available,
        "in_use": in_use,
        "offline": offline,
        "booked": booked,
        "total": len(pcs),
        "full": _arena_pcs_full(pcs, data.get("stale")),
        "pcs": pcs,
        "stage": stage,
        "error": data.get("error"),
        "last_updated": data.get("last_updated"),
        "poll_seconds": _pc_poll_seconds(),
    })


# Kiosk-side PC reservations: when a guest signs in for a PC we "hold" it for a
# few minutes so nobody else can pick it while they walk over. The kiosk is in
# full control — GGLeap is never told to book/lock. If they don't log in within
# the hold window the PC frees again; once they log in (GGLeap State =
# UserLoggedIn) it shows occupied for as long as they stay, then frees on logout.
KIOSK_HOLD_MINUTES = 10
_arena_pc_holds = {}   # machine_uuid -> {"name", "email", "kiosk_id", "until"}

# Manually disabled ("maintenance mode") PCs — staff can pull a specific working
# machine out of rotation without it looking "offline" to GGLeap. Persisted in
# the arena config so it survives a restart; enforced both on the guest-facing
# picker (excluded entirely) and the booking endpoints (defense in depth).
def _arena_disabled_meta(cfg=None):
    """dict of machine_uuid -> {uuid, name, since, by} for every disabled PC."""
    from .arena_kiosk import load_arena_config
    cfg = cfg or load_arena_config()
    return {d.get("uuid"): d for d in (cfg.get("disabled_machines") or []) if d.get("uuid")}

def _arena_disabled_uuids(cfg=None):
    return set(_arena_disabled_meta(cfg).keys())

def _pc_hold_active(machine_uuid):
    import time as _t
    h = _arena_pc_holds.get(machine_uuid)
    if not h:
        return None
    if _t.time() > h.get("until", 0):
        _arena_pc_holds.pop(machine_uuid, None)
        return None
    return h

def _pc_set_hold(machine_uuid, name, email, kiosk_id):
    from .arena_kiosk import load_arena_config
    import time as _t
    minutes = KIOSK_HOLD_MINUTES
    try:
        minutes = max(1, min(120, int(load_arena_config().get("pc_hold_minutes", KIOSK_HOLD_MINUTES))))
    except (ValueError, TypeError):
        pass
    _arena_pc_holds[machine_uuid] = {
        "name": name, "email": email, "kiosk_id": kiosk_id,
        "until": _t.time() + minutes * 60,
    }

def _pc_clear_hold(machine_uuid):
    _arena_pc_holds.pop(machine_uuid, None)


# Who is on / reserved each PC (for the Active Sessions tab). Unlike a hold, this
# is NOT cleared when the guest logs in — it persists through their session so the
# Sessions tab can name them. Cleared on logout/cancel or when the slot frees.
# Persisted to disk so a server restart still remembers who's on each machine
# (otherwise the PC Manager shows "Unknown" until they re-check-in).
_arena_pc_occupants = {}   # machine_uuid -> {"name","email","kiosk_id","reserved_at","varsity","tier"}
ARENA_OCCUPANTS_FILE = os.path.join(DATA_DIR, "arena_pc_occupants.json")

def _save_arena_occupants():
    # Encrypted at rest with the shared Fernet key — the whole blob is a single
    # token, so names/emails never touch disk in plaintext.
    try:
        raw = json.dumps(_arena_pc_occupants).encode("utf-8")
        token = arena_db._key().encrypt(raw)
        with open(ARENA_OCCUPANTS_FILE, "wb") as f:
            f.write(token)
    except Exception as e:
        logger.warning(f"[OCCUPANTS] save failed: {e}")

def _load_arena_occupants():
    try:
        if not os.path.exists(ARENA_OCCUPANTS_FILE):
            return
        with open(ARENA_OCCUPANTS_FILE, "rb") as f:
            blob = f.read().strip()
        if not blob:
            return
        try:
            data = json.loads(arena_db._key().decrypt(blob).decode("utf-8"))
        except Exception:
            # Legacy plaintext file (pre-encryption) — read it, then re-save so it's
            # immediately re-written encrypted below.
            data = json.loads(blob.decode("utf-8"))
        if isinstance(data, dict):
            _arena_pc_occupants.update(data)
        _now = datetime.now()
        for _occ in _arena_pc_occupants.values():
            _s = _occ.get("session_started_at")
            try:
                if _s and (_now - datetime.fromisoformat(_s)).total_seconds() > 16 * 3600:
                    _occ["session_started_at"] = min(x for x in (_occ.get("checked_in_at"), _occ.get("reserved_at"), _occ.get("logged_in_at")) if x)
            except (ValueError, TypeError):
                _occ.pop("session_started_at", None)
        _save_arena_occupants()   # guarantee the on-disk copy is encrypted going forward
    except Exception as e:
        logger.warning(f"[OCCUPANTS] load failed: {e}")

def _arena_set_occupant(machine_uuid, name, email, kiosk_id, varsity=False, tier=None):
    _now_iso = datetime.now().isoformat(timespec="seconds")
    _arena_pc_occupants[machine_uuid] = {
        "name": name, "email": email, "kiosk_id": kiosk_id,
        "reserved_at": _now_iso,
        "checked_in_at": _now_iso,   # never moved (wellness resets reserved_at/logged_in_at)
        "varsity": bool(varsity),
        "tier": tier or ("varsity" if varsity else "general"),
    }
    _save_arena_occupants()

def _arena_clear_occupant(machine_uuid):
    if _arena_pc_occupants.pop(machine_uuid, None) is not None:
        _save_arena_occupants()


_load_arena_occupants()


def _reconcile_occupants():
    """Keep "who checked in on this PC" in step with GGLeap, every few seconds,
    whether or not anyone has the PC Manager open:
      * first time we see them logged in -> record the real login time + GGLeap user
      * they log out                       -> the check-in is over, clear it
      * a different GGLeap user logs in    -> not the student who checked in, clear it
      * checked in but never logged in and the hold lapsed (no-show) -> clear it
    Wellness timers and the PC Manager both read this, so a student who left can
    never be wellness-checked for someone else's session."""
    if not _arena_pc_occupants:
        return
    devices, _ = _ggleap_get_machines()
    if not devices or not _ggleap_data_fresh():
        return   # never clear anyone based on stale data
    by_uuid = {d.get("Uuid"): d for d in devices if d.get("Uuid")}
    now_iso = datetime.now().isoformat(timespec="seconds")
    changed = False
    for uid, occ in list(_arena_pc_occupants.items()):
        d = by_uuid.get(uid)
        if not d:
            continue
        user = d.get("UserUuid")
        if d.get("State") in _ARENA_SESSION_STATES:
            if not occ.get("logged_in_at"):
                # Hold still live = they just walked over and logged in; otherwise they
                # were already on before we started watching (e.g. a server restart).
                occ["logged_in_at"] = now_iso if _pc_hold_active(uid) else (occ.get("reserved_at") or now_iso)
                # Display/time-played clock. Set once, never moved by wellness checks.
                occ.setdefault("session_started_at", occ["logged_in_at"])
                if user:
                    occ["ggleap_user"] = user
                changed = True
            elif user and occ.get("ggleap_user") and user != occ["ggleap_user"]:
                logger.info(f"[OCCUPANTS] {d.get('Name')}: different user logged in — clearing {occ.get('name')}'s check-in")
                _arena_pc_occupants.pop(uid, None)
                changed = True
            elif user and not occ.get("ggleap_user"):
                occ["ggleap_user"] = user
                changed = True
        elif occ.get("logged_in_at") or not _pc_hold_active(uid):
            _arena_pc_occupants.pop(uid, None)   # logged out, or a no-show whose hold lapsed
            changed = True
    if changed:
        _save_arena_occupants()


# Tracks live login→logout so we can record how long each student was on a system.
# uuid -> {"email","name","machine","started_at"}. Finalized (written to the DB) the
# moment a machine leaves UserLoggedIn or a different student takes the seat.
_arena_session_track = {}
_MIN_SESSION_SECONDS = 60          # ignore accidental sub-minute blips
_last_session_purge = 0.0          # epoch of the last retention prune


def _arena_live_sessions_by_email():
    """Map of normalized email -> {machine_name, started_at} for every student
    currently logged in on a station (drawn from the live session tracker)."""
    from .arena_public import _norm_email
    out = {}
    for tr in list(_arena_session_track.values()):
        em = _norm_email(tr.get("email"))
        if em:
            out[em] = {"machine_name": tr.get("machine", ""), "started_at": tr.get("started_at", "")}
    return out


# -- GGLeap screen lock/unlock (kiosk gating) -------------------------------
KIOSK_PC_LOCK_MESSAGE = "Must be checked in on Kiosk to use system"
KIOSK_VARSITY_LOCK_MESSAGE = "Varsity Members must check in on the Kiosk"

def _is_island_pc(name):
    return bool(re.match(r"\s*island", name or "", re.IGNORECASE))

def _is_varsity_pc(name):
    """Stage machines are the varsity-only stations."""
    return bool(re.match(r"\s*stage", name or "", re.IGNORECASE))

def _is_kiosk_pc(name):
    """Machines the kiosk lock loop manages: Island (guest) + Stage (varsity).
    Anything else (e.g. StudentWorkerPC, DirectorPC) is an office PC: staff can
    manage it in the PC Manager, but the kiosk never locks, lists or books it."""
    return _is_island_pc(name) or _is_varsity_pc(name)

OFFICE_PC_LOCK_MESSAGE = "This PC is locked by arena staff"

def _pc_lock_message(name):
    """The on-screen lock message for a PC (varsity wording for Stage, staff wording for office PCs)."""
    if not _is_kiosk_pc(name):
        return OFFICE_PC_LOCK_MESSAGE
    return KIOSK_VARSITY_LOCK_MESSAGE if _is_varsity_pc(name) else KIOSK_PC_LOCK_MESSAGE

# GGLeap is rate-limited (~20 req/min account-wide) — this is the ONE shared
# pacing gate for EVERY GGLeap API call anywhere in the app (kiosk screen-lock,
# admin mode, group sync, key tests, etc). They all hit the same account/token,
# so two independent limiters could each individually stay under 20/min while
# their COMBINED traffic still trips a real 429 — a single serialized clock is
# what actually keeps the account safe no matter which feature is calling.
_ggleap_write_lock = threading.Lock()
_ggleap_last_write = [0.0]
_GGLEAP_WRITE_INTERVAL = 4.5  # seconds between ANY GGLeap write/read (~13/min, safely under the 20/min cap)

def _ggleap_throttle_write():
    """Block until at least _GGLEAP_WRITE_INTERVAL has passed since the last
    GGLeap call from anywhere in the app. If called from a tracked sync job's
    thread, also publishes a live "rate limited, waiting Ns" status."""
    job_id = getattr(_ggleap_rl_context, 'job_id', None)
    with _ggleap_write_lock:
        wait = _GGLEAP_WRITE_INTERVAL - (time.time() - _ggleap_last_write[0])
        if wait > 0.05 and job_id:
            _update_job_progress(job_id, {
                "rate_limit_cooldown": True,
                "rate_limit_wait_seconds": round(wait),
                "rate_limit_wait_until": (datetime.now(timezone.utc) + timedelta(seconds=wait)).isoformat(),
                "current_step": f"Pacing requests to stay under GGLeap's rate limit \u2014 waiting {round(wait)}s\u2026",
            })
        if wait > 0:
            time.sleep(wait)
        _ggleap_last_write[0] = time.time()
    if job_id:
        _update_job_progress(job_id, {"rate_limit_cooldown": False})

def _ggleap_set_screen_lock(machine_uuid, lock, message=None):
    """Lock/unlock a single PC's screen via GGLeap. Returns (ok, error).
    Locking blanks the screen with an optional message; unlocking clears it."""
    global ggleap_jwt_token
    import requests as _req
    if not machine_uuid:
        return False, "no machine"
    if _ggleap_is_paused():
        return False, "GGLeap paused"
    if not ggleap_jwt_token or time.time() >= ggleap_jwt_expires_at:
        get_ggleap_jwt()
    if not ggleap_jwt_token:
        return False, "GGLeap auth failed"
    body = {"LockScreen": bool(lock), "Message": message, "MachineUuid": machine_uuid}
    hdrs = {"Accept": "application/json", "Content-Type": "application/json",
            "Authorization": f"Bearer {ggleap_jwt_token}"}
    _ggleap_throttle_write()
    try:
        _ggleap_count("set-lock")
        r = _req.post(f"{GGLEAP_BASE_URL}/machines/set-screen-lock", headers=hdrs, json=body, timeout=20)
        if r.status_code == 401:
            get_ggleap_jwt()
            hdrs["Authorization"] = f"Bearer {ggleap_jwt_token}"
            _ggleap_throttle_write()
            _ggleap_count("set-lock")
            r = _req.post(f"{GGLEAP_BASE_URL}/machines/set-screen-lock", headers=hdrs, json=body, timeout=20)
        if r.status_code == 204 or r.ok:
            _ggleap_patch_machine_lock(machine_uuid, lock, message)
            return True, None
        return False, f"GGLeap {r.status_code}: {(r.text or '')[:150]}"
    except _req.exceptions.RequestException as e:
        return False, str(e)

# Cancel Session force-restarts the PC via GGLeap's execute-action endpoint —
# a restart ends the session and logs the student out.
GGLEAP_EXECUTE_ACTION_PATH = "/machines/execute-action"

def _ggleap_reboot_machine(machine_uuid):
    """Restart a single PC via GGLeap (ends the session / logs the user out). Returns (ok, error)."""
    global ggleap_jwt_token
    import requests as _req
    if not machine_uuid:
        return False, "no machine"
    if _ggleap_is_paused():
        return False, "GGLeap paused"
    if not ggleap_jwt_token or time.time() >= ggleap_jwt_expires_at:
        get_ggleap_jwt()
    if not ggleap_jwt_token:
        return False, "GGLeap auth failed"
    body = {"Action": "Restart", "Reason": "SessionEnded", "MachineUuid": machine_uuid, "EndOfSession": True}
    hdrs = {"Accept": "application/json", "Content-Type": "application/json",
            "Authorization": f"Bearer {ggleap_jwt_token}"}
    _ggleap_throttle_write()
    try:
        _ggleap_count("reboot")
        r = _req.post(f"{GGLEAP_BASE_URL}{GGLEAP_EXECUTE_ACTION_PATH}", headers=hdrs, json=body, timeout=20)
        if r.status_code == 401:
            get_ggleap_jwt()
            hdrs["Authorization"] = f"Bearer {ggleap_jwt_token}"
            _ggleap_throttle_write()
            _ggleap_count("reboot")
            r = _req.post(f"{GGLEAP_BASE_URL}{GGLEAP_EXECUTE_ACTION_PATH}", headers=hdrs, json=body, timeout=20)
        if r.status_code == 204 or r.ok:
            return True, None
        return False, f"GGLeap {r.status_code}: {(r.text or '')[:150]}"
    except _req.exceptions.RequestException as e:
        return False, str(e)

def _ggleap_shutdown_machine(machine_uuid):
    """Power off a single PC via GGLeap. Returns (ok, error). Used for stations
    stuck in Admin Mode, where the only sane remote actions are restart/shutdown."""
    global ggleap_jwt_token
    import requests as _req
    if not machine_uuid:
        return False, "no machine"
    if _ggleap_is_paused():
        return False, "GGLeap paused"
    if not ggleap_jwt_token or time.time() >= ggleap_jwt_expires_at:
        get_ggleap_jwt()
    if not ggleap_jwt_token:
        return False, "GGLeap auth failed"
    body = {"Action": "Shutdown", "Reason": "AdminRequested", "MachineUuid": machine_uuid, "EndOfSession": True}
    hdrs = {"Accept": "application/json", "Content-Type": "application/json",
            "Authorization": f"Bearer {ggleap_jwt_token}"}
    _ggleap_throttle_write()
    try:
        _ggleap_count("shutdown")
        r = _req.post(f"{GGLEAP_BASE_URL}{GGLEAP_EXECUTE_ACTION_PATH}", headers=hdrs, json=body, timeout=20)
        if r.status_code == 401:
            get_ggleap_jwt()
            hdrs["Authorization"] = f"Bearer {ggleap_jwt_token}"
            _ggleap_throttle_write()
            _ggleap_count("shutdown")
            r = _req.post(f"{GGLEAP_BASE_URL}{GGLEAP_EXECUTE_ACTION_PATH}", headers=hdrs, json=body, timeout=20)
        if r.status_code == 204 or r.ok:
            return True, None
        return False, f"GGLeap {r.status_code}: {(r.text or '')[:150]}"
    except _req.exceptions.RequestException as e:
        return False, str(e)

def _ggleap_enable_admin_mode(machine_uuid):
    """Force a PC into GGLeap Admin Mode via the same execute-action endpoint
    used for restart/shutdown. Ends any active student session and locks the
    station for staff/admin use only, until it's restarted or powered off."""
    global ggleap_jwt_token
    import requests as _req
    if not machine_uuid:
        return False, "no machine"
    if _ggleap_is_paused():
        return False, "GGLeap paused"
    if not ggleap_jwt_token or time.time() >= ggleap_jwt_expires_at:
        get_ggleap_jwt()
    if not ggleap_jwt_token:
        return False, "GGLeap auth failed"
    body = {"Action": "AdminMode", "MachineUuid": machine_uuid, "EndOfSession": True}
    hdrs = {"Accept": "application/json", "Content-Type": "application/json",
            "Authorization": f"Bearer {ggleap_jwt_token}"}
    _ggleap_throttle_write()
    try:
        _ggleap_count("admin-mode")
        r = _req.post(f"{GGLEAP_BASE_URL}{GGLEAP_EXECUTE_ACTION_PATH}", headers=hdrs, json=body, timeout=20)
        if r.status_code == 401:
            get_ggleap_jwt()
            hdrs["Authorization"] = f"Bearer {ggleap_jwt_token}"
            _ggleap_throttle_write()
            _ggleap_count("admin-mode")
            r = _req.post(f"{GGLEAP_BASE_URL}{GGLEAP_EXECUTE_ACTION_PATH}", headers=hdrs, json=body, timeout=20)
        if r.status_code == 204 or r.ok:
            return True, None
        return False, f"GGLeap {r.status_code}: {(r.text or '')[:150]}"
    except _req.exceptions.RequestException as e:
        return False, str(e)

# ============ GGLEAP GROUP SYNC (Varsity after-hours access group) ============
# Moves a player's real GGLeap account into the "Varsity" user group so they get
# after-hours game-pass access, matched by the PNW/Purdue email already on their
# roster. GGLeap allows only ~20 requests/minute account-wide (shared with the
# kiosk PC lock/unlock system) — every call this feature makes goes through the
# single app-wide _ggleap_throttle_write() pacing gate, so a full sync can never
# combine with other GGLeap traffic to burst past that, no matter what triggers it.

GGLEAP_GROUPSYNC_SETTINGS_FILE = os.path.join(DATA_DIR, "ggleap_groupsync_settings.json")
GGLEAP_USER_UUID_CACHE_FILE = os.path.join(DATA_DIR, "ggleap_user_uuid_cache.json")
GGLEAP_VARSITY_MEMBERS_FILE = os.path.join(DATA_DIR, "ggleap_varsity_members.json")
GGLEAP_GROUPSYNC_ISSUES_FILE = os.path.join(DATA_DIR, "ggleap_groupsync_issues.json")
GGLEAP_GROUPS_CACHE_TTL = 3600  # groups barely change; refresh hourly

# purdue.edu and pnw.edu are the same identity with a different suffix (same
# pattern already used for the arena kiosk check-in) — a roster email on one
# domain should still match a GGLeap account registered under the other.
GGLEAP_EQUIV_EMAIL_DOMAINS = ("purdue.edu", "pnw.edu")

_ggleap_groups_cache = {"by_name": {}, "fetched_at": 0.0}
_ggleap_groups_cache_lock = threading.Lock()
_ggleap_rl_context = threading.local()  # tracks which job (if any) the CURRENT thread's rate-limit waits belong to

def load_ggleap_groupsync_settings():
    return load_json_file(GGLEAP_GROUPSYNC_SETTINGS_FILE, {
        "enabled": False, "varsity_group_name": "Esports", "default_group_name": "Default"
    })

def save_ggleap_groupsync_settings(data):
    save_json_file(GGLEAP_GROUPSYNC_SETTINGS_FILE, data)

def _ggleap_varsity_members_load():
    """Our own record of who WE moved into the Varsity GGLeap group, keyed by
    email. GGLeap has no "list group members" endpoint, so this local record is
    the only source of truth for the removal/reconciliation phase — it never
    touches anyone this tool didn't itself move in."""
    return load_json_file(GGLEAP_VARSITY_MEMBERS_FILE, {})

def _ggleap_varsity_members_save(members):
    save_json_file(GGLEAP_VARSITY_MEMBERS_FILE, members)

def _ggleap_issues_load():
    return load_json_file(GGLEAP_GROUPSYNC_ISSUES_FILE, {"issues": []})

def _ggleap_issues_save(data):
    save_json_file(GGLEAP_GROUPSYNC_ISSUES_FILE, data)

GGLEAP_ISSUES_RETENTION_DAYS = 30

def _ggleap_issues_prune(data):
    """Drops resolved/dismissed issues older than the retention window in-place
    so the list never grows forever. Open issues are never auto-removed — only
    staff resolving/dismissing (or the manual "Clear Resolved" button) does that.
    Returns True if anything was removed (so the caller knows whether to save)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=GGLEAP_ISSUES_RETENTION_DAYS)
    kept = []
    for issue in data["issues"]:
        if issue.get("status") == "open":
            kept.append(issue)
            continue
        try:
            updated = datetime.fromisoformat(issue.get("updated_at", ""))
        except (ValueError, TypeError):
            kept.append(issue)
            continue
        if updated > cutoff:
            kept.append(issue)
    removed = len(data["issues"]) != len(kept)
    data["issues"] = kept
    return removed

def _ggleap_issue_upsert(job_id, issue_type, username, email, reason, user_id=None):
    """Records a problem so staff can see exactly who/why a sync had trouble and
    resolve or dismiss it from Settings. Re-uses the same open issue for the same
    person+problem across runs instead of piling up duplicates every sync."""
    data = _ggleap_issues_load()
    now = datetime.now(timezone.utc).isoformat()
    email_key = (email or "").strip().lower()
    for issue in data["issues"]:
        if issue.get("status") == "open" and issue.get("type") == issue_type and (issue.get("email") or "").strip().lower() == email_key:
            issue["job_id"] = job_id
            issue["reason"] = reason
            issue["username"] = username or issue.get("username")
            issue["user_id"] = user_id or issue.get("user_id")
            issue["updated_at"] = now
            issue["occurrences"] = issue.get("occurrences", 1) + 1
            _ggleap_issues_save(data)
            return issue
    issue = {
        "id": f"ggissue_{uuid.uuid4().hex[:10]}",
        "job_id": job_id,
        "type": issue_type,  # lookup_failed | move_failed | removal_failed
        "username": username,
        "email": email,
        "user_id": user_id,
        "reason": reason,
        "status": "open",
        "occurrences": 1,
        "created_at": now,
        "updated_at": now,
    }
    data["issues"].append(issue)
    _ggleap_issues_save(data)
    return issue

def _ggleap_groupsync_wait_for_slot():
    """Delegates to the single app-wide GGLeap pacing gate (_ggleap_throttle_write)
    instead of keeping a separate per-feature limiter — see that function's
    docstring for why a shared gate is required, not just a per-feature one."""
    _ggleap_throttle_write()

def _ggleap_groupsync_headers():
    if not ggleap_jwt_token or time.time() >= ggleap_jwt_expires_at:
        get_ggleap_jwt()
    return {"Accept": "application/json", "Content-Type": "application/json",
            "Authorization": f"Bearer {ggleap_jwt_token}"}

def _ggleap_request(method, url, count_kind, **kwargs):
    """Shared HTTP call for every GGLeap group-sync request: paces through the
    single app-wide gate, refreshes the JWT once on 401, and retries (honoring
    a Retry-After header if GGLeap sends one) up to twice on 429 before giving
    up — a stray 429 (e.g. another feature calling GGLeap at the same instant)
    no longer permanently fails a player."""
    r = None
    for attempt in range(3):
        _ggleap_groupsync_wait_for_slot()
        _ggleap_count(count_kind)
        r = requests.request(method, url, headers=_ggleap_groupsync_headers(), timeout=20, **kwargs)
        if r.status_code == 401 and attempt == 0:
            get_ggleap_jwt()
            continue
        if r.status_code == 429 and attempt < 2:
            retry_after = r.headers.get("Retry-After")
            try:
                wait = float(retry_after) if retry_after else _GGLEAP_WRITE_INTERVAL * 4
            except ValueError:
                wait = _GGLEAP_WRITE_INTERVAL * 4
            time.sleep(min(max(wait, 1), 30))
            continue
        return r
    return r

def _ggleap_get_groups(force=False):
    """Returns ({group_name: group_uuid}, error). Cached for an hour since groups
    barely change — avoids spending a rate-limited request per sync run."""
    with _ggleap_groups_cache_lock:
        if not force and _ggleap_groups_cache["by_name"] and (time.time() - _ggleap_groups_cache["fetched_at"] < GGLEAP_GROUPS_CACHE_TTL):
            return dict(_ggleap_groups_cache["by_name"]), None
    if _ggleap_is_paused():
        return {}, "GGLeap paused"
    try:
        r = _ggleap_request("GET", f"{GGLEAP_BASE_URL}/user-groups/list_v2", "groups-list")
        r.raise_for_status()
        groups = r.json().get("Groups", [])
        by_name = {g.get("Name"): g.get("GroupUuid") for g in groups if g.get("Name")}
        with _ggleap_groups_cache_lock:
            _ggleap_groups_cache["by_name"] = by_name
            _ggleap_groups_cache["fetched_at"] = time.time()
        return by_name, None
    except Exception as e:
        return {}, str(e)

def _ggleap_user_uuid_cache_load():
    return load_json_file(GGLEAP_USER_UUID_CACHE_FILE, {})

def _ggleap_user_uuid_cache_save(cache):
    save_json_file(GGLEAP_USER_UUID_CACHE_FILE, cache)

def _ggleap_lookup_user_by_email(email, cache=None):
    """Returns (uuid, error). Checks/updates a local disk cache first since a
    GGLeap user's UUID never changes — avoids re-spending a rate-limited request
    on someone already looked up in a previous sync. If the roster email is on
    purdue.edu or pnw.edu and isn't found, also tries the other domain (same
    mailbox name) before giving up, since they're the same identity to GGLeap."""
    email_key = (email or "").strip().lower()
    if not email_key:
        return None, "no email on file"
    own_cache = cache is None
    if cache is None:
        cache = _ggleap_user_uuid_cache_load()
    cached = cache.get(email_key)
    if cached and cached.get("uuid"):
        return cached["uuid"], None

    def _raw_lookup(addr):
        if _ggleap_is_paused():
            return None, "GGLeap paused"
        try:
            r = _ggleap_request("GET", f"{GGLEAP_BASE_URL}/users/user-details", "user-details", params={"Email": addr})
            # GGLeap returns 400 (not 404) with {"Error":"User not found."} for a
            # non-existent email — treat both as a clean "no account" result.
            if r.status_code in (400, 404):
                return None, "no GGLeap account with that email"
            r.raise_for_status()
            user = r.json().get("User") or {}
            uuid_val = user.get("Uuid")
            return uuid_val, (None if uuid_val else "GGLeap returned no Uuid")
        except Exception as e:
            return None, str(e)

    uuid_val, err = _raw_lookup(email_key)
    if not uuid_val:
        local, _, domain = email_key.partition("@")
        if domain in GGLEAP_EQUIV_EMAIL_DOMAINS:
            for alt_domain in GGLEAP_EQUIV_EMAIL_DOMAINS:
                if alt_domain == domain:
                    continue
                alt_uuid, alt_err = _raw_lookup(f"{local}@{alt_domain}")
                if alt_uuid:
                    uuid_val, err = alt_uuid, None
                    break
    if uuid_val:
        cache[email_key] = {"uuid": uuid_val, "cached_at": datetime.now(timezone.utc).isoformat()}
        if own_cache:
            _ggleap_user_uuid_cache_save(cache)
    return uuid_val, err

def _ggleap_move_users_to_group(user_uuids, group_uuid):
    """Moves up to 20 UserUuids into the given group in a single call. Returns (ok, error)."""
    if not user_uuids:
        return True, None
    if _ggleap_is_paused():
        return False, "GGLeap paused"
    try:
        r = _ggleap_request("POST", f"{GGLEAP_BASE_URL}/user-groups/apply-free-group", "apply-group",
                             json={"UserUuids": user_uuids, "UserGroupUuid": group_uuid})
        if r.status_code == 204 or r.ok:
            return True, None
        return False, f"GGLeap {r.status_code}: {(r.text or '')[:150]}"
    except Exception as e:
        return False, str(e)

def _update_job_progress(job_id, updates):
    """Same read-modify-write pattern main.py's bot process uses for the Discord
    sync job, writing to the SAME job_progress.json — so this Flask-side job shows
    up in the same /api/jobs/progress/<id> the frontend already polls."""
    if not job_id:
        return
    progress_data = load_json_file(JOB_PROGRESS_FILE, {})
    if job_id in progress_data:
        progress_data[job_id].update(updates)
        progress_data[job_id]["updated_at"] = datetime.now(timezone.utc).isoformat()
        save_json_file(JOB_PROGRESS_FILE, progress_data)

def _run_ggleap_groupsync_job(job_id, players, allow_removal=False, varsity_group_name=None, default_group_name=None):
    """players: list of {"user_id","username","email","player_type"} — every player
    CURRENTLY on the roster as Varsity (the full desired-state set for this run).
    Runs entirely in a background thread, rate-limited to GGLeap's real 20 req/min
    cap — a full roster can take a few minutes, which is expected and disclosed.

    If allow_removal is True, also reconciles: anyone WE previously moved into the
    Varsity group (tracked locally, since GGLeap has no "list members" endpoint)
    who is no longer in `players` gets moved back to the Default group and is
    dropped from our local tracking file."""
    _ggleap_rl_context.job_id = job_id   # lets rate-limit waits report live status for THIS job
    settings = load_ggleap_groupsync_settings()
    varsity_group_name = (varsity_group_name or settings.get("varsity_group_name") or "Varsity").strip()
    default_group_name = (default_group_name or settings.get("default_group_name") or "Default").strip()
    groups, err = _ggleap_get_groups()
    if err or varsity_group_name not in groups:
        _update_job_progress(job_id, {
            "status": "failed",
            "current_step": f"Could not find GGLeap group '{varsity_group_name}'" + (f": {err}" if err else ""),
            "error": err or f"Group '{varsity_group_name}' not found in GGLeap",
        })
        _ggleap_rl_context.job_id = None
        return
    if allow_removal and default_group_name not in groups:
        _update_job_progress(job_id, {
            "status": "failed",
            "current_step": f"Could not find GGLeap group '{default_group_name}' for removals",
            "error": f"Group '{default_group_name}' not found in GGLeap",
        })
        _ggleap_rl_context.job_id = None
        return
    varsity_group_uuid = groups[varsity_group_name]
    default_group_uuid = groups.get(default_group_name)

    uuid_cache = _ggleap_user_uuid_cache_load()
    varsity_members = _ggleap_varsity_members_load()
    total = len(players)
    matched = []  # list of (player_dict, uuid)
    not_found = []
    def _auto_resolve(email_key, issue_type):
        """Self-contained load/mutate/save so it never clobbers issues written
        concurrently by _ggleap_issue_upsert (both hit the same JSON file)."""
        data = _ggleap_issues_load()
        changed = False
        for iss in data["issues"]:
            if iss.get("status") == "open" and iss.get("type") == issue_type and (iss.get("email") or "").strip().lower() == email_key:
                iss["status"] = "resolved"
                iss["updated_at"] = datetime.now(timezone.utc).isoformat()
                iss["resolution"] = "auto (succeeded on a later sync)"
                changed = True
        if changed:
            _ggleap_issues_save(data)
    _update_job_progress(job_id, {
        "status": "running", "phase": "lookup", "total_players": total,
        "current_step": f"Looking up {total} player(s) on GGLeap...",
        "completed_operations": 0,
    })
    for i, p in enumerate(players):
        email_key = (p.get("email") or "").strip().lower()
        uuid_val, lerr = _ggleap_lookup_user_by_email(p.get("email"), cache=uuid_cache)
        if uuid_val:
            matched.append((p, uuid_val))
            _auto_resolve(email_key, "lookup_failed")
        else:
            not_found.append({"username": p.get("username"), "email": p.get("email"), "reason": lerr})
            _ggleap_issue_upsert(job_id, "lookup_failed", p.get("username"), p.get("email"), lerr, user_id=p.get("user_id"))
        _update_job_progress(job_id, {
            "completed_operations": i + 1,
            "current_step": f"Looked up {i + 1}/{total}: {p.get('username')}",
            "not_found_count": len(not_found),
        })
    _ggleap_user_uuid_cache_save(uuid_cache)

    moved = 0
    move_errors = []
    _update_job_progress(job_id, {"phase": "moving", "current_step": f"Moving {len(matched)} player(s) into '{varsity_group_name}'..."})
    for i in range(0, len(matched), 20):
        chunk = matched[i:i + 20]
        ok, merr = _ggleap_move_users_to_group([u for _, u in chunk], varsity_group_uuid)
        if ok:
            moved += len(chunk)
            for p, u in chunk:
                email_key = (p.get("email") or "").strip().lower()
                if email_key:
                    varsity_members[email_key] = {"uuid": u, "username": p.get("username"), "moved_at": datetime.now(timezone.utc).isoformat()}
                    _auto_resolve(email_key, "move_failed")
        else:
            # A single bad/stale UUID anywhere in the batch fails the WHOLE batch —
            # retry this chunk one user at a time so everyone else still goes
            # through, and only the genuinely bad user(s) get flagged.
            for p, u in chunk:
                ok1, err1 = _ggleap_move_users_to_group([u], varsity_group_uuid)
                if ok1:
                    moved += 1
                    email_key = (p.get("email") or "").strip().lower()
                    if email_key:
                        varsity_members[email_key] = {"uuid": u, "username": p.get("username"), "moved_at": datetime.now(timezone.utc).isoformat()}
                        _auto_resolve(email_key, "move_failed")
                else:
                    move_errors.append(err1)
                    _ggleap_issue_upsert(job_id, "move_failed", p.get("username"), p.get("email"), err1, user_id=p.get("user_id"))
                    # "User not found" means our cached UUID is stale (account was
                    # recreated on GGLeap's side) — drop it so the next sync looks it up fresh.
                    email_key = (p.get("email") or "").strip().lower()
                    if email_key and "not found" in (err1 or "").lower():
                        uuid_cache.pop(email_key, None)
        _update_job_progress(job_id, {
            "current_step": f"Moved {moved}/{len(matched)} into '{varsity_group_name}'",
            "moved_count": moved,
        })
    _ggleap_user_uuid_cache_save(uuid_cache)
    _ggleap_varsity_members_save(varsity_members)

    removed = 0
    removal_errors = []
    if allow_removal:
        current_emails = {(p.get("email") or "").strip().lower() for p, _ in matched}
        stale = [(email, info) for email, info in varsity_members.items() if email not in current_emails]
        _update_job_progress(job_id, {"phase": "removing", "current_step": f"Checking {len(stale)} previously-synced player(s) no longer on the roster..."})
        stale_uuids = [info["uuid"] for _, info in stale if info.get("uuid")]
        for i in range(0, len(stale_uuids), 20):
            chunk_pairs = stale[i:i + 20]
            chunk_uuids = [info["uuid"] for _, info in chunk_pairs]
            ok, rerr = _ggleap_move_users_to_group(chunk_uuids, default_group_uuid)
            if ok:
                removed += len(chunk_pairs)
                for email_key, _ in chunk_pairs:
                    _auto_resolve(email_key, "removal_failed")
            else:
                # Same batch-cascade issue as the move loop above — retry individually.
                for email_key, info in chunk_pairs:
                    ok1, err1 = _ggleap_move_users_to_group([info["uuid"]], default_group_uuid)
                    if ok1:
                        removed += 1
                        _auto_resolve(email_key, "removal_failed")
                    else:
                        removal_errors.append(err1)
                        _ggleap_issue_upsert(job_id, "removal_failed", info.get("username"), email_key, err1)
            _update_job_progress(job_id, {
                "current_step": f"Moved {removed}/{len(stale_uuids)} back to '{default_group_name}'",
                "removed_count": removed,
            })
        # Only drop from tracking the ones actually confirmed moved (whole batches on success)
        if not removal_errors:
            for email, _ in stale:
                varsity_members.pop(email, None)
            _ggleap_varsity_members_save(varsity_members)

    open_issues = len([i for i in _ggleap_issues_load()["issues"] if i.get("status") == "open"])
    summary_parts = [f"Moved {moved} into '{varsity_group_name}'"]
    if allow_removal:
        summary_parts.append(f"{removed} moved back to '{default_group_name}'")
    summary_parts.append(f"{len(not_found)} not found on GGLeap")
    if move_errors or removal_errors:
        summary_parts.append(f"{len(move_errors) + len(removal_errors)} batch error(s)")
    summary = "Done — " + ", ".join(summary_parts) + "."
    if open_issues:
        summary += f" {open_issues} issue(s) need review — see GGLeap Sync Issues in Settings."

    _update_job_progress(job_id, {
        "status": "completed",
        "phase": "done",
        "current_step": summary,
        "moved_count": moved,
        "removed_count": removed,
        "not_found": not_found,
        "errors": move_errors + removal_errors,
        "open_issues": open_issues,
        "rate_limit_cooldown": False,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    })
    _ggleap_rl_context.job_id = None

@app.route('/api/settings/ggleap-groupsync', methods=['GET', 'POST'])
@api_auth_required
def api_settings_ggleap_groupsync():
    """View / update the GGLeap Varsity group-sync toggle + target group names."""
    if request.method == 'GET':
        return jsonify(load_ggleap_groupsync_settings())
    if not has_perm('settings.manage'):
        return jsonify({"success": False, "error": "Permission denied"}), 403
    data = request.json or {}
    settings = {
        "enabled": bool(data.get("enabled", False)),
        "varsity_group_name": (data.get("varsity_group_name") or "Varsity").strip()[:80],
        "default_group_name": (data.get("default_group_name") or "Default").strip()[:80],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    save_ggleap_groupsync_settings(settings)
    return jsonify({"success": True, "message": "Saved."})

@app.route('/api/settings/ggleap-groupsync/groups', methods=['GET'])
@api_auth_required
def api_settings_ggleap_groupsync_groups():
    """Real GGLeap group names for the settings dropdown (read-only, cached hourly)."""
    groups, err = _ggleap_get_groups()
    if err:
        return jsonify({"success": False, "error": err, "groups": []})
    return jsonify({"success": True, "groups": sorted(groups.keys())})

@app.route('/api/settings/ggleap-groupsync/issues', methods=['GET'])
@api_auth_required
def api_settings_ggleap_groupsync_issues():
    """List sync problems (who + why) so staff can review, resolve, or dismiss them."""
    data = _ggleap_issues_load()
    if _ggleap_issues_prune(data):
        _ggleap_issues_save(data)
    issues = sorted(data["issues"], key=lambda i: i.get("updated_at", ""), reverse=True)
    open_count = len([i for i in issues if i.get("status") == "open"])
    return jsonify({"success": True, "issues": issues, "open_count": open_count})

@app.route('/api/settings/ggleap-groupsync/issues/<issue_id>', methods=['POST'])
@api_auth_required
def api_settings_ggleap_groupsync_issue_update(issue_id):
    """Mark a GGLeap sync issue resolved, dismissed, or reopened."""
    if not has_perm('settings.manage'):
        return jsonify({"success": False, "error": "Permission denied"}), 403
    new_status = (request.json or {}).get("status")
    if new_status not in ("resolved", "dismissed", "open"):
        return jsonify({"success": False, "error": "Invalid status"}), 400
    data = _ggleap_issues_load()
    for issue in data["issues"]:
        if issue.get("id") == issue_id:
            issue["status"] = new_status
            issue["updated_at"] = datetime.now(timezone.utc).isoformat()
            issue["resolution"] = f"marked {new_status} by staff" if new_status != "open" else None
            _ggleap_issues_save(data)
            return jsonify({"success": True, "issue": issue})
    return jsonify({"success": False, "error": "Issue not found"}), 404

@app.route('/api/settings/ggleap-groupsync/issues/clear-resolved', methods=['POST'])
@api_auth_required
def api_settings_ggleap_groupsync_issues_clear():
    """Bulk-remove every resolved/dismissed issue right now (open issues are never
    touched) so the list doesn't slowly fill up with old, already-handled entries."""
    if not has_perm('settings.manage'):
        return jsonify({"success": False, "error": "Permission denied"}), 403
    data = _ggleap_issues_load()
    before = len(data["issues"])
    data["issues"] = [i for i in data["issues"] if i.get("status") == "open"]
    removed = before - len(data["issues"])
    _ggleap_issues_save(data)
    return jsonify({"success": True, "removed": removed})

# PC that is unlocked gets locked with the check-in message. We remember which PCs
# WE locked; if such a PC later shows up unlocked without having rebooted, a human
# (a worker via GGLeap, or the kiosk check-in) unlocked it — so we leave it alone
# until it reboots. A reboot (a down/boot state) resets that memory so the PC
# re-locks the moment it powers back on.
_pc_prev_state = {}        # machine_uuid -> last observed GGLeap State
_pc_we_locked = set()      # uuids we locked this power session
_pc_human_unlocked = set() # uuids a worker unlocked — don't re-lock until reboot
_pc_kiosk_unlocked = set() # uuids the kiosk check-in unlocked — re-lock if held slot lapses with no login (no-show)
_pc_session_ended = {}     # uuid -> ts: session cancelled/restarting — hide from Active Sessions until it reboots
_PC_SESSION_ENDED_TTL = 300  # safety: stop hiding after 5 min even if GGLeap still reports in-use
_ARENA_SESSION_STATES = {"UserLoggedIn", "UserLoggingIn"}  # states that mean a real student is actually on the PC
_arena_system_events = []  # ephemeral live-feed events (e.g. admin unlocks) — shown in Live Feed only, never persisted

def _arena_push_system_event(rec):
    """Record a transient Live-Feed event (not a real sign-in). Kept in memory,
    capped, and auto-dropped when it ages out of the current day."""
    _arena_system_events.append(rec)
    today = datetime.now().strftime("%Y-%m-%d")
    _arena_system_events[:] = [e for e in _arena_system_events
                               if (e.get("signed_in_at", "")[:10] == today)][-60:]

_PC_DOWN_STATES = {"Off", "StartingUp", "Restarting", "ShuttingDown"}

def _reconcile_pc_locks():
    """Keep idle Island PCs locked behind the kiosk gate while the feature is on:
    lock any unlocked idle PC, but never re-lock one a worker or the kiosk
    deliberately unlocked (until it reboots). When the feature is off, clear our
    admin locks so PCs work normally."""
    from .arena_kiosk import load_arena_config
    cfg = load_arena_config()
    enabled = bool(cfg.get("pc_lock_enabled", False))
    devices, error = _ggleap_get_machines()
    if error and not devices:
        return  # transient (e.g. 429) and no cached data yet — try again next cycle
    if enabled and not _ggleap_data_fresh():
        return  # don't lock/unlock anything based on an old snapshot
    for d in devices:
        if d.get("GgRockVm"):
            continue
        name = d.get("Name", "")
        uuid = d.get("Uuid")
        if not uuid or not _is_kiosk_pc(name):
            continue
        state = d.get("State")
        is_locked = bool(d.get("IsLocked"))
        by_admin = bool(d.get("LockedByAdmin"))
        prev_state = _pc_prev_state.get(uuid)
        _pc_prev_state[uuid] = state
        if prev_state in _ARENA_SESSION_STATES and state not in _ARENA_SESSION_STATES:
            # The student logged out — any unlock (staff, kiosk, wellness) was for
            # that session only. Forget it so the PC locks behind the kiosk again.
            _pc_we_locked.discard(uuid)
            _pc_human_unlocked.discard(uuid)
            _pc_kiosk_unlocked.discard(uuid)

        if not enabled:
            # Feature off — undo any lock we placed so PCs work normally.
            _pc_we_locked.discard(uuid)
            _pc_human_unlocked.discard(uuid)
            _pc_kiosk_unlocked.discard(uuid)
            if is_locked and by_admin:
                ok, err = _ggleap_set_screen_lock(uuid, False)
                if not ok:
                    logger.warning(f"[PCLOCK] unlock(disable) {name} failed: {err}")
            continue

        if state in _PC_DOWN_STATES:
            # Rebooting/off — forget this power session so it re-locks on next boot.
            # Also release any kiosk hold: a student who reserved this machine and
            # then it restarted must be free to pick the same or another station
            # right away (don't make them wait out the 10-minute hold).
            _pc_we_locked.discard(uuid)
            _pc_human_unlocked.discard(uuid)
            _pc_kiosk_unlocked.discard(uuid)
            _pc_clear_hold(uuid)
            continue

        if state != "ReadyForUser":
            continue  # in a session / transitioning — leave it

        # --- idle & available (ReadyForUser) ---
        if uuid in _pc_human_unlocked:
            continue  # a worker unlocked it — respect that until it reboots

        if uuid in _pc_kiosk_unlocked:
            # Unlocked for a kiosk check-in. Keep it open while the hold is live;
            # once the slot lapses and it's still sitting idle & unlocked, the guest
            # never logged in (no-show) — re-lock it behind the kiosk gate.
            if _pc_hold_active(uuid):
                continue
            if not is_locked:
                ok, err = _ggleap_set_screen_lock(uuid, True, _pc_lock_message(name))
                if ok:
                    _pc_kiosk_unlocked.discard(uuid)
                    _pc_we_locked.add(uuid)
                else:
                    logger.warning(f"[PCLOCK] no-show re-lock {name} failed: {err}")
            else:
                _pc_kiosk_unlocked.discard(uuid)
                _pc_we_locked.add(uuid)
            continue

        if is_locked:
            _pc_we_locked.add(uuid)  # locked already — remember it's ours to manage
            continue

        if uuid in _pc_we_locked:
            # We locked it earlier but it's unlocked now with no reboot seen — a
            # worker unlocked it. Respect that and stop re-locking until it reboots.
            _pc_we_locked.discard(uuid)
            _pc_human_unlocked.add(uuid)
            continue

        # Idle, unlocked, and not unlocked by a human — lock it behind the kiosk gate.
        ok, err = _ggleap_set_screen_lock(uuid, True, _pc_lock_message(name))
        if ok:
            _pc_we_locked.add(uuid)
        else:
            logger.warning(f"[PCLOCK] lock {name} failed: {err}")  # retried next cycle


# -- Wellness check timers ---------------------------------------------------
# Pure local timestamp math on every loop tick (no extra GGLeap calls) — the
# only GGLeap call this ever makes is the already-throttled screen-lock, and
# only the moment a grace period genuinely expires.
def _wellness_upcoming(cfg):
    """Players whose wellness check comes up within the next `upcoming_minutes`, soonest first.
    Uses exactly the reconciler's rules (tier hours from the logged-in time, verified student,
    kiosk PC that's logged in, no check already open) and skips anyone whose check would land
    after today's closing time. Read-only: never creates or changes a check."""
    from .arena_kiosk import _arena_is_open_now, _arena_today_entry, _parse_hhmm
    wc = cfg.get("wellness") or {}
    if not wc.get("enabled") or not _arena_is_open_now(cfg):
        return []
    try:
        within_s = max(5, min(120, int(wc.get("upcoming_minutes", 30) or 30))) * 60
    except (TypeError, ValueError):
        within_s = 1800
    thresholds = {"varsity": wc.get("varsity_hours", 4), "jv": wc.get("jv_hours", 3), "general": wc.get("general_hours", 2)}
    now = datetime.now()
    close_dt = None
    try:
        entry, _ = _arena_today_entry(cfg, now)
        day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
        close_dt = day0 + timedelta(hours=_parse_hhmm(entry.get("end"), 24.0))
    except Exception:
        pass
    try:
        pcs = {p.get("uuid"): p for p in (_fetch_ggleap_status(max_age=_ggleap_cache_ttl()).get("pcs") or [])}
    except Exception:
        return []
    busy = {c.get("machine_uuid") for c in arena_db.list_active_wellness_checks()}
    out = []
    for uid, occ in list(_arena_pc_occupants.items()):
        p = pcs.get(uid)
        if not p or uid in busy or not _is_kiosk_pc(p.get("name", "")):
            continue
        if p.get("state") != "UserLoggedIn" or not occ.get("email") or not occ.get("logged_in_at"):
            continue
        tier = occ.get("tier") or "general"
        try:
            started = datetime.fromisoformat(occ["logged_in_at"])
            due = started + timedelta(hours=float(thresholds.get(tier, thresholds["general"])))
        except Exception:
            continue
        left = (due - now).total_seconds()
        if left > within_s or left < -90:          # not soon yet / the reconciler is about to open it
            continue
        if close_dt and due > close_dt:
            continue                                # the arena closes first, so no check today
        out.append({"uuid": uid, "machine_name": p.get("name", ""), "student_name": occ.get("name", ""),
                    "tier": tier, "due_at": due.isoformat(timespec="seconds"), "due_in_s": max(0, int(left)),
                    "playing_s": max(0, int((now - started).total_seconds())),
                    "limit_s": int(float(thresholds.get(tier, thresholds["general"])) * 3600)})
    out.sort(key=lambda x: x["due_in_s"])
    return out


def _reconcile_wellness_checks():
    from .arena_kiosk import _arena_is_open_now, load_arena_config
    from .arena_public import _norm_email
    cfg = load_arena_config()
    wc = cfg.get("wellness") or {}
    if not wc.get("enabled"):
        return
    if not _arena_is_open_now(cfg):
        # Wellness checks only apply during arena hours — after close, cancel any
        # timer still ticking (pending, auto-locked or on hold) instead of letting
        # it trip after everyone's gone home. A closed sign-in also can't create new ones.
        # hold_expired is NOT a timer — it still needs the staff write-up, so it stays.
        for wcheck in arena_db.list_active_wellness_checks():
            if wcheck["status"] == "hold_expired":
                continue
            arena_db.resolve_wellness_check(wcheck["id"], "closed", "", "System")
            arena_db.add_wellness_event(wcheck["id"], "closed", "System",
                                         "Arena closed — wellness check cancelled")
        return
    now = datetime.now()
    for wcheck in arena_db.list_active_wellness_checks():
        if wcheck["status"] != "on_hold":
            continue
        try:
            hold_dt = datetime.fromisoformat(wcheck["hold_until"])
        except Exception:
            hold_dt = None
        if hold_dt and now >= hold_dt and (wcheck.get("hold_reason") or "") == "Student is not at Machine":
            # Leaving the Arena policy: they left (class, etc.) and didn't come back. End the
            # session, release the wellness lock, and record the check as COMPLETED, not a refusal.
            uid = wcheck.get("machine_uuid")
            if uid:
                try:
                    _arena_cancel_session_internal(uid)
                except Exception as e:
                    logger.warning(f"[WELLNESS] ending the away session on {wcheck['machine_name']} failed: {e}")
                try:
                    _ggleap_set_screen_lock(uid, False)
                    _pc_we_locked.discard(uid)
                except Exception as e:
                    logger.warning(f"[WELLNESS] releasing the hold lock on {wcheck['machine_name']} failed: {e}")
            desc = "Student has completed the wellness check under the Leaving the Arena policy: they were away from the station (for example, they left for class) and didn't return before the hold ended, so their session was ended. Not a refusal."
            arena_db.resolve_wellness_check(wcheck["id"], "completed", desc, "System")
            arena_db.add_wellness_event(wcheck["id"], "completed_left_arena", "System", desc)
            arena_db.log_staff_action("System", "wellness_left_arena", wcheck["machine_name"],
                                      f"{wcheck['student_name'] or 'Student'} didn't return to {wcheck['machine_name'] or 'their station'}: "
                                      "session ended, wellness check completed (Leaving the Arena policy)")
            continue
        if hold_dt and now >= hold_dt:
            arena_db.expire_wellness_hold(wcheck["id"])
            arena_db.add_wellness_event(wcheck["id"], "hold_expired", "System",
                                         f"Student did not return ({wcheck['hold_reason']}) — "
                                         "converted to a refusal; staff write-up required")
            from .site_hooks import notify_directors
            notify_directors("wellness", "Wellness hold ran out",
                             f"{wcheck['student_name'] or 'A student'} didn't return to {wcheck['machine_name'] or 'their station'} "
                             f"({wcheck['hold_reason'] or 'unable to complete'}). It's now a refusal and a report is needed.",
                             link="/arena/wellness", dedupe_key=f"wellness-hold:{wcheck['id']}")
    devices, error = _ggleap_get_machines()
    if error and not devices:
        return
    if not _ggleap_data_fresh():
        return   # GGLeap isn't answering — never start/lock/close checks off an old snapshot
    _reconcile_occupants()   # make sure logouts are applied before deciding anything
    now = datetime.now()
    thresholds = {
        "varsity": wc.get("varsity_hours", 4),
        "jv": wc.get("jv_hours", 3),
        "general": wc.get("general_hours", 2),
    }
    grace_minutes = wc.get("grace_minutes", 15)
    lock_message = wc.get("lock_message") or "Your Wellness Check is Due. Please see the Student Worker on Duty."

    live_uuids = set()
    for d in devices:
        if d.get("GgRockVm"):
            continue
        machine_uuid = d.get("Uuid")
        name = d.get("Name", "")
        if not machine_uuid or not _is_kiosk_pc(name):
            continue
        if d.get("State") != "UserLoggedIn":
            continue
        live_uuids.add(machine_uuid)
        occ = _arena_pc_occupants.get(machine_uuid)
        if not occ or not occ.get("email") or not occ.get("logged_in_at"):
            continue  # no verified, logged-in student to wellness-check
        if d.get("UserUuid") and occ.get("ggleap_user") and d.get("UserUuid") != occ["ggleap_user"]:
            continue  # someone else is on this PC now
        tier = occ.get("tier") or "general"
        threshold_hours = thresholds.get(tier, thresholds["general"])
        try:
            started = datetime.fromisoformat(occ["logged_in_at"])
        except Exception:
            continue
        existing = arena_db.get_active_wellness_for_machine(machine_uuid)
        if existing:
            if existing["status"] == "pending":
                try:
                    grace_dt = datetime.fromisoformat(existing["grace_deadline"])
                except Exception:
                    grace_dt = None
                if grace_dt and now >= grace_dt:
                    ok, err = _ggleap_set_screen_lock(machine_uuid, True, lock_message)
                    if ok:
                        arena_db.mark_wellness_auto_locked(existing["id"])
                        arena_db.add_wellness_event(existing["id"], "auto_locked", "System",
                                                     "Grace period expired — station auto-locked")
                        from .site_hooks import notify_directors
                        notify_directors("wellness", "Wellness check missed",
                                         f"Nobody checked on {existing['student_name'] or 'a student'} at {name} in time, so the station locked itself.",
                                         link="/arena/wellness", dedupe_key=f"wellness-locked:{existing['id']}")
                    else:
                        logger.warning(f"[WELLNESS] auto-lock {name} failed: {err}")
            continue
        elapsed_hours = (now - started).total_seconds() / 3600.0
        if elapsed_hours >= threshold_hours:
            due_at = now.isoformat(timespec="seconds")
            grace_deadline = (now + timedelta(minutes=grace_minutes)).isoformat(timespec="seconds")
            wid = arena_db.add_wellness_check(
                machine_uuid, name, occ.get("name", ""), occ.get("email", ""), tier,
                occ["logged_in_at"], due_at, grace_deadline,
            )
            arena_db.add_wellness_event(wid, "created", "System", f"{threshold_hours}h threshold reached")

    # A session that ended (logout/cancel) before staff got to it — close the
    # stale check out instead of leaving it pending forever. Holds/expired holds
    # keep the station locked and must be resolved by staff, so they're skipped.
    for wcheck in arena_db.list_active_wellness_checks():
        if wcheck["status"] in ("on_hold", "hold_expired"):
            continue
        occ = _arena_pc_occupants.get(wcheck["machine_uuid"])
        same_student = bool(occ) and _norm_email(occ.get("email")) == _norm_email(wcheck.get("student_email"))
        if wcheck["machine_uuid"] not in live_uuids or not same_student:
            arena_db.resolve_wellness_check(wcheck["id"], "session_ended", "", "System")
            arena_db.add_wellness_event(wcheck["id"], "session_ended", "System",
                                         "Student logged out before the check was resolved")


def _reconcile_session_times():
    """Record how long each student was logged in (login→logout) to their profile.
    Pure local bookkeeping off the shared machines cache — no extra GGLeap calls.
    Also prunes rows past the configured retention window (default 30 days)."""
    from .arena_kiosk import load_arena_config
    global _last_session_purge
    devices, error = _ggleap_get_machines()
    if error and not devices:
        return
    now = datetime.now()
    live = {}
    for d in devices:
        if d.get("GgRockVm"):
            continue
        uuid = d.get("Uuid")
        name = d.get("Name", "")
        if not uuid or not _is_kiosk_pc(name):
            continue
        if d.get("State") != "UserLoggedIn":
            continue
        occ = _arena_pc_occupants.get(uuid)
        if not occ or not occ.get("email"):
            continue  # unknown identity — can't attribute the time
        live[uuid] = (name, occ)
        tracked = _arena_session_track.get(uuid)
        if not tracked:
            # After a restart, pick up from the saved session start instead of "now".
            start = now
            if occ.get("session_started_at"):
                try:
                    s = datetime.fromisoformat(occ["session_started_at"])
                    if s <= now and (now - s).total_seconds() < 24 * 3600:
                        start = s
                except (ValueError, TypeError):
                    pass
            _arena_session_track[uuid] = {
                "email": occ["email"], "name": occ.get("name", ""),
                "machine": name, "started_at": start.isoformat(timespec="seconds"),
            }
        elif tracked["email"] != occ["email"]:
            # Seat changed hands without a reboot gap — bank the old session, start fresh.
            _finalize_session(uuid, tracked, now)
            _arena_session_track[uuid] = {
                "email": occ["email"], "name": occ.get("name", ""),
                "machine": name, "started_at": now.isoformat(timespec="seconds"),
            }

    for uuid, tracked in list(_arena_session_track.items()):
        if uuid not in live:
            _finalize_session(uuid, tracked, now)
            _arena_session_track.pop(uuid, None)

    # Retention prune — at most once an hour.
    if (_t_now() - _last_session_purge) > 3600:
        _last_session_purge = _t_now()
        try:
            days = int(load_arena_config().get("profile_history_days", 0))
            arena_db.purge_old_session_times(days)
        except Exception as e:
            logger.warning(f"[SESSIONTIME] purge error: {e}")


def _finalize_session(uuid, tracked, now):
    try:
        started = datetime.fromisoformat(tracked["started_at"])
    except Exception:
        return
    seconds = int((now - started).total_seconds())
    if seconds < _MIN_SESSION_SECONDS:
        return
    try:
        arena_db.add_session_time(tracked.get("machine", ""), tracked.get("name", ""),
                                  tracked["email"], tracked["started_at"],
                                  now.isoformat(timespec="seconds"), seconds)
    except Exception as e:
        logger.warning(f"[SESSIONTIME] record error: {e}")


def _t_now():
    import time as _t
    return _t.time()


def _reconcile_equipment_after_close():
    """Once per day, 10 minutes after today's closing time, put a bell notification
    in Nova if any equipment is still checked out or pulled for arena use."""
    from .site_hooks import add_live_notification
    from .arena_kiosk import load_arena_config
    from .signage import _signage_hours_ms
    cfg = load_arena_config()
    hrs = _signage_hours_ms(cfg)
    close_ms = hrs.get("close")
    if not close_ms:
        return
    now = datetime.now()
    if now.timestamp() * 1000 < close_ms + 10 * 60 * 1000:
        return
    today = now.strftime("%Y-%m-%d")
    if get_after_close_flag() == today:
        return
    set_after_close_flag(today)   # one reminder per day, even if nothing is out
    out = get_active_checkouts()
    if not out:
        return
    people = [c for c in out if c.get("checkout_type") != "arena"]
    arena = [c for c in out if c.get("checkout_type") == "arena"]
    held = sum(1 for c in people if c.get("id_held"))
    qty = sum(int(c.get("quantity") or 0) for c in out)
    parts = [f"{int(c.get('quantity') or 0)}× {c.get('item_name')} — {c.get('checked_out_to')}" for c in people[:5]]
    parts += [f"{int(c.get('quantity') or 0)}× {c.get('item_name')} — arena use ({c.get('purpose') or 'no reason'})" for c in arena[:3]]
    more = len(out) - len(parts)
    msg = "; ".join(parts) + (f"; +{more} more" if more > 0 else "")
    if held:
        msg += f". {held} ID{'s are' if held != 1 else ' is'} still being held at the desk."
    add_live_notification("warning", f"{qty} item{'s' if qty != 1 else ''} still checked out after closing", msg, link="/arena/inventory#checked-out")
    logger.info(f"[EQUIPMENT] after-close reminder: {len(out)} open checkout(s)")


_pc_lock_thread_started = False

def _weekly_report_tick():
    from .weekly_report import tick
    tick()


def _start_pc_lock_thread():
    """Start the background PC-lock reconcile loop once per process."""
    from .bookings import _reconcile_bookings
    global _pc_lock_thread_started
    if _pc_lock_thread_started:
        return
    _pc_lock_thread_started = True

    def _state_worker():
        # Logouts, wellness and session times: pure bookkeeping off the shared cache,
        # so it runs often and is never stuck behind rate-limited lock commands.
        import time as _t
        _t.sleep(6)  # let the app settle before the first pass
        while True:
            for fn, tag in ((_reconcile_occupants, "OCCUPANTS"), (_reconcile_wellness_checks, "WELLNESS"),
                            (_reconcile_session_times, "SESSIONTIME"), (_reconcile_bookings, "BOOKINGS"),
                            (_reconcile_equipment_after_close, "EQUIPMENT"), (_weekly_report_tick, "WEEKLY REPORT")):
                try:
                    fn()
                except Exception as e:
                    logger.warning(f"[{tag}] loop error: {e}")
            _t.sleep(4)

    def _lock_worker():
        # Lock commands are paced by the shared GGLeap throttle (4.5 s each), so a
        # batch of locks may take a while — on its own thread it can't delay the above.
        import time as _t
        _t.sleep(8)
        while True:
            try:
                _reconcile_pc_locks()
            except Exception as e:
                logger.warning(f"[PCLOCK] loop error: {e}")
            _t.sleep(5)

    threading.Thread(target=_state_worker, daemon=True).start()
    threading.Thread(target=_lock_worker, daemon=True).start()


@app.route('/api/arena/kiosk/book', methods=['POST'])
def api_arena_kiosk_book():
    """Public: a guest picked a PC and signed in. Hold that PC at the kiosk for
    KIOSK_HOLD_MINUTES so nobody else grabs it while they walk over, and record
    the arena check-in. Play time is unlimited — the PC frees when they log out."""
    from .arena_kiosk import _arena_kiosk_cfg, _clean_str, load_arena_config
    from .bookings import _booking_kiosk_overlay, _booking_upcoming_today
    from .arena_public import (_arena_name_check, _arena_name_mismatch_response, _signin_guard, _blocked_reason,
                               _af_mask, _kiosk_email, _kiosk_pick_used, _kiosk_visit, _pick_expired_response)
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    kid = _clean_str(data.get("kioskId") or data.get("kiosk_id") or "kiosk-1", 40)
    kcfg = _arena_kiosk_cfg(cfg, kid)
    machine_uuid = _clean_str(data.get("machineUuid") or data.get("machine_uuid"), 60)

    first = arena_db.tidy_name(_clean_str(data.get("firstName") or data.get("first_name"), 60))
    last = arena_db.tidy_name(_clean_str(data.get("lastName") or data.get("last_name"), 60))
    name = arena_db.tidy_name(_clean_str(data.get("name"), 120)) or (first + " " + last).strip()
    email = _kiosk_email(data, kid)
    picked = _kiosk_pick_used(data)

    if not machine_uuid:
        return jsonify({"success": False, "error": "Please select a PC first."}), 400
    if not name:
        return jsonify({"success": False, "error": "Please enter your full name."}), 400
    if picked and not email:
        return _pick_expired_response()
    if cfg.get("require_email", True):
        domains = [d.lower().lstrip("@") for d in (cfg.get("email_domains") or [])]
        if not email or (domains and not any(email.endswith("@" + d) for d in domains)):
            allowed = " or ".join("@" + d for d in domains) if domains else "a valid email"
            return jsonify({"success": False, "error": f"Please use {allowed}."}), 400

    guard_ok, guard_msg = _signin_guard(cfg, email, name, kid, is_pc=True)
    if not guard_ok:
        return jsonify({"success": False, "error": guard_msg, "blocked": True, "reason": _blocked_reason(cfg, email)}), 403
    if _arena_name_check(cfg, email, name, kid):
        return _arena_name_mismatch_response()

    # Confirm the machine is still free and not already held by someone else.
    status = _fetch_ggleap_status()
    machine = next((p for p in status.get("pcs", []) if p.get("uuid") == machine_uuid), None)
    if not machine:
        return jsonify({"success": False, "error": "That PC is no longer listed. Please pick another."}), 404
    if not _is_kiosk_pc(machine.get("name", "")):
        return jsonify({"success": False, "error": "That PC isn't available for check-in. Please pick another."}), 409
    if machine_uuid in _arena_disabled_uuids(cfg):
        return jsonify({"success": False, "error": "That PC is temporarily out of service. Please pick another."}), 409
    if machine.get("status") != "available":
        return jsonify({"success": False, "error": "That PC was just taken. Please pick another."}), 409
    if _pc_hold_active(machine_uuid):
        return jsonify({"success": False, "error": "That PC was just reserved. Please pick another."}), 409
    if machine_uuid in _booking_kiosk_overlay():
        return jsonify({"success": False, "error": "That PC is booked for someone arriving soon. Please pick another."}), 409
    _up = _booking_upcoming_today().get(machine_uuid)
    if _up and not data.get("acceptBooking"):
        return jsonify({"success": False, "reason": "upcoming_booking", "booking_at": _up["at"],
                        "restart_at": _up["restart_at"], "restart_minutes": _up["restart_minutes"],
                        "error": f"This PC is booked at {_up['at']}. It will restart at {_up['restart_at']} "
                                 "and log you out. Please confirm or pick another PC."}), 409

    machine_name = machine.get("name", "your PC")
    prior = arena_db.find_recent_guest(email) if email else None
    returning = bool(prior)
    # Kiosk-only reservation — no GGLeap booking/lock. Just hold it locally so
    # nobody else can pick it while the guest walks over; the hold auto-expires.
    _pc_set_hold(machine_uuid, name, email, kid)
    _arena_set_occupant(machine_uuid, name, email, kid)
    # NOTE: the physical screen unlock is deliberately deferred to a separate
    # /unlock-station call the kiosk makes only after any sign-in disclaimers
    # have been shown/accepted — the station must not unlock before that.
    record = {
        "id": uuid.uuid4().hex,
        "name": name,
        "first_name": first,
        "last_name": last,
        "email": email,
        "kiosk_id": kid,
        "kiosk_label": kcfg.get("label"),
        "room": _clean_str(data.get("room"), 60) or kcfg.get("room", ""),
        "accepted_rules": True,
        "reason": f"PC Session — {machine_name}",
        "pc_session": True,
        "machine": machine_name,
        "machine_uuid": machine_uuid,
        "signed_in_at": datetime.now().isoformat(timespec="seconds"),
    }
    arena_db.add_signin(record)
    log_activity("arena_pc_reserve", "arena",
                 f"{name} reserved {machine_name} via {kcfg.get('label') or kid}")
    record["returning"] = returning
    if picked:      # the kiosk never gets the real address back
        record["email"] = _af_mask(email)
    return jsonify({
        "success": True,
        "record": record,
        "returning": returning,
        "visit": _kiosk_visit(email),
        "machine_name": machine_name,
        "hold_minutes": max(1, min(120, int(load_arena_config().get("pc_hold_minutes", KIOSK_HOLD_MINUTES)))),
    })


@app.route('/api/arena/kiosk/unlock-station', methods=['POST'])
def api_arena_kiosk_unlock_station():
    """Public: physically unlocks a just-reserved station. Called by the kiosk
    only once any sign-in disclaimers have been shown and accepted/dismissed —
    kept separate from booking so the PC can never unlock before that happens."""
    from .arena_kiosk import _clean_str, load_arena_config
    data = request.get_json(silent=True) or {}
    machine_uuid = _clean_str(data.get("machineUuid") or data.get("machine_uuid"), 60)
    if not machine_uuid:
        return jsonify({"success": False, "error": "Missing machine"}), 400
    # Only unlock a station that actually has a live hold/occupant right now —
    # stops this public endpoint from being used to unlock an arbitrary PC.
    if not _pc_hold_active(machine_uuid) and machine_uuid not in _arena_pc_occupants:
        return jsonify({"success": False, "error": "No active reservation for that station"}), 404
    if not load_arena_config().get("pc_lock_enabled", False):
        return jsonify({"success": True})  # locking isn't even enabled — nothing to do
    _pc_we_locked.discard(machine_uuid)
    _pc_human_unlocked.discard(machine_uuid)
    _pc_kiosk_unlocked.add(machine_uuid)
    ok, err = _ggleap_set_screen_lock(machine_uuid, False)
    if not ok:
        logger.warning(f"[PCLOCK] post-disclaimer unlock failed: {err}")
        return jsonify({"success": False, "error": err or "Could not unlock the machine."}), 502
    return jsonify({"success": True})


def _occupant_session_start(occ, pc_name, ggleap_user, usage):
    """When this checked-in student's session really started (local ISO). Set once and
    saved; older records (from before this clock existed) are backfilled from their
    GGLeap login in the event log, or failing that their kiosk check-in time.
    Wellness checks do NOT use this — they keep their own clock (logged_in_at)."""
    if occ.get("session_started_at"):
        return occ["session_started_at"]
    if not occ.get("logged_in_at"):
        return None
    best = None
    ev = _last_login_event(usage.get("event_log", []), pc_name, occ.get("ggleap_user") or ggleap_user)
    if ev and (occ.get("ggleap_user") or ggleap_user) and ev.get("user_uuid") == (occ.get("ggleap_user") or ggleap_user):
        best = _utc_iso_to_local_naive(ev["timestamp"])
        floor = None
        try:
            floor = datetime.fromisoformat(occ["checked_in_at"]) - timedelta(minutes=10) if occ.get("checked_in_at") else None
        except (ValueError, TypeError):
            floor = None
        if best and (datetime.now() - best).total_seconds() > 16 * 3600:
            best = None
        if best and floor and best < floor:
            best = None
    if best is None:
        try:
            best = datetime.fromisoformat(occ.get("reserved_at") or occ["logged_in_at"])
        except (ValueError, TypeError):
            return None
    if best > datetime.now():
        best = datetime.now()
    occ["session_started_at"] = best.isoformat(timespec="seconds")
    _save_arena_occupants()
    return occ["session_started_at"]


def _arena_active_sessions():
    """Build the Active Sessions list for Nova: every kiosk-managed PC that is
    currently reserved (held, walking over) or in use (logged in), with who's on
    it and how long. Combines GGLeap live state, kiosk holds, and occupant info."""
    from .arena_kiosk import load_arena_config
    import time as _t
    status = _fetch_ggleap_status()
    usage = _load_arena_usage()
    active_sessions = usage.get("active_sessions", {}) or {}
    try:
        hold_minutes = max(1, min(120, int(load_arena_config().get("pc_hold_minutes", KIOSK_HOLD_MINUTES))))
    except (ValueError, TypeError):
        hold_minutes = KIOSK_HOLD_MINUTES
    out = []
    for p in status.get("pcs", []):
        uid = p.get("uuid")
        name = p.get("name", "")
        if not _is_kiosk_pc(name):
            continue                  # office PCs never have student sessions
        st = p.get("status")          # available | in-use | offline
        state = p.get("state", "")    # raw GGLeap state
        hold = _pc_hold_active(uid)
        occ = _arena_pc_occupants.get(uid)

        # A machine only counts as an ACTIVE session when a real user is on it.
        # States like AdminMode / Restarting / StartingUp / ShuttingDown report as
        # "in-use" for booking purposes but are NOT student sessions.
        is_session = state in _ARENA_SESSION_STATES

        # Session was just cancelled/restarted — hide it until the machine actually
        # reboots and frees up (GGLeap can still report the user for a moment).
        ended_at = _pc_session_ended.get(uid)
        if ended_at is not None:
            if not is_session or (_t.time() - ended_at) > _PC_SESSION_ENDED_TTL:
                _pc_session_ended.pop(uid, None)  # reboot done (or timed out) — stop hiding
            else:
                if occ:
                    _arena_clear_occupant(uid)
                continue

        if is_session:
            sess_status = "active"    # a real user is logged in and playing
        elif hold:
            sess_status = "reserved"  # held for an arriving guest
        else:
            if occ:                   # freed up — drop stale occupant record
                _arena_clear_occupant(uid)
            continue

        who_name = who_email = ""
        varsity = False
        if hold:
            who_name = hold.get("name", "") or who_name
            who_email = hold.get("email", "") or who_email
        if occ:
            who_name = who_name or occ.get("name", "")
            who_email = who_email or occ.get("email", "")
            varsity = bool(occ.get("varsity"))

        started_at = None
        if sess_status == "active":
            sess = active_sessions.get(name)
            if occ and not hold:
                started_at = _occupant_session_start(occ, name, p.get("user_uuid"), usage)
            if not started_at and sess and sess.get("start_time"):
                started_at = sess["start_time"]
            elif not started_at and occ and occ.get("reserved_at"):
                started_at = occ["reserved_at"]
        else:  # reserved
            until = hold.get("until", _t.time()) if hold else _t.time()
            started_at = datetime.fromtimestamp(until - hold_minutes * 60).isoformat(timespec="seconds")

        hold_until = None
        if hold:
            hold_until = datetime.fromtimestamp(hold.get("until", _t.time())).isoformat(timespec="seconds")

        out.append({
            "uuid": uid,
            "machine": name,
            "status": sess_status,          # active | reserved
            "name": who_name,
            "email": who_email,
            "varsity": varsity,
            "started_at": started_at,
            "hold_until": hold_until,
        })

    def _skey(s):
        m = re.match(r"Island (\d+) S(\d+)", s["machine"], re.IGNORECASE)
        if m:
            return (0, int(m.group(1)), int(m.group(2)))
        m = re.match(r"Stage S(\d+)", s["machine"], re.IGNORECASE)
        if m:
            return (1, 0, int(m.group(1)))
        return (2, 999, 999)
    out.sort(key=_skey)
    return out


@app.route('/api/arena/sessions')
@api_perm_required('page.arena_sessions')
def api_arena_sessions():
    """Active PC sessions + full room map for the Nova PC Manager tab.
    Uses `_pc_manager_max_age()` — 8s while the arena's open (identical to the
    public kiosk cadence, so it never changes anything for students at the
    kiosks) and 45s while closed (vs the kiosk's 120s, so after-hours
    restart-testing isn't stuck waiting two minutes). It still shares the ONE
    global GGLeap cache, so this can only *shorten* the effective refresh
    cadence while someone's actively viewing this tab; it never spins up a
    separate polling loop. Worst case (this tab left open 24/7) stays under
    49% of the daily budget by design — the circuit breaker
    (`_ggleap_budget_guard`) is only an extra backstop for the unexpected.

    ?force=1 (the manual Refresh button only) bypasses the window entirely for
    that one request — a human can't click faster than the browser-side cooldown
    lets them, so this stays budget-safe while giving staff a true "check right
    now" after physically restarting a machine, instead of waiting out the window."""
    forced = request.args.get('force') in ('1', 'true', 'yes')
    resp = jsonify({"success": True, **_pc_snapshot(force=forced), "poll_seconds": _pc_poll_seconds()})
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _pc_counts(machines):
    """The ONE definition of the station counters, shared by the PC Manager and
    the signage TVs so they always show identical numbers."""
    by = lambda st: sum(1 for m in machines if m["seat_status"] == st)
    # Restarting / starting up / shutting down counts as offline — nobody can use it.
    rebooting = sum(1 for m in machines if m["seat_status"] == "maint" and m.get("state") in _PC_REBOOT_STATES)
    return {
        "available": by("available"),
        "in_use": by("active") + by("maint") - rebooting,   # a student on it, or busy (admin mode)
        "logged_in": by("active"),
        "busy": by("maint"),
        "reserved": by("reserved"),
        "offline": by("offline") + by("disabled") + rebooting,
        "rebooting": rebooting,
        "powered_off": by("offline"),
        "disabled": by("disabled"),
        "locked": sum(1 for m in machines if m["locked"] and m["seat_status"] in ("available", "reserved")),
        "unlocked_idle": sum(1 for m in machines if not m["locked"] and m["seat_status"] == "available"),
        "total": len(machines),
    }


def _secs_since(iso):
    """Seconds from an ISO timestamp (naive = server local time) to now; None if unparseable."""
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    now = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()
    return int((now - dt).total_seconds())


def _pc_snapshot(force=False):
    """Every station with its live status, who's on it and its lock state — built
    from the shared GGLeap cache (no extra API calls unless `force`)."""
    status = _fetch_ggleap_status(max_age=0 if force else _ggleap_cache_ttl())
    sessions = _arena_active_sessions()
    sess_by_uid = {s["uuid"]: s for s in sessions}
    disabled_meta = _arena_disabled_meta()
    machines = []
    for p in status.get("pcs", []):
        uid = p.get("uuid")
        name = p.get("name", "")
        ov = _pc_power_overlay(uid, p.get("state"))
        state = ov or p.get("state")
        s = None if ov else sess_by_uid.get(uid)
        m = re.match(r"^(Island\s+\d+|Stage)\s+S(\d+)", name, re.IGNORECASE)
        office = not _is_kiosk_pc(name)
        area = m.group(1).title() if m else ("Office" if office else "Other")
        seat = m.group(2) if m else name
        dis = disabled_meta.get(uid)
        if s:
            seat_status = s["status"]              # active | reserved
        elif dis:
            seat_status = "disabled"                # manually pulled from rotation — takes priority over available/offline/maint
        elif ov == "ShuttingDown":
            seat_status = "offline"
        elif ov:
            seat_status = "maint"
        elif p.get("status") == "available":
            seat_status = "available"
        elif p.get("status") == "offline":
            seat_status = "offline"
        else:
            seat_status = "maint"                  # in-use but no real session (AdminMode, restarting…)
        _is_unlocked = (uid in _pc_kiosk_unlocked or uid in _pc_human_unlocked)
        entry = {
            "uuid": uid,
            "machine": name,
            "area": area,
            "seat": seat,
            "seat_status": seat_status,
            "disabled": bool(dis),
            "disabled_since": dis.get("since") if dis else None,
            "disabled_by": dis.get("by") if dis else None,
            "locked": (not _is_unlocked) and (bool(p.get("locked")) or uid in _pc_we_locked),
            "unlocked": _is_unlocked,
            "unlocked_by": ("kiosk" if uid in _pc_kiosk_unlocked else ("staff" if uid in _pc_human_unlocked else None)),
            "varsity": bool(s["varsity"]) if s else bool(re.match(r"Stage", name, re.IGNORECASE)),
            "office": office,
            "state": state,
            "admin_mode": state == "AdminMode",
            "last_state_update": p.get("last_state_update"),
            "has_guest": bool(p.get("has_guest")),
        }
        if s:
            entry.update({
                "name": s.get("name", ""),
                "email": s.get("email", ""),
                "started_at": s.get("started_at"),
                "hold_until": s.get("hold_until"),
                "checked_in": bool(s.get("name") or s.get("email")),
                # Server-computed so the PC Manager's timers can't be skewed by a staff device's clock.
                "session_secs": _secs_since(s.get("started_at")),
                "hold_left_s": (-_secs_since(s.get("hold_until"))) if s.get("hold_until") else None,
            })
        machines.append(entry)
    # Student-facing numbers (signage + PC Manager stats) only count Island/Stage stations.
    counts = _pc_counts([m for m in machines if not m["office"]])
    counts["office"] = sum(1 for m in machines if m["office"])
    return {
        "sessions": sessions,
        "machines": machines,
        "counts": counts,
        "active": counts["logged_in"],
        "reserved": counts["reserved"],
        "available": counts["available"],
        "offline": counts["powered_off"],
        "disabled": counts["disabled"],
        "stale": bool(status.get("stale")),
        "data_age": status.get("data_age"),
        "error": status.get("error"),
        "last_updated": status.get("last_updated"),
    }


def _arena_cancel_session_internal(uid):
    """Shared logic behind 'Cancel & Restart' — also reused by the wellness
    'Student Refused' action. Returns (ok, action, name, err)."""
    status = _fetch_ggleap_status()
    machine = next((p for p in status.get("pcs", []) if p.get("uuid") == uid), None)
    if not machine:
        return False, None, None, "That station is no longer listed."
    name = machine.get("name", "the station")
    st = machine.get("status")

    if st == "in-use":
        ok, err = _ggleap_reboot_machine(uid)
        action = "restarted" if ok else "restart_failed"
        if not ok:
            _ggleap_set_screen_lock(uid, True, _pc_lock_message(name))
        if ok:
            _pc_session_ended[uid] = time.time()
            _pc_note_power(uid, "restart", machine.get("state"))
    else:
        ok, err = _ggleap_set_screen_lock(uid, True, _pc_lock_message(name))
        action = "locked" if ok else "lock_failed"
        if ok:
            _pc_we_locked.add(uid)

    _pc_clear_hold(uid)
    _pc_kiosk_unlocked.discard(uid)
    _pc_human_unlocked.discard(uid)
    _arena_clear_occupant(uid)
    return ok, action, name, err


@app.route('/api/arena/sessions/<uid>/cancel', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_session_cancel(uid):
    """Cancel a PC session. If the student is logged in ? force-restart the machine.
    If it's only reserved/unlocked (not logged in yet) ? re-lock it. Either way the
    station frees up so another machine can be selected."""
    from .arena_people import _arena_staff_name
    ok, action, name, err = _arena_cancel_session_internal(uid)
    if action is None:
        return jsonify({"success": False, "error": err}), 404
    log_activity("arena_session_cancel", "arena",
                 f"{_arena_staff_name()} cancelled session on {name} ({action})")
    if not ok:
        detail = " GGLeap could not restart the machine." if action == "restart_failed" else " GGLeap could not lock the machine."
        return jsonify({"success": False, "error": (err or "GGLeap error") + detail, "action": action}), 502
    arena_db.log_staff_action(_arena_staff_name(), "pc_cancel_restart", name, f"Cancelled session on {name} ({action})")
    return jsonify({"success": True, "action": action, "machine": name})


@app.route('/api/arena/sessions/<uid>/power', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_session_power(uid):
    """Restart or shut down a station stuck in Admin Mode — the only remote
    actions available there since there's no student session to manage."""
    from .arena_people import _arena_staff_name
    data = request.get_json(silent=True) or {}
    action = data.get("action")
    if action not in ("restart", "shutdown"):
        return jsonify({"success": False, "error": "Invalid action"}), 400
    status = _fetch_ggleap_status()
    machine = next((p for p in status.get("pcs", []) if p.get("uuid") == uid), None)
    if not machine:
        return jsonify({"success": False, "error": "That station is no longer listed."}), 404
    name = machine.get("name", "the station")
    ok, err = _ggleap_reboot_machine(uid) if action == "restart" else _ggleap_shutdown_machine(uid)
    if ok:
        _pc_note_power(uid, action, machine.get("state"))
        _pc_session_ended[uid] = time.time()
        _pc_clear_hold(uid)
        _pc_we_locked.discard(uid)
        _pc_kiosk_unlocked.discard(uid)
        _pc_human_unlocked.discard(uid)
        _arena_clear_occupant(uid)
        arena_db.log_staff_action(_arena_staff_name(), f"pc_{action}", name, f"{action.title()} {name}")
    log_activity("arena_session_power", "arena", f"{_arena_staff_name()} {action}ed {name}")
    if not ok:
        return jsonify({"success": False, "error": (err or "GGLeap error") + f" Could not {action} the machine."}), 502
    return jsonify({"success": True, "action": action, "machine": name})


_pc_bulk_jobs = {}   # job id -> {"action", "total", "done", "failed", "finished"}


def _pc_bulk_worker(job_id, action, targets, staff):
    job = _pc_bulk_jobs[job_id]
    for uid, name in targets:
        try:
            if action == "lock":
                ok, err = _ggleap_set_screen_lock(uid, True, _pc_lock_message(name))
                if ok:
                    _pc_kiosk_unlocked.discard(uid); _pc_human_unlocked.discard(uid); _pc_we_locked.add(uid)
            elif action == "unlock":
                ok, err = _ggleap_set_screen_lock(uid, False)
                if ok:
                    _pc_we_locked.discard(uid); _pc_human_unlocked.add(uid)
            else:
                before = _pc_cached_state(uid)
                ok, err = _ggleap_reboot_machine(uid) if action == "restart" else _ggleap_shutdown_machine(uid)
                if ok:
                    _pc_note_power(uid, action, before)
                    _pc_session_ended[uid] = time.time()
                    _pc_clear_hold(uid)
                    _pc_we_locked.discard(uid); _pc_kiosk_unlocked.discard(uid); _pc_human_unlocked.discard(uid)
                    _arena_clear_occupant(uid)
        except Exception as e:
            ok, err = False, str(e)
        job["done"] += 1
        if not ok:
            job["failed"].append(name)
            logger.warning(f"[PCBULK] {action} {name} failed: {err}")
    job["finished"] = True
    names = ", ".join(n for _, n in targets)
    arena_db.log_staff_action(staff, f"pc_bulk_{action}", f"{len(targets)} stations", f"{action.title()}: {names}")


@app.route('/api/arena/pcs/bulk', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_pcs_bulk():
    """Lock / unlock / restart / shut down several stations at once. Runs in the
    background (each GGLeap command is paced by the shared throttle); poll
    /api/arena/pcs/bulk/<job> for progress."""
    from .arena_people import _arena_staff_name
    data = request.get_json(silent=True) or {}
    action = data.get("action")
    if action not in ("lock", "unlock", "restart", "shutdown"):
        return jsonify({"success": False, "error": "Invalid action"}), 400
    wanted = {str(u) for u in (data.get("uuids") or [])[:60]}
    status = _fetch_ggleap_status()
    targets = [(p["uuid"], p.get("name", "")) for p in status.get("pcs", [])
               if p.get("uuid") in wanted and p.get("status") != "offline"]
    if not targets:
        return jsonify({"success": False, "error": "None of the selected stations are online."}), 400
    job_id = uuid.uuid4().hex[:12]
    for k in [k for k, j in _pc_bulk_jobs.items() if j["finished"]][:-20]:
        _pc_bulk_jobs.pop(k, None)
    _pc_bulk_jobs[job_id] = {"action": action, "total": len(targets), "done": 0, "failed": [], "finished": False}
    threading.Thread(target=_pc_bulk_worker, args=(job_id, action, targets, _arena_staff_name()), daemon=True).start()
    log_activity("arena_pc_bulk", "arena", f"{_arena_staff_name()} {action} on {len(targets)} station(s)")
    return jsonify({"success": True, "job": job_id, "total": len(targets)})


@app.route('/api/arena/pcs/bulk/<job_id>')
@api_perm_required('arena.manage')
def api_arena_pcs_bulk_status(job_id):
    job = _pc_bulk_jobs.get(job_id)
    if not job:
        return jsonify({"success": False, "error": "Unknown job"}), 404
    resp = jsonify({"success": True, **job})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/arena/sessions/<uid>/admin-mode', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_session_admin_mode(uid):
    """Put a station into GGLeap Admin Mode from PC Manager. Ends any active
    student session and locks the station for staff/admin use only, until it's
    restarted or powered off (the same recovery path as any other Admin Mode PC)."""
    from .arena_people import _arena_staff_name
    status = _fetch_ggleap_status()
    machine = next((p for p in status.get("pcs", []) if p.get("uuid") == uid), None)
    if not machine:
        return jsonify({"success": False, "error": "That station is no longer listed."}), 404
    if machine.get("state") == "AdminMode":
        return jsonify({"success": False, "error": "That station is already in Admin Mode."}), 409
    name = machine.get("name", "the station")
    ok, err = _ggleap_enable_admin_mode(uid)
    if ok:
        _pc_session_ended[uid] = time.time()
        _pc_clear_hold(uid)
        _pc_we_locked.discard(uid)
        _pc_kiosk_unlocked.discard(uid)
        _pc_human_unlocked.discard(uid)
        _arena_clear_occupant(uid)
    log_activity("arena_session_admin_mode", "arena", f"{_arena_staff_name()} enabled Admin Mode on {name}")
    if not ok:
        return jsonify({"success": False, "error": (err or "GGLeap error") + " Could not enable Admin Mode."}), 502
    return jsonify({"success": True, "machine": name})



@app.route('/api/arena/sessions/<uid>/unlock', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_session_unlock(uid):
    """Remotely unlock a single station from the Sessions map (no check-in)."""
    from .arena_people import _arena_staff_name
    status = _fetch_ggleap_status()
    machine = next((p for p in status.get("pcs", []) if p.get("uuid") == uid), None)
    if not machine:
        return jsonify({"success": False, "error": "That station is no longer listed."}), 404
    name = machine.get("name", "the station")
    _pc_we_locked.discard(uid)
    _pc_human_unlocked.add(uid)   # a staff member unlocked — don't auto re-lock until it reboots
    _pc_kiosk_unlocked.add(uid)
    _pc_session_ended.pop(uid, None)
    ok, err = _ggleap_set_screen_lock(uid, False)
    if not ok:
        return jsonify({"success": False, "error": (err or "GGLeap error") + " Could not unlock the machine."}), 502
    log_activity("arena_session_unlock", "arena", f"{_arena_staff_name()} unlocked {name}")
    arena_db.log_staff_action(_arena_staff_name(), "pc_unlock", name, f"Unlocked {name}")
    return jsonify({"success": True, "machine": name})


@app.route('/api/arena/sessions/<uid>/lock', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_session_lock(uid):
    """Re-lock a single station from the Sessions map (e.g. after an admin unlock)."""
    from .arena_people import _arena_staff_name
    status = _fetch_ggleap_status()
    machine = next((p for p in status.get("pcs", []) if p.get("uuid") == uid), None)
    if not machine:
        return jsonify({"success": False, "error": "That station is no longer listed."}), 404
    name = machine.get("name", "the station")
    _pc_kiosk_unlocked.discard(uid)
    _pc_human_unlocked.discard(uid)
    _pc_clear_hold(uid)
    _arena_clear_occupant(uid)
    ok, err = _ggleap_set_screen_lock(uid, True, _pc_lock_message(name))
    if not ok:
        return jsonify({"success": False, "error": (err or "GGLeap error") + " Could not lock the machine."}), 502
    _pc_we_locked.add(uid)
    log_activity("arena_session_lock", "arena", f"{_arena_staff_name()} locked {name}")
    arena_db.log_staff_action(_arena_staff_name(), "pc_lock", name, f"Locked {name}")
    return jsonify({"success": True, "machine": name})


@app.route('/api/arena/sessions/<uid>/disable', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_session_disable(uid):
    """Pull a specific PC out of rotation (maintenance mode). Guests and Team
    Check-In can no longer pick it, even though GGLeap still sees it as fine —
    for a machine that's physically broken, being serviced, etc. Takes effect
    immediately: the guest picker re-polls every few seconds and PC Manager
    shares the same live data, so no restart or manual refresh is needed."""
    from .arena_kiosk import load_arena_config, save_arena_config
    from .arena_people import _arena_staff_name
    status = _fetch_ggleap_status()
    machine = next((p for p in status.get("pcs", []) if p.get("uuid") == uid), None)
    name = machine.get("name", uid) if machine else uid
    cfg = load_arena_config()
    entries = [d for d in (cfg.get("disabled_machines") or []) if d.get("uuid") != uid]
    entries.append({
        "uuid": uid, "name": name,
        "since": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "by": _arena_staff_name(),
    })
    cfg["disabled_machines"] = entries
    save_arena_config(cfg)
    log_activity("arena_pc_disable", "arena", f"{_arena_staff_name()} disabled {name} (maintenance)")
    return jsonify({"success": True, "machine": name})


@app.route('/api/arena/sessions/<uid>/enable', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_session_enable(uid):
    """Put a manually-disabled PC back into rotation."""
    from .arena_kiosk import load_arena_config, save_arena_config
    from .arena_people import _arena_staff_name
    cfg = load_arena_config()
    entries = cfg.get("disabled_machines") or []
    name = next((d.get("name") for d in entries if d.get("uuid") == uid), uid)
    cfg["disabled_machines"] = [d for d in entries if d.get("uuid") != uid]
    save_arena_config(cfg)
    log_activity("arena_pc_enable", "arena", f"{_arena_staff_name()} re-enabled {name}")
    return jsonify({"success": True, "machine": name})


@app.route('/api/arena/sessions/<uid>/checkin', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_session_checkin(uid):
    """Staff check-in on a specific station from the Sessions map. Bypasses the
    varsity roster check (trusted staff action), unlocks the machine, records a
    sign-in (appears in the live feed), and marks the station occupied."""
    from .arena_kiosk import _arena_kiosk_cfg, _clean_str, load_arena_config
    from .arena_people import _arena_staff_name
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    status = _fetch_ggleap_status()
    machine = next((p for p in status.get("pcs", []) if p.get("uuid") == uid), None)
    if not machine:
        return jsonify({"success": False, "error": "That station is no longer listed."}), 404
    name_m = machine.get("name", "the station")
    if not _is_kiosk_pc(name_m):
        return jsonify({"success": False, "error": f"{name_m} is an office PC — it doesn't use student check-in."}), 400

    first = arena_db.tidy_name(_clean_str(data.get("firstName") or data.get("first_name"), 60))
    last = arena_db.tidy_name(_clean_str(data.get("lastName") or data.get("last_name"), 60))
    name = arena_db.tidy_name(_clean_str(data.get("name"), 120)) or (first + " " + last).strip()
    if not name:
        return jsonify({"success": False, "error": "Please enter the student's full name."}), 400
    email = _clean_str(data.get("email"), 120).lower()

    # Attribute to the PC kiosk if there is one, else the first kiosk.
    kid = next((k for k, kc in cfg.get("kiosks", {}).items() if kc.get("type") == "pc"), None) \
        or next(iter(cfg.get("kiosks", {})), "kiosk-1")
    kcfg = _arena_kiosk_cfg(cfg, kid)
    staff_name = _arena_staff_name()

    # Unlock + reserve the station for this person.
    _pc_set_hold(uid, name, email, kid)
    _arena_set_occupant(uid, name, email, kid, varsity=False)
    _pc_we_locked.discard(uid)
    _pc_human_unlocked.discard(uid)
    _pc_kiosk_unlocked.add(uid)
    _pc_session_ended.pop(uid, None)
    ok, uerr = _ggleap_set_screen_lock(uid, False)
    if not ok:
        logger.warning(f"[SESSION CHECKIN] unlock {name_m} failed: {uerr}")

    prior = arena_db.find_recent_guest(email) if email else None
    returning = bool(prior)
    record = {
        "id": uuid.uuid4().hex, "name": name,
        "first_name": first, "last_name": last, "email": email,
        "kiosk_id": kid, "kiosk_label": kcfg.get("label"),
        "room": name_m,
        "accepted_rules": True, "manual": True, "kind": "staff",
        "reason": "Staff Check-In — " + name_m,
        "machine": name_m, "machine_uuid": uid,
        "checked_in_by": staff_name,
        "signed_in_at": datetime.now().isoformat(timespec="seconds"),
    }
    arena_db.add_signin(record)
    log_activity("arena_session_checkin", "arena", f"{staff_name} checked in {name} on {name_m}")
    record["returning"] = returning
    return jsonify({"success": True, "record": record, "returning": returning,
                    "machine_name": name_m, "unlocked": ok})


# -- Team (Varsity + JV) after-hours check-in ------------------------------
_VARSITY_DM = (
    "\U0001F3AE **Your Machine is Ready — {machine}**\n\n"
    "Your after-hours Arena session is now **active under privilege of policy**.\n\n"
    "After-hours play is a privilege reserved for approved team members. Any misuse "
    "of after-hours access may result in this privilege being revoked by any means "
    "necessary. Please use after-hours play respectfully and represent PNW Esports with integrity.\n\n"
    "— PNW Esports Arena"
)


def _arena_norm_name(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower())


# purdue.edu and pnw.edu are the same identity with a different suffix — accept
# either domain on either side (roster vs. what the student typed) as a match.
_ARENA_EQUIV_EMAIL_DOMAINS = ("purdue.edu", "pnw.edu")


def _arena_email_matches(submitted, roster_email):
    a = (submitted or "").strip().lower()
    b = (roster_email or "").strip().lower()
    if not a or not b:
        return False
    if a == b:
        return True
    a_local, _, a_dom = a.partition("@")
    b_local, _, b_dom = b.partition("@")
    return a_local == b_local and a_dom in _ARENA_EQUIV_EMAIL_DOMAINS and b_dom in _ARENA_EQUIV_EMAIL_DOMAINS


def _arena_name_matches(first, last, full_name):
    """True if first/last match the roster's full name. Handles a middle name in
    between (e.g. full name "Jane Q. Smith") and a multi-word last name (e.g.
    entering last name "Van Till" against full name "John Van Till")."""
    first_n = _arena_norm_name(first)
    last_n = _arena_norm_name(last)
    full_n = _arena_norm_name(full_name)
    if not first_n or not last_n or not full_n:
        return False
    if full_n == f"{first_n} {last_n}":
        return True
    return full_n.startswith(first_n + " ") and full_n.endswith(" " + last_n)


def _arena_find_varsity(first, last, email):
    """Match a kiosk Team Check-In login against the roster. Returns (player, error_code).
    A player qualifies if their Purdue/PNW email matches (either domain accepted for
    the same mailbox name), they're a varsity or JV player, active, and the first/last
    name they entered matches their roster full name (multi-word last names supported).
    Callers should check `player.get("player_type")` for "jv" to enforce the
    Stage-machine restriction (JV can check in on Island PCs, not Stage)."""
    from .rosters import load_rosters
    email = (email or "").strip().lower()
    if not email:
        return None, "email_required"
    try:
        players = load_rosters().get("players", [])
    except Exception:
        players = []
    match = None
    for p in players:
        pe = p.get("purdue_email") or ""
        if pe and _arena_email_matches(email, pe):
            match = p
            break
    if not match:
        return None, "not_found"
    ptype = (match.get("player_type") or "").lower()
    if "varsity" not in ptype and "jv" not in ptype:
        return None, "not_varsity"
    if (match.get("status") or "active").lower() != "active":
        return None, "inactive"
    if not _arena_name_matches(first, last, match.get("full_name")):
        return None, "name_mismatch"
    return match, None


def _arena_varsity_by_email(email):
    """Return the active varsity roster player for an email, or None."""
    from .rosters import load_rosters
    email = (email or "").strip().lower()
    if not email:
        return None
    try:
        players = load_rosters().get("players", [])
    except Exception:
        players = []
    for p in players:
        pe = p.get("purdue_email") or ""
        if pe and _arena_email_matches(email, pe) and "varsity" in (p.get("player_type") or "").lower() \
                and (p.get("status") or "active").lower() == "active":
            return p
    return None


@app.route('/api/arena/puid-scan', methods=['POST'])
@api_auth_required
def api_arena_puid_scan():
    """Demo kiosk: identify a scanned PUID. The PUID is never echoed back."""
    from .arena_kiosk import _arena_is_open_now, _arena_kiosk_cfg, _clean_str, load_arena_config
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    kid = _clean_str(data.get("kioskId") or data.get("kiosk_id") or "kiosk-demo", 40)
    raw = data.get("puid", "")
    if not puid_db.is_valid_puid(raw):
        return jsonify({"success": False, "error": "That card didn't scan correctly — please try again."}), 400
    kcfg = _arena_kiosk_cfg(cfg, kid)
    arena_open = _arena_is_open_now(cfg, kcfg)
    profile = puid_db.lookup(raw)
    known = bool(profile)
    varsity = bool(_arena_varsity_by_email(profile.get("email"))) if known else False

    if arena_open:
        if known:
            puid_db.touch(raw)
            return jsonify({"success": True, "known": True, "arena_open": True, "allowed": True,
                            "reason": "ok", "varsity": varsity, "name": profile.get("name"),
                            "first_name": profile.get("first_name"), "email": profile.get("email")})
        return jsonify({"success": True, "known": False, "arena_open": True, "allowed": True,
                        "reason": "register", "varsity": False})

    # Arena is closed — only approved varsity members get in.
    if known and varsity:
        puid_db.touch(raw)
        return jsonify({"success": True, "known": True, "arena_open": False, "allowed": True,
                        "reason": "varsity_after_hours", "varsity": True, "name": profile.get("name"),
                        "first_name": profile.get("first_name"), "email": profile.get("email")})
    return jsonify({"success": True, "known": known, "arena_open": False, "allowed": False,
                    "reason": "closed_students", "varsity": False,
                    "name": profile.get("name") if known else "",
                    "first_name": profile.get("first_name") if known else ""})


@app.route('/api/arena/puid-register', methods=['POST'])
@api_auth_required
def api_arena_puid_register():
    """Demo kiosk: first-time student registration, linked to a PUID (encrypted)."""
    from .arena_kiosk import _clean_str, load_arena_config
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    raw = data.get("puid", "")
    if not puid_db.is_valid_puid(raw):
        return jsonify({"success": False, "error": "That card didn't scan correctly — please try again."}), 400
    first = arena_db.tidy_name(_clean_str(data.get("firstName") or data.get("first_name"), 60))
    last = arena_db.tidy_name(_clean_str(data.get("lastName") or data.get("last_name"), 60))
    name = arena_db.tidy_name(_clean_str(data.get("name"), 120)) or (first + " " + last).strip()
    if not first or not last:
        return jsonify({"success": False, "error": "Please enter your first and last name."}), 400
    email = _clean_str(data.get("email"), 120).lower()
    if cfg.get("require_email", True):
        domains = [d.lower().lstrip("@") for d in (cfg.get("email_domains") or [])]
        if not email or (domains and not any(email.endswith("@" + d) for d in domains)):
            allowed = " or ".join("@" + d for d in domains) if domains else "a valid email"
            return jsonify({"success": False, "error": f"Please use {allowed}."}), 400
    puid_db.register(raw, first_name=first, last_name=last, name=name, email=email)
    varsity = bool(_arena_varsity_by_email(email))
    return jsonify({"success": True, "name": name, "first_name": first, "email": email, "varsity": varsity})


@app.route('/api/arena/varsity-checkin', methods=['POST'])
def api_arena_varsity_checkin():
    """Public: an approved varsity or JV team member checks in for after-hours
    play. Works regardless of open hours. On a PC kiosk they also pick a station
    to unlock — JV can pick any Island station but not Stage (Stage stays
    Varsity-only, enforced below)."""
    from .arena_kiosk import _arena_kiosk_cfg, _clean_str, load_arena_config
    from .arena_public import _kiosk_visit
    cfg = load_arena_config()
    if not cfg.get("varsity_checkin", False):
        return jsonify({"success": False, "error": "Team Check-In is not available right now."}), 403
    data = request.get_json(silent=True) or {}
    kid = _clean_str(data.get("kioskId") or data.get("kiosk_id") or "kiosk-1", 40)
    kcfg = _arena_kiosk_cfg(cfg, kid)
    first = arena_db.tidy_name(_clean_str(data.get("firstName") or data.get("first_name"), 60))
    last = arena_db.tidy_name(_clean_str(data.get("lastName") or data.get("last_name"), 60))
    email = _clean_str(data.get("email"), 120).lower()
    machine_uuid = _clean_str(data.get("machineUuid") or data.get("machine_uuid"), 60)

    if not first or not last:
        return jsonify({"success": False, "error": "Please enter your first and last name."}), 400
    if not email:
        return jsonify({"success": False, "error": "Please enter your Purdue or PNW email."}), 400

    player, err = _arena_find_varsity(first, last, email)
    if not player:
        msg = ("We couldn't match your details to an approved team roster entry. "
               "Double-check your first name, last name, and Purdue/PNW email exactly as they "
               "appear on your roster — if it still doesn't work, contact your coach to fix your roster info.")
        return jsonify({"success": False, "error": msg, "mismatch": True, "reason": err}), 403

    name = player.get("full_name") or (first + " " + last).strip()
    is_jv = "varsity" not in (player.get("player_type") or "").lower()
    tier = "jv" if is_jv else "varsity"

    # Validate-only: PC kiosk checks the roster match before showing the station
    # picker. No sign-in is recorded and no DM is sent until the final check-in.
    if data.get("validate"):
        return jsonify({"success": True, "validated": True, "name": name, "first_name": first, "tier": tier})

    machine_name = None
    if machine_uuid:
        status = _fetch_ggleap_status()
        machine = next((p for p in status.get("pcs", []) if p.get("uuid") == machine_uuid), None)
        if not machine:
            return jsonify({"success": False, "error": "That station is no longer listed. Please pick another."}), 404
        if machine_uuid in _arena_disabled_uuids(cfg):
            return jsonify({"success": False, "error": "That station is temporarily out of service. Please pick another."}), 409
        if is_jv and _is_varsity_pc(machine.get("name", "")):
            return jsonify({"success": False, "error": "Stage is reserved for Varsity — JV can check in on any Island station instead."}), 403
        if machine.get("status") != "available" or _pc_hold_active(machine_uuid):
            return jsonify({"success": False, "error": "That station was just taken. Please pick another."}), 409
        machine_name = machine.get("name", "your station")
        _pc_set_hold(machine_uuid, name, email, kid)
        _arena_set_occupant(machine_uuid, name, email, kid, varsity=True, tier=tier)
        # NOTE: physical unlock is deferred to /unlock-station, called only after
        # any sign-in disclaimers have been shown/accepted — see api_arena_kiosk_book.

    prior = arena_db.find_recent_guest(email)
    returning = bool(prior)
    record = {
        "id": uuid.uuid4().hex, "name": name,
        "first_name": first, "last_name": last, "email": email,
        "kiosk_id": kid, "kiosk_label": kcfg.get("label"),
        "room": machine_name or kcfg.get("room", ""),
        "accepted_rules": True, "kind": "varsity", "player_type": tier,
        "reason": (("JV" if is_jv else "Varsity") + " After-Hours" + (f" — {machine_name}" if machine_name else "")),
        "machine": machine_name, "machine_uuid": machine_uuid or None,
        "signed_in_at": datetime.now().isoformat(timespec="seconds"),
    }
    arena_db.add_signin(record)
    log_activity("arena_varsity_checkin", "arena",
                 f"Varsity check-in: {name}" + (f" on {machine_name}" if machine_name else ""))

    dmed = False
    discord_id = str(player.get("discord_id") or "").strip()
    if discord_id:
        try:
            queue_discord_notification({
                "type": "send_dm",
                "user_id": discord_id,
                "message": _VARSITY_DM.format(machine=machine_name or "a station"),
                "silent": True,  # varsity check-ins are frequent — don't spam staff with "DM Delivered"
            })
            dmed = True
        except Exception as e:
            logger.warning(f"[VARSITY] DM queue failed: {e}")

    record["returning"] = returning
    return jsonify({
        "success": True,
        "record": record,
        "returning": returning,
        "visit": _kiosk_visit(email),
        "name": name,
        "first_name": first,
        "tier": tier,
        "machine_name": machine_name,
        "dmed": dmed,
        "hold_minutes": max(1, min(120, int(cfg.get("pc_hold_minutes", KIOSK_HOLD_MINUTES)))),
    })

@app.route('/api/ggleap/games')
@api_auth_required
def api_ggleap_games():
    """Get available games and apps from GGLeap"""
    global ggleap_games_jwt_token
    import requests

    if _ggleap_is_paused():
        return jsonify({"error": "GGLeap paused", "games": [], "apps": []})

    # Always try to get fresh JWT
    if not ggleap_games_jwt_token or time.time() >= ggleap_games_jwt_expires_at:
        get_ggleap_games_jwt()
    
    if not ggleap_games_jwt_token:
        return jsonify({
            "error": "Failed to authenticate with GGLeap Games API",
            "games": [],
            "apps": []
        })
    
    try:
        r = requests.get(
            f"{GGLEAP_BASE_URL}/apps/get-enabled-apps-summary",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {ggleap_games_jwt_token}"
            },
            timeout=15
        )
        _ggleap_count("games")
        
        # Handle 401 - refresh token and retry
        if r.status_code == 401:
            get_ggleap_games_jwt()
            if ggleap_games_jwt_token:
                r = requests.get(
                    f"{GGLEAP_BASE_URL}/apps/get-enabled-apps-summary",
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {ggleap_games_jwt_token}"
                    },
                    timeout=15
                )
                _ggleap_count("games")
        
        r.raise_for_status()
        data = r.json()
        apps_data = data.get("Apps", [])
        
        games = []
        apps = []
        
        for app in apps_data:
            if not app.get("IsEnabled", False):
                continue
            
            app_type = app.get("AppType", "Unknown")
            app_entry = {
                "name": app.get("Name", "Unknown"),
                "icon": app.get("ImageUrl") or app.get("IconUrl") or None
            }
            
            if app_type == "Game":
                games.append(app_entry)
            elif app_type in {"Program", "Setting"}:
                apps.append(app_entry)
        
        # Sort alphabetically
        games.sort(key=lambda x: x["name"].lower())
        apps.sort(key=lambda x: x["name"].lower())
        
        return jsonify({
            "games": games,
            "apps": apps
        })
        
    except requests.exceptions.Timeout:
        return jsonify({
            "error": "GGLeap API request timed out",
            "games": [],
            "apps": []
        })
    except requests.exceptions.RequestException as e:
        return jsonify({
            "error": f"Failed to connect to GGLeap API: {str(e)}",
            "games": [],
            "apps": []
        })

@app.route('/api/arena/pc/<path:pc_name>')
@api_auth_required
def api_arena_pc_detail(pc_name):
    """Return detailed info for a single PC: sessions, events, stats."""
    period = request.args.get('period', 'month')
    now = datetime.now(timezone.utc)

    if period == 'today':
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == 'week':
        start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    start_iso = start.isoformat()
    usage = _load_arena_usage()

    # Filter sessions for this PC
    sessions = [s for s in usage.get("sessions", []) if s["pc_name"] == pc_name and s["end_time"] >= start_iso]
    events = [e for e in usage.get("event_log", []) if e["pc_name"] == pc_name and e["timestamp"] >= start_iso]

    total_sessions = len(sessions)
    total_minutes = sum(s["duration_minutes"] for s in sessions)
    avg_duration = round(total_minutes / total_sessions, 1) if total_sessions else 0
    longest = max((s["duration_minutes"] for s in sessions), default=0)
    shortest = min((s["duration_minutes"] for s in sessions), default=0) if sessions else 0

    # Current status from live state cache
    current_info = _arena_previous_states.get(pc_name, {})
    current_status = current_info.get("status", "unknown") if isinstance(current_info, dict) else (current_info or "unknown")
    current_raw = current_info.get("raw_state", "Unknown") if isinstance(current_info, dict) else "Unknown"

    # Check active session
    active = usage.get("active_sessions", {}).get(pc_name)
    active_since = None
    if active:
        active_since = active.get("start_time")

    # Hourly breakdown for this PC
    hourly = [0] * 24
    for s in sessions:
        try:
            st = datetime.fromisoformat(s["start_time"])
            hourly[st.hour] += 1
        except Exception:
            pass

    # Shutdown count
    shutdowns = len([e for e in events if e.get("event") == "shutdown"])
    boots = len([e for e in events if e.get("event") == "boot"])

    # User stats
    unique_users = set()
    guest_sessions = 0
    for s in sessions:
        if s.get("user_uuid"):
            unique_users.add(s["user_uuid"])
        if s.get("is_guest"):
            guest_sessions += 1

    # Current user from active session
    current_user_uuid = None
    current_is_guest = False
    current_open_windows = []
    if active:
        current_user_uuid = active.get("user_uuid")
        current_is_guest = active.get("is_guest", False)
        current_open_windows = active.get("open_windows", [])

    return jsonify({
        "pc_name": pc_name,
        "period": period,
        "current_status": current_status,
        "current_raw_state": current_raw,
        "active_since": active_since,
        "current_user_uuid": current_user_uuid,
        "current_is_guest": current_is_guest,
        "current_open_windows": current_open_windows,
        "total_sessions": total_sessions,
        "total_hours": round(total_minutes / 60, 1),
        "avg_duration_minutes": avg_duration,
        "longest_session_minutes": round(longest, 1),
        "shortest_session_minutes": round(shortest, 1),
        "shutdowns": shutdowns,
        "boots": boots,
        "unique_users": len(unique_users),
        "guest_sessions": guest_sessions,
        "hourly": hourly,
        "sessions": sorted(sessions, key=lambda s: s["start_time"], reverse=True)[:100],
        "events": sorted(events, key=lambda e: e["timestamp"], reverse=True)[:200],
    })

@app.route('/api/reaction-roles')
@api_auth_required
def api_reaction_roles():
    filepath = os.path.join(DATA_DIR, "reaction_roles.json")
    return jsonify(load_json_file(filepath, {}))

@app.route('/api/reaction-roles', methods=['POST'])
@api_auth_required
@api_perm_required('reaction_roles.manage')
def api_save_reaction_roles():
    data = request.json
    filepath = os.path.join(DATA_DIR, "reaction_roles.json")
    save_json_file(filepath, data)
    from .reaction_roles_admin import queue_reload
    queue_reload()   # the bot keeps these in memory: have it load the saved file
    return jsonify({"success": True, "message": "Reaction roles saved"})
