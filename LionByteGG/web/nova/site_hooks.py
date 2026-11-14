"""Live notifications, security headers, error handlers, slow-request log.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta, timezone
from flask import jsonify, render_template, request
import os
import time
import uuid

from .core import (
    api_auth_required, app, DATA_DIR, load_json_file, logger, _nova_allowed_origins, save_json_file,
)


# ============ Live Notifications API ============

LIVE_NOTIFICATIONS_FILE = os.path.join(DATA_DIR, "live_notifications.json")

@app.route('/api/live-notifications')
@api_auth_required
def api_get_live_notifications():
    """Get live notifications for the dashboard bell"""
    notifications = load_json_file(LIVE_NOTIFICATIONS_FILE, {"notifications": [], "last_cleared": None})
    
    # Only return notifications from the last 24 hours
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    recent = [n for n in notifications.get("notifications", []) 
              if datetime.fromisoformat(n.get("timestamp", "2000-01-01T00:00:00+00:00").replace('Z', '+00:00')) > cutoff]
    
    return jsonify({
        "notifications": recent[:50],  # Limit to 50 most recent
        "count": len(recent)
    })

@app.route('/api/live-notifications/mark-read', methods=['POST'])
@api_auth_required
def api_mark_notifications_read():
    """Mark all notifications as read"""
    notifications = load_json_file(LIVE_NOTIFICATIONS_FILE, {"notifications": [], "last_cleared": None})
    for n in notifications.get("notifications", []):
        n["read"] = True
    save_json_file(LIVE_NOTIFICATIONS_FILE, notifications)
    return jsonify({"success": True})

@app.route('/api/live-notifications/clear', methods=['POST'])
@api_auth_required
def api_clear_notifications():
    """Clear all notifications"""
    save_json_file(LIVE_NOTIFICATIONS_FILE, {
        "notifications": [],
        "last_cleared": datetime.now(timezone.utc).isoformat()
    })
    return jsonify({"success": True})

def add_live_notification(notif_type, title, message, link=None, target_id=None):
    """Add a live notification that will appear in the dashboard bell"""
    notifications = load_json_file(LIVE_NOTIFICATIONS_FILE, {"notifications": [], "last_cleared": None})
    
    notification = {
        "id": f"notif_{datetime.now().strftime('%Y%m%d%H%M%S')}_{os.urandom(4).hex()}",
        "type": notif_type,  # registration, warning, kick, ban, team, info
        "title": title,
        "message": message,
        "link": link,
        "target_id": target_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "read": False
    }
    
    # Add to beginning of list
    notifications["notifications"].insert(0, notification)
    
    # Keep only last 100 notifications
    notifications["notifications"] = notifications["notifications"][:100]
    
    save_json_file(LIVE_NOTIFICATIONS_FILE, notifications)
    return notification

@app.route('/api/live-notifications/test', methods=['POST'])
@api_auth_required
def api_test_notification():
    """Send a test notification to verify the system works"""
    notif = add_live_notification(
        notif_type="info",
        title="Test Notification",
        message="This is a test notification to verify the bell system is working!",
        link="/dashboard"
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
    return render_template('404.html'), 400

@app.errorhandler(404)
def not_found(e):
    """Handle not found errors"""
    if request.path.startswith('/api/'):
        return jsonify({"error": "Not found", "message": "The requested resource was not found"}), 404
    return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(e):
    """Handle internal server errors with logging"""
    logger.error(f"Internal server error: {e}", exc_info=True)
    if request.path.startswith('/api/'):
        return jsonify({"error": "Internal server error", "message": "An unexpected error occurred"}), 500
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
        return e
    err_id = uuid.uuid4().hex[:8]
    logger.error(f"Unhandled exception [{err_id}] on {request.method} {request.path}: {e}", exc_info=True)
    if request.path.startswith('/api/'):
        return jsonify({"error": "Internal server error",
                        "message": f"Something went wrong on the server (error id {err_id}).",
                        "error_id": err_id}), 500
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
