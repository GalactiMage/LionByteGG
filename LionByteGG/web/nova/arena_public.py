"""Public kiosk endpoints and sign-in protection (guards, ban/watch list, flags).

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timezone
from flask import jsonify, request, session
import hmac
import os
import re
import secrets
import time
import uuid

import arena_db
import puid_db

from .core import api_perm_required, app, DATA_DIR, has_perm, _is_full_access_user, log_activity, logger
from .ggleap import (
    _arena_pc_holds, _arena_push_system_event, _fetch_ggleap_status, _ggleap_set_screen_lock,
    _pc_human_unlocked, _pc_kiosk_unlocked, _pc_session_ended, _pc_we_locked,
)
from .arena_kiosk import (
    _arena_closed_message, _arena_disclaimers_for_kiosk, _arena_is_open_now, _arena_kiosk_cfg,
    _arena_kiosk_public, _arena_parse_dt, _arena_pin_attempt, _arena_prune_signins, _clean_str,
    load_arena_config, load_arena_signins, load_arena_state, save_arena_config, save_arena_state,
)
from .kiosk_power import kiosk_page_beat, kiosk_power_public
from .kiosk_scanner import scanner_public
from .kiosk_admin import kiosk_admin_note


# -- Arena API — public kiosk endpoints (no login) -------------------------

@app.route('/api/arena/kiosk/<kid>/config')
def api_arena_kiosk_config(kid):
    """Public per-kiosk display config (no passcode). Doubles as a heartbeat."""
    cfg = load_arena_config()
    state = load_arena_state()
    ks = state.setdefault(kid, {})
    ks["last_seen"] = datetime.now(timezone.utc).isoformat()
    # Kiosk reports its own lockout state so staff can see/unlock it remotely.
    if request.args.get("locked") is not None:
        reported_locked = request.args.get("locked") == "1"
        # Ignore a stale locked=1 from a kiosk that hasn't yet processed the latest
        # remote unlock (prevents the alert from re-appearing right after unlocking).
        try:
            kiosk_utok = int(request.args.get("utok", 0))
        except (ValueError, TypeError):
            kiosk_utok = 0
        server_utok = int(_arena_kiosk_cfg(cfg, kid).get("unlock_token", 0))
        if reported_locked and kiosk_utok < server_utok:
            reported_locked = False
        ks["locked"] = reported_locked
        try:
            ks["attempts"] = int(request.args.get("attempts", 0))
        except (ValueError, TypeError):
            ks["attempts"] = 0
    save_arena_state(state)
    out = _arena_kiosk_public(cfg, kid)
    if kid in cfg.get("kiosks", {}):
        kiosk_page_beat(kid, request.args.get("busy") == "1")
        out["power"] = kiosk_power_public(cfg, kid)
        out["scanner"] = scanner_public(cfg, kid)
    return jsonify({"success": True, "config": out})


@app.route('/api/arena/kiosk/<kid>/disclaimers', methods=['POST'])
def api_arena_kiosk_disclaimers(kid):
    """Public: which sign-in disclaimers this kiosk should show right now for this
    student (post-checkin, before they proceed). 'once'-frequency disclaimers this
    student has already acknowledged are excluded."""
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    data = request.get_json(silent=True) or {}
    email = _kiosk_email(data, kid)
    tier = _clean_str(data.get("tier"), 20).lower() or None
    if tier not in ("varsity", "jv"):
        tier = None
    out = []
    for d in _arena_disclaimers_for_kiosk(cfg, kid, tier=tier):
        if d.get("frequency") == "once" and email and arena_db.has_seen_disclaimer(d["id"], email):
            continue
        out.append({
            "id": d["id"], "title": d.get("title", ""), "body": d.get("body", ""),
            "theme": d.get("theme", "info"), "color": d.get("color", "#22d3ee"),
            "icon": d.get("icon", "fa-circle-info"), "required": bool(d.get("required")),
            "frequency": d.get("frequency", "every"),
        })
    return jsonify({"success": True, "disclaimers": out})


@app.route('/api/arena/kiosk/disclaimer-ack', methods=['POST'])
def api_arena_kiosk_disclaimer_ack():
    """Public: record that a student saw/accepted a disclaimer at a kiosk."""
    data = request.get_json(silent=True) or {}
    disclaimer_id = _clean_str(data.get("disclaimer_id"), 40)
    kiosk_id = _clean_str(data.get("kioskId") or data.get("kiosk_id"), 40)
    email = _kiosk_email(data, kiosk_id or None)
    if not disclaimer_id:
        return jsonify({"success": False, "error": "Missing disclaimer_id"}), 400
    cfg = load_arena_config()
    matched = next((d for d in cfg.get("disclaimers") or [] if d.get("id") == disclaimer_id), None)
    arena_db.record_disclaimer_ack(disclaimer_id, email, kiosk_id, required=bool(matched and matched.get("required")))
    return jsonify({"success": True})


@app.route('/api/arena/kiosk/<kid>/reload', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_kiosk_reload(kid):
    """Remotely tell a kiosk (or all) to reload — kiosks pick this up within seconds."""
    cfg = load_arena_config()
    targets = list(cfg.get("kiosks", {}).keys()) if kid == "all" else [kid]
    if kid != "all" and kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    for t in targets:
        cfg["kiosks"][t]["reload_token"] = int(cfg["kiosks"][t].get("reload_token", 0)) + 1
    save_arena_config(cfg)
    return jsonify({"success": True})


@app.route('/api/arena/kiosk/<kid>/unlock', methods=['POST'])
@api_perm_required('arena.unlock')
def api_arena_kiosk_unlock(kid):
    """Remotely clear a kiosk's failed-attempt lockout so the visitor can retry."""
    cfg = load_arena_config()
    targets = list(cfg.get("kiosks", {}).keys()) if kid == "all" else [kid]
    if kid != "all" and kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    for t in targets:
        cfg["kiosks"][t]["unlock_token"] = int(cfg["kiosks"][t].get("unlock_token", 0)) + 1
    save_arena_config(cfg)
    # Optimistically clear the reported lock state so the UI updates immediately.
    state = load_arena_state()
    for t in targets:
        if t in state:
            state[t]["locked"] = False
            state[t]["attempts"] = 0
    save_arena_state(state)
    return jsonify({"success": True})




@app.route('/api/arena/verify-pin', methods=['POST'])
def api_arena_verify_pin():
    """Public: verify the staff passcode for the on-kiosk admin panel."""
    cfg = load_arena_config()
    entered = (request.get_json(silent=True) or {}).get("pin", "")
    denied = _arena_pin_attempt(cfg, entered)
    return denied if denied else jsonify({"success": True})


@app.route('/api/arena/kiosk-unlock', methods=['POST'])
def api_arena_kiosk_bypass_unlock():
    """PIN-gated (or staff): unlock a station from the on-kiosk 'Unlock System'
    map. Posts a 'System Unlocked · BYPASS ADMIN' event to the Live Feed."""
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    if not (_is_full_access_user() or has_perm('arena.manage')):
        denied = _arena_pin_attempt(cfg, data.get("pin", ""))
        if denied:
            return denied
    uid = _clean_str(data.get("machineUuid") or data.get("machine_uuid"), 60)
    kid = _clean_str(data.get("kioskId") or data.get("kiosk_id") or "kiosk-1", 40)
    status = _fetch_ggleap_status()
    machine = next((p for p in status.get("pcs", []) if p.get("uuid") == uid), None)
    if not machine:
        return jsonify({"success": False, "error": "That station is no longer listed."}), 404
    name = machine.get("name", "the station")
    _pc_we_locked.discard(uid)
    _pc_human_unlocked.add(uid)
    _pc_kiosk_unlocked.add(uid)
    _pc_session_ended.pop(uid, None)
    ok, err = _ggleap_set_screen_lock(uid, False)
    if not ok:
        return jsonify({"success": False, "error": (err or "GGLeap error") + " Could not unlock the machine."}), 502
    kcfg = _arena_kiosk_cfg(cfg, kid)
    _arena_push_system_event({
        "id": uuid.uuid4().hex,
        "name": "System Unlocked",
        "email": "",
        "kiosk_id": kid, "kiosk_label": kcfg.get("label"),
        "room": name,
        "kind": "unlock",
        "system_event": True,
        "reason": "BYPASS ADMIN",
        "machine": name, "machine_uuid": uid,
        "signed_in_at": datetime.now().isoformat(timespec="seconds"),
    })
    log_activity("arena_kiosk_unlock", "arena", f"System Unlocked (BYPASS ADMIN): {name}")
    kiosk_admin_note(kid, "unlock", f"Unlocked {name}")
    return jsonify({"success": True, "machine": name})


@app.route('/api/arena/kiosk/<kid>/bypass', methods=['POST'])
def api_arena_kiosk_bypass(kid):
    """Toggle a kiosk's arena-hours bypass. Staff session OR correct passcode."""
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    if not (_is_full_access_user() or has_perm('arena.manage')):
        denied = _arena_pin_attempt(cfg, data.get("pin", ""))
        if denied:
            return denied
    if kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    cfg["kiosks"][kid]["bypass"] = bool(data.get("value"))
    save_arena_config(cfg)
    kiosk_admin_note(kid, "bypass_on" if data.get("value") else "bypass_off",
                     "Turned the arena-hours bypass ON (kiosk stays open)" if data.get("value") else "Turned the arena-hours bypass off")
    kcfg = _arena_kiosk_cfg(cfg, kid)
    return jsonify({"success": True, "bypass": kcfg.get("bypass"), "open": _arena_is_open_now(cfg, kcfg)})


# -- Sign-in protection: rate/duplicate guards + ban/watch list + flags feed --
_ARENA_FLAGS_FILE = os.path.join(DATA_DIR, "arena_signin_flags.json")  # legacy — migrated to DB

def _as_int(v, d=0):
    try:
        return int(v)
    except (ValueError, TypeError):
        return d

def _norm_email(e):
    return (e or "").strip().lower()

def _arena_watch_entry(cfg, email):
    """Ban/watch entry for an email (read from the encrypted DB; cfg unused)."""
    return arena_db.watchlist_get(_norm_email(email))

def _arena_add_flag(kind, severity, email, name, kid, kcfg, reason):
    """Record a sign-in flag (ban / watch / blocked attempt) in the encrypted DB."""
    entry = arena_db.add_flag(kind, severity, _norm_email(email), name or "",
                              kid, (kcfg or {}).get("label") or kid, reason or "")
    try:
        log_activity("arena_signin_flag", "arena",
                     f"[{severity}] {kind}: {name} <{_norm_email(email)}> — {reason}")
    except Exception:
        pass
    return entry

def _arena_recent_flags(limit=60, since_minutes=None):
    return arena_db.recent_flags(limit, since_minutes)

def _arena_name_key(name):
    """Normalise a name for comparison: case, accents, spacing and punctuation
    are ignored, so 'José  O'Neil' == 'jose oneil'. Letters only."""
    import unicodedata as _ud
    s = _ud.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in s if ch.isalnum())


_arena_name_fails = {}   # email -> [monotonic timestamps of recent mismatches]
_NAME_FAIL_LIMIT, _NAME_FAIL_WINDOW = 5, 15 * 60


def _arena_name_check(cfg, email, name, kid):
    """Returns None when the name is fine, else a dict describing the mismatch.
    A returning email must use the same name it was first registered with (the
    name on file, which staff can correct from the Students page). Typos and
    swapped names are stopped at the kiosk and sent to a student worker."""
    g = cfg.get("signin_guard") or {}
    if g.get("name_match", True) is False or not email or not name:
        return None
    try:
        prior = arena_db.find_recent_guest(email)
    except Exception:
        prior = None
    on_file = (prior or {}).get("name") or ""
    now = time.monotonic()
    key = (email or "").strip().lower()
    recent = [t for t in _arena_name_fails.get(key, []) if now - t < _NAME_FAIL_WINDOW]
    if len(recent) >= _NAME_FAIL_LIMIT:
        _arena_name_fails[key] = recent
        return {"on_file": on_file, "locked": True}
    if not on_file or _arena_name_key(on_file) == _arena_name_key(name):
        return None
    recent.append(now)
    _arena_name_fails[key] = recent
    if len(_arena_name_fails) > 5000:   # keep memory bounded
        for k in list(_arena_name_fails)[:1000]:
            _arena_name_fails.pop(k, None)
    kcfg = _arena_kiosk_cfg(cfg, kid)
    if len(recent) == _NAME_FAIL_LIMIT:
        _arena_add_flag("name_mismatch", "high", email, name, kid, kcfg,
                        f"{_NAME_FAIL_LIMIT} wrong names in a row for this email; kiosk check-in paused 15 min")
    _arena_add_flag("name_mismatch", "med", email, name, kid, kcfg,
                    f"Entered \"{name}\" but this email is on file as \"{on_file}\"")
    return {"on_file": on_file}


def _arena_name_mismatch_response():
    # Deliberately never echoes the name on file - typing someone else's email
    # must not reveal who they are.
    return jsonify({
        "success": False, "reason": "name_mismatch", "blocked": True,
        "error": "That name doesn't match our records. A staff member can help.",
    }), 403


# -- Kiosk "Is this you?" email autofill ---------------------------------------
# A returning student types their full name and the kiosk offers their email as a
# masked hint ("ri•••4@purdue.edu"). Picking it fills the email in without the real
# address ever reaching the kiosk: the form sends "pick:<token>" and the server swaps
# it back (_kiosk_email). Exact full-name matches only, at most 3, rate-limited per
# kiosk, and never for suspended or banned students (that would tell whoever typed
# the name that the person is suspended).
AUTOFILL_TTL_S = 10 * 60
_AF_RATE, _AF_WINDOW = 60, 5 * 60
_af_picks = {}      # token -> {"email", "kid", "exp"}
_af_hits = {}       # (ip, kiosk) -> [monotonic times]


def _af_mask(email, reveal=0):
    """'rivera24@purdue.edu' -> 'ri•••4@purdue.edu' (more letters with reveal=1, 2)."""
    local, _, dom = (email or "").partition("@")
    if not local or not dom:
        return ""
    n = len(local)
    head = (1 if n <= 4 else 2) + reveal
    tail = (0 if n <= 3 else 1) + reveal
    while head + tail >= n and (head > 1 or tail > 0):
        if tail > 0:
            tail -= 1
        else:
            head -= 1
    return local[:head] + "•••" + (local[n - tail:] if tail else "") + "@" + dom


def _af_hints(emails):
    """Masked hints for a few emails, showing a little more when two would look the same."""
    hints = []
    for reveal in range(3):
        hints = [_af_mask(e, reveal) for e in emails]
        if len(set(hints)) == len(hints):
            break
    return hints


def _af_rate_ok(kid):
    now = time.monotonic()
    k = (request.remote_addr or "", kid)
    hits = [t for t in _af_hits.get(k, []) if now - t < _AF_WINDOW]
    ok = len(hits) < _AF_RATE
    if ok:
        hits.append(now)
    _af_hits[k] = hits
    if len(_af_hits) > 2000:
        _af_hits.clear()
    return ok


def _af_new_pick(email, kid, extra=None):
    now = time.monotonic()
    if len(_af_picks) > 2000:
        for t in [t for t, p in _af_picks.items() if p["exp"] < now]:
            _af_picks.pop(t, None)
        if len(_af_picks) > 2000:
            _af_picks.clear()
    tok = secrets.token_urlsafe(12)
    _af_picks[tok] = {"email": email, "kid": kid, "exp": now + AUTOFILL_TTL_S, **(extra or {})}
    return tok


def _kiosk_pick_used(data):
    return str((data or {}).get("email") or "").strip().lower().startswith("pick:")


def _kiosk_email(data, kid=None):
    """The email a kiosk form sent: what the student typed, or the real email behind an
    autofill pick ("pick:<token>"). '' when a pick is unknown, expired or from another kiosk."""
    raw = _clean_str((data or {}).get("email"), 120)
    if not raw.lower().startswith("pick:"):
        return raw.lower()
    p = _af_picks.get(raw[5:])
    if not p or p["exp"] < time.monotonic() or (kid and p["kid"] != kid):
        return ""
    return p["email"]


def _kiosk_card_pick(data, kid=None):
    """The Pride Card identity behind a "pick:<token>" a card scan handed out
    ({"email", "first", "last", "scan": True, ...}), or None for typed-in check-ins."""
    raw = _clean_str((data or {}).get("email"), 120)
    if not raw.lower().startswith("pick:"):
        return None
    p = _af_picks.get(raw[5:])
    if not p or not p.get("scan") or p["exp"] < time.monotonic() or (kid and p["kid"] != kid):
        return None
    return p


def _pick_expired_response():
    return jsonify({"success": False, "reason": "pick_expired",
                    "error": "Please type your email to finish checking in."}), 400


@app.route('/api/arena/kiosk/<kid>/whoami', methods=['POST'])
def api_arena_kiosk_whoami(kid):
    """Public (kiosk): "Is this you?" Returning students whose name on file is exactly
    the full name typed. Returns masked email hints and short-lived pick tokens, never emails."""
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    if (cfg.get("signin_guard") or {}).get("autofill", True) is False:
        return jsonify({"success": True, "off": True, "matches": []})
    kcfg = _arena_kiosk_cfg(cfg, kid)
    data = request.get_json(silent=True) or {}
    name = _clean_str(data.get("name"), 120)
    key = _arena_name_key(name)
    if (len(name.split()) < 2 or len(key) < 5 or not kcfg.get("enabled", True)
            or not _arena_is_open_now(cfg, kcfg) or not _af_rate_ok(kid)):
        return jsonify({"success": True, "matches": []})
    domains = [d.lower().lstrip("@") for d in (cfg.get("email_domains") or [])]
    found = []
    try:
        for g in arena_db.guests_by_name_key(key, _arena_name_key):
            e = _norm_email(g.get("email"))
            if not e or e in found or (domains and not any(e.endswith("@" + d) for d in domains)):
                continue
            if arena_db.suspension_active(e):
                continue
            w = arena_db.watchlist_get(e)
            if w and (w.get("mode") or "watch") == "ban":
                continue
            found.append(e)
            if len(found) == 3:
                break
    except Exception:
        found = []
    return jsonify({"success": True, "ttl": AUTOFILL_TTL_S,
                    "matches": [{"pick": _af_new_pick(e, kid), "hint": h} for e, h in zip(found, _af_hints(found))]})


def _signin_guard(cfg, email, name, kid, is_pc):
    """Enforce the ban/watch list + rate/duplicate limits. Returns (allowed, message).
    Bans, watches and blocked attempts are recorded as flags so staff see them in Nova."""
    kcfg = _arena_kiosk_cfg(cfg, kid)
    email = _norm_email(email)
    # Suspensions (set by an admin) come first and can't be bypassed by any setting.
    susp = arena_db.suspension_active(email) if email else None
    if susp:
        from .arena_people import SUSPENDED_KIOSK_MESSAGE, SUSPENDED_WELLNESS_KIOSK_MESSAGE, WELLNESS_SUSPENDER
        _arena_add_flag("suspended", "high", email, name, kid, kcfg,
                        f"Suspended account (by {susp.get('suspended_by') or 'an admin'})")
        wellness = (susp.get("suspended_by") or "") == WELLNESS_SUSPENDER
        return False, SUSPENDED_WELLNESS_KIOSK_MESSAGE if wellness else SUSPENDED_KIOSK_MESSAGE
    # Ban / watch list applies even when the numeric guards are turned off.
    w = _arena_watch_entry(cfg, email)
    if w:
        if (w.get("mode") or "watch") == "ban":
            _arena_add_flag("ban", "high", email, name, kid, kcfg, w.get("reason") or "Banned email attempted check-in")
            g = cfg.get("signin_guard") or {}
            return False, (g.get("ban_message") or "").strip() or "Please see the staff member at the front desk to check in."
        _arena_add_flag("watch", "med", email, name, kid, kcfg, w.get("reason") or "Watch-listed guest checked in")
        # watched ? allowed, but the desk is alerted
    g = cfg.get("signin_guard") or {}
    if not g.get("enabled", True) or not email:
        return True, None
    now = datetime.now()
    records = load_arena_signins()
    mine = [r for r in records if _norm_email(r.get("email")) == email]
    cd = _as_int(g.get("cooldown_minutes"), 0)
    if cd > 0 and mine:
        last = max((_arena_parse_dt(r.get("signed_in_at", "")) or datetime.min) for r in mine)
        if last and (now - last).total_seconds() < cd * 60:
            _arena_add_flag("cooldown", "low", email, name, kid, kcfg, f"Re-check-in within {cd} min")
            return False, "You just checked in a moment ago — please wait a bit before signing in again."
    mx = _as_int(g.get("max_per_day"), 0)
    if mx > 0:
        today = now.strftime("%Y-%m-%d")
        cnt = sum(1 for r in mine if (r.get("signed_in_at") or "")[:10] == today)
        if cnt >= mx:
            _arena_add_flag("daily_cap", "low", email, name, kid, kcfg, f"Reached {mx} check-ins today")
            return False, "You've reached today's check-in limit. Please see the front desk."
    if is_pc:
        mxpc = _as_int(g.get("max_active_pc"), 0)
        if mxpc > 0:
            import time as _t
            nowts = _t.time()
            active = sum(1 for h in _arena_pc_holds.values()
                         if _norm_email(h.get("email")) == email and h.get("until", 0) > nowts)
            if active >= mxpc:
                _arena_add_flag("dup_pc", "med", email, name, kid, kcfg, "Already holds a station")
                return False, "You already have a station reserved — head to that one, or ask the front desk."
    return True, None


def _blocked_reason(cfg, email):
    """Why a kiosk check-in was blocked, for the kiosk's friendly notice:
    'suspended_wellness' | 'suspended' | 'banned' | 'limit'."""
    email = _norm_email(email)
    susp = arena_db.suspension_active(email) if email else None
    if susp:
        from .arena_people import WELLNESS_SUSPENDER
        return "suspended_wellness" if (susp.get("suspended_by") or "") == WELLNESS_SUSPENDER else "suspended"
    w = _arena_watch_entry(cfg, email) if email else None
    if w and (w.get("mode") or "watch") == "ban":
        return "banned"
    return "limit"


# -- Kiosk "Need help?" button ------------------------------------------------
HELP_TTL_S = 30 * 60          # an unanswered request drops off staff screens after 30 min
HELP_REASONS = {"", "suspended", "suspended_wellness", "banned", "name_mismatch"}


def _help_active(h):
    try:
        return bool(h) and (datetime.now(timezone.utc) - datetime.fromisoformat(h["at"])).total_seconds() < HELP_TTL_S
    except Exception:
        return False


def arena_help_requests(cfg=None, state=None):
    """Open help requests from the kiosks, newest first (for Arena Staff alerts)."""
    cfg = cfg or load_arena_config()
    state = state if state is not None else load_arena_state()
    out = []
    for kid in cfg.get("kiosks", {}):
        h = (state.get(kid) or {}).get("help")
        if _help_active(h):
            kcfg = _arena_kiosk_cfg(cfg, kid)
            out.append({"kid": kid, "id": h["id"], "at": h["at"], "reason": h.get("reason", ""),
                        "label": kcfg.get("label") or kid, "room": kcfg.get("room") or ""})
    return sorted(out, key=lambda x: x["at"], reverse=True)


@app.route('/api/arena/kiosk/<kid>/help', methods=['GET', 'POST'])
def api_arena_kiosk_help(kid):
    """Public (kiosk): ask for a staff member (POST), or check on the request (GET).
    One open request per kiosk; pressing again while it's open doesn't make another."""
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    state = load_arena_state()
    ks = state.setdefault(kid, {})
    h = ks.get("help")
    if request.method == 'POST':
        reason = _clean_str((request.get_json(silent=True) or {}).get("reason"), 30)
        reason = reason if reason in HELP_REASONS else ""
        if not _help_active(h):
            h = ks["help"] = {"id": uuid.uuid4().hex[:12], "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "reason": reason}
            ks.pop("help_ack", None)
            save_arena_state(state)
            label = _arena_kiosk_cfg(cfg, kid).get("label") or kid
            try:
                arena_db.log_staff_action("Kiosk", "kiosk_help", label, f"Someone at {label} asked for help"
                                          + (f" ({reason.replace('_', ' ')})" if reason else ""))
            except Exception:
                pass
    ack = ks.get("help_ack") or {}
    try:
        acked = bool(ack) and (datetime.now(timezone.utc) - datetime.fromisoformat(ack["at"])).total_seconds() < 120
    except Exception:
        acked = False
    return jsonify({"success": True, "pending": _help_active(h), "on_the_way": acked})


@app.route('/api/arena/kiosk/<kid>/help/dismiss', methods=['POST'])
@api_perm_required('page.arena_live')
def api_arena_kiosk_help_dismiss(kid):
    """Staff: handled. Clears the alert for everyone and tells the kiosk someone is on the way."""
    state = load_arena_state()
    ks = state.setdefault(kid, {})
    had = ks.pop("help", None)
    _u = session.get('dashboard_user') or {}
    staff = _u.get('display_name') or _u.get('username') or 'Staff'
    ks["help_ack"] = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "by": staff}
    save_arena_state(state)
    if had:
        cfg = load_arena_config()
        label = _arena_kiosk_cfg(cfg, kid).get("label") or kid
        try:
            arena_db.log_staff_action(staff, "kiosk_help_answered", label, f"Answered the help request at {label}")
        except Exception:
            pass
    return jsonify({"success": True})


def _kiosk_visit(email):
    """Visit number for the kiosk's milestone screen, counted this semester so ranks start over
    each semester: {"n": 3, "first_today": True, "returning": True, "season": "Spring 2027"}, or None.
    "returning" means they visited in an earlier semester. Call right after the sign-in is saved.
    Never allowed to get in the way of a check-in."""
    try:
        since, season = arena_db.semester()
        v = arena_db.visit_stats(email, since) if email else None
        return {"n": v["n"], "first_today": v["today"] <= 1, "returning": v["total"] > v["n"],
                "season": season} if v and v["n"] else None
    except Exception as e:
        logger.warning(f"[KIOSK] visit count failed: {e}")
        return None


@app.route('/api/arena/signin', methods=['POST'])
def api_arena_signin():
    """Public: log a visitor entering the arena from a kiosk."""
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    kid = _clean_str(data.get("kioskId") or data.get("kiosk_id") or "kiosk-1", 40)
    kcfg = _arena_kiosk_cfg(cfg, kid)

    if not kcfg.get("enabled", True):
        return jsonify({"success": False, "error": "This kiosk is disabled."}), 403
    if not _arena_is_open_now(cfg, kcfg):
        return jsonify({"success": False, "error": _arena_closed_message(cfg)}), 403

    first = arena_db.tidy_name(_clean_str(data.get("firstName") or data.get("first_name"), 60))
    last = arena_db.tidy_name(_clean_str(data.get("lastName") or data.get("last_name"), 60))
    name = arena_db.tidy_name(_clean_str(data.get("name"), 120)) or (first + " " + last).strip()
    scan = _kiosk_card_pick(data, kid)
    if scan:        # Pride Card check-in: the name comes from the card's record, not the kiosk
        first, last = scan["first"], scan["last"]
        name = (first + " " + last).strip() or name
    if not name:
        return jsonify({"success": False, "error": "Please enter your full name."}), 400

    email = _kiosk_email(data, kid)
    picked = _kiosk_pick_used(data)
    if picked and not email:
        return _pick_expired_response()
    if cfg.get("require_email", True):
        domains = [d.lower().lstrip("@") for d in (cfg.get("email_domains") or [])]
        if not email or (domains and not any(email.endswith("@" + d) for d in domains)):
            allowed = " or ".join("@" + d for d in domains) if domains else "a valid email"
            return jsonify({"success": False, "error": f"Please use {allowed}."}), 400

    guard_ok, guard_msg = _signin_guard(cfg, email, name, kid, is_pc=False)
    if not guard_ok:
        return jsonify({"success": False, "error": guard_msg, "blocked": True, "reason": _blocked_reason(cfg, email)}), 403
    if not scan and _arena_name_check(cfg, email, name, kid):
        return _arena_name_mismatch_response()

    records = load_arena_signins()
    records, _ = _arena_prune_signins(records)
    # Every kiosk sign-in creates its own entry (a person can enter more than once).

    prior = arena_db.find_recent_guest(email) if email else None
    returning = bool(prior)

    record = {
        "id": uuid.uuid4().hex,
        "name": name,
        "first_name": first,
        "last_name": last,
        "email": email,
        "kiosk_id": kid,
        "kiosk_label": kcfg.get("label"),
        "room": _clean_str(data.get("room"), 60) or kcfg.get("room", ""),
        "accepted_rules": bool(data.get("acceptedRules") or data.get("accepted_rules")),
        "reason": _clean_str(data.get("reason"), 60),
        "signed_in_at": datetime.now().isoformat(timespec="seconds"),
    }
    if scan:
        record["method"] = "scan"
    arena_db.add_signin(record)
    record["returning"] = returning
    if picked:      # the kiosk never gets the real address back
        record["email"] = _af_mask(email)
    return jsonify({"success": True, "record": record, "returning": returning, "visit": _kiosk_visit(email)})


@app.route('/api/arena/manual-signin', methods=['POST'])
@api_perm_required('page.arena_live')
def api_arena_manual_signin():
    """Staff fallback: check a visitor in from the dashboard when a kiosk is unavailable.
    Bypasses open-hours / kiosk-enabled / email-domain checks (trusted staff action)."""
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    kid = _clean_str(data.get("kioskId") or data.get("kiosk_id") or "kiosk-1", 40)
    if kid not in cfg.get("kiosks", {}):
        kid = next(iter(cfg.get("kiosks", {})), "kiosk-1")
    kcfg = _arena_kiosk_cfg(cfg, kid)

    first = arena_db.tidy_name(_clean_str(data.get("firstName") or data.get("first_name"), 60))
    last = arena_db.tidy_name(_clean_str(data.get("lastName") or data.get("last_name"), 60))
    name = arena_db.tidy_name(_clean_str(data.get("name"), 120)) or (first + " " + last).strip()
    if not name:
        return jsonify({"success": False, "error": "Please enter the visitor's full name."}), 400
    email = _clean_str(data.get("email"), 120).lower()
    reason = _clean_str(data.get("reason"), 200)
    _u = session.get('dashboard_user') or {}
    staff_name = _u.get('display_name') or _u.get('username') or 'Staff'
    if email and arena_db.suspension_active(_norm_email(email)):
        return jsonify({"success": False, "error": f"{name}'s arena access is suspended. An admin has to lift the "
                                                   "suspension (Students, open their profile) before they can check in."}), 403

    records = load_arena_signins()
    records, _ = _arena_prune_signins(records)
    # Staff check-in is a deliberate action — always create a fresh entry so the same
    # person can be checked in again (e.g. they left and returned).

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
        "manual": True,
        "reason": reason,
        "checked_in_by": staff_name,
        "signed_in_at": datetime.now().isoformat(timespec="seconds"),
    }
    arena_db.add_signin(record)
    log_activity("arena_manual_signin", "arena",
                 f"{staff_name} manually checked in {name}" + (f" — {reason}" if reason else ""))
    return jsonify({"success": True, "record": record})


# -- Pride Card scanning -------------------------------------------------------------
# Every kiosk has a barcode reader that types the Pride Card number (PUID) like a
# keyboard. The kiosk sends what it read to /card. A known card comes back as a short-
# lived "pick:<token>" plus the first name, never the email or the PUID, and that token
# is what the kiosk uses to check in (signin / book / varsity-checkin swap it back).
# An unknown card gets a one-time link token: the student signs in once with name and
# email and /card-link saves the card to that email, so they're never asked again.
# The PUID is never stored, logged or sent back; see puid_db for how cards are kept.
CARD_LINK_TTL_S = 5 * 60
CARD_RECENT_MIN = 10            # a second scan within this many minutes: "you're already checked in"
_CARD_RATE, _CARD_WINDOW = 30, 2 * 60           # scans per kiosk device
_CARD_NEW_RATE, _CARD_NEW_WINDOW = 12, 10 * 60  # unknown cards per kiosk (stops number guessing)
_card_links = {}        # token -> {"key", "kid", "exp"}
_card_hits = {}
_card_new_hits = {}
PNW_LIFE_APP = {
    "apple": "https://apps.apple.com/us/app/purdue-northwest-life/id1640186062",
    "google": "https://play.google.com/store/apps/details?id=com.novalsys.pnw&pcampaignid=web_share",
}


def _card_rate_ok(store, key, limit, window):
    now = time.monotonic()
    hits = [t for t in store.get(key, []) if now - t < window]
    ok = len(hits) < limit
    if ok:
        hits.append(now)
    store[key] = hits
    if len(store) > 2000:
        store.clear()
    return ok


def _card_scan_on(kcfg):
    return kcfg.get("card_scan", True) is not False


def _card_gate(kid):
    """(cfg, kcfg, error_response) for a card request from kiosk `kid`."""
    from .arena_kiosk import _arena_kiosk_request_authorized
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return cfg, None, (jsonify({"success": False, "error": "Unknown kiosk"}), 404)
    kcfg = _arena_kiosk_cfg(cfg, kid)
    if not _arena_kiosk_request_authorized(cfg, kid):
        return cfg, kcfg, (jsonify({"success": False, "error": "This kiosk wasn't started the proper way. Please ask a student worker."}), 403)
    if not _card_scan_on(kcfg):
        return cfg, kcfg, (jsonify({"success": False, "error": "Card scanning is off on this kiosk. Please tap Sign in manually."}), 403)
    if not kcfg.get("enabled", True):
        return cfg, kcfg, (jsonify({"success": False, "error": "This kiosk is turned off. Please ask a student worker."}), 403)
    return cfg, kcfg, None


def _card_identity(email, first, last, kid):
    """What the kiosk gets for a recognised card: a check-in token and a first name."""
    last_at = arena_db.last_signin_at(email)
    recent = None
    if last_at:
        try:
            mins = (datetime.now() - datetime.fromisoformat(last_at)).total_seconds() / 60
            if 0 <= mins < CARD_RECENT_MIN:
                recent = int(mins)
        except ValueError:
            pass
    return {"pick": _af_new_pick(email, kid, {"scan": True, "first": first, "last": last}),
            "ttl": AUTOFILL_TTL_S, "first": first, "returning": bool(last_at), "recent_min": recent}


def _add_usual(out, email, kcfg):
    """PC kiosks: the student's usual PC (see arena_db.usual_machine), so the station picker can
    offer it when it's free. Only the PC key and how many times they picked it."""
    if (kcfg or {}).get("type") != "pc":
        return
    try:
        u = arena_db.usual_machine(email)
        if u:
            out["usual"] = u
    except Exception as e:
        logger.error(f"[CARD] usual PC lookup failed: {type(e).__name__}")


def _card_names(profile):
    first = arena_db.tidy_name(profile.get("first_name") or "")
    last = arena_db.tidy_name(profile.get("last_name") or "")
    if not first:
        parts = (profile.get("name") or "").split()
        first, last = (parts[0] if parts else ""), " ".join(parts[1:])
    return first, last


@app.route('/api/arena/kiosk/<kid>/card', methods=['POST'])
def api_arena_kiosk_card(kid):
    """Kiosk: a Pride Card was scanned. Only answers real kiosk devices (launch key cookie)
    or staff, and is rate-limited per kiosk."""
    cfg, kcfg, err = _card_gate(kid)
    if err:
        return err
    if not _card_rate_ok(_card_hits, (request.remote_addr or "", kid), _CARD_RATE, _CARD_WINDOW):
        return jsonify({"success": False, "reason": "busy",
                        "error": "Too many scans in a row. Please wait a minute, or tap Sign in manually."}), 429
    data = request.get_json(silent=True) or {}
    key = puid_db.card_key(data.get("code"))
    if not key:
        return jsonify({"success": False, "reason": "bad_scan",
                        "error": "That didn't scan right. Please try again."}), 400
    try:
        profile = puid_db.lookup_key(key)
    except Exception as e:
        logger.error(f"[CARD] lookup failed: {type(e).__name__}")
        return jsonify({"success": False, "reason": "down",
                        "error": "Card check-in isn't working right now. Please tap Sign in manually."}), 503
    open_now = _arena_is_open_now(cfg, kcfg)
    if not profile:
        if not open_now:
            # After hours a card nobody saved can still be on a team roster (PUID from registration).
            player, tier, _ = _team_for_card(cfg, data.get("code"))
            held = player and _card_on_hold(cfg, player.get("purdue_email"), player.get("full_name") or "", kid, kcfg)
            if held:
                return held
            if player:
                out = _team_card_identity(player, tier, kid)
                out.update({"success": True, "known": True, "open": False, "recent_min": None})
                _add_usual(out, player.get("purdue_email"), kcfg)
                return jsonify(out)
            return jsonify({"success": True, "known": False, "open": False, "message": _arena_closed_message(cfg)})
        if not _card_rate_ok(_card_new_hits, kid, _CARD_NEW_RATE, _CARD_NEW_WINDOW):
            return jsonify({"success": False, "reason": "busy",
                            "error": "Too many new cards in a row. Please tap Sign in manually."}), 429
        now = time.monotonic()
        for t in [t for t, p in _card_links.items() if p["exp"] < now]:
            _card_links.pop(t, None)
        tok = secrets.token_urlsafe(16)
        _card_links[tok] = {"key": key, "kid": kid, "exp": now + CARD_LINK_TTL_S}
        return jsonify({"success": True, "known": False, "open": True, "link": tok, "ttl": CARD_LINK_TTL_S})

    email = _norm_email(profile.get("email"))
    first, last = _card_names(profile)
    try:
        puid_db.touch_key(key)
    except Exception:
        pass
    held = _card_on_hold(cfg, email, (first + " " + last).strip(), kid, kcfg)
    if held:
        return held
    if not open_now:
        # After hours only approved team members get in (when Team Check-In is on).
        player, tier, _ = _team_for_card(cfg, data.get("code"), email)
        held = player and _card_on_hold(cfg, player.get("purdue_email"), player.get("full_name") or "", kid, kcfg,
                                        "Team Check-In")
        if held:
            return held
        if not player:
            return jsonify({"success": True, "known": True, "open": False, "first": first,
                            "message": _arena_closed_message(cfg)})
        out = _team_card_identity(player, tier, kid)
        out.update({"success": True, "known": True, "open": False, "recent_min": None})
        _add_usual(out, player.get("purdue_email"), kcfg)
        return jsonify(out)
    out = _card_identity(email, first, last, kid)
    out.update({"success": True, "known": True, "open": True})
    _add_esports(out, cfg, data.get("code"), email, kid)
    _add_usual(out, email, kcfg)
    return jsonify(out)


def _add_esports(out, cfg, code, email, kid):
    """Open hours: if the card is a varsity/JV player's, the kiosk shows their team and which PCs
    they can use, with a way into Team Check-In. Only the tier, game, team names and PC access."""
    try:
        player, tier, _ = _team_for_card(cfg, code, email)
        if player:
            t = _team_card_identity(player, tier, kid, pick=False)
            out["esports"] = {k: t[k] for k in ("team", "game", "teams", "captain", "access")}
    except Exception as e:
        logger.error(f"[CARD] team lookup failed: {type(e).__name__}")


# -- Team Check-In by Pride Card ------------------------------------------------------
# The Team Check-In panel asks for a scan first. The card is matched to the PUID the
# player gave on their varsity registration (copied onto their roster entry, encrypted
# in rosters.json), or failing that to the email their card was saved to. A match hands
# the kiosk the same kind of "pick:" token as a normal scan; /api/arena/varsity-checkin
# trades it back. The kiosk gets the first name and roster details (tier, game, team
# names), never the email or the PUID.
def _roster_by_puid(canon):
    """The roster player whose registration PUID is this card (8 to 10 digits, leading
    zeros optional), or None. Every entry is compared, in constant time."""
    if not canon:
        return None
    from .rosters import load_rosters
    try:
        players = load_rosters().get("players", [])
    except Exception as e:
        logger.error(f"[TEAM CARD] roster load failed: {type(e).__name__}")
        return None
    want, hit = canon.encode(), None
    for p in players:
        d = re.sub(r"\D", "", str(p.get("puid") or ""))
        if 8 <= len(d) <= 10 and d.strip("0") and hmac.compare_digest(d.zfill(10).encode(), want) and hit is None:
            hit = p
    return hit


def _team_tier(player):
    """("varsity" | "jv", None) for an active varsity/JV player, else (None, reason)."""
    ptype = (player.get("player_type") or "").lower()
    if "varsity" not in ptype and "jv" not in ptype:
        return None, "not_team"
    if (player.get("status") or "active").lower() != "active":
        return None, "inactive"
    if not _norm_email(player.get("purdue_email")):
        return None, "no_email"
    return ("varsity" if "varsity" in ptype else "jv"), None


def _team_for_card(cfg, code, card_email=None):
    """(player, tier, reason) for a scanned card: by registration PUID first, then by the
    email the card is saved to. Needs Team Check-In switched on."""
    if not cfg.get("varsity_checkin", False):
        return None, None, "off"
    reason = "not_found"
    player = _roster_by_puid(puid_db.canonical_puid(code))
    if player:
        tier, why = _team_tier(player)
        if tier:
            return player, tier, None
        reason = why
    if card_email:
        from .ggleap import _arena_find_varsity
        p2, _ = _arena_find_varsity("", "", card_email, check_name=False)
        if p2:
            tier, why = _team_tier(p2)
            if tier:
                return p2, tier, None
    return None, None, reason


def _team_blocked(cfg, email, name, kid, kcfg):
    """True if a team member's arena access is on hold (suspension or kiosk ban).
    Records a flag so staff see the attempt on the Live Feed."""
    email = _norm_email(email)
    if not email:
        return False
    susp = arena_db.suspension_active(email)
    w = _arena_watch_entry(cfg, email)
    banned = bool(w and (w.get("mode") or "watch") == "ban")
    if susp or banned:
        try:
            _arena_add_flag("suspended" if susp else "banned", "high", email, name, kid, kcfg,
                            "Team Check-In while " + ("suspended" if susp else "banned"))
        except Exception:
            pass
        return True
    return False


TEAM_ON_HOLD_MESSAGE = "Your arena access is on hold. Please see the staff member at the front desk."


def _card_on_hold(cfg, email, name, kid, kcfg, where="Pride Card scan"):
    """A suspended or banned student's card is stopped at the scan, not later at the PC step.
    Returns the same 403 as a typed check-in (reason suspended / suspended_wellness / banned,
    which the kiosk shows as its "access on hold" notice) and flags it for staff; None if clear."""
    email = _norm_email(email)
    if not email:
        return None
    reason = _blocked_reason(cfg, email)
    if reason not in ("suspended", "suspended_wellness", "banned"):
        return None
    if reason == "banned":
        g = cfg.get("signin_guard") or {}
        msg = (g.get("ban_message") or "").strip() or "Please see the staff member at the front desk to check in."
    else:
        from .arena_people import SUSPENDED_KIOSK_MESSAGE, SUSPENDED_WELLNESS_KIOSK_MESSAGE
        msg = SUSPENDED_WELLNESS_KIOSK_MESSAGE if reason == "suspended_wellness" else SUSPENDED_KIOSK_MESSAGE
    try:
        _arena_add_flag("ban" if reason == "banned" else "suspended", "high", email, name, kid, kcfg,
                        f"{where} while {'banned' if reason == 'banned' else 'suspended'}")
    except Exception:
        pass
    return jsonify({"success": False, "blocked": True, "reason": reason, "error": msg}), 403


def team_access(tier):
    """The PCs a team member can use (same rule as /api/arena/varsity-checkin): Varsity gets
    Stage and Island, JV gets Island only (Stage is Varsity-only)."""
    return ["stage", "island"] if tier == "varsity" else ["island"]


def _team_card_identity(player, tier, kid, pick=True):
    full = " ".join(str(player.get("full_name") or "").split())
    parts = full.split(" ") if full else [""]
    first, last = arena_db.tidy_name(parts[0]), arena_db.tidy_name(" ".join(parts[1:]))
    email = _norm_email(player.get("purdue_email"))
    teams = []
    try:
        from .rosters import load_teams
        ids = player.get("team_ids") or ([player["team_id"]] if player.get("team_id") else [])
        by_id = {t.get("id"): t for t in load_teams().get("teams", [])}
        teams = [str(by_id[i].get("name") or "")[:40] for i in ids if i in by_id and by_id[i].get("name")][:3]
    except Exception:
        pass
    return {"pick": _af_new_pick(email, kid, {"scan": True, "first": first, "last": last}) if pick else None,
            "ttl": AUTOFILL_TTL_S, "first": first, "returning": True, "team": tier, "game": str(player.get("game") or "")[:40],
            "teams": teams, "captain": bool(player.get("is_captain")), "access": team_access(tier)}


@app.route('/api/arena/kiosk/<kid>/team-card', methods=['POST'])
def api_arena_kiosk_team_card(kid):
    """Kiosk Team Check-In: a team member scanned their Pride Card."""
    cfg, kcfg, err = _card_gate(kid)
    if err:
        return err
    if not cfg.get("varsity_checkin", False):
        return jsonify({"success": False, "reason": "off", "error": "Team Check-In is not available right now."}), 403
    if not _card_rate_ok(_card_hits, (request.remote_addr or "", kid), _CARD_RATE, _CARD_WINDOW):
        return jsonify({"success": False, "reason": "busy",
                        "error": "Too many scans in a row. Please wait a minute, or tap Sign in manually."}), 429
    data = request.get_json(silent=True) or {}
    code = data.get("code")
    if not puid_db.canonical_puid(code):
        return jsonify({"success": False, "reason": "bad_scan", "error": "That didn't scan right. Please try again."}), 400
    card_email = None
    try:
        profile = puid_db.lookup_key(puid_db.card_key(code))
        if profile:
            card_email = _norm_email(profile.get("email"))
    except Exception as e:
        logger.error(f"[TEAM CARD] card lookup failed: {type(e).__name__}")
    player, tier, reason = _team_for_card(cfg, code, card_email)
    if not player:
        if not _card_rate_ok(_card_new_hits, kid, _CARD_NEW_RATE, _CARD_NEW_WINDOW):
            return jsonify({"success": False, "reason": "busy",
                            "error": "Too many cards in a row. Please tap Sign in manually."}), 429
        msg = {"inactive": "Your spot on the team roster isn't active right now. Please check with your coach.",
               "not_team": "This card isn't on a varsity or JV roster. Tap Sign in manually, or check with your coach."}.get(
            reason, "We couldn't find this Pride Card on a team roster. Tap Sign in manually, "
                    "or ask your coach to check the PUID on your roster.")
        return jsonify({"success": False, "reason": reason or "not_found", "error": msg}), 404
    held = _card_on_hold(cfg, card_email, "", kid, kcfg, "Team Check-In") \
        or _card_on_hold(cfg, player.get("purdue_email"), player.get("full_name") or "", kid, kcfg, "Team Check-In")
    if held:
        return held
    out = _team_card_identity(player, tier, kid)
    out["success"] = True
    _add_usual(out, player.get("purdue_email"), kcfg)
    return jsonify(out)


@app.route('/api/arena/kiosk/<kid>/card-link', methods=['POST'])
def api_arena_kiosk_card_link(kid):
    """Kiosk: first scan of a card we don't know. The student signed in with name and
    email (autofill allowed); save the card to that email. One card per email."""
    cfg, kcfg, err = _card_gate(kid)
    if err:
        return err
    if not _arena_is_open_now(cfg, kcfg):
        return jsonify({"success": False, "error": _arena_closed_message(cfg)}), 403
    data = request.get_json(silent=True) or {}
    tok = _clean_str(data.get("link"), 60)
    link = _card_links.get(tok)
    if not link or link["kid"] != kid or link["exp"] < time.monotonic():
        if link and link["exp"] < time.monotonic():
            _card_links.pop(tok, None)
        return jsonify({"success": False, "reason": "link_expired",
                        "error": "That took a little too long. Please scan your card again."}), 400
    first = arena_db.tidy_name(_clean_str(data.get("firstName") or data.get("first_name"), 60))
    last = arena_db.tidy_name(_clean_str(data.get("lastName") or data.get("last_name"), 60))
    name = (first + " " + last).strip()
    if not first or not last:
        return jsonify({"success": False, "error": "Please enter your first and last name."}), 400
    email = _kiosk_email(data, kid)
    if _kiosk_pick_used(data) and not email:
        return _pick_expired_response()
    domains = [d.lower().lstrip("@") for d in (cfg.get("email_domains") or [])]
    if not email or "@" not in email or (domains and not any(email.endswith("@" + d) for d in domains)):
        allowed = " or ".join("@" + d for d in domains) if domains else "a valid email"
        return jsonify({"success": False, "error": f"Please use {allowed}."}), 400
    if not (data.get("acceptedRules") or data.get("accepted_rules")):
        return jsonify({"success": False, "error": "You must accept the Arena Rules to continue."}), 400
    if _arena_name_check(cfg, email, name, kid):
        return _arena_name_mismatch_response()
    try:
        puid_db.link(link["key"], first_name=first, last_name=last, email=email, name=name)
    except Exception as e:
        logger.error(f"[CARD] link failed: {type(e).__name__}")
        return jsonify({"success": False, "error": "We couldn't save your card right now. Please tap Sign in manually."}), 503
    _card_links.pop(tok, None)
    log_activity("arena_card_link", "arena", f"Pride Card linked for {name} at {kcfg.get('label') or kid}")
    held = _card_on_hold(cfg, email, name, kid, kcfg)
    if held:
        return held
    out = _card_identity(email, first, last, kid)
    out.update({"success": True, "recent_min": None})
    _add_esports(out, cfg, None, email, kid)
    _add_usual(out, email, kcfg)
    return jsonify(out)


@app.route('/arena/pnw-life-qr/<store>.svg')
def arena_pnw_life_qr(store):
    """Public: QR codes to the PNW Life app (Pride Card) on the App Store / Google Play."""
    from io import BytesIO
    from flask import Response
    import qrcode
    import qrcode.image.svg as _qsvg
    url = PNW_LIFE_APP.get(store)
    if not url:
        return ("Not found", 404)
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=1)
    qr.add_data(url)
    qr.make(fit=True)
    buf = BytesIO()
    qr.make_image(image_factory=_qsvg.SvgPathFillImage).save(buf)
    resp = Response(buf.getvalue(), mimetype="image/svg+xml")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp
