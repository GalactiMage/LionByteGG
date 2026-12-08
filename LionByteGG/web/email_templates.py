"""The emails Nova sends. Each builder returns (subject, plain_text, html).

Written for the people receiving them: students (incident notices, bookings) and directors
(incident reports). Wording is plain and polite; every email works without images and has a
plain-text version. Layout and styles live in mailer.py.
"""
from datetime import datetime

import mailer as M
from mailer import esc, details_table, code_box, note_box, button, paragraph, layout, when_card, stat_row, small


# Same wording staff see on the incident form in Nova
_LABELS = {
    "behavior": "Behavior", "fight": "Fight / altercation", "damage": "Property damage", "damaged_equipment": "Damaged equipment",
    "stolen_equipment": "Stolen equipment", "theft": "Theft (personal item)", "medical": "Medical", "policy": "Policy violation",
    "other": "Other", "verbal_warning": "Verbal warning", "written_warning": "Written warning", "suspended_access": "Suspended access",
    "banned": "Banned", "security_notified": "Security / police notified", "no_action": "No action taken",
}


def _nice(v):
    v = (v or "").strip()
    return _LABELS.get(v) or v.replace("_", " ").capitalize()


def _first(name):
    return (name or "").strip().split(" ")[0] or "there"


def _ref(rid):
    rid = str(rid or "")
    return ("#" + rid[:8].upper()) if len(rid) > 12 else rid


def _duration(minutes):
    try:
        m = int(minutes or 0)
    except (TypeError, ValueError):
        return ""
    h, r = divmod(m, 60)
    if h and r:
        return f"{h} hr {r} min"
    return f"{h} hour{'s' if h != 1 else ''}" if h else f"{r} minutes"


def _when(bk, place="", cancelled=False):
    """Date / time / place card for bookings and events."""
    t = f"{bk.get('start_label')} – {bk.get('end_label')}" + (" (cancelled)" if cancelled else "")
    return when_card(bk.get("day_nice") or bk.get("day"), t, place)


def _text(lines, rows=None):
    out = list(lines)
    if rows:
        out.append("")
        out += [f"{k}: {v['text'] if isinstance(v, dict) else v}" for k, v in rows if v not in (None, "", [])]
    return "\n".join(out) + "\n" + M.text_footer()


# ---------------------------------------------------------------- incident reports

def incident_student(*, rid, name, title, itype, when, location, action_taken, logo_src=None):
    when = when or datetime.now().strftime("%b %d, %Y %I:%M %p").replace(" 0", " ")
    rows = [("Report", title), ("Type", _nice(itype)), ("Date and time", when), ("Location", location),
            ("Action taken", _nice(action_taken)), ("Reference number", _ref(rid))]
    intro = (paragraph(f"Hi {esc(_first(name))},")
             + paragraph("This is a notice that staff at the <b>PNW Esports Arena</b> filed an incident report involving you. The details are below."))
    body = (details_table(rows, "Report details")
            + note_box("What happens next", "You don't need to do anything right now. If staff need to follow up, they'll contact you.\n"
                                            f"If you have questions, or think this report is a mistake, email {M.contact_email()} "
                                            "or talk with a staff member at the arena."))
    html = layout(heading="Incident report notice", badge="Incident report", badge_color="amber",
                  preheader=f"An incident report was filed on {when}: {title}", intro_html=intro, body_html=body,
                  reason="You're receiving this because you were named in an arena incident report.", logo_src=logo_src)
    text = _text([f"Hi {_first(name)},", "",
                  "This is a notice that staff at the PNW Esports Arena filed an incident report involving you.",
                  "You don't need to do anything right now. If you have questions, or think this report is a mistake, "
                  f"email {M.contact_email()} or talk with a staff member at the arena."], rows)
    return f"Incident report notice: {title}", text, html


def incident_director(*, rid, title, itype, severity, priority, description, filed_by, involved_name, involved_email,
                      second_name="", second_email="", when="", location="", action_taken="", witnesses="", staff_assisted="",
                      injury=False, weapon=False, police=False, police_case="", follow_up=False, follow_up_due="",
                      follow_up_notes="", equipment="", cost="", stolen="", repeat_count=0, students_emailed=None,
                      include_description=True, nova_url="", logo_src=None):
    sev = (severity or "low").lower()
    urgent = (priority or "") == "urgent"
    badge_color = "red" if (sev == "high" or urgent or weapon) else "amber" if sev == "medium" else "gray"
    badge = ("Urgent · " if urgent else "") + f"{sev.capitalize()} severity"
    person = lambda n, e: (f"{n} ({e})" if n and e else n or e or "")
    flags = [f for f, on in (("Injury involved", injury), ("Weapon involved", weapon),
                             (f"Police notified{(' (case ' + police_case + ')') if police_case else ''}", police)) if on]
    notified = students_emailed
    notified_txt = (", ".join(notified) if notified else "No (no student email on the report, or student emails are off)") if notified is not None else ""
    rows = [("Student", person(involved_name, involved_email)), ("Second person", person(second_name, second_email)),
            ("Previous reports", f"{repeat_count} earlier report{'s' if repeat_count != 1 else ''} for this student" if repeat_count else ""),
            ("Type", _nice(itype)), ("Severity", sev.capitalize()), ("Priority", "Urgent" if urgent else "Normal"),
            ("Date and time", when), ("Location", location), ("Action taken", _nice(action_taken)),
            ("Witnesses", witnesses), ("Staff who helped", staff_assisted), ("Flags", ", ".join(flags)),
            ("Follow-up", ("Needed" + (f" by {follow_up_due}" if follow_up_due else "")) if follow_up else ""),
            ("Follow-up notes", follow_up_notes), ("Equipment", equipment), ("Estimated cost", cost), ("Stolen items", stolen),
            ("Filed by", filed_by), ("Student notified by email", notified_txt), ("Reference number", _ref(rid))]
    intro = paragraph(f"<b>{esc(filed_by or 'A staff member')}</b> filed a new incident report"
                      + (" and marked it <b style=\"color:#991b1b;\">urgent</b>" if urgent else "") + ".")
    R = dict(rows)
    pick = lambda *keys: [(k, R.get(k)) for k in keys]
    sev_color = "#b91c1c" if sev == "high" else "#b45309" if sev == "medium" else None
    body = stat_row([("Severity", sev.capitalize(), sev_color), ("Priority", "Urgent" if urgent else "Normal", "#b91c1c" if urgent else None),
                     ("Type", _nice(itype), None)])
    if include_description and (description or "").strip():
        body += note_box("What happened", description, "#9ca3af", "#f8f9fb")
    body += details_table(pick("Student", "Second person", "Previous reports", "Student notified by email"), "Who was involved")
    body += details_table(pick("Date and time", "Location", "Action taken", "Witnesses", "Staff who helped", "Flags", "Follow-up", "Follow-up notes"), "Details")
    body += details_table(pick("Equipment", "Estimated cost", "Stolen items"), "Equipment")
    body += details_table(pick("Filed by", "Reference number"), "Report")
    # No link button: Purdue's Outlook held incident emails that link to an outside site.
    body += small('To view or follow up, open <b>Nova</b> and go to <b>Arena Staff &rsaquo; Incident Reports</b>.')
    html = layout(heading=title, badge=badge, badge_color=badge_color,
                  preheader=f"{filed_by or 'Staff'} filed: {title} ({sev} severity)", intro_html=intro, body_html=body,
                  reason="You're receiving this because you're on the incident report list in Nova (Settings > Email & Notifications).",
                  logo_src=logo_src)
    text_rows = rows + ([("Description", description)] if include_description and description else [])
    text = _text([f"{filed_by or 'A staff member'} filed a new incident report{' (URGENT)' if urgent else ''}: {title}"], text_rows)
    text += "\nTo view or follow up, open Nova and go to Arena Staff > Incident Reports.\n"
    # Plain subject: one starting with "Urgent" was held by Purdue's mail filter. Urgency shows inside the email.
    return f"Incident report: {title}", text, html


# ---------------------------------------------------------------- bookings

def booking_confirmed(*, bk, manage_url, early_min=15, grace_min=5, confirm_note="", staff_made=False, logo_src=None):
    first = _first(bk.get("name"))
    code = str(bk.get("code") or "")
    rows = [("Date", bk.get("day_nice") or bk.get("day")), ("Time", f"{bk.get('start_label')} – {bk.get('end_label')}"),
            ("Station", bk.get("station")), ("Length", _duration(bk.get("duration_min"))), ("Name", bk.get("name")),
            ("Booking code", code)]
    intro = paragraph(f"Hi {esc(first)},") + paragraph(
        ("A staff member booked a station for you at the <b>PNW Esports Arena</b>." if staff_made
         else "Your station at the <b>PNW Esports Arena</b> is reserved.") + " Keep this email; you'll need your code to check in.")
    arrive = (f"Check in on the arena kiosk with your booking code. You can check in up to {early_min} minutes early."
              + (f" If you're more than {grace_min} minutes late, your station is released so someone else can use it." if grace_min else ""))
    body = (when_card(bk.get("day_nice") or bk.get("day"), f"{bk.get('start_label')} – {bk.get('end_label')}", bk.get("station"))
            + code_box("Your booking code", code, "Enter this on the arena kiosk when you arrive")
            + details_table([("Length", _duration(bk.get("duration_min"))), ("Name", bk.get("name"))])
            + note_box("When you arrive", arrive)
            + (note_box("", confirm_note, "#d1d5db", "#f8f9fb") if confirm_note else "")
            + button("Manage or cancel my booking", manage_url)
            + small("Can't make it? Please cancel so someone else can play. You'll need your code and this email address."))
    html = layout(heading=f"You're booked, {first}!", badge="Booking confirmed", badge_color="green",
                  preheader=f"{bk.get('day_nice')} · {bk.get('start_label')} – {bk.get('end_label')} · {bk.get('station')} · Code {code}",
                  intro_html=intro, body_html=body,
                  reason="You're receiving this because a station was booked with this email address.", logo_src=logo_src)
    text = _text([f"Hi {first},", "", "Your station at the PNW Esports Arena is reserved.", f"Your booking code: {code}",
                  "Enter it on the arena kiosk when you arrive.", "", arrive, "", f"Manage or cancel: {manage_url}"], rows[:-1])
    return f"Booking confirmed: {bk.get('day_nice')} at {bk.get('start_label')} (code {code})", text, html


def event_received(*, bk, details, manage_url, logo_src=None):
    first = _first(bk.get("name"))
    rows = [("Event", details.get("event_name")), ("Organization", details.get("organization")),
            ("Date", bk.get("day_nice")), ("Time", f"{bk.get('start_label')} – {bk.get('end_label')}"),
            ("Group size", f"{bk.get('group_size') or details.get('group_size') or ''}".strip()), ("Reference code", bk.get("code"))]
    intro = paragraph(f"Hi {esc(first)},") + paragraph("Thanks for your interest in hosting an event at the <b>PNW Esports Arena</b>. We received your request.")
    body = (_when(bk, details.get("event_name"))
            + details_table([r for r in rows if r[0] not in ("Date", "Time", "Event")])
            + note_box("What happens next", "Our staff will review your request and email you as soon as it's approved or declined.")
            + button("View my request", manage_url, bg="#374151"))
    html = layout(heading="We received your event request", badge="Request received", badge_color="blue",
                  preheader=f"{details.get('event_name')} · {bk.get('day_nice')} · we'll email you once it's reviewed",
                  intro_html=intro, body_html=body, reason="You're receiving this because you requested an event at the arena.", logo_src=logo_src)
    text = _text([f"Hi {first},", "", "We received your event request. Staff will review it and email you once it's approved or declined."], rows)
    return f"Event request received: {details.get('event_name')}", text, html


def event_decided(*, bk, details, approved, reason="", manage_url="", logo_src=None):
    first = _first(bk.get("name"))
    rows = [("Event", details.get("event_name")), ("Date", bk.get("day_nice")),
            ("Time", f"{bk.get('start_label')} – {bk.get('end_label')}"), ("Reference code", bk.get("code"))]
    if approved:
        intro = paragraph(f"Hi {esc(first)},") + paragraph("Good news! Your event at the <b>PNW Esports Arena</b> is <b>approved</b>.")
        body = _when(bk, details.get("event_name")) + details_table(rows[3:]) + note_box("Before your event", "Please arrive a few minutes early and check in with the staff member at the front desk.")
        heading, badge, color = "Your event is approved", "Event approved", "green"
    else:
        intro = paragraph(f"Hi {esc(first)},") + paragraph("Thanks for your request. Unfortunately, we can't host this event at the arena.")
        body = (note_box("Reason", reason, "#d1d5db", "#f8f9fb") if reason else "") + _when(bk, details.get("event_name")) + details_table(rows[3:])
        heading, badge, color = "About your event request", "Request declined", "red"
    if manage_url:
        body += button("Book the arena" if not approved else "View my booking", manage_url, bg="#374151")
    html = layout(heading=heading, badge=badge, badge_color=color, preheader=f"{details.get('event_name')}: {badge.lower()}",
                  intro_html=intro, body_html=body, reason="You're receiving this because you requested an event at the arena.", logo_src=logo_src)
    text = _text([f"Hi {first},", "", f"Your event request was {'approved' if approved else 'declined'}."]
                 + ([f"Reason: {reason}"] if reason and not approved else []), rows)
    return f"Event request {'approved' if approved else 'declined'}: {details.get('event_name')}", text, html


def booking_cancelled(*, bk, by_staff=False, reason="", manage_url="", logo_src=None):
    first = _first(bk.get("name"))
    what = (bk.get("details") or {}).get("event_name") or bk.get("station") or "your booking"
    rows = [("Booking", what), ("Date", bk.get("day_nice")), ("Time", f"{bk.get('start_label')} – {bk.get('end_label')}"),
            ("Booking code", bk.get("code"))]
    intro = paragraph(f"Hi {esc(first)},") + paragraph(
        "Arena staff cancelled your booking." if by_staff else "Your booking was cancelled, as you asked. No further action is needed.")
    body = ((note_box("Reason", reason, "#d1d5db", "#f8f9fb") if reason and by_staff else "")
            + _when(bk, what, cancelled=True) + details_table(rows[3:]))
    if manage_url:
        body += button("Make a new booking", manage_url, bg="#374151")
    html = layout(heading="Your booking was cancelled", badge="Booking cancelled", badge_color="gray",
                  preheader=f"{what} · {bk.get('day_nice')} {bk.get('start_label')}", intro_html=intro, body_html=body,
                  reason="You're receiving this because a booking was made with this email address.", logo_src=logo_src)
    text = _text([f"Hi {first},", "", "Arena staff cancelled your booking." if by_staff else "Your booking was cancelled."]
                 + ([f"Reason: {reason}"] if reason and by_staff else []), rows)
    return f"Booking cancelled: {bk.get('day_nice')} at {bk.get('start_label')}", text, html


# ---------------------------------------------------------------- account suspension

def _now_label():
    return datetime.now().strftime("%b %d, %Y at %I:%M %p").replace(" 0", " ")


def student_suspended(*, name, reason, when="", bookings_cancelled=0, wellness_refusals=0, logo_src=None):
    """Sent when an admin suspends a student's arena access, or when Nova suspends it
    automatically after too many refused wellness checks (wellness_refusals > 0)."""
    if wellness_refusals:
        return _student_suspended_wellness(name=name, count=wellness_refusals, when=when,
                                           bookings_cancelled=bookings_cancelled, logo_src=logo_src)
    first = _first(name)
    when = when or _now_label()
    rows = [("Status", "Suspended"), ("Effective", when),
            ("Applies to", "Kiosk check-in, PC sign-in and online booking")]
    if bookings_cancelled:
        rows.append(("Upcoming bookings", f"{bookings_cancelled} cancelled"))
    intro = (paragraph(f"Hi {esc(first)},")
             + paragraph("Your access to the <b>PNW Esports Arena</b> has been <b>suspended</b>, effective immediately."))
    body = (note_box("Reason", reason, "#dc2626", "#fef2f2")
            + details_table(rows)
            + note_box("What you need to do",
                       f"Please email {M.contact_email()} or come to the arena and talk with staff to get this situated.\n"
                       "Until then, you won't be able to check in at the kiosks, sign in on a PC or book a station."))
    html = layout(heading="Your arena access is suspended", badge="Access suspended", badge_color="red",
                  preheader="Your arena access is suspended. Here's what to do next.",
                  intro_html=intro, body_html=body,
                  reason="You're receiving this because your arena access was suspended.", logo_src=logo_src)
    text = _text([f"Hi {first},", "",
                  "Your access to the PNW Esports Arena has been suspended, effective immediately.", "",
                  f"Reason: {reason}", "",
                  f"Please email {M.contact_email()} or come to the arena and talk with staff to get this situated. "
                  "Until then, you won't be able to check in at the kiosks, "
                  "sign in on a PC or book a station."], rows)
    return "Your PNW Esports Arena access is suspended", text, html


def _student_suspended_wellness(*, name, count, when="", bookings_cancelled=0, logo_src=None):
    first = _first(name)
    when = when or _now_label()
    checks = f"{count} refused wellness check{'s' if count != 1 else ''}"
    rows = [("Status", "Suspended"), ("Reason", checks.capitalize()), ("Effective", when),
            ("Applies to", "Kiosk check-in, PC sign-in and online booking")]
    if bookings_cancelled:
        rows.append(("Upcoming bookings", f"{bookings_cancelled} cancelled"))
    intro = (paragraph(f"Hi {esc(first)},")
             + paragraph(f"Your access to the <b>PNW Esports Arena</b> has been <b>suspended</b> because of <b>{esc(checks)}</b>."))
    ask = (f"Please meet with one of the directors of the PNW Esports Program to get this suspension lifted.\n"
           f"To set up a time, email {M.contact_email()} or stop by the arena and ask a staff member to connect you with a director.")
    body = (details_table(rows)
            + note_box("What you need to do", ask, "#dc2626", "#fef2f2")
            + note_box("About wellness checks",
                       "During long sessions, arena staff check in with players to make sure they're taking breaks and doing okay. "
                       "Each check only takes a minute. Until your suspension is lifted, you won't be able to check in at the kiosks, "
                       "sign in on a PC or book a station.", "#d1d5db", "#f8f9fb"))
    html = layout(heading="Your arena access is suspended", badge="Access suspended", badge_color="red",
                  intro_html=intro, body_html=body,
                  reason="You're receiving this because your arena access was suspended after refused wellness checks.", logo_src=logo_src)
    text = _text([f"Hi {first},", "",
                  f"Your access to the PNW Esports Arena has been suspended because of {checks}.", "",
                  "Please meet with one of the directors of the PNW Esports Program to get this suspension lifted. "
                  f"To set up a time, email {M.contact_email()} or stop by the arena and ask a staff member to connect you with a director.", "",
                  "Until then, you won't be able to check in at the kiosks, sign in on a PC or book a station."], rows)
    return "Your PNW Esports Arena access is suspended", text, html


def director_wellness_suspension(*, name, email, count, refusals, emailed_student=None, bookings_cancelled=0,
                                 session_ended=False, logo_src=None):
    """To the director list: Nova suspended a student automatically after refused wellness checks.
    refusals: [{"when", "station", "staff", "description"}], newest first."""
    who = name or email
    checks = f"{count} refused wellness check{'s' if count != 1 else ''}"
    intro = paragraph(f"<b>{esc(who)}</b> reached <b>{esc(checks)}</b>, so Nova suspended their arena access automatically.")
    body = stat_row([("Refusals", str(count), "#b91c1c"), ("Status", "Suspended", "#b91c1c"),
                     ("Student emailed", "Yes" if emailed_student else "No" if emailed_student is not None else "Sending", None)])
    body += details_table([("Student", f"{name} ({email})" if name and email else who),
                           ("Session", "Ended and the station locked" if session_ended else ""),
                           ("Upcoming bookings", f"{bookings_cancelled} cancelled" if bookings_cancelled else "")], "Student")
    for i, r in enumerate(refusals[:10], 1):
        body += details_table([("When", r.get("when")), ("Station", r.get("station")), ("Logged by", r.get("staff")),
                               ("What happened", r.get("description"))], f"Refusal {i}")
    # No link button (Purdue's filter): plain directions instead.
    body += small("Once they've met with a director, open their profile in <b>Nova</b> (<b>Arena Staff &rsaquo; Students</b>) and use "
                  "<b>Lift Suspension</b>. Lifting it also resets their wellness strikes.")
    html = layout(heading=f"{who} was suspended automatically", badge="Automatic suspension", badge_color="red",
                  intro_html=intro, body_html=body,
                  reason="You're receiving this because you're on the director list in Nova (Settings > Email & Notifications).",
                  logo_src=logo_src)
    lines = [f"{who} reached {checks}, so Nova suspended their arena access automatically.", ""]
    for i, r in enumerate(refusals[:10], 1):
        lines.append(f"Refusal {i}: {r.get('when')} at {r.get('station')} (logged by {r.get('staff')}): {r.get('description')}")
    lines += ["", "Once they've met with a director, open their profile in Nova (Arena Staff > Students) and use Lift Suspension. "
              "Lifting it also resets their wellness strikes."]
    text = _text(lines, [("Student", f"{name} ({email})" if name and email else who),
                         ("Student emailed", "Yes" if emailed_student else "No" if emailed_student is not None else ""),
                         ("Upcoming bookings cancelled", bookings_cancelled or "")])
    return f"Wellness suspension: {who}", text, html


def student_reinstated(*, name, note="", logo_src=None):
    """Sent when an admin lifts a suspension."""
    first = _first(name)
    intro = (paragraph(f"Hi {esc(first)},")
             + paragraph("Good news: your access to the <b>PNW Esports Arena</b> has been <b>restored</b>. "
                         "You can check in at the kiosks, sign in on a PC and book stations again."))
    body = (note_box("Note from staff", note, "#16a34a", "#f0fdf4") if (note or "").strip() else "")
    body += paragraph("Thanks for meeting with us. We'll see you at the arena!")
    html = layout(heading="Your arena access is restored", badge="Access restored", badge_color="green",
                  preheader="You can check in, sign in and book stations again.",
                  intro_html=intro, body_html=body,
                  reason="You're receiving this because your arena access was restored.", logo_src=logo_src)
    text = _text([f"Hi {first},", "",
                  "Your access to the PNW Esports Arena has been restored. You can check in at the kiosks, "
                  "sign in on a PC and book stations again."]
                 + (["", f"Note from staff: {note}"] if (note or "").strip() else [])
                 + ["", "Thanks for meeting with us. We'll see you at the arena!"])
    return "Your PNW Esports Arena access is restored", text, html


# ---------------------------------------------------------------- a message from staff (admins write it)

def _message_html(message):
    """Plain text from the compose box -> paragraphs (blank line) and line breaks. Always escaped."""
    blocks = [b.strip() for b in (message or "").replace("\r\n", "\n").split("\n\n") if b.strip()]
    return "".join(paragraph(esc(b).replace("\n", "<br>")) for b in blocks)


def staff_message(*, name, subject, message, sender="", logo_src=None):
    """An email an admin writes to a student from their profile in Nova."""
    first = _first(name)
    sender = (sender or "").strip() or "Arena staff"
    sign = (f'<p style="margin:22px 0 0;font:15.5px/1.6 {M.FONT};color:{M.BODY};">Best regards,<br>'
            f'<b style="color:{M.INK};">{esc(sender)}</b><br>'
            f'<span style="font-size:13.5px;color:{M.MUTED};">PNW Esports Arena staff</span></p>')
    html = layout(heading=subject, badge="Message from arena staff", badge_color="blue",
                  intro_html=paragraph(f"Hi {esc(first)},"), body_html=_message_html(message) + sign,
                  reason="You're receiving this because a staff member at the PNW Esports Arena wrote to you.", logo_src=logo_src)
    text = (f"Hi {first},\n\n" + (message or "").strip() + f"\n\nBest regards,\n{sender}\nPNW Esports Arena staff\n" + M.text_footer())
    return subject, text, html


# ---------------------------------------------------------------- weekly arena report (to the director list)

def _hm(sec):
    sec = int(sec or 0)
    h, m = divmod(sec // 60, 60)
    return f"{h}h {m}m" if h else f"{m}m"


def _hour_label(h):
    if h is None:
        return ""
    return f"{(h % 12) or 12} {'AM' if h < 12 else 'PM'}"


def _day_bars(by_day):
    """Check-ins per day as simple bars (tables only, so every mail app shows them)."""
    top = max([d["count"] for d in by_day] or [0]) or 1
    rows = []
    for d in by_day:
        try:
            lbl = datetime.strptime(d["date"], "%Y-%m-%d").strftime("%a %b %d").replace(" 0", " ")
        except ValueError:
            lbl = d["date"]
        w = max(2, round(d["count"] / top * 100)) if d["count"] else 0
        bar = (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="{w}%" style="border-collapse:collapse;"><tr>'
               f'<td height="12" bgcolor="#cfb991" style="height:12px;line-height:12px;font-size:0;background:#cfb991;border-radius:6px;">&nbsp;</td></tr></table>') if w else ""
        rows.append(f'<tr><td style="padding:6px 10px 6px 0;font:13px/1.4 {M.FONT};color:{M.MUTED};white-space:nowrap;width:92px;">{esc(lbl)}</td>'
                    f'<td style="padding:6px 0;">{bar}</td>'
                    f'<td align="right" style="padding:6px 0 6px 10px;font:600 13.5px/1.4 {M.FONT};color:{M.INK};width:40px;">{d["count"]}</td></tr>')
    return ('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:6px 0 4px;border-collapse:collapse;">'
            + "".join(rows) + "</table>")


def weekly_report(data, logo_src=None):
    """Last week at the arena, for directors."""
    start, end = data["start"], data["end"]
    span = f"{start.strftime('%b %d').replace(' 0', ' ')} \u2013 {end.strftime('%b %d, %Y').replace(' 0', ' ')}"
    tp = data.get("trend_pct")
    trend = (f"{'+' if tp >= 0 else ''}{tp}% vs the week before" if tp is not None else "No data for the week before")
    intro = paragraph(f"Here's how the <b>PNW Esports Arena</b> did last week, <b>{esc(span)}</b>.")
    body = stat_row([("Check-ins", str(data["checkins"]), None), ("Players", str(data["unique"]), None),
                     ("Play time", _hm(data["play_seconds"]), None)])
    body += small(esc(trend) + (f" ({data['prev_checkins']} check-ins)" if tp is not None else ""))
    # busiest times
    bd, ph, ps = data.get("busiest_day") or {}, data.get("peak_hour") or {}, data.get("peak_slot") or {}
    try:
        bd_lbl = datetime.strptime(bd["date"], "%Y-%m-%d").strftime("%A, %b %d").replace(" 0", " ") if bd.get("date") else ""
    except (ValueError, KeyError):
        bd_lbl = ""
    body += details_table([("Busiest day", f"{bd_lbl} ({bd.get('count', 0)} check-ins)" if bd_lbl else ""),
                           ("Busiest hour", f"{_hour_label(ph.get('hour'))} ({ph.get('count', 0)} check-ins)" if ph.get("hour") is not None else ""),
                           ("Peak time", f"{ps.get('day')} at {_hour_label(ps.get('hour'))}" if ps.get("day") else "")], "Busiest times")
    if data.get("by_day"):
        body += M.section_label("Check-ins by day") + _day_bars(data["by_day"])
    # players
    bt = data.get("by_type") or {}
    body += details_table([("New players", str(data["new"])), ("Returning players", str(data["returning"])),
                           ("Guests / Varsity & JV / Staff", f"{bt.get('guest', 0)} / {bt.get('varsity', 0)} / {bt.get('staff', 0)}")], "Players")
    if data.get("top_visitors"):
        body += details_table([(v.get("name") or v.get("email") or "Player", f"{v['count']} visit{'s' if v['count'] != 1 else ''}")
                               for v in data["top_visitors"]], "Regulars")
    if data.get("top_stations"):
        body += details_table([(x["machine"], f"{_hm(x['seconds'])} \u00b7 {x['sessions']} session{'s' if x['sessions'] != 1 else ''}")
                               for x in data["top_stations"]], "Top stations by play time")
    w = data["wellness"]
    body += details_table([("Checks", str(w["total"])), ("Completed", str(w["completed"])),
                           ("Left the arena (completed)", str(w["left_arena"]) if w["left_arena"] else ""),
                           ("Refused", str(w["refused"])), ("Put on hold", str(w["holds"]) if w["holds"] else ""),
                           ("Stations that locked (missed)", str(w["missed"]) if w["missed"] else ""),
                           ("Automatic suspensions", str(w["auto_suspended"]) if w["auto_suspended"] else "")], "Wellness checks")
    i = data["incidents"]
    body += details_table([("Incident reports filed", str(i["total"])), ("Still open", str(i["open"]) if i["total"] else ""),
                           ("High severity", str(i["high"]) if i["high"] else ""),
                           ("Suspensions", str(data["suspensions"])), ("Kiosk help requests", str(data["help_requests"]))], "Safety")
    body += small("The full numbers are in Nova under <b>Arena Staff &rsaquo; Activity</b>.")
    html = layout(heading="Weekly arena report", badge=span, badge_color="purple", intro_html=intro, body_html=body,
                  reason="You're receiving this because you're on the director list in Nova and the weekly report is turned on "
                         "(Settings > Email & Notifications).", logo_src=logo_src)
    lines = [f"PNW Esports Arena weekly report: {span}", "",
             f"Check-ins: {data['checkins']} ({trend})", f"Players: {data['unique']} ({data['new']} new, {data['returning']} returning)",
             f"Play time: {_hm(data['play_seconds'])}", "",
             f"Wellness checks: {w['total']} (completed {w['completed']}, refused {w['refused']}, left the arena {w['left_arena']})",
             f"Incident reports: {i['total']} ({i['open']} still open) · Suspensions: {data['suspensions']} · Kiosk help requests: {data['help_requests']}",
             "", "The full numbers are in Nova under Arena Staff > Activity."]
    text = "\n".join(lines) + "\n" + M.text_footer()
    return f"Weekly arena report: {span}", text, html
