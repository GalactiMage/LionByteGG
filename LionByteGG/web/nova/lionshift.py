"""LionShiftGG: schedules, workers, offers, trades, time off, logs, tasks.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from flask import jsonify, redirect, render_template, request, url_for
import os

from .core import (
    api_auth_required, api_perm_required, app, _APP_FILE, get_moderator_name, has_perm, load_json_file,
    login_required, page_permission_required, safe_queue_append, save_json_file,
)


# ============ LionShiftGG Dashboard ============

LIONSHIFT_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE)))), "LionShiftGG")
LIONSHIFT_SCHEDULES = os.path.join(LIONSHIFT_DATA_DIR, "schedules.json")
LIONSHIFT_SHIFT_BOARD = os.path.join(LIONSHIFT_DATA_DIR, "shift_board.json")
LIONSHIFT_SHIFT_LOGS = os.path.join(LIONSHIFT_DATA_DIR, "shift_logs.json")
LIONSHIFT_TRADES = os.path.join(LIONSHIFT_DATA_DIR, "trades.json")
LIONSHIFT_TIMEOFF = os.path.join(LIONSHIFT_DATA_DIR, "timeoff_requests.json")
LIONSHIFT_WORKERS = os.path.join(LIONSHIFT_DATA_DIR, "workers_cache.json")
LIONSHIFT_SETTINGS = os.path.join(LIONSHIFT_DATA_DIR, "settings.json")
LIONSHIFT_AVAILABILITY = os.path.join(LIONSHIFT_DATA_DIR, "worker_availability.json")
LIONSHIFT_SHIFT_DUTIES = os.path.join(LIONSHIFT_DATA_DIR, "shift_duties.json")

def _ls_role_gif_url():
    """A screen recording of adding the Student Worker role in Discord, if one was saved at
    static/img/lionshift/add-role.gif. "Add a worker" shows it instead of the built-in animation."""
    p = os.path.join(app.static_folder or "", "img", "lionshift", "add-role.gif")
    try:
        return url_for("static", filename="img/lionshift/add-role.gif", v=int(os.path.getmtime(p))) if os.path.isfile(p) else ""
    except Exception:
        return ""


app.jinja_env.globals["ls_role_gif_url"] = _ls_role_gif_url


def load_shift_schedules():
    return load_json_file(LIONSHIFT_SCHEDULES, [])

def load_shift_board():
    return load_json_file(LIONSHIFT_SHIFT_BOARD, {"shift_board": {}, "shift_counter": 0})

def load_shift_logs():
    return load_json_file(LIONSHIFT_SHIFT_LOGS, [])

def load_shift_trades():
    return load_json_file(LIONSHIFT_TRADES, [])

def load_shift_timeoff():
    return load_json_file(LIONSHIFT_TIMEOFF, [])

def load_shift_workers():
    return load_json_file(LIONSHIFT_WORKERS, [])

def load_shift_settings():
    return load_json_file(LIONSHIFT_SETTINGS, {})

def load_shift_availability():
    return load_json_file(LIONSHIFT_AVAILABILITY, {})


# -- Rooms / locations (configurable; shared with the bot) --------------
LIONSHIFT_ROOMS = os.path.join(LIONSHIFT_DATA_DIR, "rooms.json")

_ROOM_DEFAULTS = [
    {"id": "pc", "name": "PC Room", "emoji": "\U0001f5a5\ufe0f", "color": "#3b82f6", "order": 0},
    {"id": "console", "name": "Console Room", "emoji": "\U0001f3ae", "color": "#a855f7", "order": 1},
]


def load_shift_rooms():
    """Configurable arena rooms. Seeds a default PC + Console on first use."""
    rooms = load_json_file(LIONSHIFT_ROOMS, None)
    if not rooms or not isinstance(rooms, list):
        rooms = [dict(r) for r in _ROOM_DEFAULTS]
        save_json_file(LIONSHIFT_ROOMS, rooms)
    rooms.sort(key=lambda r: r.get("order", 0))
    return rooms


def default_room_id():
    rooms = load_shift_rooms()
    return rooms[0]["id"] if rooms else "pc"


_ROLE_KEYS = ("opener", "mid", "closer")
_ROLE_GREETINGS = {
    "opener": "\U0001f305 You're the Opener today! Here's what you need to take care of:",
    "mid": "\u2600\ufe0f You're the Mid-Shift worker today! Here's what you need to take care of:",
    "closer": "\U0001f319 You're the Closer tonight! Here's what you need to take care of:",
}


def _blank_room_duties():
    return {role: {"greeting": _ROLE_GREETINGS[role], "tasks": []} for role in _ROLE_KEYS}


def load_room_duties():
    """Return shift duties keyed by room id -> role -> {greeting, tasks}.

    Migrates the legacy flat {opener,mid,closer} format (single implicit room)
    into the first room the first time it is read, so old checklists are kept.
    """
    raw = load_json_file(LIONSHIFT_SHIFT_DUTIES, None)
    rooms = load_shift_rooms()
    room_ids = [r["id"] for r in rooms]
    out = {}
    legacy = isinstance(raw, dict) and any(k in raw for k in _ROLE_KEYS)
    for rid in room_ids:
        if isinstance(raw, dict) and isinstance(raw.get(rid), dict) and any(k in raw[rid] for k in _ROLE_KEYS):
            src = raw[rid]
        elif legacy and rid == room_ids[0]:
            src = raw  # migrate the old single checklist onto the first room
        else:
            src = None
        room = _blank_room_duties()
        if isinstance(src, dict):
            for role in _ROLE_KEYS:
                rd = src.get(role) or {}
                if isinstance(rd, dict):
                    room[role]["greeting"] = str(rd.get("greeting") or _ROLE_GREETINGS[role])
                    room[role]["tasks"] = rd.get("tasks") or []
        out[rid] = room
    return out


@app.route('/lionshift')
@app.route('/lionshift/')
@app.route('/lionshift/dashboard')
@login_required
@page_permission_required('page.shift_dashboard')
def lionshift_dashboard():
    return render_template('lionshift.html', active_tab='overview')


@app.route('/lionshift/calendar')
@login_required
@page_permission_required('page.shift_dashboard')
def lionshift_calendar():
    return render_template('lionshift.html', active_tab='calendar')


@app.route('/lionshift/schedules')
@login_required
@page_permission_required('page.shift_schedules')
def lionshift_schedules():
    return render_template('lionshift.html', active_tab='schedules')


@app.route('/lionshift/workers')
@login_required
@page_permission_required('page.shift_workers')
def lionshift_workers():
    return render_template('lionshift.html', active_tab='workers')


@app.route('/lionshift/activity')
@app.route('/lionshift/offers')
@login_required
@page_permission_required('page.shift_offers')
def lionshift_activity():
    return render_template('lionshift.html', active_tab='activity')


@app.route('/lionshift/trades')
@login_required
@page_permission_required('page.shift_trades')
def lionshift_trades():
    return render_template('lionshift.html', active_tab='activity')


@app.route('/lionshift/timeoff')
@login_required
@page_permission_required('page.shift_timeoff')
def lionshift_timeoff():
    return render_template('lionshift.html', active_tab='activity')


@app.route('/lionshift/logs')
@login_required
@page_permission_required('page.shift_logs')
def lionshift_logs():
    return render_template('lionshift.html', active_tab='logs')



@app.route('/lionshift/tasks')
@login_required
@page_permission_required('page.shift_dashboard')
def lionshift_tasks():
    return render_template('lionshift.html', active_tab='tasks')

# ── LionShift API Endpoints ─────────────────────────────────────────────

@app.route('/api/lionshift/stats')
@api_auth_required
def api_lionshift_stats():
    """Quick stats for shift dashboard."""
    schedules = load_shift_schedules()
    board = load_shift_board()
    workers = load_shift_workers()
    trades = load_shift_trades()
    timeoff = load_shift_timeoff()
    logs = load_shift_logs()

    offers = board.get("shift_board", {})
    open_offers = sum(1 for o in offers.values() if not o.get("taken_by"))
    taken_offers = sum(1 for o in offers.values() if o.get("taken_by"))
    pending_trades = sum(1 for t in trades if t.get("status", "").lower() == "pending")
    pending_timeoff = sum(1 for t in timeoff if t.get("status", "").lower() == "pending")
    clocked_in = sum(1 for w in workers if w.get("clocked_in"))

    return jsonify({
        "success": True,
        "schedule_count": len(schedules),
        "worker_count": len(workers),
        "clocked_in": clocked_in,
        "open_offers": open_offers,
        "taken_offers": taken_offers,
        "pending_trades": pending_trades,
        "pending_timeoff": pending_timeoff,
        "log_count": len(logs),
    })


@app.route('/api/lionshift/schedules')
@api_auth_required
def api_lionshift_schedules():
    return jsonify({"success": True, "schedules": load_shift_schedules()})


@app.route('/api/lionshift/workers')
@api_auth_required
def api_lionshift_workers():
    return jsonify({"success": True, "workers": load_shift_workers()})


@app.route('/api/lionshift/offers')
@api_auth_required
def api_lionshift_offers():
    board = load_shift_board()
    offers = []
    for offer_id, offer in board.get("shift_board", {}).items():
        offer["id"] = offer_id
        offers.append(offer)
    # Also include taken_shifts history for the web
    taken = board.get("taken_shifts", [])
    return jsonify({"success": True, "offers": offers, "taken_shifts": taken})


@app.route('/api/lionshift/trades')
@api_auth_required
def api_lionshift_trades():
    return jsonify({"success": True, "trades": load_shift_trades()})


@app.route('/api/lionshift/timeoff')
@api_auth_required
def api_lionshift_timeoff():
    return jsonify({"success": True, "requests": load_shift_timeoff()})


@app.route('/api/lionshift/logs')
@api_auth_required
def api_lionshift_logs():
    logs = load_shift_logs()
    # Return newest-first, limit to 100
    return jsonify({"success": True, "logs": list(reversed(logs))[:100]})


# -- LionShift Schedule Creator ------------------------------------------

LIONSHIFT_NOTIFICATION_QUEUE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE)))), "LionByteGG", "data", "lionshift_notification_queue.json")

# -- Timesheets: clock-ins paired into shifts and matched to the schedule ----------

def _ts_tz():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("America/Chicago")
    except Exception:
        return timezone(timedelta(hours=-6))


def _ts_parse(ts):
    """Stored timestamp (bot: naive UTC, Nova: aware) -> aware UTC datetime, or None."""
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _ts_mins(hhmm):
    try:
        h, m = str(hhmm).split(":")[:2]
        return int(h) * 60 + int(m)
    except Exception:
        return None


def build_timesheets(logs, schedules, start_day, end_day, now=None, late_after=10):
    """Pair each worker's start/end clock events into sessions for local days start_day..end_day (ISO dates),
    match each to that day's scheduled shift, and list scheduled shifts nobody clocked in for."""
    tz = _ts_tz()
    now = now or datetime.now(timezone.utc)
    ev = []
    for l in logs or []:
        dt = _ts_parse(l.get("timestamp"))
        act = str(l.get("action") or "").lower()
        if dt and act in ("start", "end") and l.get("user_id") is not None:
            ev.append((dt, act, l))
    ev.sort(key=lambda x: x[0])
    sessions, open_by = [], {}

    def close(sess, out_dt, out_log):
        sess["out"] = out_dt
        if out_log is not None:
            tasks = out_log.get("tasks") if isinstance(out_log.get("tasks"), list) else []
            sess["tasks"] = len(tasks)
        sessions.append(sess)

    for dt, act, l in ev:
        uid = str(l.get("user_id"))
        if act == "start":
            if uid in open_by:                       # started again without clocking out
                prev = open_by.pop(uid); prev["missing_out"] = True; close(prev, None, None)
            open_by[uid] = {"user_id": uid, "name": l.get("user_name") or "Worker", "type": (l.get("shift_type") or "").lower(),
                            "room": l.get("room") or "", "source": l.get("source") or "discord", "in": dt, "out": None,
                            "tasks": 0, "missing_out": False, "missing_in": False}
        else:
            sess = open_by.pop(uid, None)
            if sess is None:                         # clocked out without a clock-in we know of
                sess = {"user_id": uid, "name": l.get("user_name") or "Worker", "type": (l.get("shift_type") or "").lower(),
                        "room": l.get("room") or "", "source": l.get("source") or "discord", "in": None, "out": None,
                        "tasks": 0, "missing_out": False, "missing_in": True}
            close(sess, dt, l)
    for uid, sess in open_by.items():                # still open
        if now - sess["in"] > timedelta(hours=20):
            sess["missing_out"] = True
        else:
            sess["on_now"] = True
        sessions.append(sess)

    # scheduled shifts per (day, worker); drafts don't count
    sched = defaultdict(list)
    for sc in schedules or []:
        if (sc.get("status") or "published") == "draft":
            continue
        for sh in sc.get("shifts") or []:
            if sh.get("date") and sh.get("worker_id") not in (None, ""):
                sched[(sh["date"], str(sh["worker_id"]))].append(sh)

    out, used = [], set()
    for s in sessions:
        anchor = s["in"] or s["out"]
        day = anchor.astimezone(tz).date().isoformat()
        if not (start_day <= day <= end_day):
            continue
        lin = s["in"].astimezone(tz) if s["in"] else None
        lout = s["out"].astimezone(tz) if s["out"] else None
        mins = None
        if s["in"] and s["out"]:
            mins = max(0, int(round((s["out"] - s["in"]).total_seconds() / 60)))
        elif s.get("on_now"):
            mins = max(0, int(round((now - s["in"]).total_seconds() / 60)))
        row = {"user_id": s["user_id"], "name": s["name"], "day": day, "type": s["type"], "room": s["room"], "source": s["source"],
               "clock_in": lin.strftime("%H:%M") if lin else None, "clock_out": lout.strftime("%H:%M") if lout else None,
               "clock_in_iso": s["in"].isoformat() if s["in"] else None, "clock_out_iso": s["out"].isoformat() if s["out"] else None,
               "minutes": mins, "tasks": s["tasks"], "on_now": bool(s.get("on_now")),
               "missing_in": s["missing_in"], "missing_out": s["missing_out"],
               "sched_start": None, "sched_end": None, "late_min": None, "early_min": None, "late": False, "left_early": False}
        cands = [(i, sh) for i, sh in enumerate(sched.get((day, s["user_id"]), [])) if (day, s["user_id"], i) not in used]
        if cands:
            ref = (lin.hour * 60 + lin.minute) if lin else ((lout.hour * 60 + lout.minute) if lout else 0)
            key = "start" if lin else "end"
            i, sh = min(cands, key=lambda c: abs((_ts_mins(c[1].get(key)) or 0) - ref))
            used.add((day, s["user_id"], i))
            row["sched_start"], row["sched_end"] = sh.get("start"), sh.get("end")
            row["type"] = row["type"] or (sh.get("type") or "")
            st, en = _ts_mins(sh.get("start")), _ts_mins(sh.get("end"))
            if lin and st is not None:
                row["late_min"] = (lin.hour * 60 + lin.minute) - st
                row["late"] = row["late_min"] > late_after
            if lout and en is not None:
                row["early_min"] = en - (lout.hour * 60 + lout.minute)
                row["left_early"] = row["early_min"] > 10
        out.append(row)

    # scheduled shifts that already ended with no clock-in at all
    missed = []
    nowl = now.astimezone(tz)
    today, now_min = nowl.date().isoformat(), nowl.hour * 60 + nowl.minute
    for (day, uid), lst in sched.items():
        if not (start_day <= day <= end_day) or day > today:
            continue
        for i, sh in enumerate(lst):
            if (day, uid, i) in used:
                continue
            en = _ts_mins(sh.get("end"))
            if day == today and (en is None or en > now_min):
                continue
            missed.append({"user_id": uid, "name": sh.get("worker_name") or "Worker", "day": day, "type": sh.get("type") or "",
                           "room": sh.get("room") or "", "sched_start": sh.get("start"), "sched_end": sh.get("end")})
    out.sort(key=lambda r: (r["day"], r["clock_in"] or r["clock_out"] or ""), reverse=True)
    missed.sort(key=lambda r: (r["day"], r["sched_start"] or ""), reverse=True)
    return out, missed


@app.route('/api/lionshift/timesheets')
@api_auth_required
def api_lionshift_timesheets():
    """Timesheets for local days start..end (default: this Sunday-Saturday week, max 62 days)."""
    tz = _ts_tz()
    today = datetime.now(tz).date()
    try:
        start = datetime.strptime(request.args.get("start", ""), "%Y-%m-%d").date()
    except ValueError:
        start = today - timedelta(days=(today.weekday() + 1) % 7)
    try:
        end = datetime.strptime(request.args.get("end", ""), "%Y-%m-%d").date()
    except ValueError:
        end = start + timedelta(days=6)
    if end < start:
        start, end = end, start
    if (end - start).days > 62:
        end = start + timedelta(days=62)
    try:
        late_after = int(load_shift_settings().get("late_alert_minutes", 10))
    except (TypeError, ValueError):
        late_after = 10
    rows, missed = build_timesheets(load_shift_logs(), load_shift_schedules(), start.isoformat(), end.isoformat(), late_after=late_after)
    return jsonify({"success": True, "start": start.isoformat(), "end": end.isoformat(), "late_after": late_after,
                    "rows": rows, "missed": missed})


@app.route('/lionshift/schedule-creator')
@login_required
@page_permission_required('page.shift_schedules')
def lionshift_schedule_creator():
    return redirect(url_for('lionshift_schedules'))


@app.route('/api/lionshift/schedules', methods=['POST'])
@api_auth_required
def api_lionshift_schedule_create():
    """Create a new schedule (draft or published)."""
    if not has_perm('schedules.manage'):
        return jsonify({"success": False, "message": "Permission denied"}), 403
    data = request.json
    if not data:
        return jsonify({"success": False, "message": "No data provided"}), 400

    name = (data.get('name') or '').strip()
    start_date = (data.get('start_date') or '').strip()
    end_date = (data.get('end_date') or '').strip()

    if not name or not start_date or not end_date:
        return jsonify({"success": False, "message": "Name, start date, and end date are required"}), 400

    schedule_link = (data.get('schedule_link') or '').strip()
    allow_offers = data.get('allow_offers', True)
    status = data.get('status', 'draft')  # 'draft' or 'published'
    shifts = data.get('shifts', [])
    announce_at = data.get('announce_at')  # ISO datetime string or null
    custom_message = (data.get('custom_message') or '').strip()
    _shift_defaults = load_shift_settings()
    notify_workers = data.get('notify_workers', _shift_defaults.get('dm_new_schedule', True))

    if status not in ('draft', 'published'):
        status = 'draft'

    moderator = get_moderator_name()
    now = datetime.now(timezone.utc).isoformat()

    schedule = {
        "name": name,
        "start_date": start_date,
        "end_date": end_date,
        "schedule_link": schedule_link,
        "allow_offers": bool(allow_offers),
        "status": status,
        "shifts": shifts,
        "announce_at": announce_at,
        "custom_message": custom_message,
        "notify_workers": bool(notify_workers),
        "created_at": now,
        "created_by": moderator,
    }

    schedules = load_shift_schedules()
    schedules.append(schedule)
    save_json_file(LIONSHIFT_SCHEDULES, schedules)

    # If published immediately, queue announcement
    if status == 'published' and not announce_at:
        _queue_schedule_announcement(schedule, custom_message, notify_workers)

    return jsonify({"success": True, "message": f"Schedule '{name}' {'published' if status == 'published' else 'saved as draft'}.", "index": len(schedules) - 1})


@app.route('/api/lionshift/schedules/<int:index>', methods=['PUT'])
@api_auth_required
def api_lionshift_schedule_update(index):
    """Update an existing schedule."""
    if not has_perm('schedules.manage'):
        return jsonify({"success": False, "message": "Permission denied"}), 403
    data = request.json
    if not data:
        return jsonify({"success": False, "message": "No data provided"}), 400

    schedules = load_shift_schedules()
    if index < 0 or index >= len(schedules):
        return jsonify({"success": False, "message": "Schedule not found"}), 404

    schedule = schedules[index]
    old_status = schedule.get('status', 'published')

    for field in ('name', 'start_date', 'end_date', 'schedule_link', 'custom_message'):
        if field in data:
            schedule[field] = (data[field] or '').strip() if isinstance(data[field], str) else data[field]

    if 'allow_offers' in data:
        schedule['allow_offers'] = bool(data['allow_offers'])
    if 'shifts' in data:
        schedule['shifts'] = data['shifts']
    if 'status' in data and data['status'] in ('draft', 'published'):
        schedule['status'] = data['status']
    if 'announce_at' in data:
        schedule['announce_at'] = data['announce_at']
    if 'notify_workers' in data:
        schedule['notify_workers'] = bool(data['notify_workers'])

    schedule['updated_at'] = datetime.now(timezone.utc).isoformat()
    schedule['updated_by'] = get_moderator_name()

    schedules[index] = schedule
    save_json_file(LIONSHIFT_SCHEDULES, schedules)

    # If just changed from draft to published, announce
    if old_status == 'draft' and schedule.get('status') == 'published' and not schedule.get('announce_at'):
        _queue_schedule_announcement(schedule, schedule.get('custom_message', ''), schedule.get('notify_workers', False))

    return jsonify({"success": True, "message": f"Schedule '{schedule.get('name', '')}' updated."})


@app.route('/api/lionshift/schedules/<int:index>', methods=['DELETE'])
@api_auth_required
def api_lionshift_schedule_delete(index):
    """Delete a schedule."""
    if not has_perm('schedules.manage'):
        return jsonify({"success": False, "message": "Permission denied"}), 403
    schedules = load_shift_schedules()
    if index < 0 or index >= len(schedules):
        return jsonify({"success": False, "message": "Schedule not found"}), 404

    removed = schedules.pop(index)
    save_json_file(LIONSHIFT_SCHEDULES, schedules)
    return jsonify({"success": True, "message": f"Schedule '{removed.get('name', '')}' deleted."})


@app.route('/api/lionshift/schedules/<int:index>/publish', methods=['POST'])
@api_auth_required
def api_lionshift_schedule_publish(index):
    """Publish a draft schedule and optionally announce it."""
    if not has_perm('schedules.manage'):
        return jsonify({"success": False, "message": "Permission denied"}), 403
    data = request.json or {}
    schedules = load_shift_schedules()
    if index < 0 or index >= len(schedules):
        return jsonify({"success": False, "message": "Schedule not found"}), 404

    schedule = schedules[index]
    schedule['status'] = 'published'
    schedule['updated_at'] = datetime.now(timezone.utc).isoformat()
    schedule['updated_by'] = get_moderator_name()

    custom_message = data.get('custom_message', schedule.get('custom_message', ''))
    notify_workers = data.get('notify_workers', schedule.get('notify_workers', False))
    announce_at = data.get('announce_at')

    if announce_at:
        schedule['announce_at'] = announce_at
    else:
        # Announce immediately
        _queue_schedule_announcement(schedule, custom_message, notify_workers)

    schedules[index] = schedule
    save_json_file(LIONSHIFT_SCHEDULES, schedules)
    return jsonify({"success": True, "message": f"Schedule '{schedule.get('name', '')}' published!"})


@app.route('/api/lionshift/schedules/<int:index>/announce', methods=['POST'])
@api_auth_required
def api_lionshift_schedule_announce(index):
    """Manually announce a published schedule."""
    if not has_perm('schedules.manage'):
        return jsonify({"success": False, "message": "Permission denied"}), 403
    data = request.json or {}
    schedules = load_shift_schedules()
    if index < 0 or index >= len(schedules):
        return jsonify({"success": False, "message": "Schedule not found"}), 404

    schedule = schedules[index]
    custom_message = data.get('custom_message', schedule.get('custom_message', ''))
    notify_workers = data.get('notify_workers', schedule.get('notify_workers', False))

    _queue_schedule_announcement(schedule, custom_message, notify_workers)
    return jsonify({"success": True, "message": f"Announcement queued for '{schedule.get('name', '')}'!"})


@app.route('/api/lionshift/dm-workers', methods=['POST'])
@api_auth_required
@api_perm_required('page.shift_workers')
def api_lionshift_dm_workers():
    """Queue DM notifications to workers."""
    data = request.json
    if not data:
        return jsonify({"success": False, "message": "No data provided"}), 400

    worker_ids = data.get('worker_ids', [])
    message = (data.get('message') or '').strip()

    if not message:
        return jsonify({"success": False, "message": "Message is required"}), 400

    if not worker_ids:
        wk = load_shift_workers()
        worker_ids = [w.get('discord_id') or w.get('id') for w in wk if w.get('discord_id') or w.get('id')]

    safe_queue_append(LIONSHIFT_NOTIFICATION_QUEUE, {
        "type": "dm_workers",
        "status": "pending",
        "worker_ids": worker_ids,
        "message": message,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": get_moderator_name(),
    })

    return jsonify({"success": True, "message": f"DM queued for {len(worker_ids)} worker(s)."})


# -- Worker Hours Calculation ------------------------------------------

@app.route('/api/lionshift/worker-hours')
@api_auth_required
def api_lionshift_worker_hours():
    """Calculate hours for all workers from schedules (primary) and shift logs (if available)."""
    schedules = load_shift_schedules()
    logs = load_shift_logs()
    workers = load_shift_workers()

    worker_map = {w.get('id') or w.get('discord_id'): w for w in workers}

    now = datetime.now(timezone.utc)
    week_start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # -- 1. Calculate SCHEDULED hours from schedules.json --------------
    sched_data = defaultdict(lambda: {"total_s": 0, "week_s": 0, "month_s": 0, "count": 0, "name": "Unknown"})
    for schedule in schedules:
        for shift in schedule.get("shifts", []):
            wid = str(shift.get("worker_id", "") or "")
            if not wid:
                continue
            date_str = shift.get("date", "")
            start_str = shift.get("start", "")
            end_str = shift.get("end", "")
            if not (date_str and start_str and end_str):
                continue
            try:
                start_dt = datetime.fromisoformat(f"{date_str}T{start_str}:00").replace(tzinfo=timezone.utc)
                end_dt = datetime.fromisoformat(f"{date_str}T{end_str}:00").replace(tzinfo=timezone.utc)
                diff = (end_dt - start_dt).total_seconds()
                if diff <= 0:
                    continue
                sched_data[wid]["total_s"] += diff
                sched_data[wid]["count"] += 1
                sched_data[wid]["name"] = shift.get("worker_name") or worker_map.get(wid, {}).get("name", "Unknown")
                if start_dt >= week_start:
                    sched_data[wid]["week_s"] += diff
                if start_dt >= month_start:
                    sched_data[wid]["month_s"] += diff
            except Exception:
                continue

    # -- 2. Calculate LOGGED hours from shift_logs.json (clock in/out) --
    user_logs = defaultdict(list)
    for log in sorted(logs, key=lambda x: x.get('timestamp', '')):
        uid = str(log.get('user_id', ''))
        if uid:
            user_logs[uid].append(log)

    logged_data = {}
    for uid, ulogs in user_logs.items():
        total_s = week_s = month_s = shift_count = 0
        active_start = None
        for entry in ulogs:
            ts_str = entry.get('timestamp', '')
            if entry.get('action') == 'start':
                try:
                    active_start = datetime.fromisoformat(ts_str)
                    if active_start.tzinfo is None:
                        active_start = active_start.replace(tzinfo=timezone.utc)
                except Exception:
                    active_start = None
            elif entry.get('action') == 'end' and active_start:
                try:
                    end_time = datetime.fromisoformat(ts_str)
                    if end_time.tzinfo is None:
                        end_time = end_time.replace(tzinfo=timezone.utc)
                    diff = (end_time - active_start).total_seconds()
                    if 0 < diff < 86400:
                        total_s += diff
                        shift_count += 1
                        if active_start >= week_start:
                            week_s += diff
                        if active_start >= month_start:
                            month_s += diff
                except Exception:
                    pass
                active_start = None
        logged_data[uid] = {"total_s": total_s, "week_s": week_s, "month_s": month_s, "count": shift_count}

    # -- 3. Merge: prefer logged hours if they exist, else use scheduled -
    all_ids = set(sched_data.keys()) | set(logged_data.keys()) | set(worker_map.keys())
    results = []
    for uid in all_ids:
        s = sched_data.get(uid, {})
        l = logged_data.get(uid, {})
        w = worker_map.get(uid, {})
        name = s.get("name") or w.get("name", "Unknown")
        has_logs = l.get("count", 0) > 0
        if has_logs:
            total_h = round(l["total_s"] / 3600, 2)
            week_h = round(l["week_s"] / 3600, 2)
            month_h = round(l["month_s"] / 3600, 2)
            count = l["count"]
            source = "logged"
        else:
            total_h = round(s.get("total_s", 0) / 3600, 2)
            week_h = round(s.get("week_s", 0) / 3600, 2)
            month_h = round(s.get("month_s", 0) / 3600, 2)
            count = s.get("count", 0)
            source = "scheduled"
        results.append({
            "user_id": uid,
            "name": name,
            "total_hours": total_h,
            "week_hours": week_h,
            "month_hours": month_h,
            "shift_count": count,
            "is_clocked_in": w.get("clocked_in", False),
            "source": source
        })

    results.sort(key=lambda x: x["total_hours"], reverse=True)
    return jsonify({"success": True, "hours": results})


# -- Worker Availability CRUD ------------------------------------------

@app.route('/api/lionshift/availability')
@api_auth_required
def api_lionshift_availability():
    """Get all worker availability."""
    return jsonify({"success": True, "availability": load_shift_availability()})


@app.route('/api/lionshift/availability/<worker_id>', methods=['GET', 'PUT', 'DELETE'])
@api_auth_required
@api_perm_required('page.shift_workers')
def api_lionshift_worker_availability(worker_id):
    """Get, update, or delete a worker's availability."""
    avail = load_shift_availability()
    
    if request.method == 'GET':
        return jsonify({"success": True, "availability": avail.get(worker_id, {})})
    
    if request.method == 'DELETE':
        if worker_id in avail:
            del avail[worker_id]
            save_json_file(LIONSHIFT_AVAILABILITY, avail)
            return jsonify({"success": True, "message": "Availability deleted."})
        return jsonify({"success": False, "message": "Worker availability not found."}), 404
    
    # PUT — update availability
    data = request.json
    if not data:
        return jsonify({"success": False, "message": "No data provided"}), 400
    
    # Expected format: { "monday": [{"start": "09:00", "end": "14:00"}], "tuesday": [...], ... }
    avail[worker_id] = {
        "slots": data.get('slots', {}),
        "notes": (data.get('notes') or '').strip(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "updated_by": get_moderator_name()
    }
    save_json_file(LIONSHIFT_AVAILABILITY, avail)
    return jsonify({"success": True, "message": "Availability updated."})



# -- Bot Settings API --

# -- Rooms / locations CRUD ---------------------------------------------

@app.route('/api/lionshift/rooms', methods=['GET'])
@api_auth_required
def api_lionshift_rooms_get():
    return jsonify({"success": True, "rooms": load_shift_rooms()})


@app.route('/api/lionshift/rooms', methods=['POST'])
@api_auth_required
def api_lionshift_rooms_post():
    """Replace the full rooms list (managers configure/add/rename/remove rooms)."""
    if not has_perm('schedules.manage'):
        return jsonify({"success": False, "message": "Permission denied"}), 403
    import re as _re
    data = request.json or {}
    raw = data.get('rooms', [])
    if not isinstance(raw, list) or not raw:
        return jsonify({"success": False, "message": "At least one room is required"}), 400
    rooms, seen = [], set()
    for i, r in enumerate(raw):
        if not isinstance(r, dict):
            continue
        name = str(r.get('name', '')).strip()[:40]
        if not name:
            continue
        rid = _re.sub(r'[^a-z0-9_-]+', '-', str(r.get('id', '')).strip().lower()).strip('-')
        if not rid:
            rid = _re.sub(r'[^a-z0-9_-]+', '-', name.lower()).strip('-') or f'room{i}'
        base, n = rid, 2
        while rid in seen:
            rid = f'{base}-{n}'; n += 1
        seen.add(rid)
        color = str(r.get('color', '') or '').strip()
        if not _re.match(r'^#[0-9a-fA-F]{6}$', color):
            color = '#3b82f6'
        rooms.append({'id': rid, 'name': name, 'emoji': str(r.get('emoji', '') or '').strip()[:8],
                      'color': color, 'order': i})
    if not rooms:
        return jsonify({"success": False, "message": "At least one valid room is required"}), 400
    save_json_file(LIONSHIFT_ROOMS, rooms)
    return jsonify({"success": True, "rooms": rooms, "message": "Rooms saved."})


# -- Shift Duties CRUD (per room + role) --------------------------------

@app.route('/api/lionshift/shift-duties', methods=['GET'])
@api_auth_required
def api_lionshift_shift_duties_get():
    return jsonify({"success": True, "duties": load_room_duties(), "rooms": load_shift_rooms()})


@app.route('/api/lionshift/shift-duties', methods=['POST'])
@api_auth_required
def api_lionshift_shift_duties_post():
    if not has_perm('schedules.manage'):
        return jsonify({"success": False, "message": "Permission denied"}), 403
    data = request.json or {}
    incoming = data.get('duties', data)  # accept {duties:{room:{role}}} or bare {room:{role}}
    out = {}
    for rid in [r['id'] for r in load_shift_rooms()]:
        room_in = incoming.get(rid, {}) if isinstance(incoming, dict) else {}
        room_out = {}
        for role in _ROLE_KEYS:
            role_data = room_in.get(role, {}) if isinstance(room_in, dict) else {}
            greeting = str((role_data or {}).get('greeting', '')).strip()[:500] or _ROLE_GREETINGS[role]
            raw_tasks = (role_data or {}).get('tasks', []) if isinstance(role_data, dict) else []
            tasks = []
            for t in raw_tasks:
                if isinstance(t, str):
                    text = t.strip()[:200]
                    if text:
                        tasks.append({'text': text, 'show_on': 'both', 'required': False})
                elif isinstance(t, dict):
                    text = str(t.get('text', '')).strip()[:200]
                    if not text:
                        continue
                    show_on = t.get('show_on', 'both')
                    if show_on not in ('start', 'end', 'both'):
                        show_on = 'both'
                    tasks.append({'text': text, 'show_on': show_on, 'required': bool(t.get('required', False))})
            room_out[role] = {'greeting': greeting, 'tasks': tasks[:30]}
        out[rid] = room_out
    save_json_file(LIONSHIFT_SHIFT_DUTIES, out)
    return jsonify({"success": True, "message": "Shift duties saved."})


@app.route('/api/lionshift/bot-settings', methods=['GET'])
@api_auth_required
def api_lionshift_bot_settings_get():
    settings = load_shift_settings()
    return jsonify({
        "success": True,
        "dm_shift_reminders": settings.get("dm_shift_reminders", True),
        "dm_late_alerts": settings.get("dm_late_alerts", True),
        "reminder_minutes_before": int(settings.get("reminder_minutes_before", 60)),
        "late_alert_minutes": int(settings.get("late_alert_minutes", 10)),
        "dm_new_schedule": settings.get("dm_new_schedule", True),
        "allow_shift_trading": settings.get("allow_shift_trading", True),
        "clockin_enforce_schedule": settings.get("clockin_enforce_schedule", True),
        "clockin_require_link": settings.get("clockin_require_link", True),
        "max_weekly_hours": int(settings.get("max_weekly_hours", 20) or 20),
    })


@app.route('/api/lionshift/bot-settings', methods=['POST'])
@api_auth_required
@api_perm_required('page.shift_settings')
def api_lionshift_bot_settings_post():
    data = request.json or {}
    settings = load_shift_settings()
    changed = []
    # Boolean toggles
    for key in ("dm_shift_reminders", "dm_late_alerts", "dm_new_schedule", "allow_shift_trading",
                "clockin_enforce_schedule", "clockin_require_link"):
        if key in data:
            settings[key] = bool(data[key])
            changed.append(key)
    # Integer timing values — validated to reasonable ranges
    if "reminder_minutes_before" in data:
        val = int(data["reminder_minutes_before"])
        if not (5 <= val <= 480):
            return jsonify({"success": False, "message": "reminder_minutes_before must be between 5 and 480"}), 400
        settings["reminder_minutes_before"] = val
        changed.append("reminder_minutes_before")
    if "late_alert_minutes" in data:
        val = int(data["late_alert_minutes"])
        if not (1 <= val <= 60):
            return jsonify({"success": False, "message": "late_alert_minutes must be between 1 and 60"}), 400
        settings["late_alert_minutes"] = val
        changed.append("late_alert_minutes")
    if "max_weekly_hours" in data:
        try:
            val = int(data["max_weekly_hours"])
        except (TypeError, ValueError):
            return jsonify({"success": False, "message": "max_weekly_hours must be a whole number"}), 400
        if not (1 <= val <= 60):
            return jsonify({"success": False, "message": "max_weekly_hours must be between 1 and 60"}), 400
        settings["max_weekly_hours"] = val
        changed.append("max_weekly_hours")
    if not changed:
        return jsonify({"success": False, "message": "No valid settings provided"}), 400
    settings["updated_by"] = get_moderator_name()
    save_json_file(LIONSHIFT_SETTINGS, settings)
    return jsonify({"success": True, "message": "Bot settings saved."})


# -- Approve/Decline Trades & TimeOff from Web --------------------------

@app.route('/api/lionshift/trades/<trade_id>/approve', methods=['POST'])
@api_auth_required
@api_perm_required('page.shift_trades')
def api_lionshift_trade_approve(trade_id):
    """Approve a trade from the web dashboard."""
    trades = load_shift_trades()
    found = False
    for trade in trades:
        if str(trade.get('id')) == str(trade_id):
            trade['status'] = 'approved'
            trade['updated_at'] = datetime.now(timezone.utc).isoformat()
            trade['updated_by'] = get_moderator_name()
            found = True
            break
    if not found:
        return jsonify({"success": False, "message": "Trade not found"}), 404
    save_json_file(LIONSHIFT_TRADES, trades)
    
    # Queue DM notifications to both parties
    requester_id = trade.get('requester_id')
    target_id = trade.get('target_id')
    shift_info = f"{trade.get('shift_type','?').title()} on {trade.get('date','?')} ({trade.get('start','?')}–{trade.get('end','?')})"
    requester_msg = f"Your shift trade (ID #{trade_id}) for **{shift_info}** has been **approved** by {get_moderator_name()}. {trade.get('target_name','Your trade partner')} will now cover that shift."
    target_msg = f"Your shift trade (ID #{trade_id}) has been **approved** by {get_moderator_name()}. You are now covering **{shift_info}**."
    for wid, dm_msg in [(requester_id, requester_msg), (target_id, target_msg)]:
        if wid:
            safe_queue_append(LIONSHIFT_NOTIFICATION_QUEUE, {
                "type": "dm_workers",
                "status": "pending",
                "worker_ids": [str(wid)],
                "message": dm_msg,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "created_by": get_moderator_name()
            })
    
    return jsonify({"success": True, "message": "Trade approved. Workers will be notified."})


@app.route('/api/lionshift/trades/<trade_id>/decline', methods=['POST'])
@api_auth_required
@api_perm_required('page.shift_trades')
def api_lionshift_trade_decline(trade_id):
    """Decline a trade from the web dashboard."""
    data = request.json or {}
    reason = (data.get('reason') or 'Declined from dashboard').strip()
    
    trades = load_shift_trades()
    found = False
    for trade in trades:
        if str(trade.get('id')) == str(trade_id):
            trade['status'] = 'declined'
            trade['decline_reason'] = reason
            trade['updated_at'] = datetime.now(timezone.utc).isoformat()
            trade['updated_by'] = get_moderator_name()
            found = True
            break
    if not found:
        return jsonify({"success": False, "message": "Trade not found"}), 404
    save_json_file(LIONSHIFT_TRADES, trades)
    
    # DM both parties
    requester_id = trade.get('requester_id')
    target_id = trade.get('target_id')
    msg = f"Your shift trade (ID #{trade_id}) has been **declined** by {get_moderator_name()}.\n**Reason:** {reason}"
    for wid in [requester_id, target_id]:
        if wid:
            safe_queue_append(LIONSHIFT_NOTIFICATION_QUEUE, {
                "type": "dm_workers",
                "status": "pending",
                "worker_ids": [str(wid)],
                "message": msg,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "created_by": get_moderator_name()
            })
    
    return jsonify({"success": True, "message": "Trade declined. Workers will be notified."})


@app.route('/api/lionshift/timeoff/<request_id>/approve', methods=['POST'])
@api_auth_required
@api_perm_required('page.shift_timeoff')
def api_lionshift_timeoff_approve(request_id):
    """Approve a time-off request from the web dashboard."""
    requests_list = load_shift_timeoff()
    found = False
    req = None
    for r in requests_list:
        if str(r.get('id')) == str(request_id):
            r['status'] = 'approved'
            r['approved_at'] = datetime.now(timezone.utc).isoformat()
            r['approved_by'] = get_moderator_name()
            found = True
            req = r
            break
    if not found:
        return jsonify({"success": False, "message": "Request not found"}), 404
    save_json_file(LIONSHIFT_TIMEOFF, requests_list)
    
    # DM the worker
    if req and req.get('user_id'):
        msg = f"Your time-off request ({req.get('from_date')} to {req.get('to_date')}) has been **approved** by {get_moderator_name()}."
        safe_queue_append(LIONSHIFT_NOTIFICATION_QUEUE, {
            "type": "dm_workers",
            "status": "pending",
            "worker_ids": [str(req['user_id'])],
            "message": msg,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": get_moderator_name()
        })
    
    return jsonify({"success": True, "message": "Time-off request approved."})


@app.route('/api/lionshift/timeoff/<request_id>/decline', methods=['POST'])
@api_auth_required
@api_perm_required('page.shift_timeoff')
def api_lionshift_timeoff_decline(request_id):
    """Decline a time-off request from the web dashboard."""
    data = request.json or {}
    reason = (data.get('reason') or 'Declined from dashboard').strip()
    
    requests_list = load_shift_timeoff()
    found = False
    req = None
    for r in requests_list:
        if str(r.get('id')) == str(request_id):
            r['status'] = 'declined'
            r['declined_at'] = datetime.now(timezone.utc).isoformat()
            r['decline_reason'] = reason
            r['declined_by'] = get_moderator_name()
            found = True
            req = r
            break
    if not found:
        return jsonify({"success": False, "message": "Request not found"}), 404
    save_json_file(LIONSHIFT_TIMEOFF, requests_list)
    
    # DM the worker
    if req and req.get('user_id'):
        msg = f"Your time-off request ({req.get('from_date')} to {req.get('to_date')}) has been **declined**.\n**Reason:** {reason}"
        safe_queue_append(LIONSHIFT_NOTIFICATION_QUEUE, {
            "type": "dm_workers",
            "status": "pending",
            "worker_ids": [str(req['user_id'])],
            "message": msg,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": get_moderator_name()
        })
    
    return jsonify({"success": True, "message": "Time-off request declined."})


def _queue_schedule_announcement(schedule, custom_message='', notify_workers=False):
    """Queue a schedule announcement for the LionShift bot to process."""
    settings = load_shift_settings()
    channel_id = settings.get('announcement_channel_id') or settings.get('schedule_announcement_channel_id', '')
    if not channel_id:
        return

    # Build shift summary for richer Discord embed
    shifts = schedule.get('shifts', [])
    _rooms_by_id = {r['id']: r for r in load_shift_rooms()}
    shift_summary = {}
    for s in shifts:
        day = s.get('date', 'Unknown')
        if day not in shift_summary:
            shift_summary[day] = []
        worker = s.get('worker_name') or 'Unassigned'
        _room = _rooms_by_id.get(s.get('room'))
        _room_sfx = f" | {_room['name']}" if _room else ""
        shift_summary[day].append(f"{(s.get('type') or '?').title()}: {s.get('start','?')}-{s.get('end','?')} ({worker}){_room_sfx}")

    safe_queue_append(LIONSHIFT_NOTIFICATION_QUEUE, {
        "type": "schedule_announcement",
        "status": "pending",
        "channel_id": str(channel_id),
        "schedule": {
            "name": schedule.get("name", ""),
            "start_date": schedule.get("start_date", ""),
            "end_date": schedule.get("end_date", ""),
            "schedule_link": schedule.get("schedule_link", ""),
            "allow_offers": schedule.get("allow_offers", True),
            "created_by": schedule.get("created_by", "Dashboard Admin"),
            "shift_count": len(shifts),
            "shift_summary": shift_summary,
        },
        "custom_message": custom_message,
        "notify_workers": notify_workers,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
