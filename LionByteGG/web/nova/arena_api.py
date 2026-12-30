"""Arena Staff API: live feed, PCs, kiosks, stats and controls.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta
from flask import jsonify, request, Response, session
import csv
import io
import os
import re
import time
import uuid

import arena_db
import booking_db

from .core import (
    api_auth_required, api_perm_required, app, has_perm, _is_full_access_user, log_activity, logger,
)
from .ggleap import _arena_system_events, _pc_snapshot
from .arena_kiosk import (
    _arena_build_day_hours, _arena_hours_label, _arena_is_open_now, _arena_kiosk_cfg, _arena_kiosk_list,
    _arena_kiosk_online, _arena_live_cutoff, _arena_live_records, ARENA_LOG_RETENTION_DAYS,
    _arena_mark_returning, _arena_parse_dt, _arena_prune_signins, _clean_str, DEFAULT_ARENA_CONFIG,
    _fmt_hhmm, load_arena_config, load_arena_signins, load_arena_state, save_arena_config,
    save_arena_signins, _valid_hex_color,
)
from .bookings import _bk_time_label
from .arena_pages import _arena_normalize_kid
from .kiosk_power import clean_power_off, kiosk_power_public
from .kiosk_scanner import scanner_public
from .signage import _clean_signage_cfg


# -- Arena API — staff endpoints -------------------------------------------

@app.route('/api/arena/stats')
@api_auth_required
def api_arena_stats():
    cfg = load_arena_config()
    records = load_arena_signins()
    records, pruned = _arena_prune_signins(records)
    if pruned:
        save_arena_signins(records)
    today_recs = _arena_live_records(records, cfg)
    # Current calendar week to date (weeks start Sunday), not a rolling 7 days.
    _now = datetime.now()
    _week_start = (_now - timedelta(days=(_now.weekday() + 1) % 7)).replace(hour=0, minute=0, second=0, microsecond=0)
    week_count = sum(1 for r in records
                     if (_arena_parse_dt(r.get("signed_in_at", "")) or datetime.min) >= _week_start)
    state = load_arena_state()
    kiosks = []
    for kid in cfg.get("kiosks", {}):
        kcfg = _arena_kiosk_cfg(cfg, kid)
        online, last_seen = _arena_kiosk_online(state, kid)
        kiosks.append({
            "id": kid, "label": kcfg.get("label"), "room": kcfg.get("room"),
            "enabled": kcfg.get("enabled", True), "bypass": kcfg.get("bypass", False),
            "open": _arena_is_open_now(cfg, kcfg),
            "online": online, "last_seen": last_seen,
            "locked": bool((state.get(kid) or {}).get("locked")),
            "power": kiosk_power_public(cfg, kid),
            "scanner": scanner_public(cfg, kid),
        })
    return jsonify({
        "success": True,
        "today_count": len(today_recs),
        "week_count": week_count,
        "total_count": len(records),
        "arena_open": _arena_is_open_now(cfg),
        "hours_label": _arena_hours_label(cfg),
        "kiosks": kiosks,
    })


@app.route('/api/arena/active')
@api_auth_required
def api_arena_active():
    """Today's arena entries (live feed) — resets automatically at local midnight."""
    cfg = load_arena_config()
    records = load_arena_signins()
    records, pruned = _arena_prune_signins(records)
    if pruned:
        save_arena_signins(records)
    today = _arena_live_records(records, cfg)
    today.sort(key=lambda r: r.get("signed_in_at", ""), reverse=True)
    _arena_mark_returning(today, records)
    # Standing badge (warned / on hold) for the people on the feed: one lookup for all of them.
    try:
        hmap = {id(r): arena_db._email_hash((r.get("email") or "").strip().lower()) for r in today if r.get("email")}
        st = arena_db.standing_for(list(hmap.values()))
        for r in today:
            h = hmap.get(id(r))
            if h and st.get(h, {}).get("level") in ("warned", "hold"):
                r["standing"] = st[h]
    except Exception as e:
        logger.warning(f"[STANDING] live feed lookup failed: {e}")
    # Merge transient system events (admin unlocks) newer than the last live clear.
    cutoff = _arena_live_cutoff(cfg)
    sys_events = [e for e in _arena_system_events
                  if (_arena_parse_dt(e.get("signed_in_at", "")) or datetime.min) >= cutoff]
    if sys_events:
        merged = today + sys_events
        merged.sort(key=lambda r: r.get("signed_in_at", ""), reverse=True)
        today = merged
    return jsonify({"success": True, "active": today})


@app.route('/api/arena/active/clear', methods=['POST'])
@api_perm_required('page.arena_live')
def api_arena_active_clear():
    """Clear the live feed (resets the visible board for a fresh session).
    Non-destructive: entries remain in the Sign-in Logs / history."""
    cfg = load_arena_config()
    cfg["live_cleared_at"] = datetime.now().isoformat(timespec="seconds")
    save_arena_config(cfg)
    return jsonify({"success": True, "cleared_at": cfg["live_cleared_at"]})


@app.route('/api/arena/live/overview')
@api_perm_required('page.arena_live')
def api_arena_live_overview():
    """Extras for the Live Feed: arrivals per hour (today vs a typical day), who is
    still on a PC right now, PC occupancy and bookings starting soon.
    Reads the shared GGLeap cache only (no extra GGLeap calls)."""
    cfg = load_arena_config()
    records = load_arena_signins()
    now = datetime.now()
    today0 = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Arrivals by hour: today, and the average of the same weekday over the last 4 weeks.
    today_h = [0] * 24
    typ_h = [0] * 24
    past_days = [(today0 - timedelta(days=7 * k)).date() for k in range(1, 5)]
    past_set = set(past_days)
    for r in records:
        t = _arena_parse_dt(r.get("signed_in_at", ""))
        if t is None:
            continue
        if t.tzinfo is not None:
            t = t.astimezone().replace(tzinfo=None)
        if t >= today0:
            today_h[t.hour] += 1
        elif t.date() in past_set:
            typ_h[t.hour] += 1
    typ_h = [round(v / 4, 1) for v in typ_h]
    so_far_today = sum(today_h[:now.hour + 1])
    # Usual arrivals up to this exact minute (only part of the current hour counts).
    so_far_typ = sum(typ_h[:now.hour]) + typ_h[now.hour] * (now.minute / 60)

    # Who is on a station right now (keyed by email) + occupancy counts.
    pcs, on_pc = None, {}
    try:
        snap = _pc_snapshot()
        c = snap.get("counts") or {}
        pcs = {"in_use": c.get("in_use", 0), "available": c.get("available", 0), "reserved": c.get("reserved", 0),
               "offline": c.get("offline", 0), "total": c.get("total", 0), "stale": bool(snap.get("stale")),
               "error": bool(snap.get("error"))}
        for m in snap.get("machines", []):
            em = (m.get("email") or "").strip().lower()
            if em and m.get("seat_status") in ("active", "reserved"):
                on_pc[em] = {"machine": m.get("machine"), "status": m.get("seat_status"),
                             "secs": m.get("session_secs"), "hold_left_s": m.get("hold_left_s")}
    except Exception:
        pcs = None

    # Bookings starting in the next 2 hours (only for staff who can see bookings).
    upcoming = None
    if _is_full_access_user() or has_perm('page.arena_bookings'):
        upcoming = []
        try:
            now_ts = int(time.time())
            for bk in booking_db.list_range(now_ts - 30 * 60, now_ts + 2 * 3600, kind="personal", include_code=False):
                if bk.get("status") not in ("booked", "checked_in"):
                    continue
                if bk["start_ts"] < now_ts - 30 * 60 or bk["start_ts"] > now_ts + 2 * 3600:
                    continue
                upcoming.append({"name": bk.get("name") or "Guest", "machine": bk.get("machine_name") or "",
                                 "start_label": _bk_time_label(bk["start_ts"]), "status": bk["status"],
                                 "mins": int((bk["start_ts"] - now_ts) // 60)})
            upcoming.sort(key=lambda x: x["mins"])
            upcoming = upcoming[:6]
        except Exception:
            upcoming = []

    resp = jsonify({
        "success": True, "hour": now.hour,
        "hourly": {"today": today_h, "typical": typ_h, "so_far": so_far_today, "typical_so_far": round(so_far_typ, 1)},
        "pcs": pcs, "on_pc": on_pc, "upcoming": upcoming,
        "arena_open": _arena_is_open_now(cfg), "hours_label": _arena_hours_label(cfg),
    })
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _entry_type(r):
    """guest / varsity / jv / staff - JV is varsity-kind with a 'JV' reason."""
    k = _entry_kind(r)
    if k == "varsity" and re.match(r"^\s*JV\b", r.get("reason") or ""):
        return "jv"
    return k


def _arena_filter_logs(records, args):
    """Filter entry records by search text (every word must match somewhere), kiosk,
    date range, check-in type and station."""
    query = _clean_str(args.get('q', ''), 80).lower()
    words = query.split()
    kiosk = _clean_str(args.get('kiosk', ''), 40)
    dfrom = _clean_str(args.get('from', ''), 10)      # YYYY-MM-DD
    dto = _clean_str(args.get('to', ''), 10)
    etype = _clean_str(args.get('type', ''), 10).lower()
    machine = _clean_str(args.get('machine', ''), 40).lower()
    out = []
    for r in records:
        if words:
            hay = " ".join(str(r.get(k) or "") for k in ("name", "email", "kiosk_label", "room", "machine", "reason", "checked_in_by")).lower()
            if not all(w in hay for w in words):
                continue
        if kiosk and r.get("kiosk_id") != kiosk:
            continue
        if etype and _entry_type(r) != etype and not (etype == "varsity" and _entry_type(r) == "jv"):
            continue
        if machine and (_rec_machine(r) or "").lower() != machine:
            continue
        day = (r.get("signed_in_at", "") or "")[:10]
        if dfrom and day and day < dfrom:
            continue
        if dto and day and day > dto:
            continue
        out.append(r)
    return out


@app.route('/api/arena/logs')
@api_auth_required
def api_arena_logs():
    """Filtered arena entry history with a summary, newest first."""
    records = load_arena_signins()
    records, pruned = _arena_prune_signins(records)
    if pruned:
        save_arena_signins(records)
    filtered = _arena_filter_logs(records, request.args)
    unique = len({(r.get('email') or r.get('name', '')).lower() for r in filtered})
    logs = list(reversed(filtered))[:2000]
    _arena_mark_returning(logs, records)
    return jsonify({
        "success": True,
        "logs": logs,
        "summary": {"total": len(filtered), "unique": unique, "all_time": len(records),
                    "scans": sum(1 for r in filtered if r.get("method") == "scan"),
                    "retention_days": ARENA_LOG_RETENTION_DAYS},
    })


@app.route('/api/arena/entries')
@api_auth_required
def api_arena_entries():
    """Every sign-in matching the Activity filters, paged (size=all returns everything)."""
    from .arena_public import _as_int
    records = load_arena_signins()
    filtered = _arena_filter_logs(records, request.args)
    sort = request.args.get("sort", "new")
    if sort == "old":
        filtered = sorted(filtered, key=lambda r: r.get("signed_in_at", ""))
    elif sort == "name":
        filtered = sorted(filtered, key=lambda r: ((r.get("name") or "").lower(), r.get("signed_in_at", "")))
    elif sort == "station":
        filtered = sorted(filtered, key=lambda r: ((_rec_machine(r) or "~").lower(), r.get("signed_in_at", "")))
    else:
        filtered = sorted(filtered, key=lambda r: r.get("signed_in_at", ""), reverse=True)
    total = len(filtered)
    size_arg = request.args.get("size", "100")
    size = (total or 1) if size_arg == "all" else max(10, min(1000, _as_int(size_arg, 100)))
    pages = max(1, -(-total // size))
    page = max(1, min(pages, _as_int(request.args.get("page"), 1)))
    rows = [dict(r) for r in filtered[(page - 1) * size: page * size]]
    _arena_mark_returning(rows, records)
    for r in rows:
        r["type"] = _entry_type(r)
        r["station"] = _rec_machine(r)
    unique = len({(r.get('email') or r.get('name', '')).strip().lower() for r in filtered})
    resp = jsonify({"success": True, "rows": rows, "total": total, "unique": unique, "all_time": len(records),
                    "page": page, "pages": pages, "size": size})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/arena/logs/export')
@api_auth_required
def api_arena_logs_export():
    """Download filtered arena entry history as CSV."""
    records = load_arena_signins()
    filtered = list(reversed(_arena_filter_logs(records, request.args)))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Time", "Weekday", "Name", "First", "Last", "Email", "Type", "Station", "Kiosk", "Room",
                     "Reason", "Checked In By", "Accepted Rules", "Returning"])
    _arena_mark_returning(filtered, records)
    for r in filtered:
        dt = _arena_parse_dt(r.get("signed_in_at", ""))
        writer.writerow([
            dt.strftime("%Y-%m-%d") if dt else "", dt.strftime("%I:%M %p").lstrip("0") if dt else "", dt.strftime("%A") if dt else "",
            r.get("name", ""), r.get("first_name", ""), r.get("last_name", ""), r.get("email", ""),
            {"jv": "JV"}.get(_entry_type(r), _entry_type(r).title()), _rec_machine(r),
            r.get("kiosk_label", ""), r.get("room", ""),
            r.get("reason", ""), r.get("checked_in_by", ""),
            "Yes" if r.get("accepted_rules") else "No", "Yes" if r.get("returning") else "No",
        ])
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    # BOM so Excel opens names with accents correctly.
    return Response("\ufeff" + output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=arena_entries_{stamp}.csv"})


def _entry_kind(r):
    """Classify a sign-in as guest / varsity / staff for reporting."""
    k = (r.get("kind") or "").lower()
    if k in ("guest", "varsity", "staff"):
        return k
    reason = (r.get("reason") or "").lower()
    if "varsity" in reason:
        return "varsity"
    if r.get("manual") or r.get("checked_in_by"):
        return "staff"
    return "guest"


def _rec_machine(r):
    """The station a sign-in used. Prefers the explicit machine field, else falls
    back to the room when it looks like a station name (older records stored the
    station in `room`)."""
    m = (r.get("machine") or "").strip()
    if m:
        return m
    room = (r.get("room") or "").strip()
    if re.match(r"(Island\s+\d+\s+S\d+|Stage\s+S\d+)$", room, re.IGNORECASE):
        return room
    return ""


def _arena_apply_adjustments(data, adj):
    """Adds check-ins that were counted but never recorded in Nova ({day: n}) to the
    totals and the daily chart. Nothing about people, stations or hours changes."""
    if not adj:
        data["totals"]["uncounted"] = 0
        return data
    rows = {d["date"]: d for d in data["by_day"]}
    for day, n in adj.items():
        r = rows.setdefault(day, {"date": day, "count": 0, "guest": 0, "varsity": 0, "staff": 0})
        r["count"] += n
        r["uncounted"] = r.get("uncounted", 0) + n
    days = sorted(rows)
    d0 = datetime.strptime(days[0], "%Y-%m-%d").date()
    d1 = datetime.strptime(days[-1], "%Y-%m-%d").date()
    by_day, cur = [], d0
    while cur <= d1:
        k = cur.strftime("%Y-%m-%d")
        by_day.append(rows.get(k) or {"date": k, "count": 0, "guest": 0, "varsity": 0, "staff": 0})
        cur += timedelta(days=1)
    t = data["totals"]
    extra = sum(adj.values())
    t["total"] += extra
    t["uncounted"] = extra
    t["active_days"] = sum(1 for d in by_day if d["count"] > 0)
    t["avg_per_day"] = round(t["total"] / t["active_days"], 1) if t["active_days"] else 0
    t["busiest_day"] = max(by_day, key=lambda x: x["count"]) if by_day else {"date": None, "count": 0}
    data["by_day"] = by_day
    data["top_days"] = sorted([d for d in by_day if d["count"]], key=lambda x: -x["count"])[:5]
    return data


def _arena_build_analytics(records):
    """Aggregate entry records into chart-ready buckets plus headline stats."""
    from collections import Counter
    day_counts, hour_counts, weekday_counts, kiosk_counts = Counter(), Counter(), Counter(), Counter()
    type_counts = Counter()
    day_type = {}                                          # "YYYY-MM-DD" -> Counter(guest/varsity/staff)
    heat = [[0] * 24 for _ in range(7)]
    visitors = {}
    machines = {}
    emails = set()
    accepted = 0
    for r in records:
        dt = _arena_parse_dt(r.get("signed_in_at", ""))
        if not dt:
            continue
        si = r.get("signed_in_at", "")
        kind = _entry_kind(r)
        type_counts[kind] += 1
        day_counts[dt.strftime("%Y-%m-%d")] += 1
        day_type.setdefault(dt.strftime("%Y-%m-%d"), Counter())[kind] += 1
        hour_counts[dt.hour] += 1
        wd = (dt.weekday() + 1) % 7                       # -> JS weekday (0=Sun)
        weekday_counts[wd] += 1
        heat[wd][dt.hour] += 1
        kiosk_counts[r.get("kiosk_label") or r.get("kiosk_id") or "Unknown"] += 1
        key = (r.get("email") or r.get("name", "")).strip().lower()
        emails.add(key)
        v = visitors.setdefault(key, {"name": r.get("name", ""), "email": r.get("email", ""),
                                      "count": 0, "first": "", "last": "",
                                      "guest": 0, "varsity": 0, "staff": 0, "machines": Counter()})
        v["count"] += 1
        v[kind] += 1
        if not v["name"] and r.get("name"):
            v["name"] = r.get("name")
        if si > v["last"]:
            v["last"] = si
        if si and (not v["first"] or si < v["first"]):
            v["first"] = si
        mn = _rec_machine(r)
        if mn:
            v["machines"][mn] += 1
            mc = machines.setdefault(mn, {"machine": mn, "count": 0, "users": set(),
                                          "guest": 0, "varsity": 0, "staff": 0, "last": ""})
            mc["count"] += 1
            mc[kind] += 1
            if key:
                mc["users"].add(key)
            if si > mc["last"]:
                mc["last"] = si
        if r.get("accepted_rules"):
            accepted += 1

    by_day = []
    if day_counts:
        d0 = datetime.strptime(min(day_counts), "%Y-%m-%d").date()
        d1 = datetime.strptime(max(day_counts), "%Y-%m-%d").date()
        cur = d0
        while cur <= d1:
            k = cur.strftime("%Y-%m-%d")
            dtc = day_type.get(k, {})
            by_day.append({"date": k, "count": day_counts.get(k, 0), "guest": dtc.get("guest", 0),
                           "varsity": dtc.get("varsity", 0), "staff": dtc.get("staff", 0)})
            cur += timedelta(days=1)

    by_hour = [{"hour": h, "count": hour_counts.get(h, 0)} for h in range(24)]
    wk = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    by_weekday = [{"day": wk[i], "count": weekday_counts.get(i, 0)} for i in range(7)]
    by_kiosk = [{"label": k, "count": v} for k, v in sorted(kiosk_counts.items(), key=lambda x: -x[1])]

    def _mkey(name):
        m = re.match(r"Island (\d+) S(\d+)", name, re.IGNORECASE)
        if m:
            return (0, int(m.group(1)), int(m.group(2)))
        m = re.match(r"Stage S(\d+)", name, re.IGNORECASE)
        if m:
            return (1, 0, int(m.group(1)))
        return (2, 999, 999)
    by_machine = [{"machine": mc["machine"], "count": mc["count"], "unique": len(mc["users"]),
                   "guest": mc["guest"], "varsity": mc["varsity"], "staff": mc["staff"], "last": mc["last"]}
                  for mc in sorted(machines.values(), key=lambda x: _mkey(x["machine"]))]
    by_type = {"guest": type_counts.get("guest", 0), "varsity": type_counts.get("varsity", 0),
               "staff": type_counts.get("staff", 0)}

    total = sum(day_counts.values())
    busiest_day = max(by_day, key=lambda x: x["count"]) if by_day else {"date": None, "count": 0}
    peak_hour = max(by_hour, key=lambda x: x["count"]) if total else {"hour": None, "count": 0}
    active_days = sum(1 for d in by_day if d["count"] > 0)

    peak_slot = {"day": None, "hour": None, "count": 0}
    hmax = 0
    for d in range(7):
        for h in range(24):
            c = heat[d][h]
            if c > peak_slot["count"]:
                peak_slot = {"day": wk[d], "hour": h, "count": c}
            if c > hmax:
                hmax = c
    bwd = max(range(7), key=lambda i: weekday_counts.get(i, 0)) if weekday_counts else None
    busiest_weekday = {"day": wk[bwd], "count": weekday_counts.get(bwd, 0)} if bwd is not None else {"day": None, "count": 0}

    def _vis_out(v, n=60):
        top = sorted(visitors.values(), key=lambda x: -x["count"])[:n]
        out = []
        for x in top:
            fav = x["machines"].most_common(1)[0][0] if x["machines"] else ""
            out.append({"name": x["name"], "email": x["email"], "count": x["count"],
                        "first": x["first"], "last": x["last"], "guest": x["guest"],
                        "varsity": x["varsity"], "staff": x["staff"], "favorite": fav})
        return out
    students = _vis_out(visitors, 60)
    top_visitors = students[:8]

    return {
        "totals": {
            "total": total,
            "unique": len(emails),
            "active_days": active_days,
            "avg_per_day": round(total / active_days, 1) if active_days else 0,
            "busiest_day": busiest_day,
            "peak_hour": peak_hour,
            "peak_slot": peak_slot,
            "busiest_weekday": busiest_weekday,
            "accept_rate": round(accepted / total * 100) if total else 0,
            "per_person": round(total / len(emails), 1) if emails else 0,
            "repeat_rate": round(sum(1 for v in visitors.values() if v["count"] > 1) / len(visitors) * 100) if visitors else 0,
            "stations_used": len(machines),
        },
        "top_days": sorted([d for d in by_day if d["count"]], key=lambda x: -x["count"])[:5],
        "by_day": by_day,
        "by_hour": by_hour,
        "by_weekday": by_weekday,
        "by_kiosk": by_kiosk,
        "by_machine": by_machine,
        "by_type": by_type,
        "students": students,
        "heatmap": heat,
        "heatmap_max": hmax,
        "top_visitors": top_visitors,
    }


def arena_new_returning(records, filtered, kiosk=""):
    """New vs returning visitors. Returning = they've been here on an earlier day than their
    latest visit in this range (an earlier day inside the range counts too), so it stays
    meaningful even when the range covers all kept history. Also used by the weekly report."""
    vkey = lambda r: (r.get("email") or r.get("name", "")).strip().lower()
    first_ever = {}
    for r in records:
        if kiosk and r.get("kiosk_id") != kiosk:
            continue
        k, day = vkey(r), (r.get("signed_in_at", "") or "")[:10]
        if k and day and (k not in first_ever or day < first_ever[k]):
            first_ever[k] = day
    last_in_range = {}
    for r in filtered:
        k, day = vkey(r), (r.get("signed_in_at", "") or "")[:10]
        if k and day and day > last_in_range.get(k, ""):
            last_in_range[k] = day
    ret_c = sum(1 for k, d in last_in_range.items() if first_ever.get(k, d) < d)
    return {"new": len(last_in_range) - ret_c, "returning": ret_c}


@app.route('/api/arena/analytics')
@api_auth_required
def api_arena_analytics():
    """Aggregated sign-in analytics for the Activity tab (respects log filters)."""
    records = load_arena_signins()
    records, pruned = _arena_prune_signins(records)
    if pruned:
        save_arena_signins(records)
    filtered = _arena_filter_logs(records, request.args)
    cfg = load_arena_config()
    kiosks = [{"id": kid, "label": _arena_kiosk_cfg(cfg, kid).get("label") or kid}
              for kid in cfg.get("kiosks", {})]
    data = _arena_build_analytics(filtered)
    # Uncounted check-ins have no person, kiosk, station or type, so they only count when none of those filters are on.
    plain = not any(_clean_str(request.args.get(k, ''), 80) for k in ('q', 'kiosk', 'type', 'machine'))
    adj_all = arena_db.signin_adjustments() if plain else {}
    _arena_apply_adjustments(data, {d: n for d, n in adj_all.items()
                                    if (not request.args.get('from') or d >= request.args.get('from'))
                                    and (not request.args.get('to') or d <= request.args.get('to'))})
    data["all_time_total"] = len(records) + sum(adj_all.values()) if plain else None
    data["stations"] = sorted({m for m in (_rec_machine(r) for r in records) if m},
                              key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", n.lower())])

    dfrom = _clean_str(request.args.get('from', ''), 10)
    dto = _clean_str(request.args.get('to', ''), 10)
    kiosk = _clean_str(request.args.get('kiosk', ''), 40)

    # Trend vs the immediately-preceding period of equal length.
    trend = None
    if dfrom and dto:
        try:
            f = datetime.strptime(dfrom, "%Y-%m-%d").date()
            t = datetime.strptime(dto, "%Y-%m-%d").date()
            length = (t - f).days + 1
            pf, pt = f - timedelta(days=length), f - timedelta(days=1)
            prev = _arena_filter_logs(records, {"from": pf.isoformat(), "to": pt.isoformat(), "kiosk": kiosk})
            pv, cur = len(prev), data["totals"]["total"]
            if plain:
                pv += sum(arena_db.signin_adjustments(pf.isoformat(), pt.isoformat()).values())
            # No sign-ins in the previous period (e.g. older than the retention window)
            # means there's nothing honest to compare against — show no trend.
            trend = {"prev_total": pv, "pct": round((cur - pv) / pv * 100), "up": cur >= pv} if pv else None
        except ValueError:
            trend = None
    data["trend"] = trend

    data["new_returning"] = arena_new_returning(records, filtered, kiosk)

    return jsonify({"success": True, "kiosks": kiosks, **data})


@app.route('/api/arena/analytics/replay')
@api_auth_required
def api_arena_analytics_replay():
    """Minute-resolution timeline for a single day so the Activity tab can
    'replay' how busy the arena got. Returns 5-minute buckets (count + running
    total), an hourly summary, and the ordered list of that day's sign-ins."""
    day = _clean_str(request.args.get('date', ''), 10)
    kiosk = _clean_str(request.args.get('kiosk', ''), 40)
    if not day:
        day = datetime.now().strftime("%Y-%m-%d")
    records = load_arena_signins()
    todays = []
    for r in records:
        si = r.get("signed_in_at", "") or ""
        if si[:10] != day:
            continue
        if kiosk and r.get("kiosk_id") != kiosk:
            continue
        todays.append(r)
    todays.sort(key=lambda r: r.get("signed_in_at", ""))

    STEP = 5                                   # minutes per bucket
    nb = (24 * 60) // STEP                      # 288 buckets
    buckets = [0] * nb
    hourly = [0] * 24
    events = []
    for r in todays:
        dt = _arena_parse_dt(r.get("signed_in_at", ""))
        if not dt:
            continue
        idx = (dt.hour * 60 + dt.minute) // STEP
        if 0 <= idx < nb:
            buckets[idx] += 1
        hourly[dt.hour] += 1
        events.append({
            "t": dt.strftime("%H:%M"),
            "hm": dt.hour * 60 + dt.minute,
            "name": r.get("name", "") or "Guest",
            "email": r.get("email", ""),
            "machine": _rec_machine(r),
            "kind": _entry_kind(r),
        })
    cumulative = []
    run = 0
    for i, c in enumerate(buckets):
        run += c
        cumulative.append({"m": i * STEP, "t": f"{(i * STEP) // 60:02d}:{(i * STEP) % 60:02d}",
                           "count": c, "total": run})
    peak_bucket = max(range(nb), key=lambda i: buckets[i]) if todays else 0
    return jsonify({
        "success": True,
        "date": day,
        "step": STEP,
        "total": len(todays),
        "buckets": cumulative,
        "hourly": [{"hour": h, "count": hourly[h]} for h in range(24)],
        "events": events,
        "peak": {"m": peak_bucket * STEP, "count": buckets[peak_bucket] if todays else 0},
    })


@app.route('/api/arena/machine-history')
@api_auth_required
def api_arena_machine_history():
    """Full sign-in history for one station within the current filter range."""
    machine = _clean_str(request.args.get('machine', ''), 60)
    records = load_arena_signins()
    filtered = _arena_filter_logs(records, request.args)   # respects from/to/kiosk
    want = machine.strip().lower()
    rows = [r for r in filtered if _rec_machine(r).lower() == want]
    rows.sort(key=lambda r: r.get("signed_in_at", ""), reverse=True)
    users = {(r.get("email") or r.get("name", "")).strip().lower() for r in rows}
    history = [{
        "name": r.get("name", "") or "Guest",
        "email": r.get("email", ""),
        "kind": _entry_kind(r),
        "signed_in_at": r.get("signed_in_at", ""),
        "kiosk_label": r.get("kiosk_label", ""),
        "reason": r.get("reason", ""),
    } for r in rows[:500]]
    return jsonify({"success": True, "machine": machine, "count": len(rows),
                    "unique": len(users), "history": history})


@app.route('/api/arena/analytics/export')
@api_auth_required
def api_arena_analytics_export():
    """Download a professional, filterable Excel activity report."""
    records = load_arena_signins()
    filtered = _arena_filter_logs(records, request.args)
    rows = sorted(filtered, key=lambda r: r.get("signed_in_at", ""))
    stats = _arena_build_analytics(filtered)
    dfrom = _clean_str(request.args.get('from', ''), 10)
    dto = _clean_str(request.args.get('to', ''), 10)
    kiosk_id = _clean_str(request.args.get('kiosk', ''), 40)
    cfg = load_arena_config()
    kiosk_label = (_arena_kiosk_cfg(cfg, kiosk_id).get("label") or kiosk_id) if kiosk_id else "All kiosks"
    arena_name = cfg.get("arena_name", "PNW Esports Arena")

    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.chart import BarChart, LineChart, PieChart, Reference
        from openpyxl.chart.label import DataLabelList
    except ImportError:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Name", "Email", "Kiosk", "Room", "Entered", "Accepted Rules"])
        for r in rows:
            writer.writerow([r.get("name", ""), r.get("email", ""), r.get("kiosk_label", ""),
                             r.get("room", ""), r.get("signed_in_at", ""),
                             "yes" if r.get("accepted_rules") else "no"])
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        return Response(output.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=arena_activity_{stamp}.csv"})

    TEAL, TEAL_DARK, INK, MUTE = "06B6D4", "0E7490", "0F172A", "64748B"
    NAVY, NAVY2 = "0B1B2B", "12293D"          # dark header band
    GOLD, GOLD_DK = "CFB991", "9A7B2E"         # Purdue-gold accent
    STRIPE, LIGHT, GREEN = "F3F6F9", "E2E8F0", "10B981"
    WHITE = "FFFFFF"
    title_font = Font(bold=True, color=WHITE, size=20, name="Segoe UI Semibold")
    brand_font = Font(bold=True, color=GOLD, size=11, name="Segoe UI Semibold")
    sub_font = Font(color="C7D2DA", size=10, name="Segoe UI")
    meta_font = Font(color=MUTE, size=10, italic=True, name="Segoe UI")
    kpi_val_font = Font(bold=True, color=TEAL_DARK, size=26, name="Segoe UI")
    kpi_lbl_font = Font(bold=True, color=MUTE, size=9, name="Segoe UI")
    sec_font = Font(bold=True, color=INK, size=13, name="Segoe UI Semibold")
    hdr_font = Font(bold=True, color="FFFFFF", size=11, name="Segoe UI")
    cell_font = Font(color=INK, size=11, name="Segoe UI")
    hdr_fill = PatternFill("solid", fgColor=TEAL)
    title_fill = PatternFill("solid", fgColor=NAVY)
    band_fill2 = PatternFill("solid", fgColor=NAVY2)
    gold_fill = PatternFill("solid", fgColor=GOLD)
    stripe_fill = PatternFill("solid", fgColor=STRIPE)
    kpi_fill = PatternFill("solid", fgColor="ECFEFF")
    kpi_fill2 = PatternFill("solid", fgColor="F7F3E9")
    center = Alignment(horizontal="center", vertical="center")
    left = Alignment(horizontal="left", vertical="center")
    thin = Side(style="thin", color=LIGHT)
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    def section(ws, cell, text):
        ws[cell] = text
        ws[cell].font = sec_font

    def table(ws, top, left_col, headers, data, widths=None):
        """Write a styled table; returns (header_row, last_row)."""
        from openpyxl.utils import get_column_letter
        for j, h in enumerate(headers):
            c = ws.cell(row=top, column=left_col + j, value=h)
            c.font = hdr_font
            c.fill = hdr_fill
            c.alignment = center if j else left
            c.border = border
            if widths:
                ws.column_dimensions[get_column_letter(left_col + j)].width = widths[j]
        r = top
        for i, rowvals in enumerate(data):
            r = top + 1 + i
            for j, v in enumerate(rowvals):
                c = ws.cell(row=r, column=left_col + j, value=v)
                c.font = cell_font
                c.alignment = center if j else left
                c.border = border
                if i % 2:
                    c.fill = stripe_fill
        return top, r

    wb = Workbook()
    wb.properties.title = f"{arena_name} Activity Report"
    wb.properties.creator = "LionByteGG Nova"

    def as_table(ws, ref, name, style="TableStyleMedium2"):
        """Turn a written range into a real Excel table: banded rows, sort + filter buttons."""
        from openpyxl.worksheet.table import Table, TableStyleInfo
        t = Table(displayName=name, ref=ref)
        t.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True, showColumnStripes=False)
        ws.add_table(t)

    def print_setup(ws, title_rows=None):
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_options.horizontalCentered = True
        ws.oddFooter.center.text = f"{arena_name} \u00b7 Activity Report \u00b7 Page &P of &N"
        if title_rows:
            ws.print_title_rows = title_rows

    # -- Dashboard sheet --
    ov = wb.active
    ov.title = "Dashboard"
    ov.sheet_view.showGridLines = False

    # Navy header band (rows 1-4) with brand logo + title.
    for rr in range(1, 5):
        for cc in range(1, 9):
            ov.cell(row=rr, column=cc).fill = title_fill
    ov.row_dimensions[1].height = 10
    ov.row_dimensions[2].height = 30
    ov.row_dimensions[3].height = 20
    ov.row_dimensions[4].height = 12

    try:
        from openpyxl.drawing.image import Image as XLImage
        logo_path = os.path.join(app.root_path, "static", "images", "LionByteGGLogo.png")
        if os.path.exists(logo_path):
            _img = XLImage(logo_path)
            _ratio = 58 / float(_img.height or 58)
            _img.height = 58
            _img.width = int((_img.width or 58) * _ratio)
            ov.add_image(_img, "A1")
    except Exception as _e:
        logger.warning(f"[ARENA EXPORT] logo embed failed: {_e}")

    ov.merge_cells("C2:H2")
    ov["C2"] = f"{arena_name} · Activity Report"
    ov["C2"].font = title_font
    ov["C2"].alignment = Alignment(horizontal="left", vertical="center")
    ov.merge_cells("C3:H3")
    ov["C3"] = "LIONBYTEGG  ·  ARENA ANALYTICS"
    ov["C3"].font = brand_font
    ov["C3"].alignment = Alignment(horizontal="left", vertical="center")

    # Gold accent underline (row 5).
    for cc in range(1, 9):
        ov.cell(row=5, column=cc).fill = gold_fill
    ov.row_dimensions[5].height = 4

    _nice = lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%b %d, %Y") if d else ""
    rng = f"{_nice(dfrom) or 'Earliest record'} \u2192 {_nice(dto) or 'Today'}"
    _flt = []
    if request.args.get("q"):
        _flt.append(f"Search \u201c{_clean_str(request.args.get('q'), 80)}\u201d")
    if request.args.get("type"):
        _flt.append("Type: " + {"jv": "JV"}.get(request.args.get("type"), str(request.args.get("type")).title()))
    if request.args.get("machine"):
        _flt.append("Station: " + _clean_str(request.args.get("machine"), 40))
    ov.merge_cells("A6:H6")
    ov["A6"] = f"Range: {rng}    ·    Kiosk: {kiosk_label}" + ("    ·    " + "  ·  ".join(_flt) if _flt else "") + f"    ·    Generated {datetime.now().strftime('%b %d, %Y %I:%M %p')}"
    ov["A6"].font = meta_font
    ov["A6"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ov.row_dimensions[6].height = 20

    _ps = stats["totals"].get("peak_slot", {})
    _bw = stats["totals"].get("busiest_weekday", {})
    ps_txt = f"{_ps['day']} {_fmt_hhmm(str(_ps['hour']) + ':00')}" if _ps.get("day") and _ps.get("hour") is not None else "—"
    ov.merge_cells("A7:H7")
    ov["A7"] = f"Key insights    ·    Peak slot: {ps_txt}    ·    Busiest weekday: {_bw.get('day') or '—'}    ·    Rules accepted: {stats['totals'].get('accept_rate', 0)}%"
    ov["A7"].font = Font(bold=True, color=TEAL_DARK, size=10, name="Segoe UI")
    ov["A7"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ov.row_dimensions[7].height = 18

    t = stats["totals"]
    bd = t["busiest_day"]
    ph = t["peak_hour"]
    bd_txt = (datetime.strptime(bd["date"], "%Y-%m-%d").strftime("%b %d") + f"  ({bd['count']})") if bd.get("date") else "—"
    ph_txt = (_fmt_hhmm(f"{ph['hour']}:00") + f"  ({ph['count']})") if ph.get("hour") is not None else "—"
    from collections import Counter as _Counter
    kind_counts = _Counter(_entry_kind(r) for r in rows)
    kpis = [
        ("TOTAL SIGN-INS", t["total"]),
        ("UNIQUE VISITORS", t["unique"]),
        ("AVG / ACTIVE DAY", t["avg_per_day"]),
        ("GUEST", kind_counts.get("guest", 0)),
        ("VARSITY", kind_counts.get("varsity", 0)),
        ("STAFF", kind_counts.get("staff", 0)),
        ("BUSIEST DAY", bd_txt),
        ("PEAK HOUR", ph_txt),
    ]
    from openpyxl.utils import get_column_letter
    for i, (lbl, val) in enumerate(kpis):
        col = 1 + i
        fill = kpi_fill if i % 2 == 0 else kpi_fill2
        vcolor = TEAL_DARK if i % 2 == 0 else GOLD_DK
        L = ov.cell(row=9, column=col, value=lbl)
        L.font = kpi_lbl_font
        L.fill = fill
        L.alignment = center
        L.border = border
        V = ov.cell(row=10, column=col, value=val)
        V.font = kpi_val_font if isinstance(val, (int, float)) else Font(bold=True, color=vcolor, size=13, name="Segoe UI")
        if isinstance(val, (int, float)):
            V.font = Font(bold=True, color=vcolor, size=26, name="Segoe UI")
        V.fill = fill
        V.alignment = center
        V.border = border
        ov.column_dimensions[get_column_letter(col)].width = 18
    ov.row_dimensions[9].height = 18
    ov.row_dimensions[10].height = 38

    section(ov, "A12", "Sign-ins by Day of Week")
    wk_top, wk_bot = table(ov, 13, 1, ["Day", "Sign-ins"],
                           [[d["day"], d["count"]] for d in stats["by_weekday"]], widths=[14, 12])
    chart = BarChart()
    chart.type = "col"
    chart.title = "Traffic by Day of Week"
    chart.style = 10
    chart.height, chart.width = 8, 14
    chart.legend = None
    data = Reference(ov, min_col=2, min_row=wk_top, max_row=wk_bot)
    cats = Reference(ov, min_col=1, min_row=wk_top + 1, max_row=wk_bot)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    ov.add_chart(chart, "D12")

    section(ov, "A23", "Sign-ins by Kiosk")
    k_top, k_bot = table(ov, 24, 1, ["Kiosk", "Sign-ins"],
                         [[k["label"], k["count"]] for k in stats["by_kiosk"]] or [["—", 0]], widths=[24, 12])
    if stats["by_kiosk"]:
        pie = PieChart()
        pie.title = "Share by Kiosk"
        pie.height, pie.width = 8, 12
        pdata = Reference(ov, min_col=2, min_row=k_top, max_row=k_bot)
        pcats = Reference(ov, min_col=1, min_row=k_top + 1, max_row=k_bot)
        pie.add_data(pdata, titles_from_data=True)
        pie.set_categories(pcats)
        pie.dataLabels = DataLabelList()
        pie.dataLabels.showPercent = True
        ov.add_chart(pie, "D23")

    # -- Daily sheet --
    dsh = wb.create_sheet("Daily")
    dsh.sheet_view.showGridLines = False
    section(dsh, "A1", "Daily Sign-ins")
    d_top, d_bot = table(dsh, 2, 1, ["Date", "Sign-ins"],
                         [[d["date"], d["count"]] for d in stats["by_day"]] or [["—", 0]], widths=[16, 12])
    dsh.freeze_panes = "A3"
    if stats["by_day"]:
        lc = LineChart()
        lc.title = "Sign-ins per Day"
        lc.style = 12
        lc.height, lc.width = 9, 22
        lc.legend = None
        data = Reference(dsh, min_col=2, min_row=d_top, max_row=d_bot)
        cats = Reference(dsh, min_col=1, min_row=d_top + 1, max_row=d_bot)
        lc.add_data(data, titles_from_data=True)
        lc.set_categories(cats)
        dsh.add_chart(lc, "D2")

    # -- Hourly sheet --
    hsh = wb.create_sheet("Hourly")
    hsh.sheet_view.showGridLines = False
    section(hsh, "A1", "Sign-ins by Hour of Day")
    h_top, h_bot = table(hsh, 2, 1, ["Hour", "Sign-ins"],
                         [[_fmt_hhmm(f"{d['hour']}:00"), d["count"]] for d in stats["by_hour"]], widths=[14, 12])
    bc = BarChart()
    bc.type = "col"
    bc.title = "Busiest Hours"
    bc.style = 11
    bc.height, bc.width = 9, 22
    bc.legend = None
    data = Reference(hsh, min_col=2, min_row=h_top, max_row=h_bot)
    cats = Reference(hsh, min_col=1, min_row=h_top + 1, max_row=h_bot)
    bc.add_data(data, titles_from_data=True)
    bc.set_categories(cats)
    hsh.add_chart(bc, "D2")

    # -- Check-Ins sheet (every sign-in, all fields, filterable) --
    esh = wb.create_sheet("Check-Ins")
    esh.sheet_view.showGridLines = False
    headers = ["#", "Date", "Time", "Weekday", "Name", "Email", "Type", "Station", "Kiosk", "Room", "Reason", "Checked In By", "Rules", "Returning"]
    widths = [6, 12, 10, 11, 24, 30, 10, 15, 16, 14, 30, 18, 8, 11]
    _arena_mark_returning(rows, records)
    detail = []
    for idx, r in enumerate(rows, 1):
        dt = _arena_parse_dt(r.get("signed_in_at", ""))
        if dt is not None and dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        detail.append([
            idx,
            dt.date() if dt else None,
            dt.time().replace(microsecond=0) if dt else None,
            dt.strftime("%A") if dt else "",
            r.get("name", ""), r.get("email", ""),
            {"jv": "JV"}.get(_entry_type(r), _entry_type(r).title()),
            _rec_machine(r) or "",
            r.get("kiosk_label", ""), r.get("room", ""),
            r.get("reason", ""), r.get("checked_in_by", ""),
            "Yes" if r.get("accepted_rules") else "No",
            "Yes" if r.get("returning") else "No",
        ])
    e_top, e_bot = table(esh, 1, 1, headers, detail or [["", None, None, "", "No check-ins", "", "", "", "", "", "", "", "", ""]], widths=widths)
    for rr in range(2, e_bot + 1):
        esh.cell(row=rr, column=2).number_format = "mmm d, yyyy"
        esh.cell(row=rr, column=3).number_format = "h:mm AM/PM"
        for cc in range(1, 15):
            esh.cell(row=rr, column=cc).fill = PatternFill(fill_type=None)   # the table style bands the rows
    as_table(esh, f"A1:N{e_bot}", "CheckIns")
    esh.freeze_panes = "E2"
    print_setup(esh, "1:1")

    # -- Machines sheet (per-station activity) --
    mach = {}
    for r in rows:
        mname = _rec_machine(r)
        if not mname:
            continue
        m = mach.setdefault(mname, {"count": 0, "users": set(), "guest": 0, "varsity": 0, "staff": 0, "first": "", "last": ""})
        m["count"] += 1
        ukey = (r.get("email") or r.get("name", "")).strip().lower()
        if ukey:
            m["users"].add(ukey)
        m[_entry_kind(r)] += 1
        si = r.get("signed_in_at", "")
        if si:
            if not m["first"] or si < m["first"]:
                m["first"] = si
            if si > m["last"]:
                m["last"] = si

    def _mach_key(kv):
        name = kv[0]
        mm = re.match(r"Island (\d+) S(\d+)", name, re.IGNORECASE)
        if mm:
            return (0, int(mm.group(1)), int(mm.group(2)))
        mm = re.match(r"Stage S(\d+)", name, re.IGNORECASE)
        if mm:
            return (1, 0, int(mm.group(1)))
        return (2, 999, 999)
    mach_sorted = sorted(mach.items(), key=_mach_key)

    msh = wb.create_sheet("Machines")
    msh.sheet_view.showGridLines = False
    section(msh, "A1", "Station Activity")
    mheaders = ["Machine", "Sign-ins", "Unique Users", "Guest", "Varsity", "Staff", "First Used", "Last Used"]
    mdata = []
    for name, m in mach_sorted:
        fdt = _arena_parse_dt(m["first"])
        ldt = _arena_parse_dt(m["last"])
        mdata.append([name, m["count"], len(m["users"]), m["guest"], m["varsity"], m["staff"],
                      fdt.strftime("%Y-%m-%d") if fdt else "",
                      ldt.strftime("%Y-%m-%d %I:%M %p") if ldt else ""])
    m_top, m_bot = table(msh, 2, 1, mheaders, mdata or [["No station activity", 0, 0, 0, 0, 0, "", ""]],
                         widths=[16, 11, 13, 9, 9, 9, 14, 20])
    if mdata:
        for rr in range(3, m_bot + 1):
            for cc in range(1, 9):
                msh.cell(row=rr, column=cc).fill = PatternFill(fill_type=None)
        as_table(msh, f"A2:H{m_bot}", "Stations", "TableStyleMedium9")
    msh.freeze_panes = "A3"
    print_setup(msh, "2:2")
    if mach_sorted:
        # Busiest-station chart (sorted by count for the visual).
        busy = sorted(mach_sorted, key=lambda kv: -kv[1]["count"])[:15]
        cr = m_bot + 3
        msh.cell(row=cr, column=1, value="Chart data (busiest stations)").font = Font(italic=True, color=MUTE, size=9, name="Segoe UI")
        cdata_top = cr + 1
        for j, h in enumerate(["Machine", "Sign-ins"]):
            cc = msh.cell(row=cdata_top, column=1 + j, value=h)
            cc.font = hdr_font
            cc.fill = hdr_fill
            cc.alignment = center
        for i, (name, m) in enumerate(busy):
            msh.cell(row=cdata_top + 1 + i, column=1, value=name)
            msh.cell(row=cdata_top + 1 + i, column=2, value=m["count"])
        cbot = cdata_top + len(busy)
        mbar = BarChart()
        mbar.type = "bar"
        mbar.title = "Busiest Stations"
        mbar.style = 11
        mbar.height, mbar.width = 10, 20
        mbar.legend = None
        bdata = Reference(msh, min_col=2, min_row=cdata_top, max_row=cbot)
        bcats = Reference(msh, min_col=1, min_row=cdata_top + 1, max_row=cbot)
        mbar.add_data(bdata, titles_from_data=True)
        mbar.set_categories(bcats)
        msh.add_chart(mbar, "J2")

    # -- Students sheet (per-person activity leaderboard) --
    stud = {}
    for r in rows:
        key = (r.get("email") or r.get("name", "")).strip().lower()
        if not key:
            continue
        s = stud.setdefault(key, {"name": r.get("name", ""), "email": r.get("email", ""), "count": 0,
                                  "first": "", "last": "", "guest": 0, "varsity": 0, "staff": 0,
                                  "machines": _Counter(), "accepted": 0})
        s["count"] += 1
        if not s["name"] and r.get("name"):
            s["name"] = r.get("name")
        s[_entry_kind(r)] += 1
        _rm = _rec_machine(r)
        if _rm:
            s["machines"][_rm] += 1
        if r.get("accepted_rules"):
            s["accepted"] += 1
        si = r.get("signed_in_at", "")
        if si:
            if not s["first"] or si < s["first"]:
                s["first"] = si
            if si > s["last"]:
                s["last"] = si
    stud_sorted = sorted(stud.values(), key=lambda x: -x["count"])

    ssh = wb.create_sheet("Students")
    ssh.sheet_view.showGridLines = False
    section(ssh, "A1", "Student Activity")
    sheaders = ["Rank", "Name", "Email", "Visits", "Guest", "Varsity", "Staff", "Favorite Station", "First Seen", "Last Seen"]
    sdata = []
    for i, s in enumerate(stud_sorted, 1):
        fdt = _arena_parse_dt(s["first"])
        ldt = _arena_parse_dt(s["last"])
        fav = s["machines"].most_common(1)[0][0] if s["machines"] else "—"
        sdata.append([i, s["name"] or s["email"] or "Guest", s["email"], s["count"],
                      s["guest"], s["varsity"], s["staff"], fav,
                      fdt.strftime("%Y-%m-%d") if fdt else "",
                      ldt.strftime("%Y-%m-%d %I:%M %p") if ldt else ""])
    _st, s_bot = table(ssh, 2, 1, sheaders,
                       sdata or [["", "No students", "", 0, 0, 0, 0, "—", "", ""]],
                       widths=[7, 24, 28, 9, 9, 9, 9, 16, 14, 20])
    if sdata:
        for rr in range(3, s_bot + 1):
            for cc in range(1, 11):
                ssh.cell(row=rr, column=cc).fill = PatternFill(fill_type=None)
        as_table(ssh, f"A2:J{s_bot}", "Students", "TableStyleMedium4")
        from openpyxl.formatting.rule import DataBarRule
        ssh.conditional_formatting.add(f"D3:D{s_bot}", DataBarRule(start_type="num", start_value=0, end_type="max", color="06B6D4"))
    ssh.freeze_panes = "C3"
    print_setup(ssh, "2:2")

    # -- Heatmap sheet (day × hour, colour-scaled) --
    from openpyxl.formatting.rule import ColorScaleRule
    from openpyxl.utils import get_column_letter as _gcl
    hm = wb.create_sheet("Heatmap")
    hm.sheet_view.showGridLines = False
    section(hm, "A1", "Traffic Heatmap · Day × Hour")
    wknames = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    hm_top = 2
    for j, htext in enumerate(["Day"] + [_fmt_hhmm(f"{h}:00") for h in range(24)]):
        c = hm.cell(row=hm_top, column=1 + j, value=htext)
        c.font = hdr_font
        c.fill = hdr_fill
        c.alignment = center
        c.border = border
    heat = stats.get("heatmap", [[0] * 24 for _ in range(7)])
    for i in range(7):
        rr = hm_top + 1 + i
        dc = hm.cell(row=rr, column=1, value=wknames[i])
        dc.font = cell_font
        dc.alignment = left
        dc.border = border
        for h in range(24):
            cc = hm.cell(row=rr, column=2 + h, value=heat[i][h])
            cc.font = cell_font
            cc.alignment = center
            cc.border = border
    hm.conditional_formatting.add(
        f"B{hm_top + 1}:Y{hm_top + 7}",
        ColorScaleRule(start_type='num', start_value=0, start_color='FFFFFF',
                       mid_type='percentile', mid_value=55, mid_color='7DD3E8',
                       end_type='max', end_color='06B6D4'))
    hm.column_dimensions['A'].width = 12
    for h in range(24):
        hm.column_dimensions[_gcl(2 + h)].width = 5

    # Contents panel on the dashboard (clickable links to each sheet).
    toc = [("Check-Ins", f"Every sign-in ({len(rows):,}) \u2014 sortable, filterable"), ("Students", "One row per person, ranked by visits"),
           ("Machines", "Usage per station"), ("Daily", "Sign-ins per day + trend chart"), ("Hourly", "Busiest hours of the day"),
           ("Heatmap", "Day \u00d7 hour traffic grid")]
    ov["J9"] = "IN THIS REPORT"
    ov["J9"].font = kpi_lbl_font
    for i, (sheet, desc) in enumerate(toc):
        c = ov.cell(row=10 + i, column=10, value=sheet)
        from openpyxl.worksheet.hyperlink import Hyperlink
        c.hyperlink = Hyperlink(ref=c.coordinate, location=f"'{sheet}'!A1", display=sheet)
        c.font = Font(bold=True, color=TEAL_DARK, underline="single", size=11, name="Segoe UI")
        ov.cell(row=10 + i, column=11, value=desc).font = Font(color=MUTE, size=10, name="Segoe UI")
    ov.column_dimensions["J"].width = 14
    ov.column_dimensions["K"].width = 42
    print_setup(ov)
    for _ws in (dsh, hsh, hm):
        print_setup(_ws)

    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    return Response(
        bio.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=arena_activity_{stamp}.xlsx"},
    )


@app.route('/api/arena/config')
@api_auth_required
def api_arena_get_config():
    cfg = load_arena_config()
    cfg["watchlist"] = arena_db.watchlist_all()  # served from the encrypted DB, not the JSON
    # Attach a live "seen by N" count per disclaimer for the admin UI — not persisted.
    for d in cfg.get("disclaimers") or []:
        try:
            d["_seen_count"] = arena_db.count_disclaimer_acks(d["id"])
        except Exception:
            d["_seen_count"] = 0
    return jsonify({"success": True, "config": cfg})


@app.route('/api/arena/disclaimers/<did>/reset-acks', methods=['POST'])
@api_perm_required('arena.settings')
def api_arena_disclaimer_reset_acks(did):
    """Clear acknowledgment history for a disclaimer — lets a 'once per student'
    disclaimer show again for everyone (handy after editing it, or while testing)."""
    arena_db.delete_disclaimer_acks(did)
    return jsonify({"success": True})


@app.route('/api/arena/config', methods=['POST'])
@api_perm_required('arena.settings')
def api_arena_save_config():
    from .arena_public import _as_int
    data = request.get_json(silent=True) or {}
    cfg = load_arena_config()
    if "open" in data:
        cfg["open"] = bool(data["open"])
    if "arena_name" in data:
        cfg["arena_name"] = _clean_str(data["arena_name"], 60) or DEFAULT_ARENA_CONFIG["arena_name"]
    if "welcome_title" in data:
        cfg["welcome_title"] = _clean_str(data["welcome_title"], 80) or DEFAULT_ARENA_CONFIG["welcome_title"]
    if "welcome_sub" in data:
        cfg["welcome_sub"] = _clean_str(data["welcome_sub"], 160)
    if "rules_text" in data:
        cfg["rules_text"] = _clean_str(data["rules_text"], 200) or DEFAULT_ARENA_CONFIG["rules_text"]
    if "require_email" in data:
        cfg["require_email"] = bool(data["require_email"])
    if "staff_passcode" in data:
        pin = _clean_str(data["staff_passcode"], 12)
        if pin.isdigit() and 4 <= len(pin) <= 12:
            cfg["staff_passcode"] = pin
    if "max_attempts" in data:
        try:
            cfg["max_attempts"] = max(1, min(20, int(data["max_attempts"])))
        except (ValueError, TypeError):
            pass
    if "open_hour" in data:
        try:
            cfg["open_hour"] = max(0, min(23, int(data["open_hour"])))
        except (ValueError, TypeError):
            pass
    if "close_hour" in data:
        try:
            cfg["close_hour"] = max(1, min(24, int(data["close_hour"])))
        except (ValueError, TypeError):
            pass
    if "closing_soon_minutes" in data:
        try:
            cfg["closing_soon_minutes"] = max(0, min(120, int(data["closing_soon_minutes"])))
        except (ValueError, TypeError):
            pass
    if "pc_lock_enabled" in data:
        cfg["pc_lock_enabled"] = bool(data["pc_lock_enabled"])
    if "varsity_checkin" in data:
        cfg["varsity_checkin"] = bool(data["varsity_checkin"])
    if "pc_hold_minutes" in data:
        try:
            cfg["pc_hold_minutes"] = max(1, min(120, int(data["pc_hold_minutes"])))
        except (ValueError, TypeError):
            pass
    if "pc_manager_refresh_open" in data:
        try:
            cfg["pc_manager_refresh_open"] = max(3, min(120, int(data["pc_manager_refresh_open"])))
        except (ValueError, TypeError):
            pass
    if "pc_manager_refresh_closed" in data:
        try:
            cfg["pc_manager_refresh_closed"] = max(3, min(120, int(data["pc_manager_refresh_closed"])))
        except (ValueError, TypeError):
            pass
    if "signin_guard" in data and isinstance(data["signin_guard"], dict):
        sg = dict(cfg.get("signin_guard") or {})
        d = data["signin_guard"]
        if "enabled" in d:
            sg["enabled"] = bool(d["enabled"])
        if "cooldown_minutes" in d:
            sg["cooldown_minutes"] = max(0, min(1440, _as_int(d["cooldown_minutes"], 0)))
        if "max_per_day" in d:
            sg["max_per_day"] = max(0, min(100, _as_int(d["max_per_day"], 0)))
        if "max_active_pc" in d:
            sg["max_active_pc"] = max(0, min(20, _as_int(d["max_active_pc"], 0)))
        if "ban_message" in d:
            sg["ban_message"] = _clean_str(d["ban_message"], 160)
        if "name_match" in d:
            sg["name_match"] = bool(d["name_match"])
        if "autofill" in d:
            sg["autofill"] = bool(d["autofill"])
        cfg["signin_guard"] = sg
    if "wellness" in data and isinstance(data["wellness"], dict):
        wc = dict(cfg.get("wellness") or {})
        d = data["wellness"]
        if "enabled" in d:
            wc["enabled"] = bool(d["enabled"])
        if "varsity_hours" in d:
            wc["varsity_hours"] = max(1, min(24, _as_int(d["varsity_hours"], 4)))
        if "jv_hours" in d:
            wc["jv_hours"] = max(1, min(24, _as_int(d["jv_hours"], 3)))
        if "general_hours" in d:
            wc["general_hours"] = max(1, min(24, _as_int(d["general_hours"], 2)))
        if "grace_minutes" in d:
            wc["grace_minutes"] = max(1, min(120, _as_int(d["grace_minutes"], 15)))
        if "pushback_minutes" in d:
            wc["pushback_minutes"] = max(5, min(240, _as_int(d["pushback_minutes"], 30)))
        if "hold_minutes" in d:
            wc["hold_minutes"] = max(1, min(60, _as_int(d["hold_minutes"], 10)))
        if "away_hold_minutes" in d:
            wc["away_hold_minutes"] = max(5, min(120, _as_int(d["away_hold_minutes"], 30)))
        if "upcoming_minutes" in d:
            wc["upcoming_minutes"] = max(5, min(120, _as_int(d["upcoming_minutes"], 30)))
        if "refusals_before_ban" in d:
            wc["refusals_before_ban"] = max(1, min(20, _as_int(d["refusals_before_ban"], 3)))
        if "history_days" in d:
            wc["history_days"] = max(0, min(365, _as_int(d["history_days"], 1)))
        if "lock_message" in d:
            wc["lock_message"] = _clean_str(d["lock_message"], 200)
        cfg["wellness"] = wc
    if "profile_history_days" in data:
        cfg["profile_history_days"] = max(0, min(3650, _as_int(data["profile_history_days"], 0)))
    if "disclaimers_enabled" in data:
        cfg["disclaimers_enabled"] = bool(data["disclaimers_enabled"])
    if "signage" in data and isinstance(data["signage"], dict):
        cfg["signage"] = _clean_signage_cfg(data["signage"])
    if "disclaimers" in data and isinstance(data["disclaimers"], list):
        existing = {d.get("id"): d for d in (cfg.get("disclaimers") or []) if isinstance(d, dict) and d.get("id")}
        known_kiosk_ids = set(cfg.get("kiosks", {}).keys())
        valid_themes = {"info", "success", "warning", "danger", "custom"}
        now_iso = datetime.now().isoformat(timespec="seconds")
        new_list = []
        for raw in data["disclaimers"][:50]:
            if not isinstance(raw, dict):
                continue
            title = _clean_str(raw.get("title"), 80)
            body = _clean_str(raw.get("body"), 2000)
            if not title or not body:
                continue
            did = _clean_str(raw.get("id"), 40) or uuid.uuid4().hex
            prev = existing.get(did)
            theme = raw.get("theme") if raw.get("theme") in valid_themes else "info"
            color = _clean_str(raw.get("color", "#22d3ee"), 7)
            if not _valid_hex_color(color):
                color = "#22d3ee"
            icon = _clean_str(raw.get("icon", "fa-circle-info"), 40)
            if not re.match(r'^fa-[a-z0-9-]{1,40}$', icon):
                icon = "fa-circle-info"
            frequency = "once" if raw.get("frequency") == "once" else "every"
            kiosks_in = raw.get("kiosks")
            if isinstance(kiosks_in, list) and kiosks_in and kiosks_in != ["all"]:
                kiosks = [k for k in kiosks_in if k in known_kiosk_ids][:20]
                if not kiosks:
                    kiosks = ["all"]
            else:
                kiosks = ["all"]
            new_list.append({
                "id": did,
                "title": title,
                "body": body,
                "theme": theme,
                "color": color,
                "icon": icon,
                "frequency": frequency,
                "required": bool(raw.get("required")),
                "enabled": raw.get("enabled", True) is not False,
                "show_varsity": raw.get("show_varsity", True) is not False,
                "show_jv": raw.get("show_jv", True) is not False,
                "kiosks": kiosks,
                "created_at": (prev or {}).get("created_at") or now_iso,
                "updated_at": now_iso,
            })
        # Clean up ack history for any disclaimer that's being removed entirely.
        removed_ids = set(existing.keys()) - {d["id"] for d in new_list}
        for rid in removed_ids:
            try:
                arena_db.delete_disclaimer_acks(rid)
            except Exception:
                pass
        cfg["disclaimers"] = new_list
    if "closed_days" in data and isinstance(data["closed_days"], list):
        cfg["closed_days"] = sorted({d for d in data["closed_days"] if isinstance(d, int) and 0 <= d <= 6})
    if "day_hours" in data and isinstance(data["day_hours"], list):
        cfg["day_hours"] = _arena_build_day_hours({"day_hours": data["day_hours"]}, had_day_hours=True)
    if "announcement" in data and isinstance(data["announcement"], dict):
        a = data["announcement"]
        cur = cfg.get("announcement") or {}
        color = _clean_str(a.get("color", cur.get("color", "#CFB991")), 7)
        if not _valid_hex_color(color):
            color = "#CFB991"
        color2 = _clean_str(a.get("color2", cur.get("color2", "#4C6EDC")), 7)
        if not _valid_hex_color(color2):
            color2 = "#4C6EDC"
        mode = a.get("mode", cur.get("mode", "solid"))
        if mode not in ("solid", "gradient", "cycle"):
            mode = "solid"
        size = a.get("size", cur.get("size", "normal"))
        if size not in ("normal", "large"):
            size = "normal"
        try:
            speed = int(a.get("speed", cur.get("speed", 5)))
        except (TypeError, ValueError):
            speed = 5
        speed = max(1, min(10, speed))
        cfg["announcement"] = {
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
    if "email_domains" in data and isinstance(data["email_domains"], list):
        domains = [_clean_str(d, 40).lower().lstrip("@") for d in data["email_domains"] if _clean_str(d, 40)]
        cfg["email_domains"] = domains[:10]
    if "kiosks" in data and isinstance(data["kiosks"], dict):
        for kid, kv in data["kiosks"].items():
            if kid not in cfg.get("kiosks", {}):
                continue
            if not isinstance(kv, dict):
                continue
            k = cfg["kiosks"][kid]
            if "label" in kv:
                k["label"] = _clean_str(kv["label"], 40) or k.get("label", kid)
            if "room" in kv:
                k["room"] = _clean_str(kv["room"], 60)
            if "enabled" in kv:
                k["enabled"] = bool(kv["enabled"])
            if "bypass" in kv:
                k["bypass"] = bool(kv["bypass"])
            if kv.get("type") in ("pc", "console"):
                k["type"] = kv["type"]
            if "card_scan" in kv:
                k["card_scan"] = bool(kv["card_scan"])
            if isinstance(kv.get("power_off"), dict):
                k["power_off"] = clean_power_off(kv["power_off"])
    save_arena_config(cfg)
    log_activity("arena_settings", "settings", "Updated arena kiosk settings")
    return jsonify({"success": True, "config": cfg})


# -- Kiosk staff cards (staff_cards.py): printed barcodes that open a kiosk's staff menu --
@app.route('/api/arena/staff-cards', methods=['GET'])
@api_perm_required('arena.settings')
def api_arena_staff_cards():
    import staff_cards
    return jsonify({"success": True, "cards": staff_cards.list_cards()})


@app.route('/api/arena/staff-cards', methods=['POST'])
@api_perm_required('arena.settings')
def api_arena_staff_card_make():
    """Make a new staff card and return its printable page. The number is in that page only:
    Nova keeps a fingerprint, so this is the one time it can be printed."""
    import staff_cards
    from flask import render_template, url_for
    from .arena_people import _arena_staff_name
    label = _clean_str((request.get_json(silent=True) or {}).get("label"), 40) or staff_cards.next_label()
    who = _arena_staff_name()
    card, code = staff_cards.make_card(label, created_by=who)
    html = render_template("kiosk_staff_cards_print.html", cards=[staff_cards.print_card(code, card["label"])],
                           logo_src=url_for("static", filename="images/pnw-logo.png", _external=True))
    log_activity("arena_staff_card_made", "arena", f"{who} made kiosk staff card \"{card['label']}\"")
    arena_db.log_staff_action(who, "staff_card_made", "", f"Made kiosk staff card \"{card['label']}\"")
    resp = jsonify({"success": True, "card": card, "html": html})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/arena/staff-cards/<cid>/revoke', methods=['POST'])
@api_perm_required('arena.settings')
def api_arena_staff_card_revoke(cid):
    import staff_cards
    from .arena_people import _arena_staff_name
    card = staff_cards.revoke(_clean_str(cid, 20))
    if not card:
        return jsonify({"success": False, "error": "That card was not found or is already switched off."}), 404
    from .arena_kiosk import staff_card_passes_end
    staff_card_passes_end(card["id"])
    who = _arena_staff_name()
    log_activity("arena_staff_card_revoked", "arena", f"{who} switched off kiosk staff card \"{card['label']}\"")
    arena_db.log_staff_action(who, "staff_card_revoked", "", f"Switched off kiosk staff card \"{card['label']}\"")
    return jsonify({"success": True, "card": card})


@app.route('/api/arena/staff-cards/<cid>/reprint', methods=['POST'])
@api_perm_required('arena.settings')
def api_arena_staff_card_reprint(cid):
    """Print again: the card gets a new number and its printable page comes back. Any copy
    printed before stops working right away (Nova never kept the old number)."""
    import staff_cards
    from flask import render_template, url_for
    from .arena_people import _arena_staff_name
    from .arena_kiosk import staff_card_passes_end
    card, code = staff_cards.reissue(_clean_str(cid, 20))
    if not card:
        return jsonify({"success": False, "error": "That card was not found or is switched off. Make a new card instead."}), 404
    staff_card_passes_end(card["id"])
    html = render_template("kiosk_staff_cards_print.html", cards=[staff_cards.print_card(code, card["label"])],
                           logo_src=url_for("static", filename="images/pnw-logo.png", _external=True))
    who = _arena_staff_name()
    log_activity("arena_staff_card_reprinted", "arena", f"{who} printed kiosk staff card \"{card['label']}\" again (new barcode)")
    arena_db.log_staff_action(who, "staff_card_reprinted", "", f"Printed kiosk staff card \"{card['label']}\" again (new barcode)")
    resp = jsonify({"success": True, "card": card, "html": html})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/arena/staff-cards/<cid>', methods=['DELETE'])
@api_perm_required('arena.settings')
def api_arena_staff_card_delete(cid):
    """Delete a card: it stops working and is removed from Nova's card file completely."""
    import staff_cards
    from .arena_people import _arena_staff_name
    from .arena_kiosk import staff_card_passes_end
    card = staff_cards.delete(_clean_str(cid, 20))
    if not card:
        return jsonify({"success": False, "error": "That card was not found. It may already be deleted."}), 404
    staff_card_passes_end(card["id"])
    who = _arena_staff_name()
    log_activity("arena_staff_card_deleted", "arena", f"{who} deleted kiosk staff card \"{card['label']}\"")
    arena_db.log_staff_action(who, "staff_card_deleted", "", f"Deleted kiosk staff card \"{card['label']}\"")
    return jsonify({"success": True, "card": card})


@app.route('/api/arena/staff-cards/<cid>/rename', methods=['POST'])
@api_perm_required('arena.settings')
def api_arena_staff_card_rename(cid):
    import staff_cards
    card = staff_cards.rename(_clean_str(cid, 20), _clean_str((request.get_json(silent=True) or {}).get("label"), 40))
    if not card:
        return jsonify({"success": False, "error": "Enter a name for the card."}), 400
    return jsonify({"success": True, "card": card})


@app.route('/api/arena/kiosks', methods=['POST'])
@api_perm_required('arena.settings')
def api_arena_kiosk_add():
    """Add a new kiosk (unique id) for a room. type 'pc' = station picker, else simple."""
    data = request.get_json(silent=True) or {}
    label = _clean_str(data.get("label"), 40)
    room = _clean_str(data.get("room"), 60)
    ktype = "pc" if data.get("type") == "pc" else "console"
    if not room:
        return jsonify({"success": False, "error": "A room name is required."}), 400
    cfg = load_arena_config()
    kiosks = cfg.setdefault("kiosks", {})
    nums = [int(k.split("-")[1]) for k in kiosks
            if k.startswith("kiosk-") and k.split("-")[1].isdigit()]
    new_num = (max(nums) + 1) if nums else 1
    kid = f"kiosk-{new_num}"
    kiosks[kid] = {
        "label": label or f"Kiosk {new_num}",
        "room": room, "type": ktype, "enabled": True, "bypass": False,
    }
    save_arena_config(cfg)
    log_activity("arena_kiosk", "settings", f"Added kiosk {kid} ({room})")
    return jsonify({"success": True, "id": kid, "kiosks": _arena_kiosk_list(cfg)})


@app.route('/api/arena/kiosks/<kid>', methods=['DELETE'])
@api_perm_required('arena.settings')
def api_arena_kiosk_remove(kid):
    """Remove a kiosk (never the last one)."""
    kid = _arena_normalize_kid(kid)
    cfg = load_arena_config()
    kiosks = cfg.get("kiosks") or {}
    if kid not in kiosks:
        return jsonify({"success": False, "error": "Kiosk not found."}), 404
    if len(kiosks) <= 1:
        return jsonify({"success": False, "error": "At least one kiosk is required."}), 400
    kiosks.pop(kid, None)
    save_arena_config(cfg)
    log_activity("arena_kiosk", "settings", f"Removed kiosk {kid}")
    return jsonify({"success": True, "kiosks": _arena_kiosk_list(cfg)})


@app.route('/api/arena/watchlist/add', methods=['POST'])
@api_perm_required('arena.ban')
def api_arena_watchlist_add():
    """Add (or update) an email on the ban/watch list."""
    from .arena_public import _norm_email
    data = request.get_json(silent=True) or {}
    email = _norm_email(data.get("email"))
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email is required."}), 400
    mode = "ban" if data.get("mode") == "ban" else "watch"
    reason = _clean_str(data.get("reason"), 120)
    _u = session.get('dashboard_user') or {}
    staff = _u.get('display_name') or _u.get('username') or 'Staff'
    arena_db.watchlist_set(email, mode, reason, staff)
    log_activity("arena_watchlist", "settings", f"{staff} {mode}-listed {email}")
    arena_db.log_staff_action(staff, "watchlist_add", email, f"{mode.title()}-listed {email}" + (f": {reason}" if reason else ""))
    return jsonify({"success": True, "watchlist": arena_db.watchlist_all()})


@app.route('/api/arena/watchlist/remove', methods=['POST'])
@api_perm_required('arena.ban')
def api_arena_watchlist_remove():
    """Remove an email from the ban/watch list."""
    from .arena_people import _arena_staff_name
    from .arena_public import _norm_email
    data = request.get_json(silent=True) or {}
    email = _norm_email(data.get("email"))
    arena_db.watchlist_remove(email)
    log_activity("arena_watchlist", "settings", f"Removed {email} from watch/ban list")
    arena_db.log_staff_action(_arena_staff_name(), "watchlist_remove", email, f"Removed {email} from watch/ban list")
    return jsonify({"success": True, "watchlist": arena_db.watchlist_all()})


@app.route('/api/arena/signin-flags')
@api_perm_required('arena.manage')
def api_arena_signin_flags():
    """Recent sign-in flags (bans, watches, blocked attempts) for the Nova feed."""
    from .arena_public import _arena_recent_flags
    return jsonify({"success": True, "flags": _arena_recent_flags(60)})


@app.route('/api/arena/signin-flags/clear', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_signin_flags_clear():
    """Clear the sign-in flags feed."""
    arena_db.clear_flags()
    log_activity("arena_signin_flag", "arena", "Cleared sign-in flags feed")
    return jsonify({"success": True})
