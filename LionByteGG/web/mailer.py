"""Nova email sender.

The mail account comes from the server's private LionByteGG/.env file (never from code):

    EMAIL_ENABLED=1
    EMAIL_SMTP_HOST=smtp.gmail.com
    EMAIL_SMTP_PORT=587            # 587 = STARTTLS, 465 = SSL
    EMAIL_USERNAME=arena@example.com
    EMAIL_PASSWORD=app-password    # for Gmail/Outlook use an "app password", not the real one
    EMAIL_FROM_NAME=PNW Esports Arena
    EMAIL_REPLY_TO=                # optional
    EMAIL_NOTIFY_INCIDENTS=1       # default for "email students about incident reports"

What gets emailed, to whom, and the Discord link live in data/email_settings.json and are
edited in Settings -> Nova -> Email & Notifications.

Sending happens on a background thread, so a slow or broken mail server can never slow
down or break the page that triggered it. Every attempt is logged.
"""
import io
import os
import ssl
import json
import time
import smtplib
import logging
import threading
import html as _html
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, formatdate

logger = logging.getLogger("LionByteGG")

_WEB_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(os.path.dirname(_WEB_DIR), "data", "email_settings.json")
LOG_FILE = os.path.join(os.path.dirname(_WEB_DIR), "data", "email_log.json")
LOG_KEEP = 300
LOGO_FILE = os.path.join(_WEB_DIR, "static", "images", "pnw-logo.png")
LOGO_CID = "pnwlogo"


def _env(key, default=""):
    return (os.environ.get(key) or default).strip()


def _password(host):
    pw = os.environ.get("EMAIL_PASSWORD", "")
    # Google shows app passwords as "abcd efgh ijkl mnop"; the real password has no spaces.
    return pw.replace(" ", "").strip() if "gmail" in (host or "").lower() else pw


# ---------------------------------------------------------------- what to send (Settings page)

def _default_settings():
    return {
        "student_incident": _env("EMAIL_NOTIFY_INCIDENTS") in ("1", "true", "yes", "on"),
        "director_incident": True,
        "director_emails": [],
        "director_include_description": True,
        "booking_confirm": True,
        "booking_updates": True,
        "discord_invite": "",
        "footer_note": "",
        "contact_email": "pnwesports@purdue.edu",
    }


_settings_lock = threading.Lock()


def email_settings():
    d = _default_settings()
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            d.update({k: v for k, v in saved.items() if k in d})
    except FileNotFoundError:
        pass
    except Exception as e:
        logger.warning(f"[EMAIL] could not read email settings: {e}")
    return d


def _clean_email(v):
    v = str(v or "").strip().lower()
    if "@" not in v or any(c in v for c in " \r\n,;<>\"'") or len(v) > 120 or v.startswith("@") or v.endswith("@"):
        return None
    return v


def save_email_settings(changes):
    """Validate and save. Returns (settings, error)."""
    d = email_settings()
    for k in ("student_incident", "director_incident", "director_include_description", "booking_confirm", "booking_updates"):
        if k in changes:
            d[k] = bool(changes[k])
    if "director_emails" in changes:
        raw = changes["director_emails"] if isinstance(changes["director_emails"], list) else []
        good, bad = [], []
        for e in raw[:25]:
            c = _clean_email(e)
            (good if c else bad).append(c or str(e))
        if bad:
            return None, f"Not a valid email: {', '.join(bad[:3])}"
        d["director_emails"] = list(dict.fromkeys(good))
    if "discord_invite" in changes:
        u = str(changes["discord_invite"] or "").strip()
        if u and not u.lower().startswith(("https://discord.gg/", "https://discord.com/invite/", "https://www.discord.gg/")):
            return None, "The Discord link should look like https://discord.gg/yourcode"
        d["discord_invite"] = u[:120]
    if "footer_note" in changes:
        d["footer_note"] = str(changes["footer_note"] or "").strip()[:240]
    if "contact_email" in changes:
        ce = _clean_email(changes["contact_email"])
        if not ce:
            return None, "The contact email should be a full address, like pnwesports@purdue.edu"
        d["contact_email"] = ce
    with _settings_lock:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
        os.replace(tmp, SETTINGS_FILE)
    return d, None


def contact_email():
    """Where emails tell people to write with questions (they're asked not to reply)."""
    return email_settings().get("contact_email") or "pnwesports@purdue.edu"


# ---------------------------------------------------------------- account

def config():
    return {
        "enabled": _env("EMAIL_ENABLED") in ("1", "true", "yes", "on"),
        "host": _env("EMAIL_SMTP_HOST"),
        "port": int(_env("EMAIL_SMTP_PORT", "587") or 587),
        "username": _env("EMAIL_USERNAME"),
        "password": _password(_env("EMAIL_SMTP_HOST")),
        "from_name": _env("EMAIL_FROM_NAME", "PNW Esports Arena"),
        "reply_to": _env("EMAIL_REPLY_TO"),
        "notify_incidents": bool(email_settings().get("student_incident")),
    }


def is_ready():
    c = config()
    return bool(c["enabled"] and c["host"] and c["username"] and c["password"])


def status():
    """Safe summary for the UI/terminal (never includes the password)."""
    c = config()
    return {"enabled": c["enabled"], "configured": is_ready(), "host": c["host"], "port": c["port"],
            "from": c["username"], "from_name": c["from_name"], "reply_to": c["reply_to"],
            "notify_incidents": c["notify_incidents"]}


# ---------------------------------------------------------------- logo (embedded in the email)

_logo_cache = {}


def logo_png():
    """The PNW logo, sized for email (about 360px wide for sharp 2x display). Embedded in each
    email so it shows even when a mail app blocks outside images."""
    if "png" not in _logo_cache:
        data = b""
        try:
            from PIL import Image
            im = Image.open(LOGO_FILE).convert("RGBA")
            w = 360
            im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "PNG", optimize=True)
            data = buf.getvalue()
        except Exception:
            try:
                with open(LOGO_FILE, "rb") as f:
                    data = f.read()
            except Exception:
                data = b""
        _logo_cache["png"] = data
    return _logo_cache["png"]


# ---------------------------------------------------------------- sending

def _build(to, subject, text, html_body=None):
    c = config()
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((c["from_name"], c["username"]))
    msg["To"] = to
    if c["reply_to"]:
        msg["Reply-To"] = c["reply_to"]
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=(c["username"].split("@")[-1] or "nova.local"))
    msg["Auto-Submitted"] = "auto-generated"
    msg["X-Auto-Response-Suppress"] = "OOF, AutoReply"
    msg.set_content(text)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
        if f"cid:{LOGO_CID}" in html_body:
            png = logo_png()
            if png:
                html_part = msg.get_payload()[-1]
                html_part.add_related(png, maintype="image", subtype="png", cid=f"<{LOGO_CID}>", filename="pnw-logo.png")
    return msg


# Errors worth retrying (the server was busy or the connection dropped). A wrong password or
# a refused address won't fix itself, so those fail straight away.
_TRANSIENT = (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, ConnectionError, TimeoutError, OSError)


def _send_once(to, subject, text, html_body):
    """One attempt. Returns (ok, error, retry_makes_sense)."""
    c = config()
    try:
        msg = _build(to, subject, text, html_body)
        ctx = ssl.create_default_context()
        if c["port"] == 465:
            with smtplib.SMTP_SSL(c["host"], c["port"], context=ctx, timeout=20) as s:
                s.login(c["username"], c["password"])
                s.send_message(msg)
        else:
            with smtplib.SMTP(c["host"], c["port"], timeout=20) as s:
                s.starttls(context=ctx)
                s.login(c["username"], c["password"])
                s.send_message(msg)
        return True, None, False
    except smtplib.SMTPAuthenticationError:
        return False, "The mail server rejected the username/password (use an app password)", False
    except smtplib.SMTPRecipientsRefused:
        return False, "The mail server refused this address", False
    except smtplib.SMTPResponseException as e:
        # 4xx = try again later, 5xx = permanent
        return False, f"Mail server said {e.smtp_code}: {(e.smtp_error or b'').decode('utf-8', 'replace')[:160]}", 400 <= e.smtp_code < 500
    except _TRANSIENT as e:
        return False, f"{type(e).__name__}: {e}", True
    except Exception as e:
        return False, f"{type(e).__name__}: {e}", False


def send_now(to, subject, text, html_body=None, *, kind="", attempts=1):
    """Send (blocking). Retries temporary failures up to `attempts` times. Returns (ok, error).
    Every result goes in the delivery log (Settings > Email & Notifications)."""
    if not is_ready():
        return False, "Email isn't set up yet (see EMAIL_* in the server's .env file)"
    to = (to or "").strip()
    if "@" not in to or "\n" in to or "\r" in to:
        return False, "Invalid recipient address"
    ok, err, tries = False, None, 0
    for tries in range(1, max(1, attempts) + 1):
        ok, err, again = _send_once(to, subject, text, html_body)
        if ok or not again or tries >= attempts:
            break
        time.sleep(min(60, 5 * 3 ** (tries - 1)))        # 5s, 15s, 45s
    if ok:
        logger.info(f"[EMAIL] sent '{subject}' to {to}" + (f" (after {tries} tries)" if tries > 1 else ""))
    else:
        logger.warning(f"[EMAIL] failed to send '{subject}' to {to}: {err}")
    _log_send(to, subject, ok, err, kind, tries)
    return ok, err


def send_async(to, subject, text, html_body=None, kind=""):
    """Send in the background (with retries), so the page that triggered it never waits.
    Returns False straight away if email isn't configured."""
    if not is_ready():
        return False
    threading.Thread(target=send_now, args=(to, subject, text, html_body),
                     kwargs={"kind": kind, "attempts": 4}, daemon=True).start()
    return True


# ---------------------------------------------------------------- delivery log

_log_lock = threading.Lock()


def _log_send(to, subject, ok, err, kind, tries):
    try:
        with _log_lock:
            rows = recent_sends(LOG_KEEP)
            rows.insert(0, {"at": datetime.now().isoformat(timespec="seconds"), "to": to, "subject": subject[:200],
                            "ok": bool(ok), "error": (err or "")[:240], "kind": kind or "", "tries": tries})
            os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
            tmp = LOG_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(rows[:LOG_KEEP], f)
            os.replace(tmp, LOG_FILE)
    except Exception as e:
        logger.warning(f"[EMAIL] could not write the delivery log: {e}")


def recent_sends(limit=50):
    """Newest first: [{at, to, subject, ok, error, kind, tries}]."""
    try:
        with open(LOG_FILE, encoding="utf-8") as f:
            rows = json.load(f)
        return rows[:limit] if isinstance(rows, list) else []
    except FileNotFoundError:
        return []
    except Exception:
        return []


# ---------------------------------------------------------------- the email layout
# Table-based, inline-styled HTML that renders the same in Gmail, Outlook, Apple Mail and on
# phones. Readable without images, and every email also has a plain-text version.

FONT = "'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
INK, MUTED, LINE, GOLD = "#111827", "#6b7280", "#e5e7eb", "#cfb991"
BADGES = {
    "green": ("#166534", "#dcfce7"), "red": ("#991b1b", "#fee2e2"), "amber": ("#92400e", "#fef3c7"),
    "blue": ("#1e40af", "#dbeafe"), "gray": ("#374151", "#f3f4f6"), "purple": ("#5b21b6", "#ede9fe"),
}


def esc(s):
    return _html.escape(str(s if s is not None else ""))


def details_table(rows):
    """[(label, value)] -> a clean two-column table. Values are escaped; pass ('label', Markup) via html= dict."""
    out = []
    for r in rows:
        if not r or r[1] in (None, "", []):
            continue
        label, value = r[0], r[1]
        val_html = value["html"] if isinstance(value, dict) and "html" in value else esc(value)
        out.append(f'<tr><td valign="top" style="padding:11px 14px 11px 0;border-bottom:1px solid {LINE};font:13px/1.5 {FONT};color:{MUTED};width:38%;">{esc(label)}</td>'
                   f'<td valign="top" style="padding:11px 0;border-bottom:1px solid {LINE};font:600 14px/1.5 {FONT};color:{INK};">{val_html}</td></tr>')
    if not out:
        return ""
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:6px 0 4px;border-collapse:collapse;">{"".join(out)}</table>'


def code_box(label, code, hint=""):
    spaced = " ".join(str(code)[i:i + 3] for i in range(0, len(str(code)), 3))
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:18px 0 8px;">'
            f'<tr><td align="center" style="background:#f9fafb;border:1px dashed #d1d5db;border-radius:12px;padding:18px 16px;">'
            f'<div style="font:700 11px/1.4 {FONT};letter-spacing:2px;text-transform:uppercase;color:{MUTED};">{esc(label)}</div>'
            f'<div style="font:800 34px/1.25 Consolas, \'Courier New\', monospace;letter-spacing:6px;color:{INK};margin-top:6px;">{esc(spaced)}</div>'
            + (f'<div style="font:13px/1.5 {FONT};color:{MUTED};margin-top:6px;">{esc(hint)}</div>' if hint else "")
            + '</td></tr></table>')


def note_box(title, body, color="#cfb991", bg="#fffbeb"):
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:16px 0 6px;">'
            f'<tr><td style="background:{bg};border-left:4px solid {color};border-radius:8px;padding:13px 16px;">'
            + (f'<div style="font:700 13px/1.4 {FONT};color:{INK};margin-bottom:4px;">{esc(title)}</div>' if title else "")
            + f'<div style="font:14px/1.6 {FONT};color:#374151;white-space:pre-wrap;">{esc(body)}</div></td></tr></table>')


def button(text, url, bg=INK, fg="#ffffff"):
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:20px 0 6px;"><tr>'
            f'<td align="center" bgcolor="{bg}" style="border-radius:10px;">'
            f'<a href="{esc(url)}" target="_blank" style="display:inline-block;padding:13px 24px;font:700 15px/1.2 {FONT};color:{fg};text-decoration:none;border-radius:10px;">{esc(text)}</a>'
            f'</td></tr></table>')


def paragraph(text_html):
    return f'<p style="margin:0 0 14px;font:15px/1.65 {FONT};color:#374151;">{text_html}</p>'


def layout(*, heading, intro_html, body_html="", badge=None, badge_color="gray", preheader="", reason="", logo_src=None):
    """The full email. logo_src defaults to the embedded logo (cid:); previews pass a normal URL."""
    s = email_settings()
    c = config()
    brand = esc(c["from_name"] or "PNW Esports Arena")
    logo = logo_src or f"cid:{LOGO_CID}"
    fg, bg = BADGES.get(badge_color, BADGES["gray"])
    badge_html = (f'<span style="display:inline-block;padding:5px 11px;border-radius:999px;background:{bg};color:{fg};'
                  f'font:800 11px/1.3 {FONT};letter-spacing:1.2px;text-transform:uppercase;">{esc(badge)}</span>') if badge else ""
    discord = (s.get("discord_invite") or "").strip()
    discord_html = ""
    if discord:
        discord_html = (f'<tr><td style="padding:22px 32px 6px;" align="center">'
                        f'<div style="font:700 15px/1.4 {FONT};color:{INK};">Join the PNW Esports community</div>'
                        f'<div style="font:13px/1.5 {FONT};color:{MUTED};margin:4px 0 0;">Events, tournaments, team tryouts and arena news.</div>'
                        f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:12px auto 0;"><tr>'
                        f'<td align="center" bgcolor="#5865F2" style="border-radius:10px;">'
                        f'<a href="{esc(discord)}" target="_blank" style="display:inline-block;padding:11px 22px;font:700 14px/1.2 {FONT};color:#ffffff;text-decoration:none;border-radius:10px;">Join our Discord</a>'
                        f'</td></tr></table>'
                        f'<div style="font:12px/1.5 {FONT};color:#9ca3af;margin-top:8px;"><a href="{esc(discord)}" style="color:#5865F2;text-decoration:underline;">{esc(discord)}</a></div>'
                        f'</td></tr>')
    contact = s.get("contact_email") or "pnwesports@purdue.edu"
    footer_note = (s.get("footer_note") or "").strip()
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light"><title>{esc(heading)}</title></head>
<body style="margin:0;padding:0;background:#f3f4f6;-webkit-text-size-adjust:100%;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#f3f4f6" style="background:#f3f4f6;">
<tr><td align="center" style="padding:28px 12px;">
  <table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;background:#ffffff;border:1px solid {LINE};border-radius:16px;border-collapse:separate;overflow:hidden;">
    <tr><td style="padding:24px 32px 18px;border-bottom:4px solid {GOLD};">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>
        <td valign="middle"><img src="{esc(logo)}" width="104" alt="PNW" style="display:block;width:104px;height:auto;border:0;outline:none;text-decoration:none;"></td>
        <td valign="middle" align="right" style="font:700 12px/1.4 {FONT};letter-spacing:1.6px;text-transform:uppercase;color:{MUTED};">{brand}</td>
      </tr></table>
    </td></tr>
    <tr><td style="padding:28px 32px 8px;">
      {badge_html}
      <h1 style="margin:{'14px' if badge_html else '0'} 0 12px;font:800 24px/1.3 {FONT};color:{INK};letter-spacing:-0.3px;">{esc(heading)}</h1>
      {intro_html}
      {body_html}
    </td></tr>
    {discord_html}
    <tr><td style="padding:22px 32px 26px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td style="border-top:1px solid {LINE};padding-top:16px;font:12px/1.6 {FONT};color:{MUTED};" align="center">
        <b style="color:#374151;">{brand}</b> &middot; Purdue University Northwest<br>
        {esc(reason) + '<br>' if reason else ''}{esc(footer_note) + '<br>' if footer_note else ''}Questions? Email <a href="mailto:{esc(contact)}" style="color:#374151;">{esc(contact)}</a> or talk with staff at the arena.<br>
        <b style="color:#374151;">Please don't reply to this email.</b> This inbox isn't monitored.
      </td></tr></table>
    </td></tr>
  </table>
  <div style="font:11px/1.5 {FONT};color:#9ca3af;margin-top:12px;">This is an automated message from the {brand} staff system.</div>
</td></tr></table>
</body></html>"""


def render(title, intro, rows=None, footer=""):
    """Simple message in the standard layout (kept for older callers, e.g. the test email)."""
    body = details_table(rows or []) + (paragraph(esc(footer)) if footer else "")
    return layout(heading=title, intro_html=intro, body_html=body)


def text_footer():
    s = email_settings()
    c = config()
    lines = ["", "--", f"{c['from_name'] or 'PNW Esports Arena'} · Purdue University Northwest"]
    if s.get("discord_invite"):
        lines.append(f"Join our Discord: {s['discord_invite']}")
    lines.append(f"Questions? Email {s.get('contact_email') or 'pnwesports@purdue.edu'} or talk with staff at the arena.")
    lines.append("Please don't reply to this email. This inbox isn't monitored.")
    return "\n".join(lines)
