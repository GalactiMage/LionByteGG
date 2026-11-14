"""Nova email sender.

Configured entirely from the server's private .env file (never from code):

    EMAIL_ENABLED=1
    EMAIL_SMTP_HOST=smtp.gmail.com
    EMAIL_SMTP_PORT=587            # 587 = STARTTLS, 465 = SSL
    EMAIL_USERNAME=arena@example.com
    EMAIL_PASSWORD=app-password    # for Gmail/Outlook use an "app password", not the real one
    EMAIL_FROM_NAME=PNW Esports Arena
    EMAIL_REPLY_TO=                # optional
    EMAIL_NOTIFY_INCIDENTS=1       # email students when an incident report is filed about them

Sending happens on a background thread, so a slow or broken mail server can never
slow down or break the page that triggered it. Every attempt is logged.
"""
import os
import ssl
import smtplib
import logging
import threading
import html as _html
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

logger = logging.getLogger("LionByteGG")


def _env(key, default=""):
    return (os.environ.get(key) or default).strip()


def _password(host):
    pw = os.environ.get("EMAIL_PASSWORD", "")
    # Google shows app passwords as "abcd efgh ijkl mnop"; the real password has no spaces.
    return pw.replace(" ", "").strip() if "gmail" in (host or "").lower() else pw


def config():
    return {
        "enabled": _env("EMAIL_ENABLED") in ("1", "true", "yes", "on"),
        "host": _env("EMAIL_SMTP_HOST"),
        "port": int(_env("EMAIL_SMTP_PORT", "587") or 587),
        "username": _env("EMAIL_USERNAME"),
        "password": _password(_env("EMAIL_SMTP_HOST")),
        "from_name": _env("EMAIL_FROM_NAME", "PNW Esports Arena"),
        "reply_to": _env("EMAIL_REPLY_TO"),
        "notify_incidents": _env("EMAIL_NOTIFY_INCIDENTS") in ("1", "true", "yes", "on"),
    }


def is_ready():
    c = config()
    return bool(c["enabled"] and c["host"] and c["username"] and c["password"])


def status():
    """Safe summary for the UI/terminal (never includes the password)."""
    c = config()
    return {"enabled": c["enabled"], "configured": is_ready(), "host": c["host"], "port": c["port"],
            "from": c["username"], "from_name": c["from_name"], "notify_incidents": c["notify_incidents"]}


def _build(to, subject, text, html_body=None):
    c = config()
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((c["from_name"], c["username"]))
    msg["To"] = to
    if c["reply_to"]:
        msg["Reply-To"] = c["reply_to"]
    msg["Message-ID"] = make_msgid(domain=(c["username"].split("@")[-1] or "nova.local"))
    msg.set_content(text)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    return msg


def send_now(to, subject, text, html_body=None):
    """Send immediately (blocking). Returns (ok, error)."""
    if not is_ready():
        return False, "Email isn't set up yet (see EMAIL_* in the server's .env file)"
    to = (to or "").strip()
    if "@" not in to or "\n" in to or "\r" in to:
        return False, "Invalid recipient address"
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
        logger.info(f"[EMAIL] sent '{subject}' to {to}")
        return True, None
    except smtplib.SMTPAuthenticationError:
        err = "The mail server rejected the username/password (use an app password)"
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
    logger.warning(f"[EMAIL] failed to send '{subject}' to {to}: {err}")
    return False, err


def send_async(to, subject, text, html_body=None):
    """Fire-and-forget. Returns False straight away if email isn't configured."""
    if not is_ready():
        return False
    threading.Thread(target=send_now, args=(to, subject, text, html_body), daemon=True).start()
    return True


def render(title, intro, rows=None, footer=""):
    """A simple, professional HTML email: header, intro text, a details table, footer."""
    c = config()
    esc = lambda s: _html.escape(str(s or ""))
    table = ""
    if rows:
        table = "<table style='width:100%;border-collapse:collapse;margin:18px 0'>" + "".join(
            f"<tr><td style='padding:8px 10px;border-bottom:1px solid #eee;color:#666;width:38%;font-size:14px'>{esc(k)}</td>"
            f"<td style='padding:8px 10px;border-bottom:1px solid #eee;color:#111;font-size:14px'>{esc(v)}</td></tr>"
            for k, v in rows if v) + "</table>"
    return f"""<!doctype html><html><body style="margin:0;background:#f4f4f5;font-family:Segoe UI,Arial,sans-serif">
<div style="max-width:600px;margin:24px auto;background:#fff;border-radius:12px;overflow:hidden;border:1px solid #e5e7eb">
  <div style="background:#111827;padding:20px 26px;border-bottom:4px solid #CFB991">
    <div style="color:#CFB991;font-size:12px;letter-spacing:2px;text-transform:uppercase;font-weight:700">{esc(c['from_name'])}</div>
    <div style="color:#fff;font-size:20px;font-weight:700;margin-top:4px">{esc(title)}</div>
  </div>
  <div style="padding:24px 26px;color:#222;font-size:15px;line-height:1.6">
    {intro}
    {table}
    <p style="color:#666;font-size:13px;margin-top:22px">{footer}</p>
  </div>
  <div style="background:#f9fafb;padding:14px 26px;color:#999;font-size:12px">This is an automated message from the arena's staff system.</div>
</div></body></html>"""
