"""Student profiles, incident reports (+ email notices), wellness checks.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta
from flask import make_response, jsonify, request, send_from_directory, session
import os
import re
import threading
import uuid

from equipment_db import get_checkouts_for_student
import arena_db
import email_templates
import mailer
import puid_db

from .core import (
    api_auth_required, api_perm_required, app, DATA_DIR, has_perm, _is_full_access_user, log_activity,
    logger, queue_discord_notification,
)
from .ggleap import (
    _arena_cancel_session_internal, _arena_live_sessions_by_email, _arena_pc_occupants,
    GGLEAP_DAILY_LIMIT, _ggleap_get_machines, _ggleap_set_screen_lock, _ggleap_usage,
    _ggleap_usage_lock, _ggleap_usage_today, _is_kiosk_pc, _pc_human_unlocked, _pc_lock_message,
    _pc_we_locked, _save_arena_occupants,
)
from .site_hooks import add_live_notification
from .arena_kiosk import (
    _arena_kiosk_cfg, _arena_kiosk_online, _clean_str, load_arena_config, load_arena_state,
)


# -- Arena students (profiles + notes) -------------------------------------

def _arena_staff_name():
    _u = session.get('dashboard_user') or {}
    return _u.get('display_name') or _u.get('username') or 'Staff'


@app.route('/api/arena/students')
@api_perm_required('page.arena_students')
def api_arena_students():
    """Every distinct student from the sign-in history + note counts + flag status."""
    from .arena_public import _norm_email
    query = request.args.get("q", "")
    students = arena_db.list_students(query)
    watch = {(_norm_email(w.get("email"))): w.get("mode") for w in arena_db.watchlist_all()}
    live = _arena_live_sessions_by_email()
    suspended = arena_db.suspended_hashes()
    for s in students:
        em = _norm_email(s.get("email"))
        s["status"] = watch.get(em, "")  # '', 'watch', or 'ban'
        s["live"] = em in live           # currently logged in on a station
        s["suspended"] = arena_db._email_hash(em) in suspended
    return jsonify({"success": True, "students": students})


@app.route('/api/arena/student')
@api_perm_required('page.arena_students')
def api_arena_student():
    """Full profile for one student: visits, notes, incidents, watch/ban status, flags."""
    from .arena_public import _arena_recent_flags, _arena_watch_entry, _norm_email
    email = _norm_email(request.args.get("email"))
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email is required."}), 400
    visits = arena_db.get_visits(email, limit=100)
    notes = arena_db.get_notes(email)
    incidents = arena_db.get_incidents_for(email)
    can_clear = _can_clear_student_records()
    if not has_perm('arena.reports_all') and not can_clear:
        me = _arena_staff_name()
        incidents = [i for i in incidents if (i.get("author") or "") == me]
    w = _arena_watch_entry(None, email)
    flags = [f for f in _arena_recent_flags(200) if _norm_email(f.get("email")) == email]
    session_times = arena_db.get_session_times_for(email, limit=60)
    session_summary = arena_db.get_session_time_summary(email)
    live_session = _arena_live_sessions_by_email().get(email)
    wellness_history = []
    wellness_refusal_count = 0
    wellness_reset_info = None
    if has_perm('page.arena_wellness') or can_clear:
        wellness_history = arena_db.get_wellness_history_for(email)
        wellness_refusal_count = arena_db.count_refusals_since_reset(email)
        wellness_reset_info = arena_db.get_wellness_reset_info(email)
    name = ""
    for v in visits:
        if v.get("name"):
            name = v["name"]
            break
    equipment_checkouts = []
    if has_perm('page.arena_inventory'):
        equipment_checkouts = get_checkouts_for_student(email, name)
    try:
        pride_card = puid_db.card_info(email)
    except Exception as e:                   # the profile still opens without the badge
        logger.warning(f"[STUDENT] Pride Card check failed: {type(e).__name__}")
        pride_card = None
    return jsonify({
        "success": True,
        "profile": {
            "email": email,
            "name": name,
            "visit_count": len(visits),
            "first_at": visits[-1]["signed_in_at"] if visits else None,
            "last_at": visits[0]["signed_in_at"] if visits else None,
            "status": (w.get("mode") if w else ""),
            "status_reason": (w.get("reason") if w else ""),
            "visits": visits,
            "notes": notes,
            "incidents": incidents,
            "flags": flags,
            "session_times": session_times,
            "session_summary": session_summary,
            "live_session": live_session,
            "wellness_history": wellness_history,
            "wellness_refusal_count": wellness_refusal_count,
            "wellness_reset_info": wellness_reset_info,
            "equipment_checkouts": equipment_checkouts,
            "suspension": arena_db.suspension_active(email),
            "suspension_history": arena_db.suspension_history(email),
            "can_suspend": _is_full_access_user(),
            "can_clear": can_clear,
            "standing": arena_db.standing_for_email(email),
            "pride_card": pride_card,        # {saved_at, last_scan} when a card is on file, else None
        },
    })


@app.route('/api/arena/student/note', methods=['POST'])
@api_perm_required('arena.notes')
def api_arena_student_note_add():
    from .arena_public import _norm_email
    data = request.get_json(silent=True) or {}
    email = _norm_email(data.get("email"))
    note = _clean_str(data.get("note"), 1000)
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email is required."}), 400
    if not note:
        return jsonify({"success": False, "error": "Note text is required."}), 400
    name = _clean_str(data.get("name"), 120)
    ntype = _clean_str(data.get("type"), 30) or "general"
    nid = arena_db.add_note(email, name, note, ntype, _arena_staff_name())
    log_activity("arena_student_note", "arena", f"{_arena_staff_name()} noted {email}: {note[:60]}")
    return jsonify({"success": True, "id": nid, "notes": arena_db.get_notes(email)})


@app.route('/api/arena/student/note/<nid>', methods=['DELETE'])
@api_perm_required('arena.notes')
def api_arena_student_note_delete(nid):
    arena_db.delete_note(nid)
    return jsonify({"success": True})


@app.route('/api/arena/student', methods=['DELETE'])
@api_perm_required('arena.students_manage')
def api_arena_student_delete():
    """Delete a student's entire record (all sign-ins + notes)."""
    from .arena_public import _norm_email
    email = _norm_email(request.args.get("email"))
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email is required."}), 400
    visits, notes = arena_db.delete_student(email)
    try:
        puid_db.delete_by_email(email)      # their saved Pride Card goes with the record
    except Exception as e:
        logger.warning(f"[STUDENT DELETE] Card delete failed: {e}")
    log_activity("arena_student_delete", "arena", f"{_arena_staff_name()} deleted {email} ({visits} visits, {notes} notes)")
    arena_db.log_staff_action(_arena_staff_name(), "student_delete", email, f"Deleted student record ({visits} visits, {notes} notes)")
    return jsonify({"success": True, "deleted_visits": visits, "deleted_notes": notes})


@app.route('/api/arena/student/edit', methods=['POST'])
@api_perm_required('arena.students_manage')
def api_arena_student_edit():
    """Edit a student's name and/or email across all their records + PUID entry."""
    from .arena_public import _norm_email
    data = request.get_json(silent=True) or {}
    email = _norm_email(data.get("email"))
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email is required."}), 400
    new_name = _clean_str(data.get("name"), 120)
    new_email = _norm_email(data.get("new_email")) if data.get("new_email") else None
    if new_email and "@" not in new_email:
        return jsonify({"success": False, "error": "Enter a valid new email."}), 400
    if not new_name and not new_email:
        return jsonify({"success": False, "error": "Nothing to update."}), 400
    if new_email and new_email != email and arena_db.suspension_active(email):
        return jsonify({"success": False, "error": "This student is suspended. An admin needs to lift the suspension "
                                                   "before their email can be changed."}), 409
    arena_db.update_student(email, new_name=new_name or None, new_email=new_email)
    try:
        puid_db.update_by_email(email, new_name=new_name or None, new_email=new_email)
    except Exception as e:
        logger.warning(f"[STUDENT EDIT] PUID sync failed: {e}")
    log_activity("arena_student_edit", "arena",
                 f"{_arena_staff_name()} edited student {email}" + (f" ? {new_email}" if new_email else ""))
    arena_db.log_staff_action(_arena_staff_name(), "student_edit", email, f"Edited student {email}" + (f" -> {new_email}" if new_email else ""))
    return jsonify({"success": True, "email": new_email or email, "name": new_name})


@app.route('/api/arena/student/reset', methods=['POST'])
@api_perm_required('arena.students_manage')
def api_arena_student_reset():
    """Reset a student's account: clears their saved PUID registration so they
    re-register on their next scan. Visit history is preserved."""
    from .arena_public import _norm_email
    data = request.get_json(silent=True) or {}
    email = _norm_email(data.get("email"))
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email is required."}), 400
    removed = 0
    try:
        removed = puid_db.delete_by_email(email)
    except Exception as e:
        logger.warning(f"[STUDENT RESET] PUID delete failed: {e}")
    log_activity("arena_student_reset", "arena", f"{_arena_staff_name()} reset account for {email}")
    arena_db.log_staff_action(_arena_staff_name(), "student_reset", email, f"Reset PUID registration for {email}")
    return jsonify({"success": True, "reset": bool(removed), "email": email})


# -- Suspensions (admins only) ------------------------------------------------
# A suspended student can't check in at a kiosk, sign in on a PC, redeem a booking code or
# book online, and staff can't sign them in or book for them, until an admin lifts it.

SUSPENDED_KIOSK_MESSAGE = "Your arena access is on hold. Please see the staff member at the front desk."
SUSPENDED_WELLNESS_KIOSK_MESSAGE = ("Your arena access is on hold because of refused wellness checks. Please meet with one of the "
                                    "directors of the PNW Esports Program to get it lifted. A staff member at the front desk can help.")


def _student_name_for(email):
    for v in arena_db.get_visits(email, limit=10):
        if v.get("name"):
            return v["name"]
    return ""


def _live_machine_uuid(email):
    """The PC this student is logged in on right now, if any."""
    from .arena_public import _norm_email
    from .ggleap import _arena_session_track
    for uid, tr in list(_arena_session_track.items()):
        if _norm_email(tr.get("email")) == email:
            return uid
    return None


def _suspend_cancel_bookings(email, staff):
    """Cancel every upcoming booking / event request for this email. Returns how many."""
    import time as _time
    import booking_db
    now_ts, n = int(_time.time()), 0
    now_iso = datetime.now().isoformat(timespec="seconds")
    for bk in booking_db.history_for_email(email, limit=100):
        if bk.get("status") in ("booked", "pending", "approved") and int(bk.get("end_ts") or 0) > now_ts:
            booking_db.update(bk["id"], status="cancelled", cancelled_at=now_iso, cancelled_by=staff,
                              cancel_reason="Arena access suspended")
            n += 1
    return n


def _send_now_then_retry(to, subject, text, html_body, kind):
    """Try once right away so the admin sees the real result; if that fails, keep
    retrying in the background. Returns (sent_now, error)."""
    if not mailer.is_ready():
        return False, "Email isn't set up on this server, so no email was sent."
    ok, err = mailer.send_now(to, subject, text, html_body, kind=kind, attempts=1)
    if not ok and err and "refused" not in err and "rejected" not in err:
        mailer.send_async(to, subject, text, html_body, kind=kind)
        err += " (Nova will keep retrying in the background.)"
    return ok, err


@app.route('/api/arena/student/suspend', methods=['POST'])
@api_auth_required
def api_arena_student_suspend():
    """Admins: lock a student's arena access, with a reason, and email them about it."""
    from .arena_public import _norm_email
    from .ggleap import _arena_cancel_session_internal
    import email_templates
    if not _is_full_access_user():
        return jsonify({"success": False, "error": "Only admins can suspend students."}), 403
    data = request.get_json(silent=True) or {}
    email = _norm_email(data.get("email"))
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email is required."}), 400
    reason = _clean_str(data.get("reason"), 500)
    if len(reason) < 5:
        return jsonify({"success": False, "error": "Please write the reason. The student will see it in their email."}), 400
    if arena_db.suspension_active(email):
        return jsonify({"success": False, "error": "This student is already suspended."}), 409
    name = _clean_str(data.get("name"), 120) or _student_name_for(email)
    staff = _arena_staff_name()
    rec = arena_db.suspension_add(email, name, reason, staff)
    if not rec:
        return jsonify({"success": False, "error": "This student is already suspended."}), 409

    cancelled = 0
    if data.get("cancel_bookings", True) is not False:
        try:
            cancelled = _suspend_cancel_bookings(email, staff)
        except Exception as e:
            logger.warning(f"[SUSPEND] cancelling bookings for {email} failed: {e}")
    session_result = None
    if data.get("end_session"):
        uid = _live_machine_uuid(email)
        if uid:
            ok, action, mname, err = _arena_cancel_session_internal(uid)
            session_result = {"ok": bool(ok), "machine": mname, "action": action, "error": err}
    emailed, email_error = False, None
    if data.get("notify", True) is not False:
        subject, text, html_body = email_templates.student_suspended(name=name, reason=reason, bookings_cancelled=cancelled)
        emailed, email_error = _send_now_then_retry(email, subject, text, html_body, "suspension")
    arena_db.suspension_update(rec["id"], emailed=emailed, bookings_cancelled=cancelled)

    detail = f"Suspended {name or email}: {reason}" + (f" ({cancelled} booking(s) cancelled)" if cancelled else "")
    log_activity("arena_student_suspend", "arena", f"{staff} suspended {email}")
    from .site_hooks import notify_directors, current_viewer_key
    notify_directors("suspension", "Student suspended", f"{staff} suspended {name or email}: {reason}",
                     link=f"/arena/students#profile={email}", dedupe_key=f"suspend:{rec['id']}", actor_key=current_viewer_key())
    arena_db.log_staff_action(staff, "student_suspend", email, detail)
    return jsonify({"success": True, "suspension": arena_db.suspension_active(email), "emailed": emailed,
                    "email_error": email_error, "bookings_cancelled": cancelled, "session": session_result})


@app.route('/api/arena/student/suspend/preview')
@api_auth_required
def api_arena_student_suspend_preview():
    """Admins: the exact email the student will get, with the reason typed so far."""
    import email_templates
    if not _is_full_access_user():
        return jsonify({"success": False, "error": "Admins only"}), 403
    name = _clean_str(request.args.get("name"), 120) or "Student"
    if request.args.get("kind") == "lift":
        _s, _t, html_body = email_templates.student_reinstated(name=name, note=_clean_str(request.args.get("note"), 500),
                                                               logo_src="/static/images/pnw-logo.png")
    else:
        _s, _t, html_body = email_templates.student_suspended(
            name=name, reason=_clean_str(request.args.get("reason"), 500) or "(The reason you write will appear here.)",
            bookings_cancelled=int(request.args.get("bookings") or 0) if str(request.args.get("bookings") or "0").isdigit() else 0,
            logo_src="/static/images/pnw-logo.png")
    resp = make_response(html_body)
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/arena/student/unsuspend', methods=['POST'])
@api_auth_required
def api_arena_student_unsuspend():
    """Admins: lift a suspension (optionally with a note), and let the student know."""
    from .arena_public import _norm_email
    import email_templates
    if not _is_full_access_user():
        return jsonify({"success": False, "error": "Only admins can lift a suspension."}), 403
    data = request.get_json(silent=True) or {}
    email = _norm_email(data.get("email"))
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email is required."}), 400
    note = _clean_str(data.get("note"), 500)
    staff = _arena_staff_name()
    rec = arena_db.suspension_lift(email, staff, note)
    if not rec:
        return jsonify({"success": False, "error": "This student isn't suspended."}), 404
    strikes_reset = False
    if (rec.get("suspended_by") or "") == WELLNESS_SUSPENDER:
        arena_db.reset_wellness_record(email, staff, "Wellness suspension lifted" + (f": {note}" if note else ""))
        strikes_reset = True
    emailed, email_error = False, None
    if data.get("notify", True) is not False:
        subject, text, html_body = email_templates.student_reinstated(name=rec.get("name") or _student_name_for(email), note=note)
        emailed, email_error = _send_now_then_retry(email, subject, text, html_body, "reinstated")
    log_activity("arena_student_unsuspend", "arena", f"{staff} lifted the suspension for {email}")
    from .site_hooks import notify_directors, current_viewer_key
    notify_directors("success", "Suspension lifted", f"{staff} lifted the suspension for {rec.get('name') or email}."
                     + (f" Note: {note}" if note else ""), link=f"/arena/students#profile={email}",
                     dedupe_key=f"unsuspend:{rec['id']}", actor_key=current_viewer_key())
    arena_db.log_staff_action(staff, "student_unsuspend", email,
                              f"Lifted suspension for {rec.get('name') or email}" + (f": {note}" if note else "")
                              + (" (wellness strikes reset)" if strikes_reset else ""))
    return jsonify({"success": True, "emailed": emailed, "email_error": email_error, "strikes_reset": strikes_reset})


# -- Arena incident reports ------------------------------------------------

def _arena_visible_incidents():
    """Incidents the current user may see: all if 'arena.reports_all', else only their own."""
    incidents = arena_db.list_incidents()
    if not has_perm('arena.reports_all'):
        me = _arena_staff_name()
        incidents = [i for i in incidents if (i.get("author") or "") == me]
    return incidents


def _arena_can_edit_incident(rid):
    """True if the user can resolve/delete this incident (owner or reports_all).
    Reads one row's author - no decrypting the whole report list."""
    exists, author = arena_db.get_incident_author(rid)
    if not exists:
        return False
    return has_perm('arena.reports_all') or author == _arena_staff_name()


def _can_clear_student_records():
    """Admins and the Directors group can clear incident reports and suspension history
    from a student's profile. Nobody else (student workers included)."""
    if _is_full_access_user():
        return True
    try:
        from .site_hooks import _viewer
        return bool(_viewer()[1])
    except Exception:
        return False


def _arena_can_view_incident(rid):
    # Same rule as the list: everything with reports_all, otherwise your own reports.
    # Directors can also open any report (they can clear them from a profile).
    return _arena_can_edit_incident(rid) or (_can_clear_student_records() and arena_db.get_incident_author(rid)[0])


INCIDENT_TYPES = {"behavior", "fight", "damage", "stolen_equipment", "damaged_equipment",
                   "theft", "medical", "policy", "other"}
INCIDENT_ACTIONS = {"", "verbal_warning", "written_warning", "suspended_access", "banned",
                     "security_notified", "no_action", "other"}
INCIDENT_EVIDENCE_DIR = os.path.join(DATA_DIR, "incident_evidence")
INCIDENT_EVIDENCE_MAX_BYTES = 8 * 1024 * 1024
INCIDENT_EVIDENCE_EXTS = {"png", "jpg", "jpeg", "webp"}


def _incident_evidence_dir(rid):
    d = os.path.join(INCIDENT_EVIDENCE_DIR, rid)
    os.makedirs(d, exist_ok=True)
    return d


def _clean_cost(value):
    """Keep only digits and a single decimal point, cap to a sane length."""
    s = re.sub(r'[^0-9.]', '', str(value or ""))[:20]
    return s


@app.route('/api/arena/incidents')
@api_perm_required('page.arena_reports')
def api_arena_incidents():
    return jsonify({"success": True, "incidents": _arena_visible_incidents(),
                    "can_see_all": has_perm('arena.reports_all')})


@app.route('/api/arena/incidents', methods=['POST'])
@api_perm_required('arena.reports')
def api_arena_incident_create():
    from .arena_public import _norm_email
    data = request.get_json(silent=True) or {}
    title = _clean_str(data.get("title"), 140)
    desc = _clean_str(data.get("description"), 4000)
    if not title:
        return jsonify({"success": False, "error": "A title is required."}), 400
    if not data.get("confirmed_accurate"):
        return jsonify({"success": False, "error": "You must confirm this report is accurate before filing it."}), 400
    itype = _clean_str(data.get("type"), 30) or "other"
    if itype not in INCIDENT_TYPES:
        itype = "other"
    severity = data.get("severity") if data.get("severity") in ("low", "medium", "high") else "low"
    priority = data.get("priority") if data.get("priority") in ("normal", "urgent") else "normal"
    action_taken = _clean_str(data.get("action_taken"), 30)
    if action_taken not in INCIDENT_ACTIONS:
        action_taken = ""
    involved_email = _norm_email(data.get("involved_email"))
    rid = arena_db.add_incident(
        title, itype, severity, desc, _arena_staff_name(),
        involved_name=_clean_str(data.get("involved_name"), 120),
        involved_email=involved_email,
        incident_date=_clean_str(data.get("incident_date"), 40),
        location=_clean_str(data.get("location"), 80),
        priority=priority,
        second_name=_clean_str(data.get("second_name"), 120),
        second_email=_norm_email(data.get("second_email")),
        witnesses=_clean_str(data.get("witnesses"), 1000),
        staff_assisted=_clean_str(data.get("staff_assisted"), 300),
        action_taken=action_taken,
        follow_up_needed=bool(data.get("follow_up_needed")),
        follow_up_notes=_clean_str(data.get("follow_up_notes"), 2000),
        follow_up_due=_clean_str(data.get("follow_up_due"), 40),
        injury_involved=bool(data.get("injury_involved")),
        weapon_involved=bool(data.get("weapon_involved")),
        police_notified=bool(data.get("police_notified")),
        police_case_number=_clean_str(data.get("police_case_number"), 60),
        related_equipment=_clean_str(data.get("related_equipment"), 200),
        estimated_cost=_clean_cost(data.get("estimated_cost")),
        stolen_items=_clean_str(data.get("stolen_items"), 1000),
        tags=_clean_str(data.get("tags"), 300),
        confirmed_accurate=True,
    )
    repeat_count = arena_db.count_prior_incidents(involved_email, exclude_id=rid) if involved_email else 0
    from .site_hooks import notify_directors, current_viewer_key
    urgent = priority == "urgent" or severity == "high" or data.get("weapon_involved")
    who = _clean_str(data.get("involved_name"), 120)
    notify_directors("incident", ("Urgent incident report" if urgent else "New incident report"),
                     f"{_arena_staff_name()} filed \u201c{title}\u201d ({severity} severity{', urgent' if priority == 'urgent' else ''})"
                     + (f" about {who}" if who else "") + ".",
                     link=f"/arena/reports#report-{rid}", dedupe_key=f"incident:{rid}", actor_key=current_viewer_key())
    if data.get("auto_notify") and urgent:
        queue_discord_notification({
            "type": "arena_incident_alert",
            "title": title,
            "severity": severity,
            "priority": priority,
            "author": _arena_staff_name(),
        })
    log_activity("arena_incident", "arena", f"{_arena_staff_name()} filed incident: {title}")
    arena_db.log_staff_action(_arena_staff_name(), "incident_filed", title, f"Filed incident report: {title} ({severity} severity)")
    emailed = _email_incident_all(rid, data, title, itype, severity, priority, desc, action_taken, involved_email, repeat_count)
    return jsonify({"success": True, "id": rid, "repeat_count": repeat_count, "incidents": _arena_visible_incidents(), "emailed": emailed})


def _email_incident_to_student(rid, email, name, title, itype, when, location, action_taken):
    """Tell a student an incident report was filed about them (Settings > Email & Notifications).
    The staff description and internal notes are never included."""
    if not email or not mailer.email_settings().get("student_incident") or not mailer.is_ready():
        return False
    import email_templates
    subject, text, html_body = email_templates.incident_student(rid=rid, name=name, title=title, itype=itype, when=when,
                                                                location=location, action_taken=action_taken)
    ok = mailer.send_async(email, subject, text, html_body, kind="incident_student")
    if ok:
        arena_db.log_staff_action(_arena_staff_name(), "incident_emailed", title, f"Incident notice emailed to {email}")
    return ok


def _email_incident_all(rid, data, title, itype, severity, priority, desc, action_taken, involved_email, repeat_count):
    """Email everyone named on the report, then every director on the incident list.
    Returns True if at least one student was emailed. Never raises."""
    from .arena_public import _norm_email
    from .signage import SIGNAGE_PUBLIC_URL
    import email_templates
    try:
        when = _clean_str(data.get("incident_date"), 40)
        location = _clean_str(data.get("location"), 80)
        people = [(involved_email, _clean_str(data.get("involved_name"), 120)),
                  (_norm_email(data.get("second_email")), _clean_str(data.get("second_name"), 120))]
        emailed = []
        for em, nm in people:
            if em and em not in emailed and _email_incident_to_student(rid, em, nm, title, itype, when, location, action_taken):
                emailed.append(em)
        s = mailer.email_settings()
        directors = [d for d in (s.get("director_emails") or []) if d] if s.get("director_incident") else []
        if directors and mailer.is_ready():
            subject, text, html_body = email_templates.incident_director(
                rid=rid, title=title, itype=itype, severity=severity, priority=priority, description=desc,
                filed_by=_arena_staff_name(), involved_name=_clean_str(data.get("involved_name"), 120), involved_email=involved_email,
                second_name=_clean_str(data.get("second_name"), 120), second_email=_norm_email(data.get("second_email")),
                when=when, location=location, action_taken=action_taken, witnesses=_clean_str(data.get("witnesses"), 1000),
                staff_assisted=_clean_str(data.get("staff_assisted"), 300), injury=bool(data.get("injury_involved")),
                weapon=bool(data.get("weapon_involved")), police=bool(data.get("police_notified")),
                police_case=_clean_str(data.get("police_case_number"), 60), follow_up=bool(data.get("follow_up_needed")),
                follow_up_due=_clean_str(data.get("follow_up_due"), 40), follow_up_notes=_clean_str(data.get("follow_up_notes"), 2000),
                equipment=_clean_str(data.get("related_equipment"), 200), cost=str(_clean_cost(data.get("estimated_cost")) or ""),
                stolen=_clean_str(data.get("stolen_items"), 1000), repeat_count=repeat_count,
                students_emailed=emailed, include_description=bool(s.get("director_include_description", True)),
                nova_url=SIGNAGE_PUBLIC_URL)
            for d in directors:
                mailer.send_async(d, subject, text, html_body, kind="incident_director")
            arena_db.log_staff_action(_arena_staff_name(), "incident_emailed_directors", title,
                                       f"Incident report emailed to {len(directors)} director(s)")
        return bool(emailed)
    except Exception as e:
        logger.warning(f"[EMAIL] incident emails for {rid} failed: {e}")
        return False


def _html_escape(s):
    import html as _h
    return _h.escape(str(s or ""))


@app.route('/api/email/status')
@api_auth_required
def api_email_status():
    if not _is_full_access_user():
        return jsonify({"success": False, "error": "Admins only"}), 403
    return jsonify({"success": True, **mailer.status()})


@app.route('/api/email/test', methods=['POST'])
@api_auth_required
def api_email_test():
    """Admins: send a test email to check the setup. Waits for the result so you see the real error."""
    from .arena_public import _norm_email
    if not _is_full_access_user():
        return jsonify({"success": False, "error": "Admins only"}), 403
    data = request.get_json(silent=True) or {}
    kind = data.get("kind") or "test"
    if kind != "test" and kind not in EMAIL_SAMPLE_KINDS:
        return jsonify({"success": False, "error": "Unknown email type"}), 400
    if data.get("to") == "directors":
        targets = list(mailer.email_settings().get("director_emails") or [])
        if not targets:
            return jsonify({"success": False, "error": "Add at least one director email first (Incident reports card)."}), 400
    else:
        to = _norm_email(data.get("to"))
        if not to or "@" not in to:
            return jsonify({"success": False, "error": "Enter an email address to send the test to"}), 400
        targets = [to]
    if kind == "test":
        subject, text, html_body = ("Nova email test", "Email from Nova is working." + mailer.text_footer(),
                                    mailer.render("Email is working", mailer.paragraph(
                                        "This is a test email from Nova. If you can read this, email notifications are set up correctly.")))
    else:
        subject, text, html_body = _email_sample(kind)
        subject = "Sample: " + subject
    results = []
    for t in targets[:25]:
        ok, err = mailer.send_now(t, subject, text, html_body, kind="test" if kind == "test" else "sample")
        results.append({"to": t, "ok": ok, "error": err})
    sent = [r["to"] for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]
    log_activity("email_test", "settings", f"Test email ({kind}) to {', '.join(targets)}: "
                 + (f"{len(sent)} sent" + (f", {len(failed)} failed" if failed else "")))
    return jsonify({"success": not failed, "error": "; ".join(f"{r['to']}: {r['error']}" for r in failed) or None,
                    "results": results, "sent": sent})


# ---- Email settings (Settings > Nova > Email & Notifications) + previews ----

EMAIL_SAMPLE_KINDS = {
    "incident_student": "Incident notice (to the student)",
    "incident_director": "New incident report (to directors)",
    "booking_confirmed": "Booking confirmed",
    "event_received": "Event request received",
    "event_approved": "Event approved",
    "event_declined": "Event declined",
    "booking_cancelled": "Booking cancelled",
    "student_suspended": "Access suspended (to the student)",
    "student_reinstated": "Access restored (to the student)",
    "student_suspended_wellness": "Suspended after refused wellness checks (to the student)",
    "director_wellness_suspension": "Student suspended after refused wellness checks (to directors)",
    "weekly_report": "Weekly arena report (to directors, last week's real numbers)",
}


def _email_sample(kind, logo_src=None):
    """A realistic example of each email, filled with made-up details."""
    import email_templates as T
    from .signage import SIGNAGE_PUBLIC_URL
    url = SIGNAGE_PUBLIC_URL + "/booking"
    bk = {"name": "Jordan Blake", "email": "jordan@pnw.edu", "code": "482913", "station": "Island 3 · Station 4",
          "day_nice": "Saturday, Nov 15", "day": "Sat", "start_label": "4:00 PM", "end_label": "6:00 PM", "duration_min": 120,
          "group_size": 24, "status": "booked"}
    ev = {"event_name": "Smash Bros. Club Night", "organization": "PNW Smash Club"}
    if kind == "incident_student":
        return T.incident_student(rid="3f2a9c1b7d0e4a55", name="Jordan Blake", title="Food at a station", itype="policy",
                                  when="Nov 14, 2026 2:30 PM", location="Island 2, Station 4", action_taken="verbal_warning", logo_src=logo_src)
    if kind == "incident_director":
        return T.incident_director(rid="3f2a9c1b7d0e4a55", title="Food at a station", itype="policy", severity="medium", priority="normal",
                                   description="Student was eating chips at Island 2. Reminded them of the no-food rule and they put it away.",
                                   filed_by="Kat Seinen", involved_name="Jordan Blake", involved_email="jordan@pnw.edu",
                                   when="Nov 14, 2026 2:30 PM", location="Island 2, Station 4", action_taken="verbal_warning",
                                   repeat_count=1, students_emailed=["jordan@pnw.edu"], nova_url=SIGNAGE_PUBLIC_URL, logo_src=logo_src)
    if kind == "booking_confirmed":
        return T.booking_confirmed(bk=bk, manage_url=url, early_min=15, grace_min=10, logo_src=logo_src)
    if kind == "event_received":
        return T.event_received(bk=bk, details=ev, manage_url=url, logo_src=logo_src)
    if kind in ("event_approved", "event_declined"):
        return T.event_decided(bk=bk, details=ev, approved=kind == "event_approved",
                               reason="" if kind == "event_approved" else "The arena is booked for a Varsity match that night.",
                               manage_url=url, logo_src=logo_src)
    if kind == "student_suspended":
        return T.student_suspended(name="Jordan Blake", reason="Repeated violations of the arena's food and drink policy after two written warnings.",
                                   bookings_cancelled=1, logo_src=logo_src)
    if kind == "weekly_report":
        from .weekly_report import render
        return render(logo_src=logo_src)
    if kind == "student_suspended_wellness":
        return T.student_suspended(name="Jordan Blake", reason="", bookings_cancelled=1, wellness_refusals=3, logo_src=logo_src)
    if kind == "director_wellness_suspension":
        return T.director_wellness_suspension(
            name="Jordan Blake", email="jordan@pnw.edu", count=3, emailed_student=True, bookings_cancelled=1, session_ended=True,
            refusals=[{"when": "Nov 14, 2026 4:10 PM", "station": "Island 2 S4", "staff": "Kat Seinen", "description": "Said they were mid-match and wouldn't stop."},
                      {"when": "Nov 9, 2026 6:45 PM", "station": "Island 5 S1", "staff": "Tristan Hsu", "description": "Refused to talk with staff."},
                      {"when": "Nov 2, 2026 3:20 PM", "station": "Island 2 S2", "staff": "Kat Seinen", "description": "Waved staff away."}],
            logo_src=logo_src)
    if kind == "student_reinstated":
        return T.student_reinstated(name="Jordan Blake", note="Thanks for meeting with Shaun. Please review the arena rules posted at the front desk.",
                                    logo_src=logo_src)
    return T.booking_cancelled(bk=bk, by_staff=True, reason="The arena is closing early for maintenance.", manage_url=url, logo_src=logo_src)


@app.route('/api/settings/email', methods=['GET', 'POST'])
@api_auth_required
def api_settings_email():
    if not _is_full_access_user():
        return jsonify({"success": False, "error": "Admins only"}), 403
    if request.method == 'POST':
        saved, err = mailer.save_email_settings(request.get_json(silent=True) or {})
        if err:
            return jsonify({"success": False, "error": err}), 400
        log_activity("email_settings", "settings", "Updated email & notification settings")
    return jsonify({"success": True, "settings": mailer.email_settings(), "status": mailer.status(),
                    "samples": [[k, v] for k, v in EMAIL_SAMPLE_KINDS.items()], "log": mailer.recent_sends(40)})


@app.route('/api/settings/email/log')
@api_auth_required
def api_settings_email_log():
    """Admins: the last emails Nova tried to send, newest first."""
    if not _is_full_access_user():
        return jsonify({"success": False, "error": "Admins only"}), 403
    return jsonify({"success": True, "log": mailer.recent_sends(40)})


@app.route('/api/email/preview/<kind>')
@api_auth_required
def api_email_preview(kind):
    """Admins: see exactly what an email looks like (sample data), right in the browser."""
    if not _is_full_access_user():
        return jsonify({"success": False, "error": "Admins only"}), 403
    if kind not in EMAIL_SAMPLE_KINDS:
        return jsonify({"success": False, "error": "Unknown email type"}), 404
    _subject, _text, html_body = _email_sample(kind, logo_src="/static/images/pnw-logo.png")
    resp = make_response(html_body)
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/arena/incidents/<rid>/resolve', methods=['POST'])
@api_perm_required('arena.reports')
def api_arena_incident_resolve(rid):
    if not _arena_can_edit_incident(rid):
        return jsonify({"success": False, "error": "You can only manage your own reports."}), 403
    data = request.get_json(silent=True) or {}
    status = data.get("status") if data.get("status") in ("open", "resolved") else "resolved"
    me = _arena_staff_name()
    arena_db.resolve_incident(rid, me, status)
    note = _clean_str(data.get("note"), 2000).strip()
    if note:
        arena_db.add_incident_comment(rid, note, me)
    arena_db.add_incident_comment(rid, "marked this report resolved" if status == "resolved" else "reopened this report", me, kind="system")
    arena_db.log_staff_action(me, "incident_resolved", rid, f"Marked incident {rid} as {status}")
    if data.get("lite"):
        return jsonify({"success": True, "incident": arena_db.get_incident(rid)})
    return jsonify({"success": True, "incidents": _arena_visible_incidents()})


def _delete_incident_and_files(rid):
    """Delete a report, its comments and its photos (database rows and files on disk)."""
    n, stored_names = arena_db.delete_incident(rid)
    evidence_dir = os.path.join(INCIDENT_EVIDENCE_DIR, rid)
    for name in stored_names:
        try:
            os.remove(os.path.join(evidence_dir, name))
        except OSError:
            pass
    try:
        os.rmdir(evidence_dir)
    except OSError:
        pass
    return n


STAFF_EMAIL_SUBJECT_MAX, STAFF_EMAIL_BODY_MAX = 150, 4000


def _staff_email_parts(data):
    """(email, name, subject, message, error) from the compose box."""
    from .arena_public import _norm_email
    email = _norm_email(data.get("email"))
    if not email or "@" not in email:
        return None, None, None, None, "This student doesn't have a valid email address."
    subject = " ".join(_clean_str(data.get("subject"), STAFF_EMAIL_SUBJECT_MAX).split())
    message = (data.get("message") if isinstance(data.get("message"), str) else "").strip()[:STAFF_EMAIL_BODY_MAX]
    name = _clean_str(data.get("name"), 120) or _student_name_for(email) or ""
    return email, name, subject, message, None


@app.route('/api/arena/student/email/preview', methods=['POST'])
@api_auth_required
def api_arena_student_email_preview():
    """Admins: exactly what the student will receive (rendered, nothing sent)."""
    if not has_perm('arena.email_students'):
        return jsonify({"success": False, "error": "You don't have permission to email students."}), 403
    email, name, subject, message, err = _staff_email_parts(request.get_json(silent=True) or {})
    if err:
        return jsonify({"success": False, "error": err}), 400
    subj, _text, html_body = email_templates.staff_message(name=name, subject=subject or "(no subject yet)",
                                                           message=message or "Your message will appear here.",
                                                           sender=_arena_staff_name(), logo_src="/static/images/pnw-logo.png")
    return jsonify({"success": True, "html": html_body, "subject": subj, "to": email})


@app.route('/api/arena/student/email', methods=['POST'])
@api_auth_required
def api_arena_student_email():
    """Staff with "Email students" (Student Workers, directors, admins): send a student an email from their profile. Waits for the mail server so the
    admin sees whether it really went out. Logged in the Staff Log and the delivery log."""
    if not has_perm('arena.email_students'):
        return jsonify({"success": False, "error": "You don't have permission to email students."}), 403
    if not mailer.is_ready():
        return jsonify({"success": False, "error": "Email isn't set up on this server yet."}), 503
    email, name, subject, message, err = _staff_email_parts(request.get_json(silent=True) or {})
    if err:
        return jsonify({"success": False, "error": err}), 400
    if len(subject) < 3:
        return jsonify({"success": False, "error": "Add a subject."}), 400
    if len(message) < 5:
        return jsonify({"success": False, "error": "Write a message first."}), 400
    staff = _arena_staff_name()
    subj, text, html_body = email_templates.staff_message(name=name, subject=subject, message=message, sender=staff)
    ok, send_err = mailer.send_now(email, subj, text, html_body, kind="staff_message", attempts=3)
    if not ok:
        return jsonify({"success": False, "error": f"It didn't send: {send_err}"}), 502
    arena_db.log_staff_action(staff, "student_emailed", email, f"Emailed {name or email}: {subject}")
    log_activity("arena_student_emailed", "arena", f"{staff} emailed {email}: {subject}")
    return jsonify({"success": True, "to": email})


@app.route('/api/arena/student/clear', methods=['POST'])
@api_auth_required
def api_arena_student_clear():
    """Admins + Directors: clear incident reports and/or finished suspensions from a profile.
    Body: {email, incidents: [ids] | "all", suspensions: [ids] | "all", wellness: [ids] | "all"}.
    Only records that belong to this student are touched; an active suspension is never removed
    (lift it first). The Staff Log keeps its history and gets one line saying who cleared what."""
    from .arena_public import _norm_email
    if not _can_clear_student_records():
        return jsonify({"success": False, "error": "Only admins and directors can clear records."}), 403
    data = request.get_json(silent=True) or {}
    email = _norm_email(data.get("email"))
    if not email or "@" not in email:
        return jsonify({"success": False, "error": "A valid email is required."}), 400

    want_inc, want_sus, want_wc = data.get("incidents") or [], data.get("suspensions") or [], data.get("wellness") or []
    mine_inc = {i["id"]: i for i in arena_db.get_incidents_for(email)}
    mine_sus = {h["id"]: h for h in arena_db.suspension_history(email, limit=500)}
    inc_ids = list(mine_inc) if want_inc == "all" else [i for i in want_inc if i in mine_inc] if isinstance(want_inc, list) else []
    sus_ids = list(mine_sus) if want_sus == "all" else [i for i in want_sus if i in mine_sus] if isinstance(want_sus, list) else []
    active = [i for i in sus_ids if mine_sus[i]["active"]]
    if active and want_sus != "all":
        return jsonify({"success": False, "error": "That suspension is still active. Lift it first, then clear it."}), 409
    sus_ids = [i for i in sus_ids if not mine_sus[i]["active"]]
    mine_wc = {w["id"]: w for w in arena_db.get_wellness_history_for(email)}
    wc_ids = list(mine_wc) if want_wc == "all" else [i for i in want_wc if i in mine_wc] if isinstance(want_wc, list) else []
    wc_busy = [i for i in wc_ids if mine_wc[i].get("status") in arena_db.WELLNESS_ACTIVE_STATUSES]
    if wc_busy and want_wc != "all":
        return jsonify({"success": False, "error": "That wellness check is still in progress. Finish it first, then clear it."}), 409
    wc_ids = [i for i in wc_ids if i not in wc_busy]
    if not inc_ids and not sus_ids and not wc_ids:
        return jsonify({"success": False, "error": "Nothing to clear."}), 400

    removed_inc = sum(1 for rid in inc_ids if _delete_incident_and_files(rid))
    removed_sus = sum(arena_db.suspension_delete(sid) for sid in sus_ids)
    removed_wc = arena_db.delete_wellness_checks(wc_ids)
    staff = _arena_staff_name()
    name = (next(iter(mine_inc.values()), {}).get("involved_name") or next(iter(mine_sus.values()), {}).get("name")
            or _student_name_for(email) or email)
    parts = []
    if removed_inc:
        titles = ", ".join(f"\u201c{mine_inc[r]['title']}\u201d" for r in inc_ids[:5]) + (" and more" if len(inc_ids) > 5 else "")
        parts.append(f"{removed_inc} incident report{'s' if removed_inc != 1 else ''} ({titles})")
    if removed_sus:
        parts.append(f"{removed_sus} past suspension{'s' if removed_sus != 1 else ''}")
    if removed_wc:
        parts.append(f"{removed_wc} wellness check{'s' if removed_wc != 1 else ''}")
    detail = f"Cleared {', '.join(parts[:-1]) + ' and ' + parts[-1] if len(parts) > 1 else parts[0]} from {name}'s profile"
    arena_db.log_staff_action(staff, "student_records_cleared", email, detail)
    log_activity("arena_student_records_cleared", "arena", f"{staff}: {detail}")
    return jsonify({"success": True, "incidents_removed": removed_inc, "suspensions_removed": removed_sus,
                    "wellness_removed": removed_wc, "kept_active": len(active) if want_sus == "all" else 0,
                    "wellness_kept_active": len(wc_busy) if want_wc == "all" else 0})


@app.route('/api/arena/incidents/<rid>', methods=['DELETE'])
@api_perm_required('arena.reports')
def api_arena_incident_delete(rid):
    if not _arena_can_edit_incident(rid):
        return jsonify({"success": False, "error": "You can only delete your own reports."}), 403
    _delete_incident_and_files(rid)
    arena_db.log_staff_action(_arena_staff_name(), "incident_deleted", rid, f"Deleted incident report {rid}")
    return jsonify({"success": True, "incidents": _arena_visible_incidents()})


def _incident_detail(rid):
    inc = arena_db.get_incident(rid)
    if not inc:
        return None
    related = arena_db.related_incidents(inc.get("involved_email"), exclude_id=rid) if inc.get("involved_email") else []
    if not has_perm('arena.reports_all'):
        me = _arena_staff_name()
        related = [r for r in related if r.get("author") == me]
    return {"incident": inc, "comments": arena_db.list_incident_comments(rid),
            "attachments": arena_db.list_incident_attachments(rid), "related": related,
            "can_edit": _arena_can_edit_incident(rid), "can_comment": has_perm('arena.reports'),
            "can_moderate": has_perm('arena.reports_all'), "me": _arena_staff_name()}


@app.route('/api/arena/incidents/<rid>')
@api_perm_required('page.arena_reports')
def api_arena_incident_detail(rid):
    """Everything the full-screen report viewer needs, in one request."""
    if not _arena_can_view_incident(rid):
        return jsonify({"success": False, "error": "Report not found or no access."}), 404
    return jsonify(dict(success=True, **_incident_detail(rid)))


_INC_FIELD_LABELS = {"severity": "severity", "priority": "priority", "type": "type", "action_taken": "action taken",
                     "follow_up_needed": "follow-up", "follow_up_due": "follow-up date", "tags": "tags"}


@app.route('/api/arena/incidents/<rid>', methods=['PATCH'])
@api_perm_required('arena.reports')
def api_arena_incident_update(rid):
    """Inline triage edits from the viewer. Each change is written to the timeline."""
    if not _arena_can_edit_incident(rid):
        return jsonify({"success": False, "error": "You can only edit your own reports."}), 403
    data = request.get_json(silent=True) or {}
    f = {}
    if data.get("severity") in ("low", "medium", "high"):
        f["severity"] = data["severity"]
    if data.get("priority") in ("normal", "urgent"):
        f["priority"] = data["priority"]
    if data.get("type") in INCIDENT_TYPES:
        f["type"] = data["type"]
    if "action_taken" in data and _clean_str(data.get("action_taken"), 30) in INCIDENT_ACTIONS:
        f["action_taken"] = _clean_str(data.get("action_taken"), 30)
    if "follow_up_needed" in data:
        f["follow_up_needed"] = bool(data["follow_up_needed"])
    if "follow_up_due" in data:
        f["follow_up_due"] = _clean_str(data.get("follow_up_due"), 40)
    if "tags" in data:
        f["tags"] = _clean_str(data.get("tags"), 300)
    changed = arena_db.update_incident_fields(rid, f)
    if changed is None:
        return jsonify({"success": False, "error": "Report not found."}), 404
    me = _arena_staff_name()
    for k, (old, new) in changed.items():
        if k == "follow_up_needed":
            msg = "marked follow-up as needed" if new else "marked follow-up as done"
        elif k == "tags":
            msg = f"set tags to \u201c{new}\u201d" if new else "cleared the tags"
        else:
            nice = lambda v: str(v or "none").replace("_", " ")
            msg = f"changed {_INC_FIELD_LABELS[k]} from {nice(old)} to {nice(new)}"
        arena_db.add_incident_comment(rid, msg, me, kind="system")
    if changed:
        arena_db.log_staff_action(me, "incident_updated", rid, "Updated incident " + ", ".join(_INC_FIELD_LABELS[k] for k in changed))
    return jsonify(dict(success=True, **_incident_detail(rid)))


@app.route('/api/arena/incidents/<rid>/comments', methods=['POST'])
@api_perm_required('arena.reports')
def api_arena_incident_comment_add(rid):
    if not _arena_can_view_incident(rid):
        return jsonify({"success": False, "error": "Report not found or no access."}), 404
    body = _clean_str((request.get_json(silent=True) or {}).get("body"), 4000).strip()
    if not body:
        return jsonify({"success": False, "error": "Write a comment first."}), 400
    me = _arena_staff_name()
    c = arena_db.add_incident_comment(rid, body, me)
    arena_db.log_staff_action(me, "incident_comment", rid, f"Commented on incident {rid}")
    return jsonify({"success": True, "comment": c, "comments": arena_db.list_incident_comments(rid)})


@app.route('/api/arena/incidents/<rid>/comments/<cid>', methods=['PATCH', 'DELETE'])
@api_perm_required('arena.reports')
def api_arena_incident_comment_change(rid, cid):
    c = arena_db.get_incident_comment(cid)
    if not c or c["incident_id"] != rid or c["kind"] != "comment" or not _arena_can_view_incident(rid):
        return jsonify({"success": False, "error": "Comment not found."}), 404
    me = _arena_staff_name()
    mine = c["author"] == me
    if request.method == 'DELETE':
        if not (mine or has_perm('arena.reports_all')):
            return jsonify({"success": False, "error": "You can only delete your own comments."}), 403
        arena_db.delete_incident_comment(cid)
        if not mine:
            arena_db.add_incident_comment(rid, f"removed a comment by {c['author']}", me, kind="system")
        arena_db.log_staff_action(me, "incident_comment_deleted", rid, f"Deleted a comment on incident {rid}")
    else:
        if not mine:
            return jsonify({"success": False, "error": "You can only edit your own comments."}), 403
        body = _clean_str((request.get_json(silent=True) or {}).get("body"), 4000).strip()
        if not body:
            return jsonify({"success": False, "error": "A comment can't be empty."}), 400
        arena_db.edit_incident_comment(cid, body)
    return jsonify({"success": True, "comments": arena_db.list_incident_comments(rid)})


@app.route('/api/arena/incidents/<rid>/attachments', methods=['POST'])
@api_perm_required('arena.reports')
def api_arena_incident_upload_attachment(rid):
    if not _arena_can_edit_incident(rid):
        return jsonify({"success": False, "error": "You can only add evidence to your own reports."}), 403
    if 'file' not in request.files:
        return jsonify({"success": False, "error": "No file provided."}), 400
    file = request.files['file']
    if not file.filename:
        return jsonify({"success": False, "error": "No file selected."}), 400
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    if ext not in INCIDENT_EVIDENCE_EXTS:
        return jsonify({"success": False, "error": "Only PNG, JPG, and WEBP images are allowed."}), 400
    raw = file.read(INCIDENT_EVIDENCE_MAX_BYTES + 1)
    if len(raw) > INCIDENT_EVIDENCE_MAX_BYTES:
        return jsonify({"success": False, "error": "Image is too large (8 MB max)."}), 400
    try:
        from PIL import Image
        import io as _io
        img = Image.open(_io.BytesIO(raw))
        img.verify()  # raises on anything that isn't a genuine image
        img = Image.open(_io.BytesIO(raw))  # verify() consumes the parser, reopen fresh
        img.load()
    except Exception:
        return jsonify({"success": False, "error": "That file isn't a valid image."}), 400
    # Re-encode through Pillow: strips EXIF/GPS metadata and neutralizes any
    # non-image payload smuggled inside an image-looking file. Cap dimensions
    # so evidence photos can't be used to balloon disk usage.
    img.thumbnail((2400, 2400))
    out = _io.BytesIO()
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        img = img.convert("RGBA")
        img.save(out, format="PNG", optimize=True)
        out_ext, content_type = "png", "image/png"
    else:
        img = img.convert("RGB")
        img.save(out, format="JPEG", quality=85, optimize=True)
        out_ext, content_type = "jpg", "image/jpeg"
    out_bytes = out.getvalue()
    stored_name = f"{uuid.uuid4().hex}.{out_ext}"
    evidence_dir = _incident_evidence_dir(rid)
    with open(os.path.join(evidence_dir, stored_name), "wb") as f:
        f.write(out_bytes)
    aid = arena_db.add_incident_attachment(rid, stored_name, _clean_str(file.filename, 200),
                                            content_type, len(out_bytes), _arena_staff_name())
    if not aid:
        try:
            os.remove(os.path.join(evidence_dir, stored_name))
        except OSError:
            pass
        return jsonify({"success": False, "error": "Maximum 5 attachments per report."}), 400
    return jsonify({"success": True, "attachments": arena_db.list_incident_attachments(rid)})


@app.route('/api/arena/incidents/<rid>/attachments')
@api_perm_required('page.arena_reports')
def api_arena_incident_list_attachments(rid):
    if not _arena_can_view_incident(rid):
        return jsonify({"success": False, "error": "No access."}), 403
    return jsonify({"success": True, "attachments": arena_db.list_incident_attachments(rid)})


@app.route('/api/arena/incidents/<rid>/attachments/<aid>')
@api_perm_required('page.arena_reports')
def api_arena_incident_get_attachment(rid, aid):
    if not _arena_can_view_incident(rid):
        return jsonify({"success": False, "error": "No access."}), 403
    att = arena_db.get_incident_attachment(aid)
    if not att or att["incident_id"] != rid:
        return jsonify({"success": False, "error": "Not found."}), 404
    return send_from_directory(_incident_evidence_dir(rid), att["stored_name"],
                                mimetype=att["content_type"] or None, as_attachment=False)


@app.route('/api/arena/incidents/<rid>/attachments/<aid>', methods=['DELETE'])
@api_perm_required('arena.reports')
def api_arena_incident_delete_attachment(rid, aid):
    if not _arena_can_edit_incident(rid):
        return jsonify({"success": False, "error": "You can only edit your own reports."}), 403
    att = arena_db.get_incident_attachment(aid)
    if not att or att["incident_id"] != rid:
        return jsonify({"success": False, "error": "Not found."}), 404
    arena_db.delete_incident_attachment(aid)
    try:
        os.remove(os.path.join(_incident_evidence_dir(rid), att["stored_name"]))
    except OSError:
        pass
    return jsonify({"success": True, "attachments": arena_db.list_incident_attachments(rid)})



@app.route('/api/arena/ggleap-usage')
@api_perm_required('arena.manage')
def api_arena_ggleap_usage():
    """Today's GGLeap API usage vs the daily cap (no GGLeap call — reads the local
    meter). Lets staff see how close we are to the limit."""
    with _ggleap_usage_lock:
        today = _ggleap_usage_today()
        if _ggleap_usage.get("date") != today:
            used, by_kind = 0, {}
        else:
            used, by_kind = int(_ggleap_usage.get("total", 0)), dict(_ggleap_usage.get("by_kind", {}))
    return jsonify({
        "success": True,
        "date": today,
        "used": used,
        "limit": GGLEAP_DAILY_LIMIT,
        "remaining": max(0, GGLEAP_DAILY_LIMIT - used),
        "pct": round(used / GGLEAP_DAILY_LIMIT * 100, 1) if GGLEAP_DAILY_LIMIT else 0,
        "by_kind": by_kind,
    })


def _pc_collect_lock_targets(lock):
    """Return [(uuid, name), ...] Island PCs to act on: for lock=True the idle
    unlocked ones; for lock=False every admin-locked one. ([] on API error)."""
    devices, error = _ggleap_get_machines()
    if error and not devices:
        return []
    out = []
    for d in devices:
        if d.get("GgRockVm"):
            continue
        name, uuid = d.get("Name", ""), d.get("Uuid")
        if not uuid or not _is_kiosk_pc(name):
            continue
        is_locked = bool(d.get("IsLocked"))
        if lock:
            if d.get("State") == "ReadyForUser" and not is_locked:
                out.append((uuid, name))
        else:
            if is_locked and bool(d.get("LockedByAdmin")):
                out.append((uuid, name))
    return out


def _pc_bulk_apply(items, lock):
    """Background: lock/unlock a batch of PCs (throttled) and keep the reconcile
    loop's memory in sync so its decision matches this manual override."""
    for uuid, name in items:
        ok, err = _ggleap_set_screen_lock(uuid, True, _pc_lock_message(name)) if lock \
            else _ggleap_set_screen_lock(uuid, False)
        if ok:
            if lock:
                _pc_human_unlocked.discard(uuid)
                _pc_we_locked.add(uuid)
            else:
                _pc_we_locked.discard(uuid)
                _pc_human_unlocked.add(uuid)  # stays unlocked until it reboots
        else:
            logger.warning(f"[PCLOCK] bulk {'lock' if lock else 'unlock'} {name} failed: {err}")


@app.route('/api/arena/pcs/lock-status')
@api_perm_required('arena.manage')
def api_arena_pcs_lock_status():
    """Lock overview for the Arena Manager: how many Island PCs are locked,
    idle-and-unlocked (lockable now), in use, or offline."""
    counts = {"locked": 0, "lockable": 0, "in_use": 0, "offline": 0, "total": 0, "enabled": bool(load_arena_config().get("pc_lock_enabled", False))}
    devices, error = _ggleap_get_machines()
    if error and not devices:
        return jsonify({"success": False, "error": error, **counts})
    for d in devices:
        if d.get("GgRockVm") or not _is_kiosk_pc(d.get("Name", "")):
            continue
        counts["total"] += 1
        state = d.get("State")
        if bool(d.get("IsLocked")):
            counts["locked"] += 1
        elif state == "Off":
            counts["offline"] += 1
        elif state == "ReadyForUser":
            counts["lockable"] += 1
        else:
            counts["in_use"] += 1
    return jsonify({"success": True, **counts})


@app.route('/api/arena/pcs/lock-all', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_pcs_lock_all():
    """Lock every idle, unlocked Island PC now (manual trigger). Runs in the
    background because calls are throttled to respect GGLeap's rate limit."""
    targets = _pc_collect_lock_targets(lock=True)
    if targets:
        threading.Thread(target=_pc_bulk_apply, args=(list(targets), True), daemon=True).start()
        log_activity("arena_pc_lock_all", "arena", f"Locking {len(targets)} idle PC(s)")
    return jsonify({"success": True, "count": len(targets)})


@app.route('/api/arena/pcs/unlock-all', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_pcs_unlock_all():
    """Unlock every admin-locked Island PC now (manual trigger). They stay
    unlocked until they reboot, even if the lock feature is on."""
    targets = _pc_collect_lock_targets(lock=False)
    if targets:
        threading.Thread(target=_pc_bulk_apply, args=(list(targets), False), daemon=True).start()
        log_activity("arena_pc_unlock_all", "arena", f"Unlocking {len(targets)} PC(s)")
    return jsonify({"success": True, "count": len(targets)})


@app.route('/api/arena/alerts')
@api_auth_required
def api_arena_alerts():
    """Lightweight per-kiosk lock/online status for fast alerting (no signin file read)."""
    from .arena_public import _arena_recent_flags
    cfg = load_arena_config()
    state = load_arena_state()
    kiosks = []
    for kid in cfg.get("kiosks", {}):
        kcfg = _arena_kiosk_cfg(cfg, kid)
        ks = state.get(kid) or {}
        online, last_seen = _arena_kiosk_online(state, kid)
        kiosks.append({
            "id": kid, "label": kcfg.get("label"), "room": kcfg.get("room"),
            "locked": bool(ks.get("locked")), "attempts": ks.get("attempts", 0),
            "max_attempts": cfg.get("max_attempts", 5),
            "online": online, "last_seen": last_seen,
        })
    open_reports = 0
    if has_perm('page.arena_reports'):
        open_reports = sum(1 for i in _arena_visible_incidents() if i.get("status") != "resolved")
    wellness = []
    if has_perm('page.arena_wellness'):
        wellness = _wellness_with_timers(arena_db.list_active_wellness_checks())
    from .arena_public import arena_help_requests
    resp = jsonify({"success": True, "kiosks": kiosks, "flags": _arena_recent_flags(8, since_minutes=10),
                    "open_reports": open_reports, "wellness": wellness, "help": arena_help_requests(cfg, state)})
    resp.headers["Cache-Control"] = "no-store"
    return resp


# -- Wellness Checks ---------------------------------------------------------

def _wellness_with_timers(checks):
    """Attach seconds remaining, computed on the server's clock. Browsers count down
    from these instead of parsing timestamps, so a staff device with a different
    timezone or a wrong clock can never show a bogus (e.g. 300+ min) timer."""
    now = datetime.now()
    for c in checks:
        for key, out in (("grace_deadline", "grace_left_s"), ("hold_until", "hold_left_s")):
            try:
                c[out] = max(0, int((datetime.fromisoformat(c[key]) - now).total_seconds())) if c.get(key) else None
            except (TypeError, ValueError):
                c[out] = None
    return checks


@app.route('/api/arena/wellness')
@api_perm_required('page.arena_wellness')
def api_arena_wellness_list():
    active = _wellness_with_timers(arena_db.list_active_wellness_checks())
    try:
        hist_days = int((load_arena_config().get("wellness") or {}).get("history_days", 1))
    except (TypeError, ValueError):
        hist_days = 1
    history = arena_db.list_wellness_history(150, since_days=hist_days if hist_days > 0 else None)
    _cfg = load_arena_config()
    away_min = max(5, min(120, int((_cfg.get("wellness") or {}).get("away_hold_minutes", 30) or 30)))
    try:
        from .ggleap import _wellness_upcoming
        upcoming = _wellness_upcoming(_cfg)
    except Exception as e:
        logger.warning(f"[WELLNESS] upcoming list failed: {e}")
        upcoming = []
    upcoming_min = max(5, min(120, int((_cfg.get("wellness") or {}).get("upcoming_minutes", 30) or 30)))
    resp = jsonify({"success": True, "active": active, "history": history, "history_days": hist_days, "away_hold_minutes": away_min,
                    "upcoming": upcoming, "upcoming_minutes": upcoming_min})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/arena/wellness/<wid>/events')
@api_perm_required('page.arena_wellness')
def api_arena_wellness_events(wid):
    return jsonify({"success": True, "events": arena_db.wellness_events_for(wid)})


@app.route('/api/arena/wellness/<wid>/complete', methods=['POST'])
@api_perm_required('arena.wellness')
def api_arena_wellness_complete(wid):
    check = arena_db.get_wellness_check(wid)
    if not check or check["status"] not in ("pending", "auto_locked", "on_hold"):
        if check and check["status"] == "hold_expired":
            return jsonify({"success": False, "error": "This check became a refusal — file the required refusal write-up instead."}), 409
        return jsonify({"success": False, "error": "This wellness check is no longer active."}), 404
    data = request.get_json(silent=True) or {}
    description = _clean_str(data.get("description"), 2000)
    if not description:
        return jsonify({"success": False, "error": "Please describe the interaction."}), 400
    staff = _arena_staff_name()
    was_locked = check["status"] in ("auto_locked", "on_hold")
    if was_locked and check["machine_uuid"]:
        _ggleap_set_screen_lock(check["machine_uuid"], False)
        _pc_we_locked.discard(check["machine_uuid"])
        _pc_human_unlocked.add(check["machine_uuid"])
    arena_db.resolve_wellness_check(wid, "completed", description, staff)
    arena_db.add_wellness_event(wid, "completed", staff, description)
    # Fresh timer for the SAME session — reset the wellness baseline, don't start a new
    # check. The reconciler measures elapsed time from logged_in_at, so that's the clock
    # we must move forward; resetting reserved_at did nothing because _reconcile_occupants
    # never re-derives logged_in_at once it's set, so the old check fired again instantly.
    occ = _arena_pc_occupants.get(check["machine_uuid"])
    if occ:
        now_iso = datetime.now().isoformat(timespec="seconds")
        occ["logged_in_at"] = now_iso
        occ["reserved_at"] = now_iso
        _save_arena_occupants()   # persist the reset so a server restart can't revert it to the old start time
    arena_db.log_staff_action(staff, "wellness_completed", check["machine_name"],
                               f"Wellness check completed for {check['student_name']}: {description}")
    return jsonify({"success": True})


@app.route('/api/arena/wellness/<wid>/refuse', methods=['POST'])
@api_perm_required('arena.wellness')
def api_arena_wellness_refuse(wid):
    check = arena_db.get_wellness_check(wid)
    if not check or check["status"] not in ("pending", "auto_locked", "on_hold", "hold_expired"):
        return jsonify({"success": False, "error": "This wellness check is no longer active."}), 404
    data = request.get_json(silent=True) or {}
    description = _clean_str(data.get("description"), 2000)
    if not description:
        return jsonify({"success": False, "error": "Please describe the interaction."}), 400
    if check["status"] == "hold_expired" and len(description) < 25:
        return jsonify({"success": False, "error": "The refusal report must describe exactly what happened and the steps you took (at least 25 characters)."}), 400
    staff = _arena_staff_name()
    if check["status"] in ("on_hold", "hold_expired") and check.get("hold_reason"):
        description = f"[Unable to complete: {check['hold_reason']}] {description}"
    arena_db.resolve_wellness_check(wid, "refused", description, staff)
    arena_db.add_wellness_event(wid, "refused", staff, description)
    ok, action, name, err = (True, None, check["machine_name"], None)
    if check["machine_uuid"]:
        ok, action, name, err = _arena_cancel_session_internal(check["machine_uuid"])
    arena_db.log_staff_action(staff, "wellness_refused", check["machine_name"],
                               f"Student refused wellness check ({check['student_name']}): {description}")
    from .site_hooks import notify_directors, current_viewer_key
    notify_directors("wellness", "Wellness check refused",
                     f"{check['student_name'] or 'A student'} at {check['machine_name'] or 'a station'} refused a wellness check (logged by {staff}).",
                     link="/arena/wellness", dedupe_key=f"wellness-refused:{wid}", actor_key=current_viewer_key())
    cfg = load_arena_config()
    limit = (cfg.get("wellness") or {}).get("refusals_before_ban", 3)
    suspended = False
    if check["student_email"]:
        count = arena_db.count_refusals_since_reset(check["student_email"])
        if count >= limit:
            suspended = _wellness_auto_suspend(check, count, session_ended=bool(check["machine_uuid"] and ok))
    return jsonify({"success": True, "session_action": action, "suspended": suspended})


WELLNESS_SUSPENDER = "Nova (wellness checks)"     # suspended_by for automatic wellness suspensions


def _run_bg(fn):
    """Run slow work (sending email) off the request, so staff never wait on the mail server."""
    threading.Thread(target=fn, daemon=True).start()


def _wellness_auto_suspend(check, count, session_ended=False):
    """The student reached the refusal limit: suspend their arena access (not a ban), cancel their
    upcoming bookings, end any session still running, email them and the director list, ring the
    directors' bell and log it. Returns True if a new suspension was made."""
    from .arena_public import _norm_email
    from .ggleap import _arena_cancel_session_internal
    from .site_hooks import notify_directors
    email = _norm_email(check.get("student_email"))
    if not email or arena_db.suspension_active(email):
        return False
    name = check.get("student_name") or _student_name_for(email) or ""
    checks = f"{count} refused wellness check{'s' if count != 1 else ''}"
    reason = f"Automatic suspension: {checks}. Must meet with a director of the PNW Esports Program to have it lifted."
    rec = arena_db.suspension_add(email, name, reason, WELLNESS_SUSPENDER)
    if not rec:
        return False
    cancelled = 0
    try:
        cancelled = _suspend_cancel_bookings(email, WELLNESS_SUSPENDER)
    except Exception as e:
        logger.warning(f"[WELLNESS] cancelling bookings for {email} failed: {e}")
    try:   # still signed in somewhere else? end that too
        uid = _live_machine_uuid(email)
        if uid and uid != check.get("machine_uuid"):
            _arena_cancel_session_internal(uid)
            session_ended = True
    except Exception as e:
        logger.warning(f"[WELLNESS] ending the session for {email} failed: {e}")
    arena_db.suspension_update(rec["id"], bookings_cancelled=cancelled)
    arena_db.log_staff_action("System", "wellness_auto_suspend", email,
                              f"Suspended {name or email} automatically after {checks}" + (f" ({cancelled} booking(s) cancelled)" if cancelled else ""))
    log_activity("arena_wellness_auto_suspend", "arena", f"Nova suspended {email} after {checks}")
    notify_directors("suspension", "Student suspended automatically",
                     f"{name or email} was suspended after {checks}. They need to meet with a director to have it lifted.",
                     link=f"/arena/students#profile={email}", dedupe_key=f"wellness-suspend:{rec['id']}")

    # the refusals that led to it (since their last reset), for the directors' email
    reset = arena_db.get_wellness_reset_info(email) or {}
    since = reset.get("reset_at") or ""
    refusals = [w for w in arena_db.get_wellness_history_for(email) if w.get("status") == "refused" and (w.get("created_at") or "") > since]
    def _when(iso):
        try:
            return datetime.fromisoformat(iso).strftime("%b %d, %Y %I:%M %p").replace(" 0", " ")
        except (TypeError, ValueError):
            return iso or ""
    rows = [{"when": _when(w.get("resolved_at") or w.get("created_at")), "station": w.get("machine_name") or "",
             "staff": w.get("resolved_by") or "", "description": w.get("description") or ""} for w in refusals[:count]]

    def _send():
        emailed = None
        if mailer.is_ready():
            subject, text, html_body = email_templates.student_suspended(name=name, reason=reason, bookings_cancelled=cancelled,
                                                                         wellness_refusals=count)
            emailed, _err = mailer.send_now(email, subject, text, html_body, kind="suspension", attempts=4)
            arena_db.suspension_update(rec["id"], emailed=bool(emailed))
            subject, text, html_body = email_templates.director_wellness_suspension(
                name=name, email=email, count=count, refusals=rows, emailed_student=emailed,
                bookings_cancelled=cancelled, session_ended=session_ended)
            for to in list(dict.fromkeys(mailer.email_settings().get("director_emails") or []))[:25]:
                mailer.send_now(to, subject, text, html_body, kind="wellness_suspension", attempts=4)
    _run_bg(_send)
    return True


@app.route('/api/arena/wellness/<wid>/pushback', methods=['POST'])
@api_perm_required('arena.wellness')
def api_arena_wellness_pushback(wid):
    check = arena_db.get_wellness_check(wid)
    if not check or check["status"] not in ("pending", "auto_locked"):
        return jsonify({"success": False, "error": "This wellness check is no longer active."}), 404
    is_admin = has_perm('arena.staff_log')
    if check.get("pushback_used") and not is_admin:
        return jsonify({"success": False, "error": "This check has already been pushed back once — it can't be pushed back again."}), 400
    data = request.get_json(silent=True) or {}
    reason = _clean_str(data.get("reason"), 500)
    if not reason:
        return jsonify({"success": False, "error": "Please give a reason for pushing this back."}), 400
    try:
        minutes = max(5, min(480, int(data.get("minutes"))))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Please enter how many minutes to push this back."}), 400
    staff = _arena_staff_name()
    cfg = load_arena_config()
    was_locked = check["status"] == "auto_locked"
    if was_locked and check["machine_uuid"]:
        _ggleap_set_screen_lock(check["machine_uuid"], False)
        _pc_we_locked.discard(check["machine_uuid"])
        _pc_human_unlocked.add(check["machine_uuid"])
    now = datetime.now()
    new_due = now + timedelta(minutes=minutes)
    new_grace = new_due + timedelta(minutes=(cfg.get("wellness") or {}).get("grace_minutes", 15))
    arena_db.push_back_wellness(wid, new_due.isoformat(timespec="seconds"), new_grace.isoformat(timespec="seconds"))
    arena_db.add_wellness_event(wid, "pushed_back", staff, f"Pushed back {minutes} min — {reason}")
    arena_db.log_staff_action(staff, "wellness_pushback", check["machine_name"],
                               f"Pushed back wellness check for {check['student_name']} {minutes}min: {reason}")
    return jsonify({"success": True})


WELLNESS_HOLD_REASONS = ("Student is not at Machine", "Student is at bathroom", "Student is in class")
# "Not at the machine": a longer hold, and if they don't come back it's COMPLETED under the
# Leaving the Arena policy (they left for class, etc.), not a refusal. See ggleap's reconciler.
WELLNESS_AWAY_REASON = WELLNESS_HOLD_REASONS[0]
WELLNESS_AWAY_LOCK_MESSAGE = "Your wellness check is on hold because this station has been inactive. Please see the student worker on duty to continue your session."


@app.route('/api/arena/wellness/<wid>/unable', methods=['POST'])
@api_perm_required('arena.wellness')
def api_arena_wellness_unable(wid):
    """'Unable to Complete' — puts the check on Hold for the configured minutes and
    locks the station. Staff can still Complete it (unlocks) or Refuse it while on
    Hold; if the hold runs out the reconciler converts it to a refusal that needs a
    mandatory staff write-up before the session is ended."""
    from .arena_public import _as_int
    check = arena_db.get_wellness_check(wid)
    if not check or check["status"] not in ("pending", "auto_locked"):
        return jsonify({"success": False, "error": "This wellness check can't be put on hold right now."}), 409
    data = request.get_json(silent=True) or {}
    reason = data.get("reason")
    if reason not in WELLNESS_HOLD_REASONS:
        return jsonify({"success": False, "error": "Please pick one of the listed reasons."}), 400
    cfg = load_arena_config()
    wcfg = cfg.get("wellness") or {}
    away = reason == WELLNESS_AWAY_REASON
    if away:
        hold_minutes = max(5, min(120, _as_int(wcfg.get("away_hold_minutes", 30), 30)))
    else:
        hold_minutes = max(1, min(60, _as_int(wcfg.get("hold_minutes", 10), 10)))
    staff = _arena_staff_name()
    if check["machine_uuid"]:
        # Not at the machine: always (re)lock with the "station inactive" message, even if it already auto-locked.
        if away or check["status"] != "auto_locked":
            lock_message = WELLNESS_AWAY_LOCK_MESSAGE if away else (wcfg.get("lock_message") or "Your Wellness Check is Due. Please see the Student Worker on Duty.")
            ok, err = _ggleap_set_screen_lock(check["machine_uuid"], True, lock_message)
            if not ok:
                logger.warning(f"[WELLNESS] hold lock {check['machine_name']} failed: {err}")
    hold_until = (datetime.now() + timedelta(minutes=hold_minutes)).isoformat(timespec="seconds")
    arena_db.start_wellness_hold(wid, reason, hold_until, staff)
    arena_db.add_wellness_event(wid, "on_hold", staff, f"Unable to complete — {reason}. On hold for {hold_minutes} min; station locked."
                                + (" If they don't return, it's completed under the Leaving the Arena policy." if away else ""))
    arena_db.log_staff_action(staff, "wellness_hold", check["machine_name"],
                               f"Wellness check on hold for {check['student_name']} ({reason}, {hold_minutes} min)")
    return jsonify({"success": True, "hold_until": hold_until, "hold_minutes": hold_minutes, "away": away})


@app.route('/api/arena/student/wellness-reset', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_student_wellness_reset():
    from .arena_public import _norm_email
    data = request.get_json(silent=True) or {}
    email = _norm_email(data.get("email"))
    reason = _clean_str(data.get("reason"), 500)
    if not email:
        return jsonify({"success": False, "error": "Email is required."}), 400
    staff = _arena_staff_name()
    arena_db.reset_wellness_record(email, staff, reason)
    wl = arena_db.watchlist_get(email)
    unbanned = False
    if wl and wl.get("mode") == "ban" and "wellness" in (wl.get("reason") or "").lower():
        arena_db.watchlist_remove(email)
        unbanned = True
    arena_db.log_staff_action(staff, "wellness_reset", email,
                               f"Reset wellness strikes for {email}" + (f": {reason}" if reason else "") +
                               (" (also lifted the auto-ban)" if unbanned else ""))
    return jsonify({"success": True, "unbanned": unbanned})


@app.route('/api/arena/staff-log')
@api_perm_required('arena.staff_log')
def api_arena_staff_log():
    action_type = request.args.get('type') or None
    return jsonify({"success": True, "log": arena_db.list_staff_log(500, action_type=action_type)})
