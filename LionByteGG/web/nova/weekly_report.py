"""Weekly arena report: last week's numbers, emailed to the director list every Monday morning.

Uses the same numbers as Arena Staff > Activity (check-ins, busiest times, stations, new vs
returning) plus wellness, incidents, suspensions, play time and kiosk help requests.
Turned on in Settings > Nova > Email & Notifications ("Weekly report").
"""
import os
import threading
from collections import Counter
from datetime import datetime, timedelta, date

import arena_db
import mailer

from .core import DATA_DIR, load_json_file, logger, save_json_file

STATE_FILE = os.path.join(DATA_DIR, "weekly_report_state.json")
SEND_WEEKDAY, SEND_HOUR = 0, 8          # Monday, 8 AM (server time)
_lock = threading.Lock()


def last_week(today=None):
    """(monday, sunday) of the week before `today`'s week."""
    today = today or date.today()
    this_monday = today - timedelta(days=today.weekday())
    start = this_monday - timedelta(days=7)
    return start, start + timedelta(days=6)


def _range_iso(start, end):
    return start.isoformat(), (end + timedelta(days=1)).isoformat()      # [start, day after end)


def _pretty_station(name):
    """GGLeap names like ISLAND2S5 / Stage4 -> Island 2 S5 / Stage S4."""
    import re
    n = (name or "").strip()
    m = re.match(r"^island\s*(\d+)\s*s?\s*(\d+)$", n, re.I)
    if m:
        return f"Island {m.group(1)} S{m.group(2)}"
    m = re.match(r"^stage\s*s?\s*(\d+)$", n, re.I)
    if m:
        return f"Stage S{m.group(1)}"
    return n or "?"


def _db_stats(start, end):
    """Wellness, incidents, suspensions, play time and help requests between two dates."""
    a, b = _range_iso(start, end)
    with arena_db.get_db() as conn:
        wc = Counter({r["status"]: r["n"] for r in conn.execute(
            "SELECT status, COUNT(*) AS n FROM wellness_checks WHERE created_at >= ? AND created_at < ? GROUP BY status", (a, b))})
        left = conn.execute("SELECT COUNT(*) FROM wellness_events WHERE event_type='completed_left_arena' AND created_at >= ? AND created_at < ?",
                            (a, b)).fetchone()[0]
        holds = conn.execute("SELECT COUNT(*) FROM wellness_events WHERE event_type='on_hold' AND created_at >= ? AND created_at < ?",
                             (a, b)).fetchone()[0]
        inc_rows = conn.execute("SELECT severity, status FROM incident_reports WHERE created_at >= ? AND created_at < ?", (a, b)).fetchall()
        help_n = conn.execute("SELECT COUNT(*) FROM staff_activity_log WHERE action_type='kiosk_help' AND created_at >= ? AND created_at < ?",
                              (a, b)).fetchone()[0]
        sess = conn.execute("SELECT machine_name, COUNT(*) AS n, COALESCE(SUM(seconds),0) AS s FROM session_times "
                            "WHERE started_at >= ? AND started_at < ? GROUP BY machine_name", (a, b)).fetchall()
    try:
        with arena_db._susp_conn() as conn:
            susp = conn.execute("SELECT suspended_by FROM suspensions WHERE suspended_at >= ? AND suspended_at < ?", (a, b)).fetchall()
    except Exception:
        susp = []
    from .arena_people import WELLNESS_SUSPENDER
    stations = sorted(({"machine": _pretty_station(r["machine_name"]), "sessions": r["n"], "seconds": int(r["s"] or 0)} for r in sess),
                      key=lambda x: -x["seconds"])
    return {
        "wellness": {"total": sum(wc.values()), "completed": wc.get("completed", 0), "refused": wc.get("refused", 0),
                     "left_arena": left, "holds": holds, "missed": wc.get("auto_locked", 0),
                     "auto_suspended": sum(1 for r in susp if (r["suspended_by"] or "") == WELLNESS_SUSPENDER)},
        "incidents": {"total": len(inc_rows), "open": sum(1 for r in inc_rows if (r["status"] or "open") != "resolved"),
                      "high": sum(1 for r in inc_rows if (r["severity"] or "") == "high")},
        "suspensions": len(susp),
        "help_requests": help_n,
        "play_seconds": sum(x["seconds"] for x in stations),
        "sessions": sum(x["sessions"] for x in stations),
        "top_stations": stations[:5],
    }


def build(start=None, end=None):
    """Everything the report shows for one week (defaults to last week)."""
    from .arena_api import _arena_build_analytics, _arena_filter_logs, arena_new_returning
    from .arena_kiosk import load_arena_signins
    if start is None:
        start, end = last_week()
    records = load_arena_signins()
    week = _arena_filter_logs(records, {"from": start.isoformat(), "to": end.isoformat()})
    prev = _arena_filter_logs(records, {"from": (start - timedelta(days=7)).isoformat(), "to": (start - timedelta(days=1)).isoformat()})
    an = _arena_build_analytics(week)
    nr = arena_new_returning(records, week)
    total, prev_total = an["totals"]["total"], len(prev)
    return {
        "start": start, "end": end,
        "checkins": total, "unique": an["totals"]["unique"], "prev_checkins": prev_total,
        "trend_pct": round((total - prev_total) / prev_total * 100) if prev_total else None,
        "new": nr["new"], "returning": nr["returning"],
        "by_day": [d for d in an["by_day"] if start.isoformat() <= d["date"] <= end.isoformat()],
        "busiest_day": an["totals"]["busiest_day"], "peak_hour": an["totals"]["peak_hour"], "peak_slot": an["totals"]["peak_slot"],
        "by_type": an["by_type"], "top_visitors": an["top_visitors"][:5],
        **_db_stats(start, end),
    }


def render(data=None, logo_src=None):
    import email_templates
    return email_templates.weekly_report(data or build(), logo_src=logo_src)


def send(to_list=None, data=None):
    """Send the report to the director list (or the given addresses). Returns how many went out."""
    if not mailer.is_ready():
        return 0
    to_list = to_list if to_list is not None else list(dict.fromkeys(mailer.email_settings().get("director_emails") or []))
    subject, text, html = render(data)
    sent = 0
    for to in to_list[:25]:
        ok, _err = mailer.send_now(to, subject, text, html, kind="weekly_report", attempts=4)
        sent += 1 if ok else 0
    return sent


def tick(now=None):
    """Called every few seconds by Nova's background loop. Sends last week's report once,
    on Monday from 8 AM, if it's turned on and nobody has sent it for that week yet."""
    now = now or datetime.now()
    if now.weekday() != SEND_WEEKDAY or now.hour < SEND_HOUR:
        return False
    if not mailer.email_settings().get("weekly_report"):
        return False
    start, end = last_week(now.date())
    key = start.isoformat()
    with _lock:
        st = load_json_file(STATE_FILE, {}) or {}
        if st.get("last_week") == key:
            return False
        st.update(last_week=key, sent_at=now.isoformat(timespec="seconds"))
        save_json_file(STATE_FILE, st)          # claim the week first, so it can never go out twice
    def _go():
        try:
            n = send(data=build(start, end))
            logger.info(f"[WEEKLY REPORT] sent the report for {start} to {end} to {n} address(es)")
        except Exception as e:
            logger.warning(f"[WEEKLY REPORT] failed: {e}")
    threading.Thread(target=_go, daemon=True).start()
    return True
