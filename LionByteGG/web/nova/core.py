"""Flask app, configuration, login decorators and shared helpers.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

import os

# Nova's real entry file. Paths everywhere are built from it, exactly as before the split.
_APP_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")


from flask import Flask, render_template, request, jsonify, redirect, url_for, session, send_from_directory, send_file, Response, make_response, g, abort
import sqlite3
from flask_cors import CORS
from functools import wraps
import os
import sys
import json
import uuid
import copy
from datetime import datetime, timezone, timedelta
import hashlib
import hmac
import secrets
import requests
import tempfile
import threading
import time
import csv
import subprocess
import platform
import psutil
import collections
from collections import defaultdict
import io
from cryptography.fernet import Fernet

# Add parent directory imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE))))
# Add web directory for local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(_APP_FILE)))

from utils.constants import (
    GUILD_ID, STUDENT_ROLE_ID, GUEST_ROLE_ID, SECURITY_CODE,
    USER_RECORDS_DIR, GUEST_TIMES_DIR, VARSITY_REG_DIR, SCHEDULE_IMAGES_DIR, LOG_CHANNEL_NAME
)
from utils.safe_json import safe_json_dump, safe_json_load, safe_queue_append as _safe_queue_append
from utils import db as user_db
from utils.automod_sync import sync_automod

DISCORD_BOT_TOKEN = os.environ.get('DISCORD_BOT_TOKEN', '')

# Initialize the SQLite user-records DB on startup
user_db.init_db()

# Import auth database
import auth_db
import mailer
import shift_track_db
# Encrypted SQLite store for arena sign-ins
import arena_db
import puid_db

# import_name 'app' + root_path keep the app identical to when this lived in app.py
app = Flask('app', root_path=os.path.dirname(_APP_FILE), static_folder='static', template_folder='templates')

# Enable gzip compression for all responses
try:
    from flask_compress import Compress
    Compress(app)
except ImportError:
    pass  # flask-compress not installed, skip compression

# Production Configuration — persist the secret key so sessions survive restarts
_secret_key_path = os.path.join(os.path.dirname(os.path.abspath(_APP_FILE)), 'data', '.flask_secret_key')
def _get_or_create_secret_key():
    """Load secret key from env or a persisted file so sessions survive restarts."""
    env_key = os.environ.get('FLASK_SECRET_KEY')
    if env_key:
        return env_key
    os.makedirs(os.path.dirname(_secret_key_path), exist_ok=True)
    if os.path.exists(_secret_key_path):
        with open(_secret_key_path, 'r') as f:
            return f.read().strip()
    new_key = secrets.token_hex(32)
    with open(_secret_key_path, 'w') as f:
        f.write(new_key)
    return new_key

app.secret_key = _get_or_create_secret_key()
app.config.update(
    # HTTPS-only cookies. Only turn on if EVERYONE reaches Nova over https (e.g. only via the
    # Cloudflare tunnel); with it on, logins over plain http://<server-ip>:5000 stop working.
    SESSION_COOKIE_SECURE=os.environ.get('NOVA_SECURE_COOKIES', '').lower() in ('1', 'true', 'yes'),
    SESSION_COOKIE_HTTPONLY=True,  # Prevent JavaScript access to session cookie
    SESSION_COOKIE_SAMESITE='Lax',  # CSRF protection
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),  # Session expires after 12 hours
    MAX_CONTENT_LENGTH=16 * 1024 * 1024,  # Max 16MB upload
)

# Enable CORS with proper configuration
def _nova_allowed_origins():
    out = set()
    for v in [os.environ.get("NOVA_PUBLIC_URL") or "https://lionbytegg.magenetwork.org"] + \
             [x for x in (os.environ.get("NOVA_CORS_ORIGINS") or "").split(",")]:
        v = (v or "").strip().rstrip("/")
        if v.startswith(("http://", "https://")):
            out.add(v)
    return sorted(out)


CORS(app, supports_credentials=True, origins=_nova_allowed_origins())

# Initialize auth database (creates tables + master admin on first run)
auth_db.init_db()

@app.before_request
def make_session_permanent():
    """Ensure every request uses permanent sessions so PERMANENT_SESSION_LIFETIME applies."""
    session.permanent = True


_PASSWORD_CHANGE_ALLOWED = {"api_account_change_password", "logout", "login", "static", "health_check"}

@app.before_request
def enforce_default_password_change():
    """Accounts still on the default password can only change it (or log out).
    Pages still load so the forced Change Password dialog can show; every API
    call is refused until the password is changed."""
    if not session.get('must_change_password'):
        return None
    if request.endpoint in _PASSWORD_CHANGE_ALLOWED:
        return None
    if request.path.startswith('/api/'):
        return jsonify({"error": "You must change the default password before using Nova.",
                        "must_change_password": True}), 403
    return None


@app.before_request
def refresh_dashboard_permissions():
    """Keep a logged-in dashboard user's permissions in sync with their group live,
    so admin permission changes (e.g. granting the Wellness tab) take effect on the
    next page load without forcing a logout/login. Only touches dashboard users."""
    du = session.get('dashboard_user')
    if not du or not du.get('id'):
        return
    try:
        fresh = auth_db.get_user_permissions(du['id'])
        if fresh != session.get('dashboard_permissions'):
            session['dashboard_permissions'] = fresh
    except Exception:
        pass

# Logging configuration for production
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('LionByteGG')

# Cache static files for 1 hour (browsers won't re-request CSS/JS/images)
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 3600

@app.context_processor
def inject_user_perms():
    """Make user_perms and has_perm available in all templates."""
    perms = get_user_perms() if (session.get('dashboard_user') or (session.get('authenticated') and session.get('legacy_login'))) else []
    resolved = set(auth_db.resolve_perm(p) for p in perms)
    return dict(user_perms=perms, has_perm=lambda p: auth_db.resolve_perm(p) in resolved,
                is_captain=False, account_role='captain')

def _static_v(filename):
    """File mtime as a cache-busting query param — static assets are cached for
    an hour (SEND_FILE_MAX_AGE_DEFAULT), so without this, editing a JS/CSS file
    and restarting the server still leaves browsers serving the old cached copy
    until it expires on its own. Using the real mtime means this never needs a
    manual version bump; it just changes itself whenever the file does."""
    try:
        path = os.path.join(app.static_folder, filename)
        return str(int(os.path.getmtime(path)))
    except OSError:
        return "0"

app.jinja_env.globals['static_v'] = _static_v

# Configuration
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE))), "data")
ENV_FILE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE))), ".env")
FLAGGED_WORDS_PATH = os.path.join(DATA_DIR, "flagged_words.json")
BOT_STATUS_FILE = os.path.join(DATA_DIR, "bot_status.json")
MEMBERS_CACHE_FILE = os.path.join(DATA_DIR, "members_cache.json")
ROLES_CACHE_FILE = os.path.join(DATA_DIR, "roles_cache.json")

# Unique per-process id, regenerated every time the server starts. Kiosks poll
# this and auto-reload the moment it changes, so a server restart/redeploy
# never leaves a kiosk stuck on a stale page needing a manual refresh.
SERVER_BOOT_ID = uuid.uuid4().hex
BOT_CONTROL_FILE = os.path.join(DATA_DIR, "bot_control.json")
BOT_PID_FILE = os.path.join(DATA_DIR, "bot.pid")
JOB_PROGRESS_FILE = os.path.join(DATA_DIR, "job_progress.json")
ACTIVITY_LOG_FILE = os.path.join(DATA_DIR, "activity_log.json")
MODERATION_TEMPLATES_FILE = os.path.join(DATA_DIR, "moderation_templates.json")
WATCHLIST_FILE = os.path.join(DATA_DIR, "watchlist.json")
VC_GENERATORS_FILE = os.path.join(DATA_DIR, "vc-generators.json")
VC_LIVE_CACHE_FILE = os.path.join(DATA_DIR, "vc_live_cache.json")

# Bot instance (will be set by main.py)
bot_instance = None
bot_process = None

def set_bot_instance(bot):
    global bot_instance
    bot_instance = bot

def set_bot_process(process):
    global bot_process
    bot_process = process

# ============ Authentication Decorators ============

def login_required(f):
    """Decorator to require authentication (dashboard user or legacy)"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check for dashboard user (new auth system)
        if session.get('dashboard_user'):
            return f(*args, **kwargs)
        # Check for legacy authentication
        if session.get('authenticated') and session.get('legacy_login'):
            return f(*args, **kwargs)
        return redirect(url_for('login'))
    return decorated_function

def api_auth_required(f):
    """Decorator for API endpoints (supports dashboard user, legacy session, and token)"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check for dashboard user (new auth system)
        if session.get('dashboard_user'):
            return f(*args, **kwargs)
        # Check for legacy session
        if session.get('authenticated') and session.get('legacy_login'):
            return f(*args, **kwargs)
        # Check for API token
        auth_token = request.headers.get('Authorization')
        if auth_token == f"Bearer {SECURITY_CODE}":
            return f(*args, **kwargs)
        return jsonify({"error": "Unauthorized"}), 401
    return decorated_function

def admin_required(f):
    """Decorator to require admin privileges"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Dashboard user (new auth system)
        user = session.get('dashboard_user')
        if user and user.get('is_admin'):
            return f(*args, **kwargs)
        # Legacy login gets admin access (they had the security code)
        if session.get('authenticated') and session.get('legacy_login'):
            return f(*args, **kwargs)
        return jsonify({"error": "Admin access required"}), 403
    return decorated_function

def _is_full_access_user():
    """Check if the current user has full unrestricted access (dashboard admin or legacy login)."""
    user = session.get('dashboard_user')
    if user and user.get('is_admin'):
        return True
    if session.get('authenticated') and session.get('legacy_login'):
        return True
    return False

def _perm_keys(permission_key):
    """Normalize a permission_key argument (str or iterable of str) to a list."""
    if isinstance(permission_key, (list, tuple, set)):
        return list(permission_key)
    return [permission_key]

def page_permission_required(permission_key):
    """Decorator factory to require a specific page permission (or any of a list of permissions)"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Discord OAuth users and legacy users get full access
            if _is_full_access_user():
                return f(*args, **kwargs)
            # Dashboard users need at least one of the specified permissions (resolved via alias)
            resolved_required = set(auth_db.resolve_perm(k) for k in _perm_keys(permission_key))
            resolved_held = set(auth_db.resolve_perm(p) for p in get_user_perms())
            if resolved_required & resolved_held:
                return f(*args, **kwargs)
            return redirect(url_for('smart_landing'))
        return decorated_function
    return decorator

def has_perm(permission_key):
    """Check if current user has a specific permission. Discord/legacy users always have all perms."""
    if _is_full_access_user():
        return True
    resolved = auth_db.resolve_perm(permission_key)
    return resolved in set(auth_db.resolve_perm(p) for p in get_user_perms())

def get_user_perms():
    """Effective permission set for the current session. Discord/legacy users get everything."""
    if _is_full_access_user():
        return auth_db.ALL_PERMISSIONS
    return list(session.get('dashboard_permissions', []))

def api_perm_required(permission_key):
    """Decorator factory for API endpoints requiring a specific action permission (or any of a list)"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Discord OAuth users and legacy users get full access
            if _is_full_access_user():
                return f(*args, **kwargs)
            # API token gets full access
            auth_token = request.headers.get('Authorization')
            if auth_token == f"Bearer {SECURITY_CODE}":
                return f(*args, **kwargs)
            # Dashboard users need at least one of the specified permissions (resolved via alias)
            resolved_required = set(auth_db.resolve_perm(k) for k in _perm_keys(permission_key))
            resolved_held = set(auth_db.resolve_perm(p) for p in get_user_perms())
            if resolved_required & resolved_held:
                return f(*args, **kwargs)
            return jsonify({"error": "Permission denied"}), 403
        return decorated_function
    return decorator

# ============ Helper Functions ============

# Discord API request timeout (seconds) - prevents hanging when Discord is slow/down
DISCORD_API_TIMEOUT = 10

def load_json_file(filepath, default=None):
    """Load JSON file using the shared thread-safe implementation."""
    return safe_json_load(filepath, default)

def save_json_file(filepath, data):
    """Save JSON file using the shared thread-safe implementation."""
    safe_json_dump(data, filepath, indent=2)

def safe_queue_append(filepath, item):
    """Thread-safe append to a JSON list file."""
    _safe_queue_append(filepath, item)

def load_flagged_words():
    return load_json_file(FLAGGED_WORDS_PATH, {"bannable": [], "kickable": [], "warning": []})

def save_flagged_words(words):
    save_json_file(FLAGGED_WORDS_PATH, words)

def _sync_automod_bg(flagged_words: dict):
    """Run AutoMod sync in a background thread so the API response isn't delayed."""
    def _run():
        try:
            result = sync_automod(DISCORD_BOT_TOKEN, GUILD_ID, flagged_words)
            logger.info(f"[AutoMod Sync] Result: {result}")
        except Exception as exc:
            logger.error(f"[AutoMod Sync] Unexpected error: {exc}")
    threading.Thread(target=_run, daemon=True).start()

def delete_schedule_images(attachments):
    """Delete schedule image files from local storage.
    
    Args:
        attachments: List of filenames (local) to delete
    Returns:
        Number of files deleted
    """
    deleted = 0
    if not attachments or not isinstance(attachments, list):
        return deleted
    for filename in attachments:
        # Skip if it's a URL (old format) instead of a local filename
        if isinstance(filename, str) and not filename.startswith('http'):
            filepath = os.path.join(SCHEDULE_IMAGES_DIR, filename)
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
                    deleted += 1
            except Exception as e:
                print(f"Error deleting schedule image {filename}: {e}")
    return deleted

def transform_attachments_to_urls(data):
    """Transform attachment filenames to proper URLs for the frontend.
    
    Handles both old format (Discord CDN URLs) and new format (local filenames).
    Falls back to attachments_cdn if local files don't exist.
    
    Args:
        data: Dictionary containing 'attachments' and optionally 'attachments_cdn'
    Returns:
        List of valid image URLs
    """
    if not data:
        return []
    
    attachments = data.get('attachments', [])
    attachments_cdn = data.get('attachments_cdn', [])
    
    if not attachments:
        return []
    
    result = []
    for idx, attachment in enumerate(attachments):
        if not isinstance(attachment, str):
            continue
            
        # If it's already a URL (old format), use it directly
        if attachment.startswith('http'):
            result.append(attachment)
        else:
            # It's a local filename - check if file exists
            filepath = os.path.join(SCHEDULE_IMAGES_DIR, attachment)
            if os.path.exists(filepath):
                # File exists locally, use local URL
                result.append(f'/schedule-images/{attachment}')
            elif attachments_cdn and idx < len(attachments_cdn):
                # File doesn't exist locally, try CDN backup
                result.append(attachments_cdn[idx])
            else:
                # No backup available, still try local URL (will 404 if missing)
                result.append(f'/schedule-images/{attachment}')
    
    return result

def load_user_records():
    return user_db.get_all_records()

def get_members_lookup():
    """Build a dict of user_id -> member info for fast lookups."""
    members_data = load_json_file(MEMBERS_CACHE_FILE, [])
    if isinstance(members_data, dict):
        members_data = members_data.get('members', [])
    if not isinstance(members_data, list):
        members_data = []
    return {str(m.get('id', '')): m for m in members_data if isinstance(m, dict)}

def queue_discord_notification(notification_data):
    """Queue a notification for the Discord bot to process (thread-safe)"""
    queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
    
    # Add notification with pending status and timestamp
    notification_data["status"] = "pending"
    notification_data["queued_at"] = datetime.now(timezone.utc).isoformat()
    
    # Thread-safe append
    safe_queue_append(queue_file, notification_data)

def log_activity(action, category, details, target_id=None, target_name=None, success=True, source="website"):
    """
    Log an activity to the unified activity log.
    
    Args:
        action: The action performed (e.g., 'kick', 'ban', 'warn', 'login', 'logout')
        category: Category of action ('moderation', 'auth', 'admin', 'settings')
        details: Description of what happened
        target_id: Discord ID of the target user (if applicable)
        target_name: Name of the target user (if applicable)
        success: Whether the action was successful
        source: Where the action originated ('website', 'bot', 'discord')
    """
    try:
        activity_log = load_json_file(ACTIVITY_LOG_FILE, [])
        
        # Get current user info from session
        moderator_info = {
            "type": "unknown",
            "name": "System",
            "id": None,
            "avatar": None
        }
        
        dashboard_user = session.get('dashboard_user')
        if dashboard_user:
            moderator_info = {
                "type": "dashboard",
                "name": dashboard_user.get('display_name') or dashboard_user.get('username'),
                "id": dashboard_user.get('id'),
                "avatar": None
            }
        elif session.get('legacy_login'):
            moderator_info = {
                "type": "legacy",
                "name": session.get('user_name', 'Admin'),
                "id": None,
                "avatar": None
            }
        elif source == "bot":
            # Bot-initiated actions
            moderator_info = {
                "type": "bot",
                "name": "LionByteGG Bot",
                "id": None,
                "avatar": None
            }
        
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "user": moderator_info,
            "ip_address": request.remote_addr if request else None,
            "action": action,
            "category": category,
            "success": success,
            "details": details,
            "target_id": str(target_id) if target_id else None,
            "target_name": target_name,
            "source": source,
            "path": request.path if request else None,
            "method": request.method if request else None
        }
        
        # Add to beginning of log (newest first)
        activity_log.insert(0, log_entry)
        
        # Keep the live file small; older entries move to monthly archives (never deleted).
        activity_log = _archive_activity_overflow(activity_log)
        
        save_json_file(ACTIVITY_LOG_FILE, activity_log)
        
    except Exception as e:
        print(f"[ACTIVITY LOG] Error logging activity: {e}")


ACTIVITY_LIVE_MAX = 1000
ACTIVITY_ARCHIVE_DIR = os.path.join(DATA_DIR, "activity_archive")

def _archive_activity_overflow(activity_log):
    """Move entries past ACTIVITY_LIVE_MAX into data/activity_archive/activity_YYYY-MM.json."""
    if len(activity_log) <= ACTIVITY_LIVE_MAX:
        return activity_log
    overflow = activity_log[ACTIVITY_LIVE_MAX:]
    by_month = {}
    for e in overflow:
        by_month.setdefault(str(e.get("timestamp") or "unknown")[:7], []).append(e)
    os.makedirs(ACTIVITY_ARCHIVE_DIR, exist_ok=True)
    for month, entries in by_month.items():
        path = os.path.join(ACTIVITY_ARCHIVE_DIR, f"activity_{month}.json")
        existing = load_json_file(path, []) or []
        save_json_file(path, existing + entries)
    return activity_log[:ACTIVITY_LIVE_MAX]

def get_moderator_name():
    """Get the current moderator's name from session"""
    dashboard_user = session.get('dashboard_user')
    if dashboard_user:
        return dashboard_user.get('display_name') or dashboard_user.get('username')
    elif session.get('legacy_login'):
        return session.get('user_name', 'Admin')
    return 'Dashboard Admin'

def get_moderator_id():
    """Get the current moderator's ID from session"""
    dashboard_user = session.get('dashboard_user')
    if dashboard_user:
        return dashboard_user.get('id')
    return None

def load_guest_times():
    guests = {}
    if os.path.exists(GUEST_TIMES_DIR):
        for fname in os.listdir(GUEST_TIMES_DIR):
            if fname.endswith("_guest_time.json"):
                user_id = fname.split("_")[0]
                guests[user_id] = load_json_file(os.path.join(GUEST_TIMES_DIR, fname))
    return guests

def get_bot_stats():
    """Get current bot statistics from status file"""
    # Try to read from bot status file (written by the bot)
    if os.path.exists(BOT_STATUS_FILE):
        try:
            data = load_json_file(BOT_STATUS_FILE, {})
            if data:
                # Check if status is recent (within last 2 minutes)
                last_update = data.get('last_update', '')
                if last_update:
                    update_time = datetime.fromisoformat(last_update.replace('Z', '+00:00'))
                    now = datetime.now(timezone.utc)
                    if (now - update_time).total_seconds() < 120:
                        return data
        except (json.JSONDecodeError, ValueError, OSError) as e:
            print(f"[ERROR] Failed to read bot status file: {e}")
    
    # If bot instance is available (integrated mode)
    if bot_instance is not None:
        try:
            total_members = sum(g.member_count for g in bot_instance.guilds)
            return {
                "status": "online",
                "guilds": len(bot_instance.guilds),
                "members": total_members,
                "latency": round(bot_instance.latency * 1000),
                "last_update": datetime.now(timezone.utc).isoformat()
            }
        except:
            pass
    
    return {
        "status": "offline",
        "guilds": 0,
        "members": 0,
        "latency": 0,
        "message": "Bot status file not found. Run the bot to sync status."
    }
