"""Page routes, login/logout, admin panel and self-service accounts.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from flask import jsonify, redirect, render_template, request, send_from_directory, session, url_for
import os
import re
import threading
import time

from utils.constants import SCHEDULE_IMAGES_DIR
import auth_db

from .core import (
    admin_required, api_auth_required, api_perm_required, app, get_user_perms, has_perm,
    _is_full_access_user, log_activity, logger, login_required, page_permission_required,
)


# ============ Routes - Pages ============

@app.route('/')
def index():
    # If already logged in, go to dashboard
    if (session.get('authenticated') and session.get('legacy_login')) or session.get('dashboard_user'):
        return redirect(url_for('smart_landing'))
    return redirect(url_for('login'))

@app.route('/schedule-images/<filename>')
@api_auth_required
def serve_schedule_image(filename):
    """Serve schedule images from the local storage"""
    # Ensure the directory exists
    if not os.path.exists(SCHEDULE_IMAGES_DIR):
        return jsonify({"error": "Image directory not found"}), 404
    # Security: only allow alphanumeric, underscore, dash, and dot in filename
    import re
    if not re.match(r'^[\w\-\.]+$', filename):
        return jsonify({"error": "Invalid filename"}), 400
    return send_from_directory(SCHEDULE_IMAGES_DIR, filename)

LOGIN_MAX_ATTEMPTS = 7
LOGIN_BASE_COOLDOWN = 60          # seconds; doubles on each repeat lockout
LOGIN_MAX_COOLDOWN = 15 * 60
LOGIN_STRIKE_RESET = 60 * 60      # a clean hour forgets past lockouts
_login_guard = {}                 # ip -> {"fails", "locked_until", "strikes", "last"}
_login_guard_lock = threading.Lock()


def _login_client_ip():
    """Real visitor IP. Cloudflare's tunnel connects from localhost, so only then
    trust its CF-Connecting-IP header (otherwise everyone would share one bucket)."""
    ip = request.remote_addr or "unknown"
    if ip in ("127.0.0.1", "::1"):
        ip = (request.headers.get("CF-Connecting-IP") or ip).strip()[:64]
    return ip


def _login_lock_status(ip):
    """Seconds left on this IP's cooldown (0 = not locked)."""
    with _login_guard_lock:
        g = _login_guard.get(ip)
        if not g:
            return 0
        return max(0, int(g["locked_until"] - time.time() + 0.999))


def _login_register_failure(ip):
    """Count a failed attempt. Returns (attempts_left, lock_seconds)."""
    now = time.time()
    with _login_guard_lock:
        if len(_login_guard) > 5000:  # drop stale entries so memory can't grow unbounded
            for k in [k for k, v in _login_guard.items() if now - v["last"] > LOGIN_STRIKE_RESET]:
                _login_guard.pop(k, None)
        g = _login_guard.setdefault(ip, {"fails": 0, "locked_until": 0, "strikes": 0, "last": now})
        if now - g["last"] > LOGIN_STRIKE_RESET:
            g["strikes"] = 0
            g["fails"] = 0
        g["last"] = now
        g["fails"] += 1
        if g["fails"] >= LOGIN_MAX_ATTEMPTS:
            g["strikes"] += 1
            g["fails"] = 0
            secs = min(LOGIN_MAX_COOLDOWN, LOGIN_BASE_COOLDOWN * (2 ** (g["strikes"] - 1)))
            g["locked_until"] = now + secs
            return 0, secs
        return LOGIN_MAX_ATTEMPTS - g["fails"], 0


def _login_register_success(ip):
    with _login_guard_lock:
        _login_guard.pop(ip, None)


@app.route('/api/validate-login', methods=['POST'])
def validate_login():
    """Validate login credentials without creating a session - used for AJAX pre-validation"""
    ip = _login_client_ip()
    wait = _login_lock_status(ip)
    if wait:
        return jsonify({"valid": False, "locked": True, "retry_after": wait,
                        "error": "Too many failed attempts. Please wait before trying again."}), 429

    data = request.get_json(silent=True) or {}
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', ''))
    
    # Validate inputs
    if not username or len(username) < 2:
        return jsonify({"valid": False, "error": "Invalid username"})
    if not password:
        return jsonify({"valid": False, "error": "Password required"})
    
    # Authenticate against database
    user = auth_db.authenticate_user(username, password)
    if user:
        return jsonify({"valid": True, "display_name": user.get('display_name', username), "role": user.get('group_name') or ""})
    left, lock = _login_register_failure(ip)
    log_activity(action="login_failed", category="auth", details=f"Failed login attempt for '{username}'"
                 + (f" — locked out for {lock}s" if lock else ""), target_name=username, success=False)
    if lock:
        return jsonify({"valid": False, "locked": True, "retry_after": lock,
                        "error": "Too many failed attempts. Please wait before trying again."}), 429
    return jsonify({"valid": False, "attempts_left": left, "error": "Invalid username or password"})

def _after_login_target():
    """Where to go after signing in, if a page sent the person here in the last 10 minutes.
    Only the guide's own window (/guide) does this, and only a /guide address is accepted,
    so nothing can use it to send someone to another site."""
    item = session.pop('after_login', None)
    try:
        to, at = str(item.get('to') or ''), float(item.get('at') or 0)
    except (AttributeError, TypeError, ValueError):
        return None
    if time.time() - at > 600 or not re.fullmatch(r'/guide(\?page=[A-Za-z0-9/_.%-]{1,400})?', to):
        return None
    return to

@app.route('/login', methods=['GET', 'POST'])
def login():
    # If already logged in, redirect to dashboard
    if session.get('dashboard_user') or (session.get('authenticated') and session.get('legacy_login')):
        return redirect(url_for('smart_landing'))
    
    error = request.args.get('error')
    error_messages = {
        'permission_denied': 'You do not have permission to access that feature.',
        'no_dashboard_access': "Your account doesn't have access to any Nova pages yet. Ask an admin to add you to a group.",
    }
    
    if request.method == 'POST':
        ip = _login_client_ip()
        wait = _login_lock_status(ip)
        if wait:
            return render_template('login.html', error="Too many failed attempts. Please wait before trying again.",
                                   lock_seconds=wait), 429
        # Username/password login
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        user = auth_db.authenticate_user(username, password)
        if user:
            _login_register_success(ip)
            # Set session for new auth system
            session['dashboard_user'] = user
            session['dashboard_permissions'] = auth_db.get_user_permissions(user['id'])
            # Still using the built-in default password (it's published in the source code):
            # make them pick a new one before they can do anything else.
            if password == auth_db.DEFAULT_MASTER_PASSWORD:
                session['must_change_password'] = True
            # Log the login activity
            log_activity(
                action="login",
                category="auth",
                details=f"Dashboard login successful",
                target_name=user['display_name'],
                success=True
            )
            return redirect(_after_login_target() or url_for('smart_landing'))
        left, lock = _login_register_failure(ip)
        # Log failed login attempt
        log_activity(
            action="login_failed",
            category="auth",
            details=f"Failed login attempt for '{username}'" + (f" — locked out for {lock}s" if lock else ""),
            target_name=username,
            success=False
        )
        if lock:
            return render_template('login.html', error="Too many failed attempts. Please wait before trying again.",
                                   lock_seconds=lock), 429
        return render_template('login.html', error="Invalid username or password")
    
    return render_template('login.html', 
                         error=error_messages.get(error),
                         lock_seconds=_login_lock_status(_login_client_ip()))

@app.route('/api/security/acknowledge', methods=['POST'])
@api_auth_required
def api_security_acknowledge():
    """Records that the signed-in user accepted the confidentiality notice."""
    du = session.get('dashboard_user') or {}
    who = du.get('display_name') or du.get('username') or ('legacy admin' if session.get('legacy_login') else 'unknown')
    try:
        log_activity('security_acknowledged', 'auth', f"{who} acknowledged the confidentiality notice",
                     target_name=who, source="website")
    except Exception as e:
        logger.warning(f"[SECURITY] could not record acknowledgment: {e}")
    return jsonify({"success": True})


@app.route('/logout')
def logout():
    dashboard_user = session.get('dashboard_user')
    user_name = None
    user_id = None
    
    if dashboard_user:
        user_name = dashboard_user.get('display_name') or dashboard_user.get('username')
        user_id = dashboard_user.get('id')
    elif session.get('legacy_login'):
        user_name = session.get('user_name', 'Admin')
    
    # Log the logout activity before clearing session
    if user_name:
        log_activity(
            action="logout",
            category="auth",
            details=f"User logged out",
            target_id=user_id,
            target_name=user_name,
            success=True
        )
    
    session.clear()
    return redirect(url_for('login'))

# ============ Auth API Endpoints ============

@app.route('/api/auth/user')
def get_current_user():
    """API endpoint to get current logged-in user info"""
    dashboard_user = session.get('dashboard_user')
    if dashboard_user:
        return jsonify({
            'authenticated': True,
            'dashboard_login': True,
            'user': {
                'id': dashboard_user.get('id'),
                'username': dashboard_user.get('username'),
                'display_name': dashboard_user.get('display_name'),
                'is_admin': dashboard_user.get('is_admin', False),
                'permissions': session.get('dashboard_permissions', [])
            }
        })
    # Check for legacy login
    if session.get('authenticated') and session.get('legacy_login'):
        return jsonify({
            'authenticated': True,
            'legacy_login': True,
            'user': {
                'username': session.get('user_name', 'Admin'),
                'is_admin': True
            }
        })
    return jsonify({'authenticated': False}), 401

@app.route('/api/auth/permissions')
def get_user_permissions():
    """API endpoint to get current user's permissions"""
    dashboard_user = session.get('dashboard_user')
    if dashboard_user:
        return jsonify({
            'permissions': session.get('dashboard_permissions', []),
            'is_admin': dashboard_user.get('is_admin', False)
        })
    if session.get('authenticated') and session.get('legacy_login'):
        return jsonify({
            'is_admin': True,
            'legacy_login': True
        })
    return jsonify({'authenticated': False}), 401

@app.route('/api/auth/check-feature/<feature>')
def check_feature_permission(feature):
    """API endpoint to check if user has permission for a feature"""
    if _is_full_access_user():
        return jsonify({'has_permission': True, 'feature': feature})
    dashboard_user = session.get('dashboard_user')
    if dashboard_user:
        return jsonify({'has_permission': has_perm(feature), 'feature': feature})
    return jsonify({'has_permission': False, 'authenticated': False}), 401

# ============ Admin Panel Routes ============

@app.route('/admin')
@login_required
def admin_panel():
    # Check admin access for page route (redirect instead of JSON 403)
    user = session.get('dashboard_user')
    is_admin = (
        (user and user.get('is_admin')) or
        (session.get('authenticated') and session.get('legacy_login'))
    )
    if not is_admin:
        return redirect(url_for('smart_landing'))
    return render_template('admin.html')

@app.route('/api/admin/users', methods=['GET'])
@login_required
@admin_required
def api_admin_get_users():
    """Get all users"""
    users = auth_db.get_all_users()
    return jsonify(users)

@app.route('/api/admin/users', methods=['POST'])
@login_required
@admin_required
@api_perm_required('admin.manage_users')
def api_admin_create_user():
    """Create a new user"""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    display_name = data.get('display_name', '').strip()
    group_id = data.get('group_id')
    is_admin = data.get('is_admin', False)
    
    if not username or not password or not display_name:
        return jsonify({"error": "Username, password, and display name are required"}), 400
    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    
    try:
        user = auth_db.create_user(username, password, display_name, group_id, is_admin)
        log_activity(
            action="create_user",
            category="admin",
            details=f"Created user '{username}' (admin={is_admin})",
            target_name=display_name,
            success=True
        )
        return jsonify(user), 201
    except Exception as e:
        if "UNIQUE constraint" in str(e):
            return jsonify({"error": "Username already exists"}), 409
        return jsonify({"error": str(e)}), 500

@app.route('/api/admin/users/<int:user_id>', methods=['PUT'])
@login_required
@admin_required
@api_perm_required('admin.manage_users')
def api_admin_update_user(user_id):
    """Update a user"""
    data = request.get_json()
    display_name = data.get('display_name')
    group_id = data.get('group_id')
    is_admin = data.get('is_admin')
    is_active = data.get('is_active')
    
    user = auth_db.update_user(user_id, display_name=display_name, group_id=group_id, is_admin=is_admin, is_active=is_active)
    if not user:
        return jsonify({"error": "User not found"}), 404
    
    log_activity(
        action="update_user",
        category="admin",
        details=f"Updated user '{user['username']}'",
        target_name=user['display_name'],
        success=True
    )
    
    # If we just updated ourselves, refresh session permissions
    current_user = session.get('dashboard_user')
    if current_user and current_user['id'] == user_id:
        session['dashboard_user'] = user
        session['dashboard_permissions'] = auth_db.get_user_permissions(user_id)
    
    return jsonify(user)

@app.route('/api/admin/users/<int:user_id>', methods=['DELETE'])
@login_required
@admin_required
@api_perm_required('admin.manage_users')
def api_admin_delete_user(user_id):
    """Delete a user"""
    # Prevent self-deletion
    current_user = session.get('dashboard_user')
    if current_user and current_user['id'] == user_id:
        return jsonify({"error": "Cannot delete your own account"}), 400
    
    target = auth_db.get_user_by_id(user_id)
    if not target:
        return jsonify({"error": "User not found"}), 404
    
    result = auth_db.delete_user(user_id)
    if not result:
        return jsonify({"error": "Cannot delete the last admin account"}), 400
    
    log_activity(
        action="delete_user",
        category="admin",
        details=f"Deleted user '{target['username']}'",
        target_name=target['display_name'],
        success=True
    )
    return jsonify({"success": True})

@app.route('/api/admin/users/<int:user_id>/password', methods=['PUT'])
@login_required
@admin_required
@api_perm_required('admin.reset_passwords')
def api_admin_reset_password(user_id):
    """Reset or change a user's password"""
    data = request.get_json()
    new_password = data.get('password', '')
    
    if len(new_password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    
    target = auth_db.get_user_by_id(user_id)
    if not target:
        return jsonify({"error": "User not found"}), 404
    
    auth_db.change_password(user_id, new_password)
    
    log_activity(
        action="reset_password",
        category="admin",
        details=f"Password reset for user '{target['username']}'",
        target_name=target['display_name'],
        success=True
    )
    return jsonify({"success": True})

# ============ Self-Service Account Endpoints ============

@app.route('/api/account/change-password', methods=['POST'])
@login_required
def api_account_change_password():
    """Allow dashboard users to change their own password."""
    dashboard_user = session.get('dashboard_user')
    if not dashboard_user:
        return jsonify({"error": "Only dashboard users can change passwords here"}), 403

    data = request.get_json()
    current_password = data.get('current_password', '')
    new_password = data.get('new_password', '')

    if not current_password or not new_password:
        return jsonify({"error": "Both current and new password are required"}), 400

    if len(new_password) < 8:
        return jsonify({"error": "New password must be at least 8 characters"}), 400
    if new_password == auth_db.DEFAULT_MASTER_PASSWORD or new_password == current_password:
        return jsonify({"error": "Choose a new password that isn't the current or default one"}), 400

    # Verify current password
    user = auth_db.authenticate_user(dashboard_user['username'], current_password)
    if not user:
        return jsonify({"error": "Current password is incorrect"}), 403

    auth_db.change_password(dashboard_user['id'], new_password)
    session.pop('must_change_password', None)

    log_activity(
        action="change_password",
        category="auth",
        details=f"User '{dashboard_user['username']}' changed their own password",
        target_name=dashboard_user.get('display_name', dashboard_user['username']),
        success=True
    )
    return jsonify({"success": True})

@app.route('/api/admin/groups', methods=['GET'])
@login_required
@admin_required
def api_admin_get_groups():
    """Get all groups"""
    groups = auth_db.get_all_groups()
    return jsonify(groups)

@app.route('/api/admin/groups', methods=['POST'])
@login_required
@admin_required
@api_perm_required('admin.manage_groups')
def api_admin_create_group():
    """Create a new group"""
    data = request.get_json()
    name = data.get('name', '').strip()
    description = data.get('description', '').strip()
    permissions = data.get('permissions', [])
    
    if not name:
        return jsonify({"error": "Group name is required"}), 400
    
    try:
        group = auth_db.create_group(name, description, permissions)
        log_activity(
            action="create_group",
            category="admin",
            details=f"Created group '{name}' with {len(permissions)} permissions",
            target_name=name,
            success=True
        )
        return jsonify(group), 201
    except Exception as e:
        if "UNIQUE constraint" in str(e):
            return jsonify({"error": "Group name already exists"}), 409
        return jsonify({"error": str(e)}), 500

@app.route('/api/admin/groups/<int:group_id>', methods=['PUT'])
@login_required
@admin_required
@api_perm_required('admin.manage_groups')
def api_admin_update_group(group_id):
    """Update a group"""
    data = request.get_json()
    name = data.get('name')
    description = data.get('description')
    permissions = data.get('permissions')
    
    group = auth_db.update_group(group_id, name=name, description=description, permissions=permissions)
    if not group:
        return jsonify({"error": "Group not found"}), 404
    
    log_activity(
        action="update_group",
        category="admin",
        details=f"Updated group '{group['name']}'",
        target_name=group['name'],
        success=True
    )
    return jsonify(group)

@app.route('/api/admin/groups/<int:group_id>', methods=['DELETE'])
@login_required
@admin_required
@api_perm_required('admin.manage_groups')
def api_admin_delete_group(group_id):
    """Delete a group"""
    group = auth_db.get_group_by_id(group_id)
    if not group:
        return jsonify({"error": "Group not found"}), 404
    
    auth_db.delete_group(group_id)
    
    log_activity(
        action="delete_group",
        category="admin",
        details=f"Deleted group '{group['name']}'",
        target_name=group['name'],
        success=True
    )
    return jsonify({"success": True})

@app.route('/api/admin/permissions', methods=['GET'])
@login_required
@admin_required
def api_admin_get_permissions():
    """Permission catalog: every key with its section + description, plus the legacy
    aliases (old fine-grained names that now resolve to a combined permission)."""
    cat = auth_db.permission_catalog()
    return jsonify({"success": True, "count": len(cat), "permissions": cat,
                    "aliases": auth_db.PERMISSION_ALIASES, "keys": auth_db.ALL_PERMISSIONS})

@app.route('/home')
@login_required
def smart_landing():
    """Redirect to the first accessible page in the first section the user has access to.
    Section-aware so a custom group (e.g. Student Worker + Captain) that has section.lionbyte
    but not page.dashboard specifically still lands inside LionByteGG instead of bouncing to
    a different section entirely."""
    # Full-access users go to main dashboard
    if _is_full_access_user():
        return redirect(url_for('dashboard'))
    # Use the unioned permission set (group perms + captain/coach baseline, if applicable)
    perms = set(auth_db.resolve_perm(p) for p in get_user_perms())
    # Student workers start on My Shift (their shift, clock in/out, tasks and the team schedule).
    uid = (session.get('dashboard_user') or {}).get('id')
    if uid and 'arena.webclock' in perms and 'section.arena' in perms:
        from .shift_clock import _nova_student_worker_account
        try:
            is_worker = _nova_student_worker_account(uid) or bool(auth_db.get_worker_link(uid))
        except Exception:
            is_worker = False
        if is_worker:
            return redirect('/arena/my-shift')
    # (section_perm, [(page_perm, url), ...]) — first section the user can access wins; within
    # that section, the first page permission they actually hold wins (not just the dashboard).
    section_fallbacks = [
        ('section.lionbyte', [
            ('page.dashboard', '/dashboard'),
            ('page.rosters', '/rosters'),
            ('page.members', '/members'),
            ('page.varsity', '/varsity'),
            ('page.analytics', '/analytics'),
            ('page.users', '/users'),
            ('page.moderation', '/moderation'),
            ('page.tickets', '/tickets'),
            ('page.reaction_roles', '/reaction-roles'),
            ('page.vc_system', '/vc-system'),
            ('page.logs', '/logs'),
            ('page.settings', '/settings'),
        ]),
        ('section.boilercraft', [
            ('page.boilercraft', '/boilercraft/dashboard'),
            ('page.boilercraft_faq', '/boilercraft/faq'),
        ]),
        ('section.lionshift', [
            ('page.shift_dashboard', '/lionshift/dashboard'),
            ('page.shift_schedules', '/lionshift/schedules'),
            ('page.shift_workers', '/lionshift/workers'),
            ('page.shift_offers', '/lionshift/offers'),
            ('page.shift_trades', '/lionshift/trades'),
            ('page.shift_timeoff', '/lionshift/timeoff'),
            ('page.shift_logs', '/lionshift/logs'),
        ]),
        ('section.lionbeats', [
            ('page.music_dashboard', '/music/dashboard'),
            ('page.music_features', '/music/features'),
        ]),
        ('section.arena', [
            ('page.arena_live', '/arena/live'),
            ('page.arena_students', '/arena/students'),
            ('page.arena_reports', '/arena/reports'),
            ('page.arena_logs', '/arena/logs'),
            ('page.arena_controls', '/arena/controls'),
            ('page.arena_inventory', '/arena/inventory'),
            ('page.arena_sessions', '/arena/sessions'),
        ]),
    ]
    for section_perm, pages in section_fallbacks:
        if section_perm in perms:
            for page_perm, url in pages:
                if page_perm in perms:
                    return redirect(url)
    if 'admin.panel' in perms:
        return redirect('/admin')
    # No sections or pages accessible — show an error
    return redirect(url_for('login', error='no_dashboard_access'))

@app.route('/dashboard')
@login_required
@page_permission_required('page.dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/moderation')
@login_required
@page_permission_required('page.moderation')
def moderation():
    return render_template('moderation.html')

@app.route('/users')
@login_required
@page_permission_required('page.users')
def users():
    return render_template('users.html')

@app.route('/tickets')
@login_required
@page_permission_required('page.tickets')
def tickets():
    return render_template('tickets.html')

# ============ ARENA INVENTORY (moved from the retired "Worker On Duty" app) ============

@app.route('/arena/inventory')
@login_required
@page_permission_required('page.arena_inventory')
def arena_inventory():
    return render_template('onduty.html', active_tab='equipment', arena_mode=True)

# Old On-Duty inventory URLs now live under Arena Staff.
@app.route('/onduty/dashboard')
@app.route('/onduty/equipment')
@login_required
def onduty_inventory_redirect():
    return redirect('/arena/inventory')
