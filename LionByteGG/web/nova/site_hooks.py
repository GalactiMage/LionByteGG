"""Live notifications, security headers, error handlers, slow-request log.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta, timezone
from flask import has_request_context, jsonify, render_template, request, session
import os
import threading
import time
import uuid

import auth_db

from .core import (
    api_auth_required, app, DATA_DIR, load_json_file, logger, _nova_allowed_origins, save_json_file,
)


# ============ Live Notifications API ============
# The bell in the top right. Each notification can have an audience:
#   None / "all"   -> everyone signed in (older notifications)
#   "directors"    -> admins + the Directors group
#   "user:<key>"   -> one person (e.g. a test notification)
# Read and Clear are per person, so one person clearing the bell never hides it for others.

LIVE_NOTIFICATIONS_FILE = os.path.join(DATA_DIR, "live_notifications.json")
DIRECTOR_GROUPS = {"directors"}          # group names (lower-case) that count as directors
_notif_lock = threading.Lock()
_dir_cache = {}                          # user id -> (time, is_director)


def _notif_load():
    d = load_json_file(LIVE_NOTIFICATIONS_FILE, {"notifications": [], "last_cleared": None}) or {}
    d.setdefault("notifications", [])
    d.setdefault("cleared_by", {})
    return d


def _viewer():
    """(key, is_director) for whoever is signed in."""
    u = session.get("dashboard_user") or {}
    if not u and session.get("authenticated") and session.get("legacy_login"):
        return "legacy", True
    uid = u.get("id")
    key = f"u:{uid}"
    if u.get("is_admin") or (session.get("authenticated") and session.get("legacy_login")):
        return key, True
    hit = _dir_cache.get(uid)
    if hit and time.time() - hit[0] < 60:
        return key, hit[1]
    is_dir = False
    try:
        full = auth_db.get_user_by_id(uid) or {}
        if full.get("is_admin"):
            is_dir = True
        elif full.get("group_id") is not None:
            names = {g["id"]: (g.get("name") or "") for g in auth_db.get_all_groups()}
            is_dir = names.get(full.get("group_id"), "").strip().lower() in DIRECTOR_GROUPS
    except Exception as e:
        logger.warning(f"[NOTIF] director lookup failed for {uid}: {e}")
    _dir_cache[uid] = (time.time(), is_dir)
    return key, is_dir


def _visible(n, key, is_dir):
    if key in (n.get("exclude") or []):
        return False
    aud = n.get("audience")
    if not aud or aud == "all":
        return True
    if aud == "directors":
        return is_dir
    if aud.startswith("user:"):
        return aud[5:] == key
    return False


def _parse_ts(n):
    try:
        return datetime.fromisoformat((n.get("timestamp") or "2000-01-01T00:00:00+00:00").replace("Z", "+00:00"))
    except Exception:
        return datetime(2000, 1, 1, tzinfo=timezone.utc)


def _mine(d, key, is_dir):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    cleared = d["cleared_by"].get(key)
    cleared_dt = datetime.fromisoformat(cleared) if cleared else None
    out = []
    for n in d["notifications"]:
        ts = _parse_ts(n)
        if ts <= cutoff or (cleared_dt and ts <= cleared_dt) or not _visible(n, key, is_dir):
            continue
        out.append(n)
    return out


@app.route('/api/live-notifications')
@api_auth_required
def api_get_live_notifications():
    """Notifications for the bell: only the ones meant for this person, with their own read state."""
    key, is_dir = _viewer()
    mine = _mine(_notif_load(), key, is_dir)
    shown = []
    for n in mine[:50]:
        v = {k: v for k, v in n.items() if k not in ("read_by", "exclude", "audience")}
        v["read"] = bool(n.get("read")) or key in (n.get("read_by") or [])
        v["for_directors"] = n.get("audience") == "directors"
        shown.append(v)
    return jsonify({"notifications": shown, "count": len(mine)})


@app.route('/api/live-notifications/mark-read', methods=['POST'])
@api_auth_required
def api_mark_notifications_read():
    """Mark one notification (body: {"id": ...}) or all of mine as read, for me only."""
    key, is_dir = _viewer()
    only = (request.get_json(silent=True) or {}).get("id")
    with _notif_lock:
        d = _notif_load()
        for n in _mine(d, key, is_dir):
            if only and n.get("id") != only:
                continue
            rb = n.setdefault("read_by", [])
            if key not in rb:
                rb.append(key)
        save_json_file(LIVE_NOTIFICATIONS_FILE, d)
    return jsonify({"success": True})


@app.route('/api/live-notifications/clear', methods=['POST'])
@api_auth_required
def api_clear_notifications():
    """Clear my bell (everyone else keeps theirs)."""
    key, _ = _viewer()
    with _notif_lock:
        d = _notif_load()
        d["cleared_by"][key] = datetime.now(timezone.utc).isoformat()
        save_json_file(LIVE_NOTIFICATIONS_FILE, d)
    return jsonify({"success": True})


def add_live_notification(notif_type, title, message, link=None, target_id=None, audience=None, exclude=None,
                          dedupe_key=None, direct=False):
    """Add a notification to the bell. Works from background threads too (no request needed).
    audience: None (everyone) | "directors" | "user:<key>". exclude: viewer keys that shouldn't get it
    (e.g. the person who did the thing). dedupe_key: skip if the same event was already posted in 24 h.
    direct: clicking it in the bell goes straight to `link`."""
    with _notif_lock:
        notifications = _notif_load()
        if dedupe_key and any(n.get("dedupe_key") == dedupe_key for n in notifications["notifications"][:100]):
            return None
        notification = {
            "id": f"notif_{datetime.now().strftime('%Y%m%d%H%M%S')}_{os.urandom(4).hex()}",
            "type": notif_type,  # registration, warning, kick, ban, team, info, incident, wellness, suspension
            "title": title,
            "message": message,
            "link": link,
            "target_id": target_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "read": False,
        }
        if audience:
            notification["audience"] = audience
        if exclude:
            notification["exclude"] = [e for e in exclude if e]
        if dedupe_key:
            notification["dedupe_key"] = dedupe_key
        if direct:
            notification["direct"] = True
        notifications["notifications"].insert(0, notification)
        notifications["notifications"] = notifications["notifications"][:100]
        save_json_file(LIVE_NOTIFICATIONS_FILE, notifications)
    return notification


def notify_directors(notif_type, title, message, link=None, dedupe_key=None, actor_key=None):
    """Bell notification for admins + the Directors group (never for the person who caused it)."""
    try:
        return add_live_notification(notif_type, title, message, link=link, audience="directors",
                                     exclude=[actor_key] if actor_key else None, dedupe_key=dedupe_key, direct=bool(link))
    except Exception as e:
        logger.warning(f"[NOTIF] could not add director notification: {e}")
        return None


def current_viewer_key():
    """Key of whoever is signed in (for `exclude`), or None outside a request."""
    try:
        if not has_request_context():
            return None
        return _viewer()[0]
    except Exception:
        return None


@app.route('/api/live-notifications/test', methods=['POST'])
@api_auth_required
def api_test_notification():
    """Send a test notification to yourself (nobody else sees it)."""
    key, _ = _viewer()
    notif = add_live_notification(
        notif_type="info",
        title="Test notification",
        message="The bell is working. Only you can see this one.",
        link="/dashboard",
        audience="user:" + key,
    )
    return jsonify({"success": True, "notification": notif})

# ============ Security Headers ============

def _same_origin_ok():
    origin = request.headers.get("Origin")
    if not origin:
        return True
    if origin == "null":
        return False
    try:
        from urllib.parse import urlparse
        host = urlparse(origin).netloc.lower()
    except Exception:
        return False
    allowed = {(request.host or "").lower(), (request.headers.get("X-Forwarded-Host") or "").split(",")[0].strip().lower()}
    for o in _nova_allowed_origins():
        allowed.add(urlparse(o).netloc.lower())
    allowed.discard("")
    return host in allowed


@app.before_request
def _block_cross_site_writes():
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and not _same_origin_ok():
        logger.warning(f"[SECURITY] Blocked cross-site {request.method} {request.path} from Origin {request.headers.get('Origin')!r}")
        return jsonify({"success": False, "error": "Cross-site request blocked."}), 403


@app.after_request
def add_security_headers(response):
    """Add security and performance headers to all responses"""
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers.setdefault('Permissions-Policy', 'geolocation=(), microphone=(), payment=(), usb=()')
    if request.path == '/settings' or request.path.startswith('/admin'):
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Cache-Control'] = 'no-store'
    if request.path.startswith('/join/'):
        # Public Varsity sign-up links: private, never framed, cached or leaked as a referrer.
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Cache-Control'] = 'no-store, max-age=0'
        response.headers['X-Robots-Tag'] = 'noindex, nofollow'

    # Cache static assets aggressively
    if request.path.startswith('/static/'):
        response.headers['Cache-Control'] = 'public, max-age=86400'  # 24 hours
    # Short-lived cache for API data so pages feel instant on back-nav (unless the route set its own)
    elif request.path.startswith(('/api/settings', '/api/console', '/api/arena/config', '/api/arena-hours', '/api/music/settings',
                                  '/api/lionshift/bot-settings', '/api/boilercraft/settings', '/api/rosters/notification-settings')):
        response.headers['Cache-Control'] = 'no-store'
    elif request.path.startswith('/api/') and request.method == 'GET' and 'Cache-Control' not in response.headers:
        live = request.path in ('/api/arena/sessions', '/api/arena/pcs', '/api/ggleap/status')
        response.headers['Cache-Control'] = 'no-store' if live else 'private, max-age=5'
    
    return response

# ============ Error Handlers ============

@app.errorhandler(400)
def bad_request(e):
    """Handle bad request errors"""
    if request.path.startswith('/api/'):
        return jsonify({"error": "Bad request", "message": str(e.description)}), 400
    if request.path.startswith('/join'):
        if request.path.endswith('/submit'):
            return jsonify({"ok": False, "message": "Something went wrong sending the form. Please try again."}), 400
        return render_template('varsity_join.html', state='invalid'), 400
    return render_template('404.html'), 400

@app.errorhandler(404)
def not_found(e):
    """Handle not found errors"""
    if request.path.startswith('/api/'):
        return jsonify({"error": "Not found", "message": "The requested resource was not found"}), 404
    if request.path.startswith('/join'):
        # the sign-up form must never point students at Nova (404.html links to the dashboard)
        return render_template('varsity_join.html', state='invalid'), 404
    return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(e):
    """Handle internal server errors with logging"""
    logger.error(f"Internal server error: {e}", exc_info=True)
    if request.path.startswith('/api/'):
        return jsonify({"error": "Internal server error", "message": "An unexpected error occurred"}), 500
    if request.path.startswith('/join'):
        return render_template('varsity_join.html', state='error'), 500
    return render_template('404.html'), 500

@app.errorhandler(Exception)
def handle_exception(e):
    """Global exception handler for real crashes.

    Normal HTTP errors (405, 403 from abort(), 413, ...) pass through with their own
    status instead of being reported as a 500 crash. Crashes get a short error id that
    is shown to the user and written to the log, so a screenshot can be matched to
    the exact traceback without exposing internals on public pages (kiosks, TVs)."""
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        if request.path.startswith('/api/'):
            return jsonify({"error": e.name, "message": e.description}), e.code
        if request.path.startswith('/join/') and request.path.endswith('/submit'):
            msg = ("Your pictures are too big together. Remove one or use a screenshot instead."
                   if e.code == 413 else "Something went wrong. Please try again.")
            return jsonify({"ok": False, "message": msg}), e.code
        if request.path.startswith('/join'):
            return render_template('varsity_join.html', state='invalid'), e.code
        return e
    err_id = uuid.uuid4().hex[:8]
    logger.error(f"Unhandled exception [{err_id}] on {request.method} {request.path}: {e}", exc_info=True)
    if request.path.startswith('/api/'):
        return jsonify({"error": "Internal server error",
                        "message": f"Something went wrong on the server (error id {err_id}).",
                        "error_id": err_id}), 500
    if request.path.startswith('/join'):
        return render_template('varsity_join.html', state='error'), 500
    return render_template('404.html'), 500


# ============ Slow request log ============
# Anything slower than NOVA_SLOW_REQUEST_SECONDS (default 3) is written to the console,
# so "Nova feels slow" can be traced to the exact page/API instead of guessed at.
_SLOW_REQUEST_S = float(os.environ.get('NOVA_SLOW_REQUEST_SECONDS', '3') or 3)

@app.before_request
def _start_request_timer():
    request.environ['nova.t0'] = time.perf_counter()

@app.after_request
def _log_slow_requests(response):
    t0 = request.environ.get('nova.t0')
    if t0 is not None:
        dt = time.perf_counter() - t0
        if dt >= _SLOW_REQUEST_S:
            logger.warning(f"[SLOW] {request.method} {request.path} took {dt:.1f}s (status {response.status_code})")
    return response
