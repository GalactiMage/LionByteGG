"""Nova clock in/out, worker account links, My Shift and Student Workers.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta, timezone
from flask import jsonify, redirect, render_template, request, session
import os
import re
import secrets
import threading
import time

import arena_db
import auth_db
import closing_equipment
import shift_track_db

from .core import (
    DATA_DIR, api_auth_required, api_perm_required, app, has_perm, _is_full_access_user, load_json_file,
    log_activity, logger, login_required, page_permission_required, safe_queue_append, save_json_file,
)
from .lionshift import (
    LIONSHIFT_NOTIFICATION_QUEUE, LIONSHIFT_ROOMS, LIONSHIFT_SCHEDULES, LIONSHIFT_SETTINGS,
    LIONSHIFT_SHIFT_BOARD, LIONSHIFT_SHIFT_DUTIES, LIONSHIFT_SHIFT_LOGS, LIONSHIFT_TRADES,
    LIONSHIFT_WORKERS,
)
from .arena_kiosk import _clean_str
from .bookings import _booking_staff_name
from .settings_hub import LIONSHIFT_SETTINGS_DEFAULTS, _sh_record


# ============ Shift Clock (Nova account <-> LionShift worker) ============
# Mirrors LionShiftGG's Discord rules exactly (cogs/shift-management.py ScheduleSelect):
# a linked worker may clock in today only if they are on a published schedule for today,
# picked up an offered shift for today, or are covering an approved trade for today, and
# they did NOT give that shift away (offer claimed by someone else / approved trade out).
# Clock-ins write the SAME shift_logs.json + workers_cache.json the bot uses, so Nova and
# Discord always agree, and the bot posts the usual "Shift Started/Ended" embed.

def _ls_tz():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("America/Chicago")
    except Exception:
        return timezone(timedelta(hours=-6))


def _ls_today():
    return datetime.now(_ls_tz()).date().isoformat()


def _ls_settings():
    s = dict(LIONSHIFT_SETTINGS_DEFAULTS)
    s.update(load_json_file(LIONSHIFT_SETTINGS, {}) or {})
    return s


def _ls_rooms_map():
    rooms = load_json_file(LIONSHIFT_ROOMS, []) or []
    return {r.get("id"): r for r in rooms if isinstance(r, dict)}


def _ls_room_label(room_id):
    r = _ls_rooms_map().get(room_id)
    return (str(r.get("emoji", "")).strip() + " " + str(r.get("name", ""))).strip() if r else ""


def _ls_fmt_time(hhmm):
    try:
        h, m = [int(x) for x in str(hhmm).split(":")[:2]]
        return datetime(2000, 1, 1, h, m).strftime("%I:%M %p").lstrip("0")
    except Exception:
        return str(hhmm or "")


def _ls_worker(discord_id):
    for w in load_json_file(LIONSHIFT_WORKERS, []) or []:
        if str(w.get("id") or w.get("discord_id")) == str(discord_id):
            return w
    return None


def _ls_clock_state(discord_id):
    """(clocked_in, clock_in_time, shift_type) — workers_cache first, then today's logs (same fallback as the bot)."""
    did = str(discord_id)
    w = _ls_worker(did) or {}
    if w.get("clocked_in"):
        return True, w.get("clock_in_time"), w.get("current_shift_type")
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=20)).replace(tzinfo=None).isoformat()
    mine = sorted([l for l in (load_json_file(LIONSHIFT_SHIFT_LOGS, []) or []) if str(l.get("user_id")) == did
                   and _ls_naive_utc(l.get("timestamp")) >= cutoff], key=lambda x: _ls_naive_utc(x.get("timestamp")))
    if mine and mine[-1].get("action") == "start":
        return True, mine[-1].get("timestamp"), mine[-1].get("shift_type")
    return False, None, None


def _ls_naive_utc(ts):
    """Any stored timestamp -> naive-UTC ISO string, so bot (naive) and Nova (aware) logs compare correctly."""
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt.isoformat()
    except Exception:
        return ""


def _ls_clock_day(ts):
    """The Chicago calendar day a clock-in timestamp falls on."""
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(_ls_tz()).date().isoformat()
    except Exception:
        return None


def _ls_shift_view(sh, source, schedule=None):
    stype = sh.get("type") or sh.get("shift_type") or "mid"
    room = sh.get("room") or ""
    return {"type": stype, "type_label": {"opener": "Opener", "mid": "Mid-Shift", "closer": "Closer"}.get(stype, stype.title()),
            "start": sh.get("start", ""), "end": sh.get("end", ""), "start_label": _ls_fmt_time(sh.get("start")), "end_label": _ls_fmt_time(sh.get("end")),
            "room": room, "room_label": _ls_room_label(room), "date": sh.get("date"), "source": source,
            "schedule": {"start_date": (schedule or {}).get("start_date"), "end_date": (schedule or {}).get("end_date"),
                         "schedule_link": (schedule or {}).get("schedule_link")} if schedule else None}


def _ls_minutes(hhmm):
    try:
        h, m = [int(x) for x in str(hhmm).split(":")[:2]]
        return h * 60 + m
    except Exception:
        return None


def _ls_add_timing(v):
    """Absolute start/end (Chicago, with offset) + length, so the page can show live countdowns."""
    try:
        from datetime import date as _date
        d = _date.fromisoformat(v.get("date") or _ls_today())
        sm, em = _ls_minutes(v.get("start")), _ls_minutes(v.get("end"))
        if sm is None or em is None:
            return v
        if em <= sm:
            em += 24 * 60                      # overnight shift
        tz = _ls_tz()
        base = datetime(d.year, d.month, d.day, tzinfo=tz)
        st = base + timedelta(minutes=sm)
        en = base + timedelta(minutes=em)
        v.update(start_iso=st.isoformat(), end_iso=en.isoformat(), minutes=em - sm,
                 hours_label=(f"{(em - sm) // 60} hr" + ("s" if (em - sm) // 60 != 1 else "") if (em - sm) % 60 == 0 else f"{(em - sm) / 60:.1f} hrs"))
    except Exception:
        pass
    return v


def _ls_pick_shift(shifts):
    """The shift happening now (or starting within 45 min), else the next one today, else the last one."""
    if not shifts:
        return None
    now = datetime.now(_ls_tz())
    def t(v, k):
        try:
            return datetime.fromisoformat(v[k])
        except Exception:
            return None
    timed = [v for v in shifts if t(v, "start_iso") and t(v, "end_iso")]
    if not timed:
        return shifts[0]
    current = [v for v in timed if t(v, "start_iso") - timedelta(minutes=45) <= now <= t(v, "end_iso")]
    if current:
        return min(current, key=lambda v: t(v, "start_iso"))
    upcoming = [v for v in timed if t(v, "start_iso") > now]
    if upcoming:
        return min(upcoming, key=lambda v: t(v, "start_iso"))
    return max(timed, key=lambda v: t(v, "end_iso"))


def _ls_task_list(room_id, shift_type, action_key):
    """Tasks for a role as [{text, required}] (same rules as the bot's checklist)."""
    duties = load_json_file(LIONSHIFT_SHIFT_DUTIES, {}) or {}
    if isinstance(duties.get("opener"), dict):
        block = duties
    elif room_id and isinstance(duties.get(room_id), dict):
        block = duties[room_id]
    else:
        block = next((v for v in duties.values() if isinstance(v, dict) and isinstance(v.get("opener"), dict)), {})
    role = (block.get(shift_type) or {}) if isinstance(block, dict) else {}
    out = []
    for t in role.get("tasks", []) or []:
        if isinstance(t, str) and t.strip():
            out.append({"text": t.strip(), "required": False})
        elif isinstance(t, dict) and (t.get("text") or "").strip() and t.get("show_on", "both") in ("both", action_key):
            out.append({"text": t["text"].strip(), "required": bool(t.get("required"))})
    return role.get("greeting") or "", out


def _ls_enrich(v, did, schedules, board):
    """Role greeting, start/end tasks, late threshold and who else is working today."""
    greet, start_tasks = _ls_task_list(v.get("room"), v.get("type"), "start")
    _g, end_tasks = _ls_task_list(v.get("room"), v.get("type"), "end")
    v["greeting"] = greet or f"You're the {v.get('type_label', 'shift')} today!"
    v["tasks_start"], v["tasks_end"] = start_tasks, end_tasks
    try:
        v["late_after_minutes"] = int(_ls_settings().get("late_alert_minutes", 10))
    except Exception:
        v["late_after_minutes"] = 10
    names = {str(w.get("id") or w.get("discord_id")): w for w in (load_json_file(LIONSHIFT_WORKERS, []) or [])}
    today, mates, seen = v.get("date"), [], set()
    for s in schedules:
        for sh in s.get("shifts") or []:
            wid = str(sh.get("worker_id", ""))
            if sh.get("date") != today or wid == str(did) or not wid or (wid, sh.get("type")) in seen:
                continue
            taker = next((o.get("taken_by") for o in board.values() if str(o.get("worker_id")) == wid and o.get("date") == today
                          and o.get("shift_type") == sh.get("type") and o.get("taken_by")), None)
            who = str(taker) if taker else wid
            if who == str(did):
                continue
            seen.add((wid, sh.get("type")))
            w = names.get(who) or {}
            mates.append({"name": w.get("name") or sh.get("worker_name") or "Worker", "avatar_url": w.get("avatar_url"),
                          "type_label": {"opener": "Opener", "mid": "Mid-Shift", "closer": "Closer"}.get(sh.get("type"), (sh.get("type") or "").title()),
                          "start_label": _ls_fmt_time(sh.get("start")), "end_label": _ls_fmt_time(sh.get("end")),
                          "room_label": _ls_room_label(sh.get("room")), "on_shift": bool(w.get("clocked_in"))})
    v["coworkers"] = sorted(mates, key=lambda m: m["start_label"])[:12]
    return v


def _ls_shift_status(discord_id):
    """Today's eligibility for a worker — the same decision the Discord bot makes."""
    did, today = str(discord_id), _ls_today()
    schedules = [s for s in (load_json_file(LIONSHIFT_SCHEDULES, []) or []) if isinstance(s, dict) and s.get("status", "published") != "draft"]
    board = (load_json_file(LIONSHIFT_SHIFT_BOARD, {}) or {}).get("shift_board", {}) or {}
    trades = load_json_file(LIONSHIFT_TRADES, []) or []

    mine_today = [(sh, s) for s in schedules for sh in (s.get("shifts") or []) if str(sh.get("worker_id", "")) == did and sh.get("date") == today]
    valid, blocked = [], None
    for sh, sched in mine_today:
        stype = sh.get("type", "")
        gave_away = any(str(o.get("worker_id")) == did and o.get("date") == today and o.get("shift_type") == stype and o.get("taken_by") for o in board.values())
        traded = any(t.get("status") == "approved" and str(t.get("requester_id")) == did and t.get("date") == today for t in trades)
        if gave_away:
            blocked = blocked or "offered_claimed"; continue
        if traded:
            blocked = blocked or "trade_approved"; continue
        valid.append(_ls_shift_view(sh, "schedule", sched))
    if not valid:
        valid += [_ls_shift_view(o, "offer") for o in board.values() if str(o.get("taken_by")) == did and o.get("date") == today]
        valid += [_ls_shift_view(t, "trade") for t in trades if t.get("status") == "approved" and str(t.get("target_id")) == did and t.get("date") == today]
    for v in valid:
        _ls_add_timing(v)
    assigned = _ls_pick_shift(valid)
    if assigned:
        _ls_enrich(assigned, did, schedules, board)

    reason_text = {
        "offered_claimed": "Your shift today was offered and picked up by another worker, so you aren't eligible to clock in today.",
        "trade_approved": "Your shift trade for today was approved. Another worker is covering your shift, so you aren't eligible to clock in today.",
        "not_scheduled": "You aren't scheduled to work today and have no approved shift trades or picked-up offers.",
    }
    reason = None if assigned else (blocked or "not_scheduled")

    # Next upcoming shift (for a helpful "your next shift is…" line).
    nxt = None
    upcoming = sorted(((sh.get("date"), sh.get("start", ""), sh, s) for s in schedules for sh in (s.get("shifts") or [])
                       if str(sh.get("worker_id", "")) == did and (sh.get("date") or "") > today), key=lambda x: (x[0], x[1]))
    for d, _st, sh, s in upcoming:
        if not any(str(o.get("worker_id")) == did and o.get("date") == d and o.get("shift_type") == sh.get("type") and o.get("taken_by") for o in board.values()):
            nxt = _ls_shift_view(sh, "schedule", s); break
    if nxt:
        _ls_add_timing(nxt)
    clocked, since, ctype = _ls_clock_state(did)
    if clocked and ctype and assigned and assigned.get("type") != ctype:
        alt = next((x for x in valid if x.get("type") == ctype), None)
        if alt:                                   # show the shift they actually clocked in for
            assigned = _ls_enrich(alt, did, schedules, board)
    stale = bool(clocked and since and (_ls_clock_day(since) or today) < today)
    return {"today": today, "eligible": bool(assigned), "shift": assigned,
            "other_shifts": [{k: x.get(k) for k in ("type", "type_label", "start_label", "end_label", "room_label", "start_iso", "end_iso")} for x in valid if x is not assigned], "reason": reason, "reason_text": reason_text.get(reason),
            "clocked_in": clocked, "clock_in_time": since, "clocked_shift_type": ctype, "stale_clock_in": stale, "next_shift": nxt,
            "checked_at": datetime.now(timezone.utc).isoformat()}


def _ls_tasks(room_id, shift_type, action_key):
    duties = load_json_file(LIONSHIFT_SHIFT_DUTIES, {}) or {}
    block = {}
    if isinstance(duties.get("opener"), dict):
        block = duties
    elif room_id and isinstance(duties.get(room_id), dict):
        block = duties[room_id]
    else:
        block = next((v for v in duties.values() if isinstance(v, dict) and isinstance(v.get("opener"), dict)), {})
    out = []
    for t in (block.get(shift_type, {}) or {}).get("tasks", []) or []:
        if isinstance(t, str):
            out.append(t)
        elif isinstance(t, dict) and (t.get("text") or "").strip() and t.get("show_on", "both") in ("both", action_key):
            out.append(("⚠️ " if t.get("required") else "") + t["text"].strip())
    return out


_ls_clock_lock = threading.Lock()


def _ls_record_clock(action, did, worker_name, shift, nova_user):
    """Write the shift log + worker clock state exactly like the bot does, then ask the
    bot to post its usual log embed in Discord."""
    stype = (shift or {}).get("type") or "mid"
    room = (shift or {}).get("room") or None
    now = datetime.utcnow()
    with _ls_clock_lock:
        logs = load_json_file(LIONSHIFT_SHIFT_LOGS, []) or []
        logs.append({"action": action, "user_id": str(did), "user_name": worker_name, "shift_type": stype, "room": room,
                     "schedule": (shift or {}).get("schedule"), "timestamp": now.isoformat(), "source": "nova_webclock",
                     "nova_user": nova_user, "tasks": _ls_tasks(room, stype, "start" if action == "start" else "end")})
        save_json_file(LIONSHIFT_SHIFT_LOGS, logs[-100:])
        workers = load_json_file(LIONSHIFT_WORKERS, []) or []
        hit = next((w for w in workers if str(w.get("id") or w.get("discord_id")) == str(did)), None)
        if not hit:
            hit = {"id": str(did), "discord_id": str(did), "name": worker_name}
            workers.append(hit)
        hit["clocked_in"] = action == "start"
        if action == "start":
            hit["current_shift_type"] = stype
            hit["clock_in_time"] = datetime.now(timezone.utc).isoformat()
        else:
            hit.pop("current_shift_type", None)
            hit.pop("clock_in_time", None)
        save_json_file(LIONSHIFT_WORKERS, workers)
    try:
        safe_queue_append(LIONSHIFT_NOTIFICATION_QUEUE, {
            "type": "shift_log", "status": "pending", "action": action, "worker_id": str(did), "worker_name": worker_name,
            "shift_type": stype, "room": room, "schedule": (shift or {}).get("schedule"), "timestamp": now.isoformat(),
            "source": "Nova WebClock", "nova_user": nova_user, "created_at": datetime.now(timezone.utc).isoformat()})
    except Exception as e:
        logger.warning(f"[SHIFTCLOCK] could not queue Discord shift log: {e}")


def _nova_student_worker_account(user_id):
    u = auth_db.get_user_by_id(user_id) if user_id else None
    if not u or u.get("is_admin") or not u.get("group_id"):
        return False
    g = auth_db.get_group_by_id(u["group_id"])
    return bool(g and (g.get("name") or "").strip().lower() == "student workers")


_ls_recent_ok = {}          # discord_id -> (monotonic time, shift dict) when Nova last said "you have a shift"
_LS_GRACE_S = 20 * 60


def _shift_me(intent=None):
    du = session.get("dashboard_user") or {}
    uid = du.get("id")
    link = auth_db.get_worker_link(uid) if uid else None
    s = _ls_settings()
    me = {"linked": bool(link), "enforce": s.get("clockin_enforce_schedule", True) is not False,
          "require_link": s.get("clockin_require_link", True) is not False,
          "is_student_worker": _nova_student_worker_account(uid), "worker": None, "status": None,
          "session_id": None, "tasks_left": 0, "tasks_block": False}
    if link:
        w = _ls_worker(link["discord_id"]) or {}
        me["worker"] = {"discord_id": link["discord_id"], "name": w.get("name") or link.get("discord_name") or "Worker",
                        "username": w.get("username") or "", "avatar_url": w.get("avatar_url"),
                        "has_role": bool(w.get("name"))}
        me["status"] = _ls_shift_status(link["discord_id"])
        _s = _shift_sync(link["discord_id"], me["worker"]["name"], me["status"])
        if _s:
            me["session_id"] = _s["id"]
            me["tasks_left"] = shift_track_db.tasks_left(_s["id"])
            # A forgotten clock-in from an earlier day never traps anyone behind tasks.
            me["tasks_block"] = bool(me["tasks_left"]) and not me["status"].get("stale_clock_in")
        # Only when they're actually heading to Purdue WebClock to clock in (not just looking).
        if intent == "in" and me["status"]["eligible"] and not me["status"]["clocked_in"]:
            _ls_recent_ok[link["discord_id"]] = (time.monotonic(), me["status"]["shift"])
    me["blocked_unlinked"] = (not link) and me["is_student_worker"] and me["require_link"]
    return me


def _shift_clock(action, role=None, room=None):
    """One clock in/out from Nova. Returns (http_status, payload)."""
    action = "out" if action == "out" else "in"
    who = _booking_staff_name()
    du = session.get("dashboard_user") or {}
    me = _shift_me()
    if me["blocked_unlinked"]:
        return 403, {"success": False, "code": "not_linked", "error": "Your Nova account isn't linked to your LionShift worker profile yet. Ask an admin to link it."}
    if me["linked"]:
        did, wname = me["worker"]["discord_id"], me["worker"]["name"]
        st = me["status"]
        if action == "in":
            if st["clocked_in"]:
                return 409, {"success": False, "code": "already_in", "error": "You're already clocked in.", "status": st}
            changed = False
            if me["enforce"] and not st["eligible"]:
                recent = _ls_recent_ok.get(did)
                if recent and time.monotonic() - recent[0] < _LS_GRACE_S:
                    # They were shown a valid shift and went to WebClock; the schedule changed since.
                    st = dict(st, shift=recent[1]); changed = True
                    log_activity("webclock_schedule_changed", "arena", f"{wname}'s shift changed while they were clocking in; accepted the shift they were shown ({recent[1].get('type')} {recent[1].get('start')}-{recent[1].get('end')})", success=True)
                else:
                    log_activity("webclock_blocked", "arena", f"{who} tried to clock in without a shift ({st['reason']})", success=False)
                    return 403, {"success": False, "code": st["reason"], "error": st["reason_text"], "status": st}
            shift = st["shift"] or {"type": role if role in ("opener", "mid", "closer") else "mid", "room": room}
            _ls_record_clock("start", did, wname, shift, du.get("username") or who)
            _ls_recent_ok.pop(did, None)
            try:
                shift_track_db.start_session(did, wname, du.get("id"), du.get("username"), shift,
                                             datetime.now(timezone.utc).isoformat(), "nova",
                                             _shift_role_tasks(shift.get("room"), shift.get("type")))
            except Exception as e:
                logger.warning(f"[MYSHIFT] could not start shift tracking: {e}")
        else:
            if not st["clocked_in"]:
                return 409, {"success": False, "code": "not_in", "error": "You haven't started a shift, so there's nothing to clock out of.", "status": st}
            shift = st["shift"] or {"type": st.get("clocked_shift_type") or role or "mid", "room": room}
            if st.get("clocked_shift_type"):
                shift = dict(shift, type=st["clocked_shift_type"])
            if me.get("tasks_block"):
                n = me["tasks_left"]
                log_activity("webclock_blocked", "arena", f"{who} tried to clock out with {n} shift task(s) left", success=False)
                return 409, {"success": False, "code": "tasks_incomplete", "tasks_left": n, "status": st,
                             "error": f"You still have {n} task{'s' if n != 1 else ''} to finish on My Shift before you can clock out."}
            _ls_record_clock("end", did, wname, shift, du.get("username") or who)
            if me.get("session_id"):
                try:
                    shift_track_db.end_session(me["session_id"], None, "nova")
                except Exception as e:
                    logger.warning(f"[MYSHIFT] could not close shift tracking: {e}")
        detail = f"Clocked {action} ({(shift.get('type') or 'shift').title()}) via Nova WebClock as {wname}"
        log_activity(f"webclock_clock_{action}", "arena", detail)
        try:
            arena_db.log_staff_action(who, f"clock_{action}", who, detail)
        except Exception as e:
            logger.warning(f"[WEBCLOCK] staff log failed: {e}")
        return 200, {"success": True, "linked": True, "shift": shift, "status": _ls_shift_status(did),
                     "schedule_changed": bool(action == "in" and changed)}
    # Not linked and not a student worker (admins / other staff): log it like before.
    role = role if role in ("opener", "mid", "closer") else "shift"
    detail = f"Clocked {action} ({role.title()}{', ' + room if room else ''}) via Nova WebClock"
    log_activity(f"webclock_clock_{action}", "arena", detail)
    try:
        arena_db.log_staff_action(who, f"clock_{action}", who, detail)
    except Exception as e:
        logger.warning(f"[WEBCLOCK] staff log failed: {e}")
    return 200, {"success": True, "linked": False}


@app.route('/api/shift/me')
@api_auth_required
@api_perm_required('arena.webclock')
def api_shift_me():
    resp = jsonify(dict(_shift_me("in" if request.args.get("intent") == "in" else None), success=True))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/shift/clock', methods=['POST'])
@api_auth_required
@api_perm_required('arena.webclock')
def api_shift_clock():
    data = request.get_json(silent=True) or {}
    code, payload = _shift_clock(data.get("action"), data.get("role"), _clean_str(data.get("room"), 40))
    return jsonify(payload), code


# ---- Admin: linking accounts to workers ----

def _link_name_key(s):
    import unicodedata as _ud
    s = _ud.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in s if ch.isalnum())


def _link_suggest(worker, accounts):
    """Best unlinked account for a worker by name, or None when it isn't clear-cut."""
    keys = {_link_name_key(worker.get("name")), _link_name_key((worker.get("username") or "").split("#")[0])} - {""}
    firsts = {_link_name_key((worker.get("name") or "").split()[0])} - {""} if worker.get("name") else set()
    scored = []
    for a in accounts:
        ak = {_link_name_key(a["display_name"]), _link_name_key(a["username"])} - {""}
        afirst = _link_name_key((a["display_name"] or "").split()[0]) if a["display_name"] else ""
        score = 3 if keys & ak else 2 if any(k and any(k in x or x in k for x in ak if len(x) >= 4) for k in keys if len(k) >= 4) else 1 if afirst and afirst in firsts else 0
        if score:
            scored.append((score, a))
    if not scored:
        return None
    best = max(s for s, _ in scored)
    top = [a for s, a in scored if s == best]
    return top[0] if len(top) == 1 else None


def _link_admin_guard():
    if not _is_full_access_user():
        return jsonify({"success": False, "error": "Only admins can link worker accounts."}), 403
    return None


def _link_history(name, old, new):
    try:
        _sh_record("LionShift", [(f"worker_links.{name}", old or "(not linked)", new or "(not linked)")], "hub")
    except Exception:
        pass


# When Nova first saw each worker in the bot's list (a fallback for the bot's own role_since).
LS_WORKER_SEEN_FILE = os.path.join(DATA_DIR, "lionshift_worker_seen.json")


def _ls_role_since(workers):
    """{discord_id: ISO time they got the Student Worker role, or None if unknown}.
    Uses the bot's role_since, else the first time Nova saw them. The first time this runs,
    everyone already there is marked unknown, so only people added later count as new."""
    first = not os.path.exists(LS_WORKER_SEEN_FILE)   # (the loader returns {} for a missing file)
    seen = {} if first else load_json_file(LS_WORKER_SEEN_FILE, {})
    if not isinstance(seen, dict):
        seen = {}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = [str(w.get("id") or w.get("discord_id")) for w in workers]
    new = [i for i in ids if i not in seen]
    for i in new:
        seen[i] = None if first else now
    if first or new:
        try:
            save_json_file(LS_WORKER_SEEN_FILE, seen)
        except Exception:
            pass
    return {i: (w.get("role_since") or seen.get(i)) for i, w in zip(ids, workers)}


def _ls_cache_updated():
    try:
        return datetime.fromtimestamp(os.path.getmtime(LIONSHIFT_WORKERS), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except OSError:
        return None


@app.route('/api/shift/links')
@api_auth_required
def api_shift_links():
    g = _link_admin_guard()
    if g:
        return g
    workers = [w for w in (load_json_file(LIONSHIFT_WORKERS, []) or []) if w.get("name")]
    users = auth_db.get_all_users()
    links = {l["user_id"]: l for l in auth_db.all_worker_links()}
    by_did = {l["discord_id"]: l for l in links.values()}
    uname = {u["id"]: u for u in users}
    free_accounts = [u for u in users if u["id"] not in links and not u.get("is_admin")]
    since = _ls_role_since(workers)
    rows = []
    for w in sorted(workers, key=lambda x: (x.get("name") or "").lower()):
        did = str(w.get("id") or w.get("discord_id"))
        l = by_did.get(did)
        st = _ls_shift_status(did)
        sug = None if l else _link_suggest(w, free_accounts)
        rows.append({"discord_id": did, "name": w.get("name"), "username": w.get("username"), "avatar_url": w.get("avatar_url"),
                     "role_since": since.get(did), "joined_at": w.get("joined_at"),
                     "linked_user": ({"id": l["user_id"], "username": (uname.get(l["user_id"]) or {}).get("username"), "display_name": (uname.get(l["user_id"]) or {}).get("display_name"),
                                      "linked_by": l["linked_by"], "linked_at": l["linked_at"]} if l else None),
                     "suggestion": ({"id": sug["id"], "username": sug["username"], "display_name": sug["display_name"]} if sug else None),
                     "today": {"eligible": st["eligible"], "shift": st["shift"], "clocked_in": st["clocked_in"], "clock_in_time": st["clock_in_time"]},
                     "next_shift": st["next_shift"]})
    worker_ids = {r["discord_id"] for r in rows}
    orphans = []   # links whose Discord member no longer has the Student Worker role
    for l in links.values():
        if l["discord_id"] not in worker_ids:
            u = uname.get(l["user_id"]) or {}
            orphans.append({"user_id": l["user_id"], "username": u.get("username"), "display_name": u.get("display_name"), "discord_id": l["discord_id"], "discord_name": l["discord_name"]})
    sw_unlinked = [{"id": u["id"], "username": u["username"], "display_name": u["display_name"]} for u in users
                   if u["id"] not in links and (u.get("group_name") or "").lower() == "student workers"]
    accounts = [{"id": u["id"], "username": u["username"], "display_name": u["display_name"], "group_name": u.get("group_name"),
                 "is_admin": u.get("is_admin"), "linked_discord": (links.get(u["id"]) or {}).get("discord_id")} for u in users]
    resp = jsonify({"success": True, "workers": rows, "accounts": accounts, "orphans": orphans, "unlinked_student_accounts": sw_unlinked,
                    "settings": {k: _ls_settings().get(k) for k in ("clockin_enforce_schedule", "clockin_require_link")}, "today": _ls_today(),
                    "cache_updated": _ls_cache_updated(), "now": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _do_link(user_id, discord_id, method):
    w = _ls_worker(discord_id)
    if not w or not w.get("name"):
        raise ValueError("That Discord member isn't a LionShift worker (they need the Student Worker role in Discord).")
    u = auth_db.get_user_by_id(int(user_id))
    if not u:
        raise ValueError("Nova account not found.")
    prev_u, prev_w = auth_db.set_worker_link(u["id"], str(discord_id), w.get("name") or "", _booking_staff_name(), method)
    _link_history(u["username"], prev_u and f"{prev_u['discord_name']} ({prev_u['discord_id']})", f"{w.get('name')} ({discord_id})")
    if prev_w and prev_w["user_id"] != u["id"]:
        old = auth_db.get_user_by_id(prev_w["user_id"]) or {}
        _link_history(old.get("username") or str(prev_w["user_id"]), f"{prev_w['discord_name']} ({prev_w['discord_id']})", None)
    log_activity("worker_link", "admin", f"Linked Nova account '{u['username']}' to LionShift worker {w.get('name')} ({discord_id})", target_name=u["display_name"])
    return u, w


@app.route('/api/shift/links', methods=['POST'])
@api_auth_required
def api_shift_link():
    g = _link_admin_guard()
    if g:
        return g
    d = request.get_json(silent=True) or {}
    pairs = d.get("pairs") if isinstance(d.get("pairs"), list) else [{"user_id": d.get("user_id"), "discord_id": d.get("discord_id")}]
    done, errors = [], []
    for p in pairs[:200]:
        try:
            u, w = _do_link(p.get("user_id"), str(p.get("discord_id") or ""), "suggested" if d.get("pairs") else "manual")
            done.append({"user": u["username"], "worker": w.get("name")})
        except Exception as e:
            errors.append(str(e))
    if not done and errors:
        return jsonify({"success": False, "error": errors[0], "errors": errors}), 400
    return jsonify({"success": True, "linked": done, "errors": errors})


@app.route('/api/shift/links/<int:user_id>', methods=['DELETE'])
@api_auth_required
def api_shift_unlink(user_id):
    g = _link_admin_guard()
    if g:
        return g
    prev = auth_db.remove_worker_link(user_id)
    if not prev:
        return jsonify({"success": False, "error": "That account isn't linked."}), 404
    u = auth_db.get_user_by_id(user_id) or {}
    _link_history(u.get("username") or str(user_id), f"{prev['discord_name']} ({prev['discord_id']})", None)
    log_activity("worker_unlink", "admin", f"Unlinked Nova account '{u.get('username')}' from LionShift worker {prev['discord_name']}")
    return jsonify({"success": True})


@app.route('/api/shift/links/create-account', methods=['POST'])
@api_auth_required
def api_shift_link_create_account():
    """Create a Student Workers Nova account for a LionShift worker and link it, in one step."""
    g = _link_admin_guard()
    if g:
        return g
    d = request.get_json(silent=True) or {}
    did = str(d.get("discord_id") or "")
    w = _ls_worker(did)
    if not w or not w.get("name"):
        return jsonify({"success": False, "error": "That Discord member isn't a LionShift worker."}), 400
    if auth_db.get_worker_link_by_discord(did):
        return jsonify({"success": False, "error": "This worker is already linked to a Nova account."}), 409
    username = re.sub(r"[^a-z0-9._-]", "", (d.get("username") or (w.get("username") or w.get("name") or "")).split("#")[0].lower())[:32]
    if len(username) < 3:
        username = (username + "worker")[:32]
    base, n = username, 2
    while auth_db.get_user_by_username(username):
        username = f"{base}{n}"[:32]; n += 1
    display = _clean_str(d.get("display_name") or w.get("name"), 60) or username
    group = next((g2 for g2 in auth_db.get_all_groups() if (g2.get("name") or "").lower() == "student workers"), None)
    password = secrets.token_urlsafe(9)
    u = auth_db.create_user(username, password, display, group["id"] if group else None, False)
    auth_db.set_worker_link(u["id"], did, w.get("name") or "", _booking_staff_name(), "created")
    _link_history(username, None, f"{w.get('name')} ({did})")
    log_activity("create_user", "admin", f"Created Student Worker account '{username}' for LionShift worker {w.get('name')} and linked it", target_name=display)
    return jsonify({"success": True, "user": {"id": u["id"], "username": username, "display_name": display}, "password": password}), 201


# ============ My Shift + Student Workers ============
# Each shift a linked worker works is tracked in shift_track_db with a snapshot of
# their tasks. Workers tick tasks off on Arena Staff -> My Shift; Nova refuses the
# clock-out until every task is done. Directors see everything on LionShift ->
# Student Workers (setup, who's on, task history, wellness checks handled).

WELLNESS_STAFF_EVENTS = {"completed": "Completed", "refused": "Refused", "on_hold": "Put on hold", "pushed_back": "Pushed back"}


def _shift_role_tasks(room_id, shift_type):
    """The role's checklist from LionShift's Shift Tasks editor as [(phase, text, required)]."""
    duties = load_json_file(LIONSHIFT_SHIFT_DUTIES, {}) or {}
    if isinstance(duties.get("opener"), dict):
        block = duties
    elif room_id and isinstance(duties.get(room_id), dict):
        block = duties[room_id]
    else:
        block = next((v for v in duties.values() if isinstance(v, dict) and isinstance(v.get("opener"), dict)), {})
    role = (block.get(shift_type) or {}) if isinstance(block, dict) else {}
    out = []
    for t in role.get("tasks", []) or []:
        if isinstance(t, str) and t.strip():
            out.append(("start", t.strip()[:300], False))
        elif isinstance(t, dict) and (t.get("text") or "").strip():
            out.append(("end" if t.get("show_on") == "end" else "start", t["text"].strip()[:300], bool(t.get("required"))))
    return out


def _ls_last_clock_out(did, after_utc_iso):
    """When a worker clocked out (Discord or Nova) after a given clock-in, from the shift log."""
    after = _ls_naive_utc(after_utc_iso)
    ends = sorted(_ls_naive_utc(l.get("timestamp")) for l in (load_json_file(LIONSHIFT_SHIFT_LOGS, []) or [])
                  if str(l.get("user_id")) == str(did) and l.get("action") == "end" and _ls_naive_utc(l.get("timestamp")) > after)
    return (ends[0] + "Z") if ends else None


def _shift_sync(did, wname, st):
    """Make the tracked session match LionShift's clock state (covers Discord clock-ins/outs).
    Returns the open session or None. Never raises."""
    try:
        s = shift_track_db.open_session(did)
        if st and st.get("clocked_in"):
            if not s:
                sh = dict(st.get("shift") or {"type": st.get("clocked_shift_type") or "mid"})
                if st.get("clocked_shift_type"):
                    sh["type"] = st["clocked_shift_type"]
                l = auth_db.get_worker_link_by_discord(str(did))
                u = auth_db.get_user_by_id(l["user_id"]) if l else None
                sid = shift_track_db.start_session(did, wname, (u or {}).get("id"), (u or {}).get("username"), sh,
                                                   st.get("clock_in_time") or datetime.now(timezone.utc).isoformat(),
                                                   "discord", _shift_role_tasks(sh.get("room"), sh.get("type")))
                s = shift_track_db.get_session(sid)
        elif s:
            shift_track_db.end_session(s["id"], _ls_last_clock_out(did, s["clock_in_at"]), "discord")
            s = None
        return s
    except Exception as e:
        logger.warning(f"[MYSHIFT] sync failed for {did}: {e}")
        return None


def _wellness_staff_rows(since_local_iso):
    """Wellness actions staff took (completed / refused / hold / push back) since a time."""
    try:
        with arena_db.get_db() as conn:
            rows = conn.execute(
                "SELECT e.event_type, e.staff_name, e.created_at, c.machine_name FROM wellness_events e "
                "LEFT JOIN wellness_checks c ON c.id = e.check_id WHERE e.created_at >= ? AND e.event_type IN "
                "('completed','refused','on_hold','pushed_back') ORDER BY e.created_at DESC LIMIT 20000",
                (since_local_iso,)).fetchall()
    except Exception as e:
        logger.warning(f"[MYSHIFT] wellness lookup failed: {e}")
        return []
    return [{"type": r["event_type"], "label": WELLNESS_STAFF_EVENTS.get(r["event_type"], r["event_type"]),
             "staff": (r["staff_name"] or "").strip().lower(), "at": r["created_at"], "machine": r["machine_name"] or ""} for r in rows]


def _staff_names_for(user):
    return {n.strip().lower() for n in ((user or {}).get("display_name"), (user or {}).get("username")) if n and n.strip()}


def _session_view(s, with_tasks=False):
    d = dict(s)
    d["hours"] = round(shift_track_db.session_hours(s), 2)
    if with_tasks:
        d["tasks"] = shift_track_db.session_tasks(s["id"])
        d["task_total"] = len(d["tasks"])
        d["task_done"] = sum(1 for t in d["tasks"] if t["done"])
    return d


def _brief_shift(sh):
    return {k: sh.get(k) for k in ("type", "type_label", "start_label", "end_label", "room_label", "date", "start_iso", "end_iso")} if sh else None


@app.route('/arena/my-shift')
@login_required
@page_permission_required('arena.webclock')
def arena_my_shift():
    return render_template('my_shift.html')


def _ls_iso_date(d):
    """Shift dates are ISO, but older board entries can be m/d/yy."""
    d = str(d or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        return d
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", d)
    if m:
        y = int(m.group(3)); y = y + 2000 if y < 100 else y
        return f"{y:04d}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    return d


def _team_schedule(my_did=None, days=7):
    """The published LionShift schedule for the next `days` days (today first), with who's
    actually working each shift after picked-up offers and approved trades."""
    from datetime import date as _date
    today = _date.fromisoformat(_ls_today())
    dates = [(today + timedelta(days=i)).isoformat() for i in range(days)]
    schedules = [s for s in (load_json_file(LIONSHIFT_SCHEDULES, []) or []) if isinstance(s, dict) and s.get("status", "published") != "draft"]
    board = list(((load_json_file(LIONSHIFT_SHIFT_BOARD, {}) or {}).get("shift_board", {}) or {}).values())
    trades = [t for t in (load_json_file(LIONSHIFT_TRADES, []) or []) if isinstance(t, dict) and t.get("status") == "approved"]
    workers = {str(w.get("id") or w.get("discord_id")): w for w in (load_json_file(LIONSHIFT_WORKERS, []) or []) if isinstance(w, dict)}
    me = str(my_did) if my_did else None
    out_days, mine_days, sched_name = [], [], None
    for d in dates:
        items, seen = [], set()
        for s in schedules:
            for sh in s.get("shifts") or []:
                if sh.get("date") != d:
                    continue
                wid, stype = str(sh.get("worker_id") or ""), sh.get("type") or "mid"
                key = (wid, stype, sh.get("start"), sh.get("end"))
                if key in seen:
                    continue
                seen.add(key)
                if d == dates[0] and not sched_name:
                    sched_name = s.get("name")
                offer = next((o for o in board if str(o.get("worker_id")) == wid and _ls_iso_date(o.get("date")) == d
                              and (o.get("shift_type") or stype) == stype), None)
                trade = next((t for t in trades if str(t.get("requester_id")) == wid and _ls_iso_date(t.get("date")) == d), None)
                cover_id, cover_name = None, None
                if offer and offer.get("taken_by"):
                    cover_id = str(offer["taken_by"])
                    cover_name = offer.get("taken_by_name") or (workers.get(cover_id) or {}).get("name")
                elif trade:
                    cover_id = str(trade.get("target_id") or "")
                    cover_name = trade.get("target_name") or (workers.get(cover_id) or {}).get("name")
                actual = cover_id or wid
                w = workers.get(wid) or {}
                aw = workers.get(actual) or {}
                v = _ls_shift_view(sh, "schedule")
                _ls_add_timing(v)
                v.update(worker_id=wid, worker_name=sh.get("worker_name") or w.get("name") or "Unassigned",
                         avatar_url=w.get("avatar_url"), notes=sh.get("notes") or "",
                         covered_by=cover_name if cover_id else None, cover_avatar=aw.get("avatar_url") if cover_id else None,
                         offered=bool(offer and not offer.get("taken_by")),
                         mine=bool(me and actual == me), gave_away=bool(me and wid == me and cover_id),
                         on_shift=bool(d == dates[0] and aw.get("clocked_in")))
                v.pop("schedule", None)
                items.append(v)
        items.sort(key=lambda x: (x.get("start") or "", x.get("worker_name") or ""))
        if any(i["mine"] for i in items):
            mine_days.append(d)
        out_days.append({"date": d, "shifts": items})
    return {"today": dates[0], "days": out_days, "mine_days": mine_days, "schedule_name": sched_name,
            "has_any": any(dd["shifts"] for dd in out_days)}


@app.route('/api/my-shift')
@api_auth_required
@api_perm_required('arena.webclock')
def api_my_shift():
    me = _shift_me()
    out = {"success": True, "linked": me["linked"], "worker": me["worker"], "blocked_unlinked": me["blocked_unlinked"],
           "is_student_worker": me["is_student_worker"], "enforce": me["enforce"], "status": me["status"],
           "tasks_left": me["tasks_left"], "tasks_block": me["tasks_block"], "session": None, "tasks": [], "preview": [],
           "history": [], "stats": None, "wellness": None, "now": shift_track_db.utcnow()}
    try:
        out["schedule"] = _team_schedule(me["worker"]["discord_id"] if me["linked"] else None)
    except Exception as e:
        logger.warning(f"[MYSHIFT] schedule widget: {e}")
        out["schedule"] = None
    if me["linked"]:
        did = me["worker"]["discord_id"]
        if me["session_id"]:
            s = shift_track_db.get_session(me["session_id"])
            out["session"] = _session_view(s)
            out["tasks"] = shift_track_db.session_tasks(s["id"])
        elif (me["status"] or {}).get("shift"):
            sh = me["status"]["shift"]
            out["preview"] = [{"phase": "assigned", "text": a["text"], "required": 1} for a in shift_track_db.list_assigned(did)
                              if not a.get("for_date") or a["for_date"] <= (sh.get("date") or "9999")] + \
                             [{"phase": ph, "text": t, "required": int(r)} for ph, t, r in _shift_role_tasks(sh.get("room"), sh.get("type"))]
        out["history"] = [_session_view(s) for s in shift_track_db.list_sessions(did, limit=12)]
        out["stats"] = {"week": shift_track_db.worker_stats(did, 7), "month": shift_track_db.worker_stats(did, 30)}
        du = session.get("dashboard_user") or {}
        names = _staff_names_for(auth_db.get_user_by_id(du.get("id")) if du.get("id") else du)
        wk = [r for r in _wellness_staff_rows((datetime.now() - timedelta(days=7)).isoformat(timespec="seconds")) if r["staff"] in names]
        today = datetime.now().date().isoformat()
        out["wellness"] = {"today": sum(1 for r in wk if (r["at"] or "").startswith(today)), "week": len(wk), "recent": wk[:5]}
    try:
        out["handoff"] = _handoff_view()
    except Exception as e:
        logger.warning(f"[HANDOFF] could not load notes: {e}")
        out["handoff"] = None
    resp = jsonify(out)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/my-shift/tasks/<int:task_id>', methods=['POST'])
@api_auth_required
@api_perm_required('arena.webclock')
def api_my_shift_task(task_id):
    me = _shift_me()
    if not me["linked"] or not me["session_id"]:
        return jsonify({"success": False, "error": "You need to be clocked in to check off tasks."}), 409
    t = shift_track_db.set_task(me["session_id"], task_id, bool((request.get_json(silent=True) or {}).get("done")),
                                me["worker"]["name"])
    if not t:
        return jsonify({"success": False, "error": "That task isn't on your current shift."}), 404
    if t.get("checkout_id") and t["done"]:
        try:   # equipment still out at closing: note it on the checkout, tick it for any other closer
            closing_equipment.on_task_ticked(t, me["worker"]["name"])
        except Exception as e:
            logger.warning(f"[MYSHIFT] equipment task follow-up failed: {e}")
    left = shift_track_db.tasks_left(me["session_id"])
    if left == 0 and t["done"]:
        log_activity("shift_tasks_done", "arena", f"{me['worker']['name']} finished all their shift tasks")
    return jsonify({"success": True, "task": t, "tasks_left": left})


# ---- Handoff notes: the outgoing worker leaves notes for the next shift ----

HANDOFF_KEEP = {"24h": 24, "resolved": None}


def _handoff_me():
    du = session.get("dashboard_user") or {}
    uid = du.get("id")
    name = du.get("display_name") or du.get("username") or ("Admin" if session.get("legacy_login") else "Staff")
    link = auth_db.get_worker_link(uid) if uid else None
    return uid, name, (link or {}).get("discord_id")


def _handoff_can_manage():
    return _is_full_access_user() or has_perm("page.shift_workers")


def _handoff_view():
    uid, _name, _did = _handoff_me()
    active, resolved = shift_track_db.list_handoff()
    avatars = {str(w.get("id") or w.get("discord_id")): w.get("avatar_url") for w in (load_json_file(LIONSHIFT_WORKERS, []) or []) if isinstance(w, dict)}
    manage = _handoff_can_manage()

    def view(n):
        d = {k: n[k] for k in ("id", "text", "category", "important", "author_name", "created_at", "expires_at",
                               "resolved_at", "resolved_by", "resolve_note")}
        d["important"] = bool(n["important"])
        d["author_avatar"] = avatars.get(str(n.get("author_did") or ""))
        d["mine"] = bool(uid and n.get("author_user") == uid)
        d["can_delete"] = d["mine"] or manage
        d["seen_by_me"] = any(x["user_id"] == uid for x in n["seen"]) if uid else True
        d["seen_by"] = [{"name": x["user_name"], "avatar": avatars.get(str(x.get("user_did") or "")), "at": x["seen_at"]}
                        for x in n["seen"] if not (n.get("author_user") and x["user_id"] == n["author_user"])]
        return d
    a = [view(n) for n in active]
    return {"active": a, "resolved": [view(n) for n in resolved], "unseen": sum(1 for n in a if not n["seen_by_me"])}


def _handoff_reply(code=200, **extra):
    return jsonify(dict({"success": code < 400, "handoff": _handoff_view()}, **extra)), code


@app.route('/api/handoff', methods=['POST'])
@api_auth_required
@api_perm_required('arena.webclock')
def api_handoff_add():
    d = request.get_json(silent=True) or {}
    text = _clean_str(d.get("text"), 500)
    if not text:
        return jsonify({"success": False, "error": "Write the note first."}), 400
    keep = d.get("keep") if d.get("keep") in HANDOFF_KEEP else "resolved"
    uid, name, did = _handoff_me()
    nid = shift_track_db.add_handoff(text, d.get("category"), bool(d.get("important")), uid, name, did, HANDOFF_KEEP[keep])
    log_activity("handoff_note", "arena", f"{name} left a handoff note: {text[:120]}")
    try:
        arena_db.log_staff_action(name, "handoff_note", (d.get("category") or "general"), f"Handoff note #{nid}: {text}")
    except Exception:
        pass
    return _handoff_reply(201, id=nid)


@app.route('/api/handoff/<int:nid>/seen', methods=['POST'])
@api_auth_required
@api_perm_required('arena.webclock')
def api_handoff_seen(nid):
    if not shift_track_db.get_handoff(nid):
        return jsonify({"success": False, "error": "That note is gone."}), 404
    uid, name, did = _handoff_me()
    if uid:
        shift_track_db.mark_handoff_seen(nid, uid, name, did)
    return _handoff_reply()


@app.route('/api/handoff/<int:nid>/resolve', methods=['POST'])
@api_auth_required
@api_perm_required('arena.webclock')
def api_handoff_resolve(nid):
    n = shift_track_db.get_handoff(nid)
    if not n:
        return jsonify({"success": False, "error": "That note is gone."}), 404
    uid, name, did = _handoff_me()
    note = _clean_str((request.get_json(silent=True) or {}).get("note"), 200)
    if not shift_track_db.resolve_handoff(nid, name, note):
        return jsonify({"success": False, "error": "Someone already resolved it."}), 409
    if uid:
        shift_track_db.mark_handoff_seen(nid, uid, name, did)
    log_activity("handoff_resolved", "arena", f"{name} resolved handoff note #{nid}" + (f": {note}" if note else ""))
    try:
        arena_db.log_staff_action(name, "handoff_resolved", n.get("category") or "general", f"Resolved handoff note #{nid}: {n['text']}" + (f" ({note})" if note else ""))
    except Exception:
        pass
    return _handoff_reply()


@app.route('/api/handoff/<int:nid>/reopen', methods=['POST'])
@api_auth_required
@api_perm_required('arena.webclock')
def api_handoff_reopen(nid):
    if not shift_track_db.reopen_handoff(nid):
        return jsonify({"success": False, "error": "That note is gone."}), 404
    _uid, name, _did = _handoff_me()
    log_activity("handoff_reopened", "arena", f"{name} reopened handoff note #{nid}")
    return _handoff_reply()


@app.route('/api/handoff/<int:nid>', methods=['DELETE'])
@api_auth_required
@api_perm_required('arena.webclock')
def api_handoff_delete(nid):
    n = shift_track_db.get_handoff(nid)
    if not n:
        return jsonify({"success": False, "error": "That note is gone."}), 404
    uid, name, _did = _handoff_me()
    if not ((uid and n.get("author_user") == uid) or _handoff_can_manage()):
        return jsonify({"success": False, "error": "Only the person who wrote it, or a director, can delete a note."}), 403
    shift_track_db.delete_handoff(nid)
    log_activity("handoff_deleted", "arena", f"{name} deleted handoff note #{nid}: {n['text'][:120]}")
    return _handoff_reply()


@app.route('/lionshift/student-workers')
@login_required
@page_permission_required('page.shift_workers')
def lionshift_student_workers():
    # Merged into LionShift -> Workers (Team). Old links/bookmarks still land there.
    return redirect('/lionshift/workers')


@app.route('/api/student-workers/assigned')
@api_auth_required
@api_perm_required('page.shift_workers')
def api_student_workers_assigned():
    """Every worker's one-off tasks: open ones and the most recently completed."""
    names = {str(w.get("id") or w.get("discord_id")): w.get("name") for w in (load_json_file(LIONSHIFT_WORKERS, []) or [])}
    rows = shift_track_db.list_assigned(None, include_closed=True, limit=300)
    for r in rows:
        r["worker_name"] = names.get(str(r["discord_id"])) or "Former worker"
    resp = jsonify({"success": True, "open": [r for r in rows if r["status"] == "open"],
                    "done": sorted([r for r in rows if r["status"] == "done"], key=lambda r: r.get("done_at") or "", reverse=True)[:30]})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/student-workers')
@api_auth_required
@api_perm_required('page.shift_workers')
def api_student_workers():
    workers = [w for w in (load_json_file(LIONSHIFT_WORKERS, []) or []) if w.get("name")]
    users = {u["id"]: u for u in auth_db.get_all_users()}
    links = {l["discord_id"]: l for l in auth_db.all_worker_links()}
    well = _wellness_staff_rows((datetime.now() - timedelta(days=30)).isoformat(timespec="seconds"))
    today_local = datetime.now().date().isoformat()
    rows = []
    for w in sorted(workers, key=lambda x: (x.get("name") or "").lower()):
        did = str(w.get("id") or w.get("discord_id"))
        l = links.get(did)
        u = users.get(l["user_id"]) if l else None
        st = _ls_shift_status(did)
        s = _shift_sync(did, w.get("name"), st)
        names = _staff_names_for(u)
        wc = [r for r in well if r["staff"] in names] if names else []
        sess = None
        if s:
            tl = shift_track_db.session_tasks(s["id"])
            sess = {"id": s["id"], "clock_in_at": s["clock_in_at"], "shift_label": s["shift_label"],
                    "task_total": len(tl), "task_done": sum(1 for t in tl if t["done"])}
        rows.append({
            "discord_id": did, "name": w.get("name"), "username": w.get("username"), "avatar_url": w.get("avatar_url"),
            "account": ({"id": u["id"], "username": u["username"], "display_name": u.get("display_name"),
                         "group_name": u.get("group_name")} if u else None),
            "on_shift": bool(st["clocked_in"]), "clock_in_time": st["clock_in_time"], "stale": st.get("stale_clock_in"),
            "today": _brief_shift(st["shift"]), "next_shift": _brief_shift(st["next_shift"]),
            "session": sess, "stats": shift_track_db.worker_stats(did, 30),
            "wellness_30d": len(wc), "wellness_today": sum(1 for r in wc if (r["at"] or "").startswith(today_local)),
            "open_tasks": len(shift_track_db.list_assigned(did)),
        })
    worker_ids = {r["discord_id"] for r in rows}
    orphans = [l for l in links.values() if l["discord_id"] not in worker_ids]
    sw_unlinked = [{"id": u["id"], "username": u["username"], "display_name": u.get("display_name")} for u in users.values()
                   if u["id"] not in {l["user_id"] for l in links.values()} and (u.get("group_name") or "").lower() == "student workers"]
    feed = shift_track_db.recent_completions(30)
    resp = jsonify({
        "success": True, "workers": rows, "feed": feed, "can_link": _is_full_access_user(),
        "can_view_activity": _is_full_access_user() or has_perm("arena.staff_log"),
        "summary": {"total": len(rows), "linked": sum(1 for r in rows if r["account"]), "on_shift": sum(1 for r in rows if r["on_shift"]),
                    "tasks_today": sum(1 for f in feed if (f.get("done_at") or "") >= (datetime.now(timezone.utc) - timedelta(hours=18)).strftime("%Y-%m-%dT%H:%M:%SZ")),
                    "wellness_today": sum(r["wellness_today"] for r in rows), "orphans": len(orphans),
                    "unlinked_accounts": len(sw_unlinked)},
        "unlinked_accounts": sw_unlinked,
        "settings": {k: _ls_settings().get(k) for k in ("clockin_enforce_schedule", "clockin_require_link")},
    })
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/student-workers/<did>')
@api_auth_required
@api_perm_required('page.shift_workers')
def api_student_worker_detail(did):
    did = str(did)
    w = _ls_worker(did)
    if not w or not w.get("name"):
        return jsonify({"success": False, "error": "Worker not found."}), 404
    l = auth_db.get_worker_link_by_discord(did)
    u = auth_db.get_user_by_id(l["user_id"]) if l else None
    st = _ls_shift_status(did)
    _shift_sync(did, w.get("name"), st)
    sessions = shift_track_db.list_sessions(did, limit=40)
    shifts = [_session_view(s, with_tasks=i < 10) for i, s in enumerate(sessions)]
    names = _staff_names_for(u)
    well = [r for r in _wellness_staff_rows((datetime.now() - timedelta(days=90)).isoformat(timespec="seconds")) if r["staff"] in names] if names else []
    activity = []
    if u and (_is_full_access_user() or has_perm("arena.staff_log")):
        seen = set()
        for n in {u.get("display_name"), u.get("username")} - {None, ""}:
            for a in arena_db.list_staff_log(limit=40, staff_name=n):
                if a["id"] not in seen:
                    seen.add(a["id"]); activity.append(a)
        activity.sort(key=lambda a: a["created_at"], reverse=True)
        activity = activity[:40]
    by_type = {}
    for r in well:
        by_type[r["label"]] = by_type.get(r["label"], 0) + 1
    resp = jsonify({
        "success": True,
        "worker": {"discord_id": did, "name": w.get("name"), "username": w.get("username"), "avatar_url": w.get("avatar_url")},
        "account": ({"id": u["id"], "username": u["username"], "display_name": u.get("display_name"), "linked_by": l.get("linked_by"),
                     "linked_at": l.get("linked_at")} if u else None),
        "status": {"on_shift": st["clocked_in"], "clock_in_time": st["clock_in_time"], "today": _brief_shift(st["shift"]),
                   "next_shift": _brief_shift(st["next_shift"]), "reason_text": st.get("reason_text")},
        "shifts": shifts, "assigned": shift_track_db.list_assigned(did, include_closed=True, limit=40),
        "stats": {"week": shift_track_db.worker_stats(did, 7), "month": shift_track_db.worker_stats(did, 30)},
        "wellness": {"total_90d": len(well), "by_type": by_type, "recent": well[:30]},
        "activity": activity,
    })
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/student-workers/<did>/tasks', methods=['POST'])
@api_auth_required
@api_perm_required('page.shift_workers')
def api_student_worker_assign(did):
    d = request.get_json(silent=True) or {}
    text = _clean_str(d.get("text"), 300)
    if not text:
        return jsonify({"success": False, "error": "Type the task first."}), 400
    w = _ls_worker(str(did))
    if not w or not w.get("name"):
        return jsonify({"success": False, "error": "Worker not found."}), 404
    for_date = _clean_str(d.get("for_date"), 10) or None
    if for_date:
        try:
            for_date = datetime.strptime(for_date, "%Y-%m-%d").date().isoformat()
        except Exception:
            return jsonify({"success": False, "error": "Pick a valid date."}), 400
    aid = shift_track_db.add_assigned(str(did), text, _booking_staff_name(), for_date)
    log_activity("shift_task_assigned", "lionshift", f"Assigned a task to {w.get('name')}: {text}")
    return jsonify({"success": True, "id": aid})


@app.route('/api/student-workers/tasks/<int:aid>', methods=['DELETE'])
@api_auth_required
@api_perm_required('page.shift_workers')
def api_student_worker_unassign(aid):
    if not shift_track_db.cancel_assigned(aid):
        return jsonify({"success": False, "error": "That task is already done or removed."}), 404
    log_activity("shift_task_removed", "lionshift", f"Removed assigned shift task #{aid}")
    return jsonify({"success": True})
