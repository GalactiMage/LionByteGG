"""Online station bookings: public site, kiosk check-in, staff tab.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta
from flask import jsonify, make_response, render_template, request, Response, session
from io import BytesIO
import copy
import csv
import io
import qrcode
import re
import threading
import time
import uuid

import arena_db

from .core import (
    api_auth_required, api_perm_required, app, has_perm, _is_full_access_user, log_activity, logger,
    login_required, page_permission_required,
)
from .pages import _login_client_ip, _login_lock_status, _login_register_failure, _login_register_success
from .ggleap import (
    _arena_clear_occupant, _arena_disabled_uuids, _arena_push_system_event, _ARENA_SESSION_STATES,
    _arena_set_occupant, _fetch_ggleap_status, _ggleap_reboot_machine, _ggleap_set_screen_lock,
    _is_island_pc, KIOSK_HOLD_MINUTES, _pc_hold_active, _pc_kiosk_unlocked, _pc_session_ended,
    _pc_set_hold, _pc_we_locked,
)
from .arena_kiosk import (
    _arena_build_day_hours, _arena_is_open_now, _arena_kiosk_cfg, _arena_today_entry, _clean_str,
    DEFAULT_ARENA_CONFIG, _fmt_hhmm, load_arena_config, _norm_hhmm, _parse_hhmm, save_arena_config,
)


# ============================================================================
#  ARENA BOOKINGS
#  Public self-serve booking site (/booking) + kiosk "I have a booking" check-in
#  + the Bookings tab in Arena Staff. Bookings live in arena.db (booking_db.py),
#  PII encrypted. The public site never links to or names Nova.
# ============================================================================
import booking_db
booking_db.init_booking_db()

BOOKING_DEFAULTS = {
    "enabled": True,                 # public booking site on/off
    "machines": None,                # None = every guest (Island) PC; else a list of machine uuids
    "max_ahead_days": 7,             # bookable: today through this many days ahead (whole days)
    "grace_minutes": 5,              # late by more than this -> released as a no-show
    "early_checkin_minutes": 15,     # earliest kiosk check-in before the start time
    "protect_before_minutes": 30,    # station shows "Booked" on the kiosk this long before the start
    "clear_before_minutes": 10,      # restart the station (logs out a walk-in) this long before a booking starts
    "slot_minutes": 15,              # start times are offered on this step
    "min_session_minutes": 60,       # a start time needs at least this long before close / the next booking
    "min_lead_minutes": 5,           # can't book a slot starting sooner than this
    "max_active_per_email": 7,       # upcoming bookings one person can hold (always max one per day)
    "require_phone": True,
    "email_domains": ["pnw.edu", "purdue.edu"],
    "events_enabled": True,          # "Event or group" requests (staff approve)
    "no_show_limit": 3,              # this many no-shows ...
    "no_show_window_days": 30,       # ... within this many days pauses online booking for that email
    "blackout_dates": [],            # ["YYYY-MM-DD", ...] - no bookings (holidays, tournaments)
    "retention_days": 180,           # finished bookings are deleted after this many days (0 = keep)
    "title": "Book your next visit",
    "subtitle": "Reserve a gaming station at the PNW Esports Arena in under a minute.",
    "notice": "",                    # optional banner on the booking site
    "confirm_note": "Your station is yours until the arena closes. Please arrive on time - it's released 5 minutes after your start time.",
}
DEFAULT_ARENA_CONFIG["booking"] = copy.deepcopy(BOOKING_DEFAULTS)

_booking_lock = threading.Lock()          # serializes create/redeem so a slot can't be double-booked
_booking_web_hits = {}                    # ip -> [timestamps] of booking creations (anti-spam)
_BOOKING_CODE_RE = re.compile(r"^\d{6}$")
_PHONE_DIGITS_RE = re.compile(r"\D")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _booking_cfg(cfg=None):
    """Booking settings merged over defaults and clamped to sane ranges."""
    from .arena_public import _as_int
    cfg = cfg or load_arena_config()
    b = copy.deepcopy(BOOKING_DEFAULTS)
    b.update({k: v for k, v in (cfg.get("booking") or {}).items() if k in BOOKING_DEFAULTS})
    clamp = lambda v, lo, hi, d: max(lo, min(hi, _as_int(v, d)))
    b["max_ahead_days"] = clamp(b["max_ahead_days"], 0, 60, 7)
    b["max_ahead_hours"] = (b["max_ahead_days"] + 1) * 24      # kept for older callers / display
    b["grace_minutes"] = clamp(b["grace_minutes"], 0, 60, 5)
    b["early_checkin_minutes"] = clamp(b["early_checkin_minutes"], 0, 120, 15)
    b["protect_before_minutes"] = clamp(b["protect_before_minutes"], 0, 240, 30)
    b["clear_before_minutes"] = clamp(b["clear_before_minutes"], 0, 60, 10)
    b["slot_minutes"] = b["slot_minutes"] if b["slot_minutes"] in (5, 10, 15, 20, 30, 60) else 15
    b["min_lead_minutes"] = clamp(b["min_lead_minutes"], 0, 240, 5)
    b["max_active_per_email"] = clamp(b["max_active_per_email"], 1, 30, 7)
    b["no_show_limit"] = clamp(b["no_show_limit"], 0, 50, 3)
    b["no_show_window_days"] = clamp(b["no_show_window_days"], 1, 365, 30)
    b["retention_days"] = clamp(b["retention_days"], 0, 3650, 180)
    b["min_session_minutes"] = clamp(b["min_session_minutes"], 15, 240, 60)
    b["email_domains"] = [d.lower().lstrip("@") for d in (b.get("email_domains") or []) if d] or ["pnw.edu", "purdue.edu"]
    b["blackout_dates"] = sorted({d for d in (b.get("blackout_dates") or []) if _DATE_RE.match(str(d))})
    return b


def _bk_time_label(ts):
    d = datetime.fromtimestamp(ts)
    return d.strftime("%I:%M %p").lstrip("0")


def _bk_day_label(ts, now=None):
    d = datetime.fromtimestamp(ts).date()
    today = (now or datetime.now()).date()
    nice = datetime.fromtimestamp(ts).strftime("%a, %b %d").replace(" 0", " ")
    if d == today:
        return "Today", nice
    if d == today + timedelta(days=1):
        return "Tomorrow", nice
    return datetime.fromtimestamp(ts).strftime("%A"), nice


def _bk_when(b):
    """'Tue, Nov 10 · 3:00 PM - 4:00 PM' for a booking dict."""
    _, nice = _bk_day_label(b["start_ts"])
    return f"{nice} · {_bk_time_label(b['start_ts'])} – {_bk_time_label(b['end_ts'])}"


def _booking_day_window(cfg, bcfg, day):
    """(open_ts, close_ts) for a date from the Arena Manager hours, or None if closed
    (closed weekday, blackout date, or - for today only - the master switch is off)."""
    if day.strftime("%Y-%m-%d") in bcfg["blackout_dates"]:
        return None
    entry, _ = _arena_today_entry(cfg, datetime(day.year, day.month, day.day, 12))
    if not entry.get("open", True):
        return None
    if day == datetime.now().date() and not cfg.get("open", True):
        return None
    base = datetime(day.year, day.month, day.day)
    o = base + timedelta(hours=_parse_hhmm(entry.get("start"), 9.0))
    c = base + timedelta(hours=_parse_hhmm(entry.get("end"), 17.0))
    if c <= o:
        return None
    return int(o.timestamp()), int(c.timestamp())


def _booking_bookable_pcs(cfg=None, bcfg=None, status=None):
    """Guest PCs that can be booked: Island PCs, not disabled, and in the allow-list
    (if one is set). Each: uuid, name, island, seat, live (available/in-use/offline)."""
    cfg = cfg or load_arena_config()
    bcfg = bcfg or _booking_cfg(cfg)
    status = status or _fetch_ggleap_status()
    allow = set(bcfg["machines"]) if isinstance(bcfg.get("machines"), list) else None
    disabled = _arena_disabled_uuids(cfg)
    out = []
    for p in status.get("pcs", []):
        name, uid = p.get("name", ""), p.get("uuid")
        if not uid or not _is_island_pc(name) or uid in disabled:
            continue
        if allow is not None and uid not in allow:
            continue
        m = re.match(r"\s*island\s*(\d+)\s*s?(\d+)", name, re.IGNORECASE)
        out.append({"uuid": uid, "name": name,
                    "island": int(m.group(1)) if m else 0, "seat": int(m.group(2)) if m else 0,
                    "live": p.get("status") or "offline"})
    out.sort(key=lambda x: (x["island"], x["seat"], x["name"]))
    return out


def _booking_horizon(bcfg, now_ts):
    """Midnight after the last bookable day (today + max_ahead_days)."""
    last = datetime.fromtimestamp(now_ts).date() + timedelta(days=bcfg["max_ahead_days"] + 1)
    return int(datetime(last.year, last.month, last.day).timestamp())


def _booking_days(cfg, bcfg, now_ts):
    """Open windows for each day guests can book (today through max_ahead_days)."""
    horizon = _booking_horizon(bcfg, now_ts)
    days, d = [], datetime.fromtimestamp(now_ts).date()
    while int(datetime(d.year, d.month, d.day).timestamp()) < horizon and len(days) < 15:
        win = _booking_day_window(cfg, bcfg, d)
        label, nice = _bk_day_label(int(datetime(d.year, d.month, d.day, 12).timestamp()))
        days.append({"date": d.strftime("%Y-%m-%d"), "label": label, "nice": nice,
                     "open_ts": win[0] if win else None, "close_ts": win[1] if win else None,
                     "hours": f"{_bk_time_label(win[0])} – {_bk_time_label(win[1])}" if win else "Closed"})
        d += timedelta(days=1)
    return days


def _booking_end_for(start_ts, close_ts, busy):
    """A booking runs until closing time, or until the next booking on that station."""
    nxt = [bs for bs, _be in busy if bs > start_ts]
    return min([close_ts] + nxt)


def _booking_slot_state(start_ts, close_ts, busy, min_s):
    """(free, end_ts) for a start time: free when no booking covers it and there's at
    least min_s seconds before closing / the next booking."""
    if any(bs <= start_ts < be for bs, be in busy):
        return False, start_ts
    end = _booking_end_for(start_ts, close_ts, busy)
    return end - start_ts >= min_s, end


def _booking_in_use_until(bcfg, now_ts):
    """Someone is playing on the station right now: it can't be booked again today, so a
    booking never cuts into their session. Returns the next midnight (tomorrow is open)."""
    d = datetime.fromtimestamp(now_ts).date() + timedelta(days=1)
    return int(datetime(d.year, d.month, d.day).timestamp())


def _booking_slots(cfg, bcfg, machine_uuid, now_ts=None, busy=None, in_use=False):
    """Start times for one machine, grouped by day. Each slot says whether it's free
    and how long it would last (until close, or until someone else's booking)."""
    now_ts = now_ts or int(time.time())
    step = bcfg["slot_minutes"] * 60
    min_s = bcfg["min_session_minutes"] * 60
    earliest = now_ts + bcfg["min_lead_minutes"] * 60
    if in_use:
        earliest = max(earliest, _booking_in_use_until(bcfg, now_ts))
    horizon = _booking_horizon(bcfg, now_ts)
    if busy is None:
        busy = booking_db.busy_intervals(now_ts - 86400, horizon + 86400).get(machine_uuid, [])
    out = []
    for day in _booking_days(cfg, bcfg, now_ts):
        slots = []
        if day["open_ts"]:
            t = day["open_ts"]
            while t + min_s <= day["close_ts"]:
                if earliest <= t <= horizon:
                    free, end = _booking_slot_state(t, day["close_ts"], busy, min_s)
                    slots.append({"ts": t, "label": _bk_time_label(t), "free": free, "end_ts": end,
                                  "until": _bk_time_label(end), "until_close": end >= day["close_ts"]})
                t += step
        out.append(dict(day, slots=slots, available=sum(1 for x in slots if x["free"])))
    return out


def _booking_next_open(cfg, bcfg, now_ts):
    """When the next bookable opening is (for the 'nothing available' message)."""
    d = datetime.fromtimestamp(now_ts).date()
    for _ in range(21):
        win = _booking_day_window(cfg, bcfg, d)
        if win and win[1] - bcfg["min_session_minutes"] * 60 > now_ts:
            start = max(win[0], now_ts)
            day, nice = _bk_day_label(start)
            bd = d - timedelta(days=bcfg["max_ahead_days"])
            bookable_from = int(datetime(bd.year, bd.month, bd.day).timestamp())
            return {"ts": start, "label": f"{day if day in ('Today', 'Tomorrow') else nice} at {_bk_time_label(win[0])}",
                    "bookable_from_ts": bookable_from,
                    "bookable_from": f"{_bk_day_label(bookable_from)[0]} at {_bk_time_label(bookable_from)}"}
        d += timedelta(days=1)
    return None


def _booking_check_slot(cfg, bcfg, machine_uuid, start_ts, now_ts, exclude_id=None, staff=False):
    """Server-side check for one requested start time. Returns (error, end_ts)."""
    if not staff:
        if start_ts < now_ts + bcfg["min_lead_minutes"] * 60 - 60:
            return "That time has already passed. Please pick a later time.", 0
        if start_ts >= _booking_horizon(bcfg, now_ts):
            return f"Bookings can only be made up to {bcfg['max_ahead_days']} days ahead.", 0
    win = _booking_day_window(cfg, bcfg, datetime.fromtimestamp(start_ts).date())
    if not win or start_ts < win[0] or start_ts >= win[1]:
        return "The arena isn't open at that time. Please pick a time within open hours.", 0
    if not staff and (start_ts - win[0]) % (bcfg["slot_minutes"] * 60):
        return "Please pick one of the listed start times.", 0
    with booking_db.get_db() as conn:
        rows = conn.execute(
            "SELECT id, start_ts, end_ts FROM bookings WHERE kind='personal' AND machine_uuid=? "
            "AND status IN ('booked','checked_in') AND end_ts > ? AND start_ts < ?",
            (machine_uuid, win[0], win[1])).fetchall()
    busy = [(r["start_ts"], r["end_ts"]) for r in rows if r["id"] != exclude_id]
    free, end = _booking_slot_state(start_ts, win[1], busy, (5 if staff else bcfg["min_session_minutes"]) * 60)
    if not free:
        if any(bs <= start_ts < be for bs, be in busy):
            return "Someone just booked this station for that time. Please pick another time or station.", 0
        return ("There isn't enough time before closing or the next booking on this station. "
                "Please pick an earlier time or another station."), 0
    return None, end


def _booking_public(b, with_code=False):
    """What the booking site may show back to the person who made the booking."""
    out = {
        "status": b["status"], "kind": b["kind"],
        "station": b.get("machine_name") or "", "when": _bk_when(b),
        "start_ts": b["start_ts"], "end_ts": b["end_ts"], "duration_min": b["duration_min"],
        "start_label": _bk_time_label(b["start_ts"]), "end_label": _bk_time_label(b["end_ts"]),
        "day": _bk_day_label(b["start_ts"])[0], "day_nice": _bk_day_label(b["start_ts"])[1],
        "first_name": (b.get("name") or "").split(" ")[0],
    }
    if with_code:
        out["code"] = b.get("code")
        out["name"] = b.get("name")
        out["email"] = b.get("email")
    return out


def _booking_rate_ok(ip, limit=6, window=3600):
    now = time.time()
    hits = [t for t in _booking_web_hits.get(ip, []) if now - t < window]
    if len(_booking_web_hits) > 5000:
        _booking_web_hits.clear()
    _booking_web_hits[ip] = hits
    if len(hits) >= limit:
        return False
    hits.append(now)
    return True


def _booking_validate_person(bcfg, data, need_phone=True):
    """Shared name / email / phone validation. Returns (clean_dict, error)."""
    name = arena_db.tidy_name(re.sub(r"\s+", " ", _clean_str(data.get("name"), 80)).strip())
    email = _clean_str(data.get("email"), 120).lower().strip()
    phone_raw = _clean_str(data.get("phone"), 30)
    if len(name) < 3 or " " not in name:
        return None, "Please enter your full name (first and last)."
    domains = bcfg["email_domains"]
    if not re.match(r"^[a-z0-9._%+-]+@[a-z0-9.-]+$", email) or not any(email.endswith("@" + d) for d in domains):
        return None, "Please use your school email (" + " or ".join("@" + d for d in domains) + ")."
    digits = _PHONE_DIGITS_RE.sub("", phone_raw)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    phone = ""
    if digits:
        if len(digits) != 10:
            return None, "Please enter a 10-digit phone number."
        phone = f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    elif need_phone and bcfg["require_phone"]:
        return None, "Please enter your phone number."
    return {"name": name, "email": email, "phone": phone}, None


# ---------- Public site ----------

@app.route('/arena/booking-qr.svg')
def arena_booking_qr():
    """Public: a permanent QR code to the online booking site, for the kiosks.
    It encodes the fixed public booking address, so it never expires."""
    from .signage import SIGNAGE_PUBLIC_URL
    import qrcode.image.svg as _qsvg
    url = SIGNAGE_PUBLIC_URL + "/booking"
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=1)
    qr.add_data(url)
    qr.make(fit=True)
    buf = BytesIO()
    qr.make_image(image_factory=_qsvg.SvgPathFillImage).save(buf)
    resp = Response(buf.getvalue(), mimetype="image/svg+xml")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@app.route('/api/arena/booking-link')
def arena_booking_link():
    """Public: the booking site address shown under the kiosk QR code."""
    from .signage import SIGNAGE_PUBLIC_URL
    url = SIGNAGE_PUBLIC_URL + "/booking"
    return jsonify({"success": True, "url": url, "display": url.split("://", 1)[-1]})


@app.route('/booking')
@app.route('/booking/')
@app.route('/book')
def booking_site():
    """Public self-serve booking site. Standalone page: no Nova branding or links."""
    resp = make_response(render_template('booking.html', arena_name=load_arena_config().get("arena_name") or "PNW Esports Arena"))
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Robots-Tag"] = "noindex"
    return resp


@app.route('/api/public/booking/info')
def api_booking_info():
    cfg = load_arena_config()
    b = _booking_cfg(cfg)
    now_ts = int(time.time())
    return jsonify({
        "success": True, "enabled": bool(b["enabled"]),
        "arena_name": cfg.get("arena_name") or "PNW Esports Arena",
        "title": b["title"], "subtitle": b["subtitle"], "notice": b["notice"], "confirm_note": b["confirm_note"],
        "email_domains": b["email_domains"], "require_phone": b["require_phone"],
        "min_session_minutes": b["min_session_minutes"],
        "max_ahead_hours": b["max_ahead_hours"], "max_ahead_days": b["max_ahead_days"], "grace_minutes": b["grace_minutes"],
        "schedule": _booking_week_schedule(cfg, b),
        "early_checkin_minutes": b["early_checkin_minutes"], "events_enabled": bool(b["events_enabled"]),
        "days": _booking_days(cfg, b, now_ts), "now_ts": now_ts,
        "next_open": _booking_next_open(cfg, b, now_ts),
        "live": _booking_live_counts(cfg, b),
    })


def _booking_week_schedule(cfg, b):
    """The arena's regular weekly hours (Mon..Sun) from Arena Manager, plus closures
    coming up in the next two weeks (blackout dates and today's manual close)."""
    hours = cfg.get("day_hours") or _arena_build_day_hours(cfg, had_day_hours=False)
    today_js = (datetime.now().weekday() + 1) % 7
    week = []
    for js in (1, 2, 3, 4, 5, 6, 0):           # Monday first
        e = hours[js]
        week.append({"day": ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"][js],
                     "open": bool(e.get("open", True)),
                     "hours": f"{_fmt_hhmm(e.get('start'))} \u2013 {_fmt_hhmm(e.get('end'))}" if e.get("open", True) else "Closed",
                     "today": js == today_js})
    closures = []
    today = datetime.now().date()
    for ds in b["blackout_dates"]:
        try:
            d = datetime.strptime(ds, "%Y-%m-%d").date()
        except ValueError:
            continue
        if today <= d <= today + timedelta(days=14):
            closures.append({"date": ds, "label": _bk_day_label(int(datetime(d.year, d.month, d.day, 12).timestamp()))[1]})
    if not cfg.get("open", True):
        closures.insert(0, {"date": today.strftime("%Y-%m-%d"), "label": "Today (closed early)"})
    return {"week": week, "closures": closures}


def _booking_live_counts(cfg, b):
    """Stations free right now (for the 'live at the arena' card). No names, no PII."""
    try:
        status = _fetch_ggleap_status()
        pcs = [p for p in status.get("pcs", []) if _is_island_pc(p.get("name", "")) and p.get("uuid") not in _arena_disabled_uuids(cfg)]
        return {"free": sum(1 for p in pcs if p.get("status") == "available"), "total": len(pcs),
                "open_now": _arena_is_open_now(cfg)}
    except Exception:
        return None


@app.route('/api/public/booking/stations')
def api_booking_stations():
    """Bookable stations + how many start times each has left for the chosen length."""
    cfg = load_arena_config()
    b = _booking_cfg(cfg)
    if not b["enabled"]:
        return jsonify({"success": False, "error": "Online booking is currently turned off."}), 403
    status = _fetch_ggleap_status()
    pcs = _booking_bookable_pcs(cfg, b, status)
    now_ts = int(time.time())
    busy = booking_db.busy_intervals(now_ts - 86400, _booking_horizon(b, now_ts) + 86400)
    out = []
    for p in pcs:
        in_use = p["live"] == "in-use"
        days = _booking_slots(cfg, b, p["uuid"], now_ts, busy.get(p["uuid"], []), in_use=in_use)
        free = [s for d in days for s in d["slots"] if s["free"]]
        out.append({"uuid": p["uuid"], "name": p["name"], "island": p["island"], "seat": p["seat"],
                    "open_slots": len(free), "live": p["live"], "in_use": in_use, "bookable": True,
                    "next": (f"{_bk_day_label(free[0]['ts'])[0]} {free[0]['label']}" if free else None)})
    # The rest of the floor (islands / seats not offered online, or out of service) is
    # still drawn - greyed out - so the map looks like the real arena.
    have = {p["uuid"] for p in pcs}
    for p in _booking_bookable_pcs(cfg, dict(b, machines=None), status) if isinstance(b.get("machines"), list) else []:
        if p["uuid"] not in have:
            out.append({"uuid": p["uuid"], "name": p["name"], "island": p["island"], "seat": p["seat"],
                        "open_slots": 0, "live": p["live"], "in_use": p["live"] == "in-use", "bookable": False, "next": None})
    out.sort(key=lambda x: (x["island"], x["seat"]))
    return jsonify({"success": True, "stations": out,
                    "error": None if pcs or not status.get("error") else "Station list is temporarily unavailable."})


@app.route('/api/public/booking/slots')
def api_booking_slots():
    cfg = load_arena_config()
    b = _booking_cfg(cfg)
    if not b["enabled"]:
        return jsonify({"success": False, "error": "Online booking is currently turned off."}), 403
    uid = _clean_str(request.args.get("station"), 60)
    pc = next((p for p in _booking_bookable_pcs(cfg, b) if p["uuid"] == uid), None)
    if not pc:
        return jsonify({"success": False, "error": "That station can't be booked."}), 404
    in_use = pc["live"] == "in-use"
    return jsonify({"success": True, "days": _booking_slots(cfg, b, uid, in_use=in_use), "in_use": in_use})


# ---------- Booking emails (Settings > Email & Notifications) ----------

def _email_booking(kind, bk, **kw):
    """Send the right booking email in the background. kind: confirmed | event_received | event_decided | cancelled.
    Never raises, never blocks the request."""
    try:
        import mailer, email_templates
        from .signage import SIGNAGE_PUBLIC_URL
        email = (bk or {}).get("email")
        if not email or not mailer.is_ready():
            return False
        s = mailer.email_settings()
        if kind in ("confirmed", "event_received") and not s.get("booking_confirm"):
            return False
        if kind in ("event_decided", "cancelled") and not s.get("booking_updates"):
            return False
        b = _booking_cfg()
        view = dict(_booking_public(bk, with_code=True), group_size=bk.get("group_size"), details=bk.get("details") or {})
        if not view.get("code") and kw.get("code"):
            view["code"] = kw["code"]
        url = SIGNAGE_PUBLIC_URL + "/booking"
        details = bk.get("details") or {}
        if kind == "confirmed":
            subject, text, html_body = email_templates.booking_confirmed(
                bk=view, manage_url=url, early_min=b["early_checkin_minutes"], grace_min=b["grace_minutes"],
                confirm_note=b.get("confirm_note") or "", staff_made=kw.get("staff_made", False))
        elif kind == "event_received":
            subject, text, html_body = email_templates.event_received(bk=view, details=details, manage_url=url)
        elif kind == "event_decided":
            subject, text, html_body = email_templates.event_decided(bk=view, details=details, approved=kw.get("approved"),
                                                                     reason=kw.get("reason", ""), manage_url=url)
        else:
            subject, text, html_body = email_templates.booking_cancelled(bk=view, by_staff=kw.get("by_staff", False),
                                                                         reason=kw.get("reason", ""), manage_url=url)
        return mailer.send_async(email, subject, text, html_body, kind="booking_" + kind)
    except Exception as e:
        logger.warning(f"[EMAIL] booking email ({kind}) failed: {e}")
        return False


@app.route('/api/public/booking', methods=['POST'])
def api_booking_create():
    from .arena_public import _arena_add_flag, _arena_watch_entry, _as_int
    cfg = load_arena_config()
    b = _booking_cfg(cfg)
    if not b["enabled"]:
        return jsonify({"success": False, "error": "Online booking is currently turned off."}), 403
    data = request.get_json(silent=True) or {}
    if _clean_str(data.get("website"), 10):          # honeypot field bots fill in
        return jsonify({"success": False, "error": "Something went wrong. Please try again."}), 400
    person, err = _booking_validate_person(b, data)
    if err:
        return jsonify({"success": False, "error": err}), 400
    ip = _login_client_ip()
    if not _booking_rate_ok("create:" + ip):
        return jsonify({"success": False, "error": "Too many bookings from this device. Please try again later."}), 429

    if arena_db.suspension_active(person["email"]):
        _arena_add_flag("suspended", "high", person["email"], person["name"], "booking-site", {"label": "Booking site"},
                        "Suspended account tried to book online")
        return jsonify({"success": False, "error": "We couldn't complete this booking online. Please visit the front desk."}), 403
    w = _arena_watch_entry(cfg, person["email"])
    if w and (w.get("mode") or "watch") == "ban":
        _arena_add_flag("ban", "high", person["email"], person["name"], "booking-site", {"label": "Booking site"},
                        "Banned email tried to book online")
        return jsonify({"success": False, "error": "We couldn't complete this booking online. Please visit the front desk."}), 403
    now_ts = int(time.time())
    if b["no_show_limit"] and booking_db.count_recent_no_shows(
            person["email"], now_ts - b["no_show_window_days"] * 86400) >= b["no_show_limit"]:
        return jsonify({"success": False, "error": "Online booking is paused for this email because of missed bookings. "
                                                   "Please visit the front desk to book."}), 403

    uid = _clean_str(data.get("station"), 60)
    start_ts = _as_int(data.get("start_ts"), 0)
    pc = next((p for p in _booking_bookable_pcs(cfg, b) if p["uuid"] == uid), None)
    if not pc:
        return jsonify({"success": False, "error": "That station can't be booked right now. Please pick another."}), 404
    if pc["live"] == "in-use" and start_ts < _booking_in_use_until(b, now_ts):
        return jsonify({"success": False, "error": "Someone is using this station right now, so it can't be booked "
                                                   "for today. Please pick another station, or book it for another day."}), 409

    with _booking_lock:
        sd = datetime.fromtimestamp(start_ts).date() if start_ts else datetime.now().date()
        d0 = int(datetime(sd.year, sd.month, sd.day).timestamp())
        if start_ts and booking_db.count_for_email_between(person["email"], d0, d0 + 86400):
            return jsonify({"success": False, "error": f"You already have a booking on {_bk_day_label(d0 + 43200)[1]}. "
                                                       "You can book one station per day — pick another day, or use "
                                                       "“Manage my booking” to change it."}), 409
        if booking_db.count_active_for_email(person["email"], now_ts) >= b["max_active_per_email"]:
            return jsonify({"success": False, "error": f"You already have {b['max_active_per_email']} upcoming bookings. "
                                                       "Use “Manage my booking” to see or cancel one."}), 409
        err, end_ts = _booking_check_slot(cfg, b, uid, start_ts, now_ts)
        if err:
            return jsonify({"success": False, "error": err}), 409
        bk, _code = booking_db.create({
            "kind": "personal", "status": "booked", "machine_uuid": uid, "machine_name": pc["name"],
            "start_ts": start_ts, "end_ts": end_ts, "duration_min": (end_ts - start_ts) // 60,
            "source": "web", **person,
        })
    log_activity("arena_booking_created", "arena", f"{person['name']} booked {pc['name']} for {_bk_when(bk)}")
    _email_booking("confirmed", bk, code=_code)
    return jsonify({"success": True, "booking": _booking_public(bk, with_code=True)})


@app.route('/api/public/booking/event', methods=['POST'])
def api_booking_event():
    """Event / group request: goes to staff in Nova to approve or decline."""
    from .arena_public import _as_int
    cfg = load_arena_config()
    b = _booking_cfg(cfg)
    if not (b["enabled"] and b["events_enabled"]):
        return jsonify({"success": False, "error": "Event requests aren't open right now."}), 403
    data = request.get_json(silent=True) or {}
    if _clean_str(data.get("website"), 10):
        return jsonify({"success": False, "error": "Something went wrong. Please try again."}), 400
    person, err = _booking_validate_person(b, data)
    if err:
        return jsonify({"success": False, "error": err}), 400
    if not _booking_rate_ok("event:" + _login_client_ip(), limit=4):
        return jsonify({"success": False, "error": "Too many requests from this device. Please try again later."}), 429
    if arena_db.suspension_active(person["email"]):
        return jsonify({"success": False, "error": "We couldn't send this request online. Please visit the front desk."}), 403
    title = _clean_str(data.get("event_name"), 100)
    org = _clean_str(data.get("organization"), 100)
    details = _clean_str(data.get("details"), 1000)
    size = max(1, min(200, _as_int(data.get("group_size"), 1)))
    date = _clean_str(data.get("date"), 10)
    start = _norm_hhmm(data.get("start"), "")
    end = _norm_hhmm(data.get("end"), "")
    if not title:
        return jsonify({"success": False, "error": "Please give your event a name."}), 400
    try:
        st = datetime.strptime(f"{date} {start}", "%Y-%m-%d %H:%M")
        en = datetime.strptime(f"{date} {end}", "%Y-%m-%d %H:%M")
    except ValueError:
        return jsonify({"success": False, "error": "Please choose a date and a start and end time."}), 400
    if en <= st:
        return jsonify({"success": False, "error": "The end time must be after the start time."}), 400
    if st < datetime.now():
        return jsonify({"success": False, "error": "Please pick a date in the future."}), 400
    if st > datetime.now() + timedelta(days=180):
        return jsonify({"success": False, "error": "Event requests can be made up to 6 months ahead."}), 400
    bk, _code = booking_db.create({
        "kind": "event", "status": "pending", "start_ts": int(st.timestamp()), "end_ts": int(en.timestamp()),
        "duration_min": int((en - st).total_seconds() // 60), "group_size": size, "source": "web",
        "details": {"event_name": title, "organization": org, "details": details,
                    "needs": [n for n in (data.get("needs") or []) if isinstance(n, str)][:8]},
        **person,
    })
    log_activity("arena_event_request", "arena", f"Event request “{title}” ({size} people) from {person['name']}")
    _email_booking("event_received", bk, code=_code)
    return jsonify({"success": True, "booking": _booking_public(bk, with_code=True)})


def _booking_lookup_guarded(data):
    """Find a booking by code + email for the public manage page, with brute-force protection.
    Returns (booking, error_response)."""
    key = "bkweb:" + _login_client_ip()
    wait = _login_lock_status(key)
    if wait:
        return None, (jsonify({"success": False, "error": f"Too many tries. Please wait {wait} seconds."}), 429)
    code = "".join(ch for ch in str(data.get("code") or "") if ch.isdigit())
    email = _clean_str(data.get("email"), 120).lower().strip()
    bk = booking_db.find_by_code(code, include_code=True) if _BOOKING_CODE_RE.match(code) else None
    if not bk or (bk.get("email") or "").lower() != email:
        _login_register_failure(key)
        return None, (jsonify({"success": False, "error": "We couldn't find a booking with that code and email."}), 404)
    _login_register_success(key)
    return bk, None


@app.route('/api/public/booking/find', methods=['POST'])
def api_booking_find():
    bk, err = _booking_lookup_guarded(request.get_json(silent=True) or {})
    if err:
        return err
    return jsonify({"success": True, "booking": _booking_public(bk, with_code=True)})


@app.route('/api/public/booking/cancel', methods=['POST'])
def api_booking_cancel_public():
    bk, err = _booking_lookup_guarded(request.get_json(silent=True) or {})
    if err:
        return err
    if bk["status"] not in ("booked", "pending", "approved"):
        return jsonify({"success": False, "error": "This booking can't be cancelled anymore."}), 409
    bk = booking_db.update(bk["id"], status="cancelled", cancelled_at=datetime.now().isoformat(timespec="seconds"),
                           cancelled_by="Guest (online)", cancel_reason="Cancelled by guest")
    log_activity("arena_booking_cancelled", "arena", f"{bk['name']} cancelled their booking ({bk.get('machine_name') or 'event'})")
    _email_booking("cancelled", bk, by_staff=False)
    return jsonify({"success": True, "booking": _booking_public(bk, with_code=True)})


# ---------- Kiosk ----------

def _booking_kiosk_overlay(now_ts=None):
    """machine_uuid -> info for stations the kiosk must show as Booked right now:
    a live booking that starts within protect_before_minutes, or has started and is
    still inside the grace period (and hasn't been checked in yet)."""
    now_ts = now_ts or int(time.time())
    b = _booking_cfg()
    out = {}
    try:
        for bk in booking_db.list_active_personal(now_ts - 6 * 3600, now_ts + b["protect_before_minutes"] * 60 + 60):
            if bk["status"] != "booked":
                continue
            if bk["start_ts"] - b["protect_before_minutes"] * 60 <= now_ts <= bk["start_ts"] + b["grace_minutes"] * 60:
                out[bk["machine_uuid"]] = {"at": _bk_time_label(bk["start_ts"]), "start_ts": bk["start_ts"]}
    except Exception as e:
        logger.warning(f"[BOOKING] overlay failed: {e}")
    return out


def _booking_upcoming_today(now_ts=None):
    """machine_uuid -> the next online booking later today that hasn't started yet.
    The kiosk warns walk-ins about it; the station is restarted clear_before_minutes
    before it starts so it's ready for the booked guest."""
    now_ts = now_ts or int(time.time())
    b = _booking_cfg()
    d = datetime.fromtimestamp(now_ts)
    midnight = int(datetime(d.year, d.month, d.day).timestamp()) + 86400
    out = {}
    try:
        for bk in booking_db.list_active_personal(now_ts, midnight):
            if bk["status"] != "booked" or bk["start_ts"] <= now_ts or bk["start_ts"] >= midnight:
                continue
            cur = out.get(bk["machine_uuid"])
            if cur and cur["start_ts"] <= bk["start_ts"]:
                continue
            out[bk["machine_uuid"]] = {
                "start_ts": bk["start_ts"], "at": _bk_time_label(bk["start_ts"]),
                "restart_ts": bk["start_ts"] - b["clear_before_minutes"] * 60,
                "restart_at": _bk_time_label(bk["start_ts"] - b["clear_before_minutes"] * 60),
                "restart_minutes": b["clear_before_minutes"]}
    except Exception as e:
        logger.warning(f"[BOOKING] upcoming lookup failed: {e}")
    return out


@app.route('/api/arena/booking/redeem', methods=['POST'])
def api_booking_redeem():
    """Kiosk 'I have a booking': check a code, check the guest in and hold their station.
    The kiosk then runs disclaimers and calls /unlock-station like a normal PC check-in."""
    from .arena_public import _arena_add_flag, _kiosk_visit
    cfg = load_arena_config()
    b = _booking_cfg(cfg)
    data = request.get_json(silent=True) or {}
    kid = _clean_str(data.get("kioskId") or data.get("kiosk_id") or "kiosk-1", 40)
    kcfg = _arena_kiosk_cfg(cfg, kid)
    key = "bkcode:" + _login_client_ip()
    wait = _login_lock_status(key)
    if wait:
        return jsonify({"success": False, "reason": "locked", "error": f"Too many wrong codes. Please wait {wait} seconds or see the front desk."}), 429
    code = "".join(ch for ch in str(data.get("code") or "") if ch.isdigit())
    bk = booking_db.find_by_code(code) if _BOOKING_CODE_RE.match(code) else None
    if not bk or bk["kind"] != "personal":
        left, lock = _login_register_failure(key)
        msg = "We couldn't find a booking with that code. Check your confirmation screenshot."
        if lock:
            msg = f"Too many wrong codes. Please wait {lock} seconds or see the front desk."
        return jsonify({"success": False, "reason": "not_found", "error": msg}), 404
    _login_register_success(key)
    from .arena_public import _arena_watch_entry
    _susp = arena_db.suspension_active(bk.get("email"))
    if _susp:
        from .arena_people import SUSPENDED_KIOSK_MESSAGE, SUSPENDED_WELLNESS_KIOSK_MESSAGE, WELLNESS_SUSPENDER
        _arena_add_flag("suspended", "high", bk.get("email"), bk.get("name"), kid, kcfg, "Suspended account tried to use a booking code")
        _wc = (_susp.get("suspended_by") or "") == WELLNESS_SUSPENDER
        return jsonify({"success": False, "reason": "suspended_wellness" if _wc else "suspended",
                        "error": SUSPENDED_WELLNESS_KIOSK_MESSAGE if _wc else SUSPENDED_KIOSK_MESSAGE}), 403
    _w = _arena_watch_entry(cfg, bk.get("email"))
    if _w and (_w.get("mode") or "watch") == "ban":
        _arena_add_flag("ban", "high", bk.get("email"), bk.get("name"), kid, kcfg, "Banned email tried to use a booking code")
        g = cfg.get("signin_guard") or {}
        return jsonify({"success": False, "reason": "banned",
                        "error": (g.get("ban_message") or "").strip() or "Please see the front desk to check in."}), 403

    now_ts = int(time.time())
    first = (bk.get("name") or "").split(" ")[0]
    start_lbl = _bk_time_label(bk["start_ts"])
    with _booking_lock:
        bk = booking_db.get(bk["id"])
        if bk["status"] == "no_show" or (bk["status"] == "booked" and now_ts > bk["start_ts"] + b["grace_minutes"] * 60):
            if bk["status"] == "booked":
                booking_db.update(bk["id"], status="no_show", cancel_reason="Late - arrived after the grace period",
                                  cancelled_at=datetime.now().isoformat(timespec="seconds"), cancelled_by="Kiosk")
                log_activity("arena_booking_no_show", "arena", f"{bk['name']} arrived late for {bk['machine_name']} - booking released")
            return jsonify({"success": False, "reason": "late", "name": first,
                            "error": f"You were late for your {start_lbl} booking, so it has been canceled. "
                                     "You can still pick an open station from Play on a PC."}), 409
        if bk["status"] == "cancelled":
            return jsonify({"success": False, "reason": "cancelled", "error": "This booking was canceled."}), 409
        if bk["status"] in ("checked_in", "completed"):
            return jsonify({"success": False, "reason": "used", "error": f"This code was already used to check in to {bk['machine_name']}."}), 409
        if now_ts < bk["start_ts"] - b["early_checkin_minutes"] * 60:
            opens = _bk_time_label(bk["start_ts"] - b["early_checkin_minutes"] * 60)
            day, _ = _bk_day_label(bk["start_ts"])
            return jsonify({"success": False, "reason": "early", "name": first,
                            "error": f"Your booking is {day.lower() if day in ('Today', 'Tomorrow') else 'on ' + day} at {start_lbl}. "
                                     f"Check-in opens at {opens}."}), 409
        if bk["machine_uuid"] in _arena_disabled_uuids(cfg):
            _arena_add_flag("booking", "med", bk["email"], bk["name"], kid, kcfg, f"Booked station {bk['machine_name']} is out of service")
            return jsonify({"success": False, "reason": "out_of_service",
                            "error": f"{bk['machine_name']} is out of service right now. Please see the front desk - we'll find you another station."}), 409
        booking_db.update(bk["id"], status="checked_in", checked_in_at=datetime.now().isoformat(timespec="seconds"),
                          checked_in_kiosk=kcfg.get("label") or kid)

    machine = next((p for p in _fetch_ggleap_status().get("pcs", []) if p.get("uuid") == bk["machine_uuid"]), None)
    occupied = bool(machine and machine.get("status") == "in-use")
    _pc_set_hold(bk["machine_uuid"], bk["name"], bk["email"], kid)
    _arena_set_occupant(bk["machine_uuid"], bk["name"], bk["email"], kid)
    parts = (bk["name"] or "").split(" ", 1)
    arena_db.add_signin({
        "id": uuid.uuid4().hex, "name": bk["name"], "first_name": parts[0], "last_name": parts[1] if len(parts) > 1 else "",
        "email": bk["email"], "kiosk_id": kid, "kiosk_label": kcfg.get("label"), "room": kcfg.get("room", ""),
        "accepted_rules": True, "reason": f"Booked Session — {bk['machine_name']}", "pc_session": True,
        "machine": bk["machine_name"], "machine_uuid": bk["machine_uuid"],
        "signed_in_at": datetime.now().isoformat(timespec="seconds"),
    })
    if occupied:
        _arena_add_flag("booking", "high", bk["email"], bk["name"], kid, kcfg,
                        f"Booked guest arrived but {bk['machine_name']} is in use by someone else")
    log_activity("arena_booking_checkin", "arena", f"{bk['name']} checked in for their booking on {bk['machine_name']}")
    return jsonify({"success": True, "name": first, "full_name": bk["name"], "email": bk["email"],
                    "machine_name": bk["machine_name"], "machine_uuid": bk["machine_uuid"],
                    "until": _bk_time_label(bk["end_ts"]), "occupied": occupied, "visit": _kiosk_visit(bk["email"])})


# ---------- Auto-release (runs in the arena state loop) ----------

_booking_last_purge = [0.0]

def _reconcile_bookings():
    b = _booking_cfg()
    now_ts = int(time.time())
    for bk in booking_db.due_no_shows(now_ts, b["grace_minutes"] * 60):
        booking_db.update(bk["id"], status="no_show", cancel_reason=f"No-show - not checked in within {b['grace_minutes']} min",
                          cancelled_at=datetime.now().isoformat(timespec="seconds"), cancelled_by="Auto-release")
        log_activity("arena_booking_no_show", "arena", f"{bk['name']} didn't check in - {bk['machine_name']} released")
        try:
            _arena_push_system_event({
                "id": uuid.uuid4().hex, "name": "Booking Released", "email": "", "kiosk_id": "booking",
                "kiosk_label": "Bookings", "room": bk["machine_name"], "kind": "unlock", "system_event": True,
                "reason": f"NO-SHOW · {bk['name']}", "machine": bk["machine_name"], "machine_uuid": bk["machine_uuid"],
                "signed_in_at": datetime.now().isoformat(timespec="seconds"),
            })
        except Exception:
            pass
    booking_db.complete_finished(now_ts)
    _booking_release_finished_sessions(now_ts)
    _booking_clear_for_upcoming(now_ts, b)
    if time.time() - _booking_last_purge[0] > 6 * 3600:
        _booking_last_purge[0] = time.time()
        booking_db.purge_older_than(b["retention_days"])


_booking_cleared = {}      # booking id -> when its station was restarted (once per booking)


def _booking_clear_for_upcoming(now_ts, b):
    """clear_before_minutes before a booking starts, restart its station if a walk-in is
    still logged in, so it's free and ready when the booked guest arrives. Walk-ins were
    warned about this on the kiosk when they picked the PC."""
    if not b["clear_before_minutes"]:
        return
    lead = b["clear_before_minutes"] * 60
    try:
        due = [bk for bk in booking_db.list_active_personal(now_ts, now_ts + lead + 60)
               if bk["status"] == "booked" and bk["start_ts"] - lead <= now_ts < bk["start_ts"] + b["grace_minutes"] * 60
               and bk["id"] not in _booking_cleared]
    except Exception as e:
        logger.warning(f"[BOOKING] clear lookup failed: {e}")
        return
    if not due:
        return
    status = _fetch_ggleap_status()
    if status.get("error") or not status.get("pcs"):
        return                                  # no reliable live data - don't restart blind
    state = {p.get("uuid"): p.get("state", "") for p in status.get("pcs", [])}
    for bk in due:
        uid = bk["machine_uuid"]
        if state.get(uid) not in _ARENA_SESSION_STATES:
            _booking_cleared[bk["id"]] = now_ts  # nobody on it - nothing to do
            continue
        ok, err = _ggleap_reboot_machine(uid)
        if not ok:
            logger.warning(f"[BOOKING] couldn't restart {bk['machine_name']} for {bk['name']}'s booking: {err}")
            continue                             # try again on the next pass
        _booking_cleared[bk["id"]] = now_ts
        _pc_session_ended[uid] = time.time()
        _arena_clear_occupant(uid)
        log_activity("arena_booking_cleared", "arena",
                     f"Restarted {bk['machine_name']} for {bk['name']}'s {_bk_time_label(bk['start_ts'])} booking")
        try:
            arena_db.log_staff_action("Bookings", "booking_restart", bk["machine_name"],
                                      f"Logged out walk-in {b['clear_before_minutes']} min before {bk['name']}'s booking")
            _arena_push_system_event({
                "id": uuid.uuid4().hex, "name": "Station Cleared for Booking", "email": "", "kiosk_id": "booking",
                "kiosk_label": "Bookings", "room": bk["machine_name"], "kind": "unlock", "system_event": True,
                "reason": f"BOOKING AT {_bk_time_label(bk['start_ts'])} · {bk['name']}", "machine": bk["machine_name"],
                "machine_uuid": uid, "signed_in_at": datetime.now().isoformat(timespec="seconds"),
            })
        except Exception:
            pass
    if len(_booking_cleared) > 500:
        for k in sorted(_booking_cleared, key=_booking_cleared.get)[:250]:
            _booking_cleared.pop(k, None)


def _booking_release_finished_sessions(now_ts):
    """Bookings last until close, but if the guest checked in and then logged off (station
    no longer in use and their arrival hold is over), the booking is done: end it now so
    the station can be booked again for the rest of the day."""
    from .arena_public import _as_int
    status = _fetch_ggleap_status()
    if status.get("error") or not status.get("pcs"):
        return                                  # no reliable live data - don't guess
    live = {p.get("uuid"): p.get("status") for p in status.get("pcs", [])}
    hold_s = max(1, min(120, _as_int(load_arena_config().get("pc_hold_minutes"), KIOSK_HOLD_MINUTES))) * 60
    for bk in booking_db.list_active_personal(now_ts - 86400, now_ts + 60):
        if bk["status"] != "checked_in" or not bk.get("checked_in_at"):
            continue
        try:
            since = (datetime.now() - datetime.fromisoformat(bk["checked_in_at"])).total_seconds()
        except ValueError:
            continue
        uid = bk["machine_uuid"]
        if live.get(uid) == "in-use" or _pc_hold_active(uid) or since < hold_s + 60:
            continue
        booking_db.update(bk["id"], status="completed", end_ts=now_ts,
                          duration_min=max(1, (now_ts - bk["start_ts"]) // 60))
        log_activity("arena_booking_completed", "arena", f"{bk['name']} left {bk['machine_name']} - booking finished")


# ---------- Staff (Nova > Arena Staff > Bookings) ----------

def _booking_staff_name():
    du = session.get('dashboard_user') or {}
    return du.get('display_name') or du.get('username') or session.get('user_name') or 'Staff'


def _booking_staff_view(bk):
    d = dict(bk)
    d["when"] = _bk_when(bk)
    d["start_label"] = _bk_time_label(bk["start_ts"])
    d["end_label"] = _bk_time_label(bk["end_ts"])
    d["day_label"], d["day_nice"] = _bk_day_label(bk["start_ts"])
    win = _booking_day_window(load_arena_config(), _booking_cfg(), datetime.fromtimestamp(bk["start_ts"]).date())
    d["until_close"] = bool(win and bk["end_ts"] >= win[1])
    return d


@app.route('/arena/bookings')
@login_required
@page_permission_required('page.arena_bookings')
def arena_bookings_page():
    return render_template('arena.html', active_tab='bookings')


@app.route('/api/arena/bookings')
@api_auth_required
@api_perm_required('page.arena_bookings')
def api_arena_bookings():
    """One day of bookings for the timeline grid, plus stats and conflict warnings."""
    cfg = load_arena_config()
    b = _booking_cfg(cfg)
    date = _clean_str(request.args.get("date"), 10) or datetime.now().strftime("%Y-%m-%d")
    try:
        day = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        day = datetime.now().date()
    d0 = int(datetime(day.year, day.month, day.day).timestamp())
    d1 = d0 + 86400
    win = _booking_day_window(cfg, b, day)
    entry, _ = _arena_today_entry(cfg, datetime(day.year, day.month, day.day, 12))
    status = _fetch_ggleap_status()
    live = {p.get("uuid"): p for p in status.get("pcs", [])}
    bookable = _booking_bookable_pcs(cfg, b, status)
    bookings = [_booking_staff_view(x) for x in booking_db.list_range(d0, d1, kind="personal")]
    # Make sure a machine with bookings still shows a row even if it's no longer bookable.
    known = {p["uuid"] for p in bookable}
    for bk in bookings:
        if bk["machine_uuid"] and bk["machine_uuid"] not in known:
            known.add(bk["machine_uuid"])
            bookable.append({"uuid": bk["machine_uuid"], "name": bk["machine_name"], "island": 99, "seat": 0,
                             "live": (live.get(bk["machine_uuid"]) or {}).get("status", "offline"), "not_bookable": True})
    now_ts = int(time.time())
    for bk in bookings:
        st = (live.get(bk["machine_uuid"]) or {}).get("status")
        # Booked guest is due soon but someone else is sitting at that station.
        bk["conflict"] = bool(bk["status"] == "booked" and st == "in-use"
                              and bk["start_ts"] - b["protect_before_minutes"] * 60 <= now_ts <= bk["start_ts"] + b["grace_minutes"] * 60)
    s = booking_db.stats(d0, d1, now_ts - 7 * 86400)
    kept, missed = s["kept_7d"], s["no_shows_7d"]
    s["show_rate"] = round(kept * 100 / (kept + missed)) if (kept + missed) else None
    return jsonify({
        "success": True, "date": date, "now_ts": now_ts,
        "day": {"label": _bk_day_label(d0 + 43200)[0], "nice": _bk_day_label(d0 + 43200)[1],
                "open": bool(win), "open_ts": win[0] if win else d0 + 9 * 3600, "close_ts": win[1] if win else d0 + 17 * 3600,
                "hours": f"{_bk_time_label(win[0])} – {_bk_time_label(win[1])}" if win else
                         ("Blackout date" if date in b["blackout_dates"] else ("Closed" if not entry.get("open", True) else "Closed"))},
        "machines": bookable, "bookings": bookings, "stats": s,
        "can_manage": bool(_is_full_access_user() or has_perm('arena.bookings')),
        "can_settings": bool(_is_full_access_user() or has_perm('arena.booking_settings')),
        "grace_minutes": b["grace_minutes"], "slot_minutes": b["slot_minutes"],
    })


@app.route('/api/arena/bookings/events')
@api_auth_required
@api_perm_required('page.arena_bookings')
def api_arena_booking_events():
    show = request.args.get("show", "open")
    statuses = ("pending", "approved") if show == "open" else ("pending", "approved", "declined", "cancelled")
    return jsonify({"success": True, "events": [_booking_staff_view(e) for e in booking_db.list_events(statuses)]})


@app.route('/api/arena/bookings/events/clear', methods=['POST'])
@api_auth_required
@api_perm_required('arena.bookings')
def api_arena_booking_events_clear():
    """Remove all declined and cancelled event requests in one go."""
    n = booking_db.delete_closed_events()
    arena_db.log_staff_action(_booking_staff_name(), "booking_clear_events", "", f"Cleared {n} declined/cancelled event request(s)")
    return jsonify({"success": True, "removed": n})


@app.route('/api/arena/bookings/lookup')
@api_auth_required
@api_perm_required('page.arena_bookings')
def api_arena_booking_lookup():
    """Find a booking by its code (staff helping a guest who lost their screenshot can search by name too)."""
    q = _clean_str(request.args.get("q"), 80).strip()
    digits = "".join(ch for ch in q if ch.isdigit())
    if len(digits) == 6:
        bk = booking_db.find_by_code(digits, include_code=True)
        return jsonify({"success": True, "results": [_booking_staff_view(bk)] if bk else []})
    if len(q) < 2:
        return jsonify({"success": True, "results": []})
    now_ts = int(time.time())
    ql = q.lower()
    rows = booking_db.list_range(now_ts - 7 * 86400, now_ts + 30 * 86400)
    hits = [_booking_staff_view(r) for r in rows if ql in (r.get("name") or "").lower() or ql in (r.get("email") or "").lower()]
    return jsonify({"success": True, "results": hits[:25]})


@app.route('/api/arena/bookings', methods=['POST'])
@api_auth_required
@api_perm_required('arena.bookings')
def api_arena_booking_staff_create():
    """Staff books a station for someone (phone call, walk-up). Skips the horizon and
    lead-time limits but still respects open hours and other bookings."""
    from .arena_public import _as_int
    cfg = load_arena_config()
    b = _booking_cfg(cfg)
    data = request.get_json(silent=True) or {}
    person, err = _booking_validate_person(b, data, need_phone=False)
    if err:
        return jsonify({"success": False, "error": err}), 400
    if arena_db.suspension_active(person["email"]):
        return jsonify({"success": False, "error": "This person's arena access is suspended. An admin has to lift the suspension (Students, open their profile) first."}), 409
    uid = _clean_str(data.get("station"), 60)
    start_ts = _as_int(data.get("start_ts"), 0)
    pc = next((p for p in _booking_bookable_pcs(cfg, dict(b, machines=None)) if p["uuid"] == uid), None)
    if not pc:
        return jsonify({"success": False, "error": "Unknown station."}), 404
    with _booking_lock:
        err, end_ts = _booking_check_slot(cfg, b, uid, start_ts, int(time.time()), staff=True)
        if err:
            return jsonify({"success": False, "error": err}), 409
        bk, _code = booking_db.create({
            "kind": "personal", "status": "booked", "machine_uuid": uid, "machine_name": pc["name"],
            "start_ts": start_ts, "end_ts": end_ts, "duration_min": (end_ts - start_ts) // 60,
            "source": "staff", **person,
        })
    if _clean_str(data.get("note"), 300):
        bk = booking_db.update(bk["id"], staff_note=_clean_str(data.get("note"), 300))
    arena_db.log_staff_action(_booking_staff_name(), "booking_create", person["name"], f"{pc['name']} {_bk_when(bk)}")
    if data.get("send_email", True) is not False:
        _email_booking("confirmed", booking_db.get(bk["id"], include_code=True) or bk, code=_code, staff_made=True)
    return jsonify({"success": True, "booking": _booking_staff_view(bk)})


@app.route('/api/arena/bookings/<bid>/action', methods=['POST'])
@api_auth_required
@api_perm_required('arena.bookings')
def api_arena_booking_action(bid):
    from .arena_public import _as_int
    cfg = load_arena_config()
    b = _booking_cfg(cfg)
    data = request.get_json(silent=True) or {}
    action = _clean_str(data.get("action"), 20)
    bk = booking_db.get(bid, include_code=True)
    if not bk:
        return jsonify({"success": False, "error": "Booking not found."}), 404
    staff = _booking_staff_name()
    now_iso = datetime.now().isoformat(timespec="seconds")
    if action in ("checkin", "approve", "restore") and arena_db.suspension_active(bk.get("email")):
        return jsonify({"success": False, "error": "This person's arena access is suspended. An admin has to lift the "
                                                   "suspension (Students, open their profile) first."}), 409
    if action == "cancel":
        if bk["status"] not in ("booked", "checked_in", "pending", "approved"):
            return jsonify({"success": False, "error": "This booking is already closed."}), 409
        bk = booking_db.update(bid, status="cancelled", cancelled_at=now_iso, cancelled_by=staff,
                               cancel_reason=_clean_str(data.get("reason"), 200) or "Cancelled by staff")
    elif action == "no_show":
        if bk["status"] != "booked":
            return jsonify({"success": False, "error": "Only upcoming bookings can be marked as no-show."}), 409
        bk = booking_db.update(bid, status="no_show", cancelled_at=now_iso, cancelled_by=staff, cancel_reason="Marked no-show by staff")
    elif action == "checkin":
        if bk["status"] != "booked":
            return jsonify({"success": False, "error": "Only upcoming bookings can be checked in."}), 409
        bk = booking_db.update(bid, status="checked_in", checked_in_at=now_iso, checked_in_kiosk=f"Staff ({staff})")
        _pc_set_hold(bk["machine_uuid"], bk["name"], bk["email"], "staff")
        _arena_set_occupant(bk["machine_uuid"], bk["name"], bk["email"], "staff")
        if cfg.get("pc_lock_enabled", False) and data.get("unlock", True):
            _pc_we_locked.discard(bk["machine_uuid"])
            _pc_kiosk_unlocked.add(bk["machine_uuid"])
            threading.Thread(target=_ggleap_set_screen_lock, args=(bk["machine_uuid"], False), daemon=True).start()
    elif action == "edit":
        person, err = _booking_validate_person(b, data, need_phone=False)
        if err:
            return jsonify({"success": False, "error": err}), 400
        bk = booking_db.update(bid, name=person["name"], email=person["email"], phone=person["phone"])
    elif action == "move":
        uid = _clean_str(data.get("station"), 60) or bk["machine_uuid"]
        start_ts = _as_int(data.get("start_ts"), bk["start_ts"])
        pc = next((p for p in _booking_bookable_pcs(cfg, dict(b, machines=None)) if p["uuid"] == uid), None)
        if not pc or bk["status"] != "booked":
            return jsonify({"success": False, "error": "Only upcoming bookings can be moved, to a guest station."}), 409
        with _booking_lock:
            err, end_ts = _booking_check_slot(cfg, b, uid, start_ts, int(time.time()), exclude_id=bid, staff=True)
            if err:
                return jsonify({"success": False, "error": err}), 409
            bk = booking_db.update(bid, machine_uuid=uid, machine_name=pc["name"], start_ts=start_ts,
                                   end_ts=end_ts, duration_min=(end_ts - start_ts) // 60)
    elif action == "restore":
        if bk["status"] not in ("cancelled", "no_show") or bk["kind"] != "personal":
            return jsonify({"success": False, "error": "Only cancelled or no-show bookings can be restored."}), 409
        if bk["end_ts"] <= int(time.time()):
            return jsonify({"success": False, "error": "That booking time is already over."}), 409
        err, end_ts = _booking_check_slot(cfg, b, bk["machine_uuid"], bk["start_ts"], int(time.time()), exclude_id=bid, staff=True)
        if err:
            return jsonify({"success": False, "error": "Someone else has booked that station for that time since."}), 409
        bk = booking_db.update(bid, status="booked", cancelled_at="", cancelled_by="", cancel_reason="",
                               end_ts=end_ts, duration_min=(end_ts - bk["start_ts"]) // 60)
    elif action in ("approve", "decline"):
        if bk["kind"] != "event" or bk["status"] not in ("pending", "approved", "declined"):
            return jsonify({"success": False, "error": "Only event requests can be approved or declined."}), 409
        bk = booking_db.update(bid, status="approved" if action == "approve" else "declined",
                               cancel_reason=_clean_str(data.get("reason"), 200) if action == "decline" else "",
                               cancelled_by=staff, cancelled_at=now_iso)
    elif action == "note":
        bk = booking_db.update(bid, staff_note=_clean_str(data.get("note"), 500))
    elif action == "delete":
        if bk["status"] not in booking_db.CLOSED_STATUSES:
            return jsonify({"success": False, "error": "Cancel or decline it first. Only closed bookings can be removed."}), 409
        booking_db.delete(bid)
        arena_db.log_staff_action(staff, "booking_delete", bk.get("name") or "",
                                  f"Removed {bk['status']} {bk['kind']} {(bk.get('details') or {}).get('event_name') or bk.get('machine_name') or ''}")
        return jsonify({"success": True, "deleted": True})
    else:
        return jsonify({"success": False, "error": "Unknown action."}), 400
    arena_db.log_staff_action(staff, f"booking_{action}", bk.get("name") or "", f"{bk.get('machine_name') or 'event'} {_bk_when(bk)}")
    if action in ("approve", "decline"):
        _email_booking("event_decided", booking_db.get(bid, include_code=True) or bk, approved=(action == "approve"),
                       reason=_clean_str(data.get("reason"), 200))
    elif action == "cancel":
        _email_booking("cancelled", booking_db.get(bid, include_code=True) or bk, by_staff=True, reason=_clean_str(data.get("reason"), 200))
    return jsonify({"success": True, "booking": _booking_staff_view(bk)})


@app.route('/api/arena/bookings/history')
@api_auth_required
@api_perm_required('page.arena_bookings')
def api_arena_booking_history():
    email = _clean_str(request.args.get("email"), 120)
    return jsonify({"success": True, "history": [_booking_staff_view(x) for x in booking_db.history_for_email(email)]})


@app.route('/api/arena/bookings/export.csv')
@login_required
@page_permission_required('page.arena_bookings')
def api_arena_bookings_export():
    try:
        d0 = datetime.strptime(_clean_str(request.args.get("from"), 10), "%Y-%m-%d")
        d1 = datetime.strptime(_clean_str(request.args.get("to"), 10), "%Y-%m-%d") + timedelta(days=1)
    except ValueError:
        d1 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        d0 = d1 - timedelta(days=30)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Type", "Status", "Station", "Date", "Start", "End", "Minutes", "Name", "Email", "Phone",
                "Group size", "Event", "Source", "Checked in", "Cancelled by", "Reason"])
    for r in booking_db.list_range(int(d0.timestamp()), int(d1.timestamp())):
        w.writerow([r["kind"], r["status"], r["machine_name"], datetime.fromtimestamp(r["start_ts"]).strftime("%Y-%m-%d"),
                    _bk_time_label(r["start_ts"]), _bk_time_label(r["end_ts"]), r["duration_min"], r["name"], r["email"],
                    r["phone"], r["group_size"], (r.get("details") or {}).get("event_name", ""), r["source"],
                    r["checked_in_at"], r["cancelled_by"], r["cancel_reason"]])
    log_activity("arena_bookings_export", "arena", f"Exported bookings {d0:%Y-%m-%d} to {(d1 - timedelta(days=1)):%Y-%m-%d}")
    resp = make_response(buf.getvalue())
    resp.headers["Content-Type"] = "text/csv"
    resp.headers["Content-Disposition"] = f"attachment; filename=arena-bookings-{d0:%Y%m%d}-{(d1 - timedelta(days=1)):%Y%m%d}.csv"
    return resp


@app.route('/api/arena/bookings/settings', methods=['GET', 'PUT'])
@api_auth_required
@api_perm_required('page.arena_bookings')
def api_arena_booking_settings():
    from .signage import SIGNAGE_PUBLIC_URL
    from .arena_public import _as_int
    cfg = load_arena_config()
    if request.method == 'GET':
        b = _booking_cfg(cfg)
        allpcs = _booking_bookable_pcs(cfg, dict(b, machines=None))
        return jsonify({"success": True, "settings": b, "all_machines": allpcs,
                        "public_url": SIGNAGE_PUBLIC_URL + "/booking"})
    if not (_is_full_access_user() or has_perm('arena.booking_settings')):
        return jsonify({"success": False, "error": "Changing booking settings needs the Booking Settings permission."}), 403
    data = request.get_json(silent=True) or {}
    cur = copy.deepcopy(cfg.get("booking") or {})
    for k in ("enabled", "require_phone", "events_enabled"):
        if k in data:
            cur[k] = bool(data[k])
    cur.pop("max_ahead_hours", None)
    for k in ("max_ahead_days", "grace_minutes", "early_checkin_minutes", "protect_before_minutes", "clear_before_minutes", "slot_minutes",
              "min_session_minutes", "min_lead_minutes", "max_active_per_email", "no_show_limit",
              "no_show_window_days", "retention_days"):
        if k in data:
            cur[k] = _as_int(data[k], BOOKING_DEFAULTS[k])
    cur.pop("durations", None)
    cur.pop("default_duration", None)
    if "email_domains" in data and isinstance(data["email_domains"], list):
        cur["email_domains"] = [_clean_str(d, 40).lower().lstrip("@") for d in data["email_domains"] if _clean_str(d, 40)][:6]
    if "blackout_dates" in data and isinstance(data["blackout_dates"], list):
        cur["blackout_dates"] = [d for d in data["blackout_dates"] if isinstance(d, str) and _DATE_RE.match(d)][:120]
    if "machines" in data:
        m = data["machines"]
        cur["machines"] = None if m is None else [_clean_str(x, 60) for x in m if isinstance(x, str)][:200]
    for k, n in (("title", 80), ("subtitle", 200), ("notice", 300), ("confirm_note", 300)):
        if k in data:
            cur[k] = _clean_str(data[k], n)
    cfg["booking"] = cur
    save_arena_config(cfg)
    arena_db.log_staff_action(_booking_staff_name(), "booking_settings", "", "Updated booking settings")
    return jsonify({"success": True, "settings": _booking_cfg(cfg)})
