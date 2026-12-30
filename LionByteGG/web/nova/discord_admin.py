"""VC generators, moderation templates, watchlist, members, Varsity registrations.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timezone
from flask import jsonify, request
import os

from utils import db as user_db
from utils.constants import GUEST_TIMES_DIR, VARSITY_REG_DIR
from utils.safe_json import safe_json_dump

from .core import (
    api_auth_required, api_perm_required, app, DATA_DIR, delete_schedule_images, get_moderator_id,
    get_moderator_name, has_perm, load_json_file, log_activity, MEMBERS_CACHE_FILE,
    MODERATION_TEMPLATES_FILE, queue_discord_notification, safe_queue_append, save_json_file,
    transform_attachments_to_urls, VC_GENERATORS_FILE, VC_LIVE_CACHE_FILE, WATCHLIST_FILE,
)
from .rosters import load_rosters, save_rosters


# ============ VC Generators API ============

def load_vc_generators():
    """Load VC generator configuration"""
    return load_json_file(VC_GENERATORS_FILE, {"normal": [], "tryout": []})

def save_vc_generators(data):
    """Save VC generator configuration"""
    save_json_file(VC_GENERATORS_FILE, data)

def load_vc_live_cache():
    """Load live VC cache (populated by bot)"""
    return load_json_file(VC_LIVE_CACHE_FILE, {
        "generators": {"normal": [], "tryout": []},
        "active_vcs": [],
        "stats": {"total_users": 0, "active_vcs": 0, "normal_generators": 0, "tryout_generators": 0},
        "last_updated": None
    })

@app.route('/api/vc-generators')
@api_auth_required
def api_get_vc_generators():
    """Get VC generator configuration (raw IDs)"""
    generators = load_vc_generators()
    return jsonify(generators)

@app.route('/api/vc-generators/live')
@api_auth_required
def api_get_vc_generators_live():
    """Get live VC data including active channels and members"""
    cache = load_vc_live_cache()
    return jsonify(cache)

@app.route('/api/vc-generators/kick', methods=['POST'])
@api_auth_required
@api_perm_required('vc.kick_users')
def api_vc_kick_user():
    """Queue a kick user from VC action"""
    data = request.json
    user_id = data.get('user_id')
    channel_id = data.get('channel_id')
    reason = data.get('reason', 'Kicked by dashboard')
    
    if not user_id or not channel_id:
        return jsonify({"success": False, "error": "User ID and Channel ID required"}), 400
    
    queue_discord_notification({
        'type': 'vc_kick_user',
        'user_id': str(user_id),
        'channel_id': str(channel_id),
        'reason': reason,
        'moderator': get_moderator_name(),
        'moderator_id': get_moderator_id()
    })
    
    log_activity(
        action="vc_kick",
        category="voice",
        details=f"Queued kick user {user_id} from VC {channel_id}: {reason}",
        target_id=user_id,
        success=True
    )
    
    return jsonify({"success": True})

@app.route('/api/vc-generators/move', methods=['POST'])
@api_auth_required
@api_perm_required('vc.move_users')
def api_vc_move_user():
    """Queue a move user to another VC action"""
    data = request.json
    user_id = data.get('user_id')
    target_channel_id = data.get('target_channel_id')
    
    if not user_id or not target_channel_id:
        return jsonify({"success": False, "error": "User ID and Target Channel ID required"}), 400
    
    queue_discord_notification({
        'type': 'vc_move_user',
        'user_id': str(user_id),
        'target_channel_id': str(target_channel_id),
        'moderator': get_moderator_name(),
        'moderator_id': get_moderator_id()
    })
    
    log_activity(
        action="vc_move",
        category="voice",
        details=f"Queued move user {user_id} to VC {target_channel_id}",
        target_id=user_id,
        success=True
    )
    
    return jsonify({"success": True})

@app.route('/api/vc-generators/lock', methods=['POST'])
@api_auth_required
@api_perm_required('vc.manage_channels')
def api_vc_lock():
    """Queue a lock/unlock VC action"""
    data = request.json
    channel_id = data.get('channel_id')
    lock = data.get('lock', True)
    
    if not channel_id:
        return jsonify({"success": False, "error": "Channel ID required"}), 400
    
    queue_discord_notification({
        'type': 'vc_lock',
        'channel_id': str(channel_id),
        'lock': lock,
        'moderator': get_moderator_name(),
        'moderator_id': get_moderator_id()
    })
    
    log_activity(
        action="vc_lock" if lock else "vc_unlock",
        category="voice",
        details=f"Queued {'lock' if lock else 'unlock'} VC {channel_id}",
        target_id=channel_id,
        success=True
    )
    
    return jsonify({"success": True})

@app.route('/api/vc-generators/limit', methods=['POST'])
@api_auth_required
@api_perm_required('vc.manage_channels')
def api_vc_set_limit():
    """Queue a set user limit action"""
    data = request.json
    channel_id = data.get('channel_id')
    limit = data.get('limit', 0)
    
    if not channel_id:
        return jsonify({"success": False, "error": "Channel ID required"}), 400
    
    queue_discord_notification({
        'type': 'vc_set_limit',
        'channel_id': str(channel_id),
        'limit': int(limit),
        'moderator': get_moderator_name(),
        'moderator_id': get_moderator_id()
    })
    
    log_activity(
        action="vc_limit",
        category="voice",
        details=f"Queued set VC {channel_id} limit to {limit}",
        target_id=channel_id,
        success=True
    )
    
    return jsonify({"success": True})

@app.route('/api/vc-generators/delete', methods=['POST'])
@api_auth_required
@api_perm_required('vc.manage_channels')
def api_vc_delete():
    """Queue a delete VC action"""
    data = request.json
    channel_id = data.get('channel_id')
    
    if not channel_id:
        return jsonify({"success": False, "error": "Channel ID required"}), 400
    
    queue_discord_notification({
        'type': 'vc_delete',
        'channel_id': str(channel_id),
        'moderator': get_moderator_name(),
        'moderator_id': get_moderator_id()
    })
    
    log_activity(
        action="vc_delete",
        category="voice",
        details=f"Queued delete VC {channel_id}",
        target_id=channel_id,
        success=True
    )
    
    return jsonify({"success": True})

@app.route('/api/vc-generators/rename', methods=['POST'])
@api_auth_required
@api_perm_required('vc.manage_channels')
def api_vc_rename():
    """Queue a rename VC action"""
    data = request.json
    channel_id = data.get('channel_id')
    new_name = data.get('name')
    
    if not channel_id or not new_name:
        return jsonify({"success": False, "error": "Channel ID and new name required"}), 400
    
    queue_discord_notification({
        'type': 'vc_rename',
        'channel_id': str(channel_id),
        'name': new_name,
        'moderator': get_moderator_name(),
        'moderator_id': get_moderator_id()
    })
    
    log_activity(
        action="vc_rename",
        category="voice",
        details=f"Queued rename VC {channel_id} to '{new_name}'",
        target_id=channel_id,
        success=True
    )
    
    return jsonify({"success": True})

@app.route('/api/vc-generators/hide', methods=['POST'])
@api_auth_required
@api_perm_required('vc.manage_channels')
def api_vc_hide():
    """Queue a hide/unhide VC action"""
    data = request.json
    channel_id = data.get('channel_id')
    hide = data.get('hide', True)
    
    if not channel_id:
        return jsonify({"success": False, "error": "Channel ID required"}), 400
    
    queue_discord_notification({
        'type': 'vc_hide',
        'channel_id': str(channel_id),
        'hide': hide,
        'moderator': get_moderator_name(),
        'moderator_id': get_moderator_id()
    })
    
    log_activity(
        action="vc_hide" if hide else "vc_unhide",
        category="voice",
        details=f"Queued {'hide' if hide else 'unhide'} VC {channel_id}",
        target_id=channel_id,
        success=True
    )
    
    return jsonify({"success": True})

@app.route('/api/vc-generators/remove', methods=['POST'])
@api_auth_required
@api_perm_required('vc.manage_generators')
def api_remove_generator():
    """Remove a channel from VC generators (doesn't delete the channel)"""
    data = request.json
    channel_id = data.get('channel_id')
    gen_type = data.get('type', 'normal')
    
    if not channel_id:
        return jsonify({"success": False, "error": "Channel ID required"}), 400
    
    generators = load_vc_generators()
    
    try:
        channel_id_int = int(channel_id)
        if gen_type == 'normal' and channel_id_int in generators.get('normal', []):
            generators['normal'].remove(channel_id_int)
        elif gen_type == 'tryout' and channel_id_int in generators.get('tryout', []):
            generators['tryout'].remove(channel_id_int)
        else:
            return jsonify({"success": False, "error": "Generator not found"}), 404
        
        save_vc_generators(generators)
        
        log_activity(
            action="vc_generator_remove",
            category="admin",
            details=f"Removed {gen_type} VC generator {channel_id}",
            success=True
        )
        
        return jsonify({"success": True})
    except ValueError:
        return jsonify({"success": False, "error": "Invalid channel ID"}), 400

@app.route('/api/vc-generators/add', methods=['POST'])
@api_auth_required
@api_perm_required('vc.manage_generators')
def api_add_generator():
    """Add a channel as a VC generator"""
    data = request.json
    channel_id = data.get('channel_id')
    gen_type = data.get('type', 'normal')
    
    if not channel_id:
        return jsonify({"success": False, "error": "Channel ID required"}), 400
    
    generators = load_vc_generators()
    
    try:
        channel_id_int = int(channel_id)
        if gen_type == 'normal':
            if channel_id_int not in generators.get('normal', []):
                generators.setdefault('normal', []).append(channel_id_int)
        elif gen_type == 'tryout':
            if channel_id_int not in generators.get('tryout', []):
                generators.setdefault('tryout', []).append(channel_id_int)
        
        save_vc_generators(generators)
        
        log_activity(
            action="vc_generator_add",
            category="admin",
            details=f"Added {gen_type} VC generator {channel_id}",
            success=True
        )
        
        return jsonify({"success": True})
    except ValueError:
        return jsonify({"success": False, "error": "Invalid channel ID"}), 400

# ============ Moderation Templates API ============

def load_moderation_templates():
    """Load moderation templates from file"""
    return load_json_file(MODERATION_TEMPLATES_FILE, {"templates": [], "categories": [], "custom_templates": []})

def save_moderation_templates(data):
    """Save moderation templates to file"""
    save_json_file(MODERATION_TEMPLATES_FILE, data)

@app.route('/api/moderation/templates')
@api_auth_required
def api_get_templates():
    """Get all moderation reason templates"""
    templates_data = load_moderation_templates()
    
    # Combine built-in and custom templates
    all_templates = templates_data.get("templates", []) + templates_data.get("custom_templates", [])
    
    # Optional filtering
    category = request.args.get('category')
    action = request.args.get('action')
    
    if category:
        all_templates = [t for t in all_templates if t.get('category', '').lower() == category.lower()]
    if action:
        all_templates = [t for t in all_templates if t.get('suggested_action') == action]
    
    return jsonify({
        "templates": all_templates,
        "categories": templates_data.get("categories", [])
    })

@app.route('/api/moderation/templates', methods=['POST'])
@api_auth_required
@api_perm_required('moderation.templates')
def api_create_template():
    """Create a custom moderation template"""
    data = request.json
    
    if not data.get('name') or not data.get('reason'):
        return jsonify({"error": "Name and reason are required"}), 400
    
    templates_data = load_moderation_templates()
    
    # Generate unique ID
    import uuid
    template_id = f"custom_{uuid.uuid4().hex[:8]}"
    
    new_template = {
        "id": template_id,
        "name": data.get('name'),
        "category": data.get('category', 'Custom'),
        "reason": data.get('reason'),
        "severity": data.get('severity', 'warning'),
        "suggested_action": data.get('suggested_action', 'warn'),
        "color": data.get('color', '#6b7280'),
        "is_custom": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": get_moderator_name()
    }
    
    templates_data.setdefault("custom_templates", []).append(new_template)
    save_moderation_templates(templates_data)
    
    log_activity(
        action="template_created",
        category="admin",
        details=f"Created moderation template: {new_template['name']}",
        success=True
    )
    
    return jsonify({"success": True, "template": new_template})

@app.route('/api/moderation/templates/<template_id>', methods=['PUT'])
@api_auth_required
@api_perm_required('moderation.templates')
def api_update_template(template_id):
    """Update a custom moderation template"""
    data = request.json
    templates_data = load_moderation_templates()
    
    # Only allow editing custom templates
    for i, template in enumerate(templates_data.get("custom_templates", [])):
        if template.get("id") == template_id:
            templates_data["custom_templates"][i].update({
                "name": data.get('name', template.get('name')),
                "category": data.get('category', template.get('category')),
                "reason": data.get('reason', template.get('reason')),
                "severity": data.get('severity', template.get('severity')),
                "suggested_action": data.get('suggested_action', template.get('suggested_action')),
                "color": data.get('color', template.get('color')),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "updated_by": get_moderator_name()
            })
            save_moderation_templates(templates_data)
            return jsonify({"success": True, "template": templates_data["custom_templates"][i]})
    
    return jsonify({"error": "Template not found or cannot be edited"}), 404

@app.route('/api/moderation/templates/<template_id>', methods=['DELETE'])
@api_auth_required
@api_perm_required('moderation.templates')
def api_delete_template(template_id):
    """Delete a custom moderation template"""
    templates_data = load_moderation_templates()
    
    # Only allow deleting custom templates
    original_count = len(templates_data.get("custom_templates", []))
    templates_data["custom_templates"] = [
        t for t in templates_data.get("custom_templates", []) 
        if t.get("id") != template_id
    ]
    
    if len(templates_data["custom_templates"]) < original_count:
        save_moderation_templates(templates_data)
        log_activity(
            action="template_deleted",
            category="admin",
            details=f"Deleted moderation template: {template_id}",
            success=True
        )
        return jsonify({"success": True})
    
    return jsonify({"error": "Template not found or cannot be deleted"}), 404

# ============ Watchlist API ============

def load_watchlist():
    """Load watchlist from file"""
    return load_json_file(WATCHLIST_FILE, {"watched_users": [], "settings": {}})

def save_watchlist(data):
    """Save watchlist to file"""
    save_json_file(WATCHLIST_FILE, data)

def is_user_watched(user_id):
    """Check if a user is on the watchlist"""
    watchlist = load_watchlist()
    return any(str(u.get('user_id')) == str(user_id) for u in watchlist.get('watched_users', []))

def get_watched_user(user_id):
    """Get watchlist entry for a user"""
    watchlist = load_watchlist()
    for user in watchlist.get('watched_users', []):
        if str(user.get('user_id')) == str(user_id):
            return user
    return None

@app.route('/api/watchlist')
@api_auth_required
def api_get_watchlist():
    """Get all watched users"""
    watchlist = load_watchlist()
    watched_users = watchlist.get('watched_users', [])
    
    # Enrich with member data
    members = load_json_file(MEMBERS_CACHE_FILE, [])
    members_dict = {str(m.get('id')): m for m in members}
    
    enriched_users = []
    for watched in watched_users:
        user_id = str(watched.get('user_id'))
        member = members_dict.get(user_id, {})
        enriched_users.append({
            **watched,
            "username": member.get('name') or member.get('username') or 'Unknown',
            "display_name": member.get('display_name') or member.get('name') or 'Unknown',
            "avatar": member.get('avatar') or member.get('avatar_url'),
            "in_server": user_id in members_dict
        })
    
    return jsonify({
        "watched_users": enriched_users,
        "settings": watchlist.get('settings', {}),
        "total": len(enriched_users)
    })

@app.route('/api/watchlist/check/<user_id>')
@api_auth_required
def api_check_watchlist(user_id):
    """Check if a specific user is on the watchlist"""
    watched = get_watched_user(user_id)
    return jsonify({
        "is_watched": watched is not None,
        "watchlist_entry": watched
    })

@app.route('/api/watchlist', methods=['POST'])
@api_auth_required
@api_perm_required('moderation.watchlist')
def api_add_to_watchlist():
    """Add a user to the watchlist"""
    from .site_hooks import add_live_notification
    data = request.json
    user_id = data.get('user_id')
    reason = data.get('reason', 'No reason provided')
    notes = data.get('notes', '')
    alert_level = data.get('alert_level', 'normal')  # low, normal, high
    
    if not user_id:
        return jsonify({"error": "User ID is required"}), 400
    
    watchlist = load_watchlist()
    
    # Check if already watched
    if is_user_watched(user_id):
        return jsonify({"error": "User is already on the watchlist"}), 400
    
    # Get user info from members cache
    members = load_json_file(MEMBERS_CACHE_FILE, [])
    member = next((m for m in members if str(m.get('id')) == str(user_id)), None)
    
    watch_entry = {
        "user_id": str(user_id),
        "username": member.get('name') if member else None,
        "reason": reason,
        "notes": notes,
        "alert_level": alert_level,
        "added_at": datetime.now(timezone.utc).isoformat(),
        "added_by": get_moderator_name(),
        "added_by_id": get_moderator_id(),
        "activity_count": 0,
        "last_activity": None
    }
    
    watchlist.setdefault('watched_users', []).append(watch_entry)
    save_watchlist(watchlist)
    
    # Add to user's record so it shows up when searching
    user_db.add_record(
        user_id=str(user_id),
        type_="Watch",
        reason=reason,
        moderator=get_moderator_name(),
        moderator_id=get_moderator_id(),
        source="website"
    )
    
    # Log activity
    log_activity(
        action="watchlist_add",
        category="moderation",
        details=f"Added to watchlist: {reason}",
        target_id=user_id,
        target_name=member.get('display_name') if member else None,
        success=True
    )
    
    # Add live notification with moderator name
    moderator_name = get_moderator_name()
    target_name = member.get('display_name') if member else user_id
    add_live_notification(
        'info',
        'User Added to Watchlist',
        f"{target_name} added by {moderator_name} - {reason[:50]}",
        link='/moderation',
        target_id=user_id
    )
    
    return jsonify({"success": True, "entry": watch_entry})

@app.route('/api/watchlist/<user_id>', methods=['PUT'])
@api_auth_required
@api_perm_required('moderation.watchlist')
def api_update_watchlist(user_id):
    """Update a watchlist entry"""
    data = request.json
    watchlist = load_watchlist()
    
    for i, watched in enumerate(watchlist.get('watched_users', [])):
        if str(watched.get('user_id')) == str(user_id):
            watchlist['watched_users'][i].update({
                "reason": data.get('reason', watched.get('reason')),
                "notes": data.get('notes', watched.get('notes')),
                "alert_level": data.get('alert_level', watched.get('alert_level')),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "updated_by": get_moderator_name()
            })
            save_watchlist(watchlist)
            return jsonify({"success": True, "entry": watchlist['watched_users'][i]})
    
    return jsonify({"error": "User not found on watchlist"}), 404

@app.route('/api/watchlist/<user_id>', methods=['DELETE'])
@api_auth_required
@api_perm_required('moderation.watchlist')
def api_remove_from_watchlist(user_id):
    """Remove a user from the watchlist"""
    watchlist = load_watchlist()
    
    original_count = len(watchlist.get('watched_users', []))
    
    # Get user info before removing
    removed_user = None
    for u in watchlist.get('watched_users', []):
        if str(u.get('user_id')) == str(user_id):
            removed_user = u
            break
    
    watchlist['watched_users'] = [
        u for u in watchlist.get('watched_users', [])
        if str(u.get('user_id')) != str(user_id)
    ]
    
    if len(watchlist['watched_users']) < original_count:
        save_watchlist(watchlist)
        
        # Remove Watch records from the DB
        user_db.remove_watch_records(user_id)
        
        # Log activity
        log_activity(
            action="watchlist_remove",
            category="moderation",
            details=f"Removed from watchlist",
            target_id=user_id,
            target_name=removed_user.get('username') if removed_user else None,
            success=True
        )
        
        return jsonify({"success": True})
    
    return jsonify({"error": "User not found on watchlist"}), 404

@app.route('/api/watchlist/settings', methods=['PUT'])
@api_auth_required
@api_perm_required('moderation.watchlist')
def api_update_watchlist_settings():
    """Update watchlist alert settings"""
    data = request.json
    watchlist = load_watchlist()
    
    watchlist['settings'] = {
        "alert_on_join": data.get('alert_on_join', True),
        "alert_on_message": data.get('alert_on_message', True),
        "alert_on_voice_join": data.get('alert_on_voice_join', True),
        "alert_on_role_change": data.get('alert_on_role_change', False),
        "alert_channel_id": data.get('alert_channel_id'),
        "dm_alerts_to": data.get('dm_alerts_to', [])
    }
    
    save_watchlist(watchlist)
    return jsonify({"success": True, "settings": watchlist['settings']})

@app.route('/api/watchlist/<user_id>/activity', methods=['POST'])
@api_auth_required
@api_perm_required('moderation.watchlist')
def api_log_watchlist_activity(user_id):
    """Log activity for a watched user (called by bot)"""
    data = request.json
    activity_type = data.get('type', 'unknown')
    details = data.get('details', '')
    
    watchlist = load_watchlist()
    
    for i, watched in enumerate(watchlist.get('watched_users', [])):
        if str(watched.get('user_id')) == str(user_id):
            watchlist['watched_users'][i]['activity_count'] = watched.get('activity_count', 0) + 1
            watchlist['watched_users'][i]['last_activity'] = datetime.now(timezone.utc).isoformat()
            watchlist['watched_users'][i].setdefault('activity_log', []).insert(0, {
                "type": activity_type,
                "details": details,
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
            # Keep only last 50 activity entries
            watchlist['watched_users'][i]['activity_log'] = watchlist['watched_users'][i]['activity_log'][:50]
            save_watchlist(watchlist)
            return jsonify({"success": True})
    
    return jsonify({"error": "User not on watchlist"}), 404

# ============ Members API ============

@app.route('/api/members')
@api_auth_required
@api_perm_required('page.members')
def api_members():
    """Get all members from the members cache file"""
    members = load_json_file(MEMBERS_CACHE_FILE, [])
    return jsonify(members)

@app.route('/api/members/<user_id>')
@api_auth_required
@api_perm_required('page.members')
def api_member_detail(user_id):
    """Get detailed info for a specific member"""
    members = load_json_file(MEMBERS_CACHE_FILE, [])
    member = next((m for m in members if str(m.get('id')) == str(user_id)), None)
    
    if not member:
        return jsonify({"error": "Member not found"}), 404
    
    # Get user's moderation records
    records = user_db.get_records(user_id)
    
    # Get guest time if applicable
    guest_time = load_json_file(os.path.join(GUEST_TIMES_DIR, f"{user_id}_guest_time.json"), None)
    
    # Get varsity registration if applicable
    varsity_reg = load_json_file(os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json"), None)

    # Get watchlist status
    watchlist_entry = get_watched_user(user_id)

    return jsonify({
        "member": member,
        "records": records,
        "guest_time": guest_time,
        "varsity_registration": varsity_reg,
        "watchlist": watchlist_entry,
        "roster": _member_roster_summary(user_id),
        "varsity_invite": _member_varsity_invite(user_id),
    })


def _member_varsity_invite(user_id):
    """Newest website sign-up link for this member (status only, never the link itself)."""
    if not has_perm('varsity.send_registration'):
        return None
    try:
        from .varsity_web import invite_summary
        return invite_summary(user_id)
    except Exception as e:
        logger.warning(f"[Members] varsity invite lookup failed for {user_id}: {e}")
        return None


def _member_roster_summary(user_id):
    """Read-only: this member's Team Manager entry (status, teams), for people who can see Team Manager."""
    if not has_perm('page.rosters'):
        return None
    try:
        from .rosters import load_teams
        p = next((x for x in load_rosters().get("players", []) if str(x.get("discord_id")) == str(user_id)), None)
        if not p:
            return None
        teams = {t.get("id"): t for t in load_teams().get("teams", [])}
        ids = p.get("team_ids") or ([p["team_id"]] if p.get("team_id") else [])
        status = p.get("status") or "active"
        out = {
            "full_name": p.get("full_name") or "",
            "player_type": p.get("player_type") or "",
            "coach_title": p.get("coach_title") or "",
            "status": status,
            "status_note": (p.get("status_notes") or "") if status != "active" else "",
            "status_since": p.get("status_updated_at") or "",
            "is_captain": bool(p.get("is_captain")),
            "game": p.get("game") or "",
            "ign": p.get("ign") or "",
            "rank": p.get("rank") or "",
            "teams": [{"name": teams[i].get("name", ""), "color": teams[i].get("color", ""), "game": teams[i].get("game", ""),
                       "type": teams[i].get("type", "")} for i in ids if i in teams],
            "arena_suspended": None,
        }
        try:
            import arena_db
            from .core import _is_full_access_user
            for em in (p.get("purdue_email"), p.get("personal_email")):
                s = arena_db.suspension_active(em) if em else None
                if s:
                    out["arena_suspended"] = {"since": s.get("suspended_at") or "",
                                              "reason": (s.get("reason") or "") if _is_full_access_user() else ""}
                    break
        except Exception:
            pass
        return out
    except Exception as e:
        print(f"[Members] roster lookup failed: {e}")
        return None

@app.route('/api/members/<user_id>/action', methods=['POST'])
@api_auth_required
def api_member_action(user_id):
    """Queue a moderation action for a member (requires bot to process)"""
    from .site_hooks import add_live_notification
    data = request.json
    action = data.get('action')  # kick, ban, timeout, warn

    # Check granular permission based on action type
    perm_map = {'kick': 'members.kick', 'ban': 'members.ban', 'timeout': 'members.timeout',
                'unban': 'members.ban', 'warn': 'members.warn'}
    required_perm = perm_map.get(action)
    if required_perm and not has_perm(required_perm):
        return jsonify({"error": "Permission denied"}), 403

    reason = data.get('reason', 'No reason provided')
    duration = data.get('duration')  # For timeout, in minutes
    
    if action not in ['kick', 'ban', 'timeout', 'unban', 'warn']:
        return jsonify({"success": False, "message": "Invalid action"})
    
    # Get the moderator info
    moderator_name = get_moderator_name()
    moderator_id = get_moderator_id()
    
    # Get target member name for logging
    members = load_json_file(MEMBERS_CACHE_FILE, [])
    target_member = next((m for m in members if str(m.get('id')) == str(user_id)), None)
    target_name = target_member.get('display_name') or target_member.get('name') if target_member else f"User {user_id}"
    
    # Handle warnings differently - they don't need bot processing
    if action == 'warn':
        # Add violation directly to DB
        user_db.add_record(
            user_id=str(user_id),
            type_="Violation",
            reason=reason,
            moderator=moderator_name,
            moderator_id=moderator_id,
            source="website"
        )
        
        # Log the activity
        log_activity(
            action="warn",
            category="moderation",
            details=f"Issued violation: {reason}",
            target_id=user_id,
            target_name=target_name,
            success=True
        )
        
        # Add live notification
        add_live_notification(
            'warning',
            'Member Violation Issued',
            f"{target_name} - {reason[:50]}{'...' if len(reason) > 50 else ''}",
            link='/moderation',
            target_id=user_id
        )
        
        # Queue Discord DM notification
        queue_discord_notification({
            "type": "warn_user",
            "user_id": user_id,
            "reason": reason,
            "moderator": moderator_name
        })
        
        return jsonify({
            "success": True, 
            "message": f"Violation issued to {target_name} and added to their record."
        })
    
    # For other actions, queue for bot processing (thread-safe)
    queue_file = os.path.join(DATA_DIR, "moderation_queue.json")
    safe_queue_append(queue_file, {
        "user_id": user_id,
        "action": action,
        "reason": reason,
        "duration": duration,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "pending",
        "moderator": moderator_name,
        "moderator_id": moderator_id,
        "source": "website"
    })
    
    # Log the activity
    action_past_tense = {
        'kick': 'kicked',
        'ban': 'banned',
        'timeout': 'timed out',
        'unban': 'unbanned'
    }
    log_activity(
        action=action,
        category="moderation",
        details=f"{action_past_tense.get(action, action)} user: {reason}" + (f" (Duration: {duration} min)" if duration else ""),
        target_id=user_id,
        target_name=target_name,
        success=True
    )
    
    # Add live notification for moderation action
    action_titles = {
        'kick': 'Member Kicked',
        'ban': 'Member Banned',
        'timeout': 'Member Timed Out',
        'unban': 'Member Unbanned'
    }
    action_types = {
        'kick': 'kick',
        'ban': 'ban',
        'timeout': 'warning',
        'unban': 'info'
    }
    add_live_notification(
        action_types.get(action, 'info'),
        action_titles.get(action, 'Moderation Action'),
        f"{target_name} - {reason[:50]}{'...' if len(reason) > 50 else ''}",
        link='/moderation',
        target_id=user_id
    )
    
    return jsonify({
        "success": True, 
        "message": f"Action '{action}' queued for {target_name}. The bot will process this action."
    })

@app.route('/api/members/<user_id>/send-varsity-registration', methods=['POST'])
@api_auth_required
@api_perm_required('varsity.send_registration')
def api_member_send_varsity_registration(user_id):
    """Queue a varsity registration to be sent to a user via Discord DM"""
    data = request.json
    player_type = data.get('player_type', 'varsity')
    
    if player_type not in ['varsity', 'jv', 'sub_varsity', 'sub_jv']:
        return jsonify({"success": False, "message": "Invalid player type"})
    
    # Generate a unique job ID for tracking
    import uuid
    job_id = f"reg_{user_id}_{uuid.uuid4().hex[:8]}"
    
    # Queue the varsity registration request for the bot to send (thread-safe)
    notification_queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
    safe_queue_append(notification_queue_file, {
        "type": "send_varsity_registration",
        "user_id": user_id,
        "player_type": player_type,
        "job_id": job_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "pending",
        "dm_status": "pending"
    })
    
    player_type_names = {
        'varsity': 'Varsity',
        'jv': 'JV',
        'sub_varsity': 'Varsity Substitute',
        'sub_jv': 'JV Substitute'
    }
    
    return jsonify({
        "success": True,
        "message": f"{player_type_names.get(player_type, player_type)} registration will be sent to the user shortly.",
        "job_id": job_id
    })

# ============ Varsity Registrations API ============

@app.route('/api/varsity-registrations')
@api_auth_required
@api_perm_required('page.varsity')
def api_varsity_registrations():
    """Get all varsity registrations"""
    registrations = []
    
    if os.path.exists(VARSITY_REG_DIR):
        for fname in os.listdir(VARSITY_REG_DIR):
            if fname.endswith("_varsity.json"):
                user_id = fname.replace("_varsity.json", "")
                filepath = os.path.join(VARSITY_REG_DIR, fname)
                try:
                    data = load_json_file(filepath, [])
                    # Handle both list and dict formats
                    if isinstance(data, list):
                        for idx, reg in enumerate(data):
                            # Transform attachments to proper URLs
                            if reg.get('data'):
                                reg['data']['attachments'] = transform_attachments_to_urls(reg.get('data', {}))
                            registrations.append({
                                "user_id": user_id,
                                "file": fname,
                                "index": idx,
                                **reg
                            })
                    else:
                        # Transform attachments to proper URLs
                        if data.get('data'):
                            data['data']['attachments'] = transform_attachments_to_urls(data.get('data', {}))
                        registrations.append({
                            "user_id": user_id,
                            "file": fname,
                            "index": 0,
                            **data
                        })
                except Exception as e:
                    print(f"Error reading {fname}: {e}")
    
    # Sort by timestamp descending
    registrations.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
    return jsonify(registrations)

@app.route('/api/varsity-registrations/<user_id>')
@api_auth_required
@api_perm_required('page.varsity')
def api_varsity_registration_detail(user_id):
    """Get detailed varsity registration for a user"""
    filepath = os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json")
    if os.path.exists(filepath):
        data = load_json_file(filepath)
        # Transform to list format and fix attachments
        registrations = data if isinstance(data, list) else [data]
        for reg in registrations:
            if reg.get('data'):
                reg['data']['attachments'] = transform_attachments_to_urls(reg.get('data', {}))
        return jsonify({"user_id": user_id, "registrations": registrations})
    return jsonify({"error": "Registration not found"}), 404

@app.route('/api/varsity-registrations/<user_id>', methods=['DELETE'])
@api_auth_required
@api_perm_required('varsity.delete')
def api_delete_varsity_registration(user_id):
    """Delete all varsity registrations for a user"""
    filepath = os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json")
    if os.path.exists(filepath):
        # First, delete any associated schedule images
        try:
            data = load_json_file(filepath, [])
            if isinstance(data, list):
                for entry in data:
                    attachments = entry.get('data', {}).get('attachments', [])
                    delete_schedule_images(attachments)
        except Exception as e:
            print(f"Error cleaning up images for {user_id}: {e}")
        # Now delete the registration file
        os.remove(filepath)
        return jsonify({"success": True, "message": f"Deleted varsity registration for {user_id}"})
    return jsonify({"success": False, "message": "Registration not found"})

@app.route('/api/varsity-registrations/<user_id>/entry/<int:index>', methods=['DELETE'])
@api_auth_required
@api_perm_required('varsity.delete')
def api_delete_varsity_entry(user_id, index):
    """Delete a specific entry from a user's varsity registrations"""

    filepath = os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json")
    if os.path.exists(filepath):
        try:
            data = load_json_file(filepath, [])
            
            if isinstance(data, list) and 0 <= index < len(data):
                # Delete associated schedule images before removing entry
                entry = data[index]
                attachments = entry.get('data', {}).get('attachments', [])
                delete_schedule_images(attachments)
                
                data.pop(index)
                
                if len(data) == 0:
                    # Delete file if no entries left
                    os.remove(filepath)
                else:
                    safe_json_dump(data, filepath, indent=2)
                
                return jsonify({"success": True, "message": "Entry deleted"})
            else:
                return jsonify({"success": False, "message": "Invalid index"})
        except Exception as e:
            return jsonify({"success": False, "message": str(e)})
    return jsonify({"success": False, "message": "Registration not found"})

@app.route('/api/varsity-registrations/all', methods=['DELETE'])
@api_auth_required
@api_perm_required('varsity.delete')
def api_delete_all_varsity_registrations():
    """Delete ALL varsity registrations (semester reset)"""
    if not os.path.exists(VARSITY_REG_DIR):
        return jsonify({"success": True, "deleted": 0, "message": "No registrations directory found"})

    deleted = 0
    errors = []
    for fname in os.listdir(VARSITY_REG_DIR):
        if not fname.endswith("_varsity.json"):
            continue
        filepath = os.path.join(VARSITY_REG_DIR, fname)
        try:
            data = load_json_file(filepath, [])
            # Clean up associated schedule images
            entries = data if isinstance(data, list) else [data]
            for entry in entries:
                attachments = entry.get('data', {}).get('attachments', [])
                delete_schedule_images(attachments)
            os.remove(filepath)
            deleted += 1
        except Exception as e:
            errors.append(f"{fname}: {e}")

    msg = f"Deleted {deleted} registration file(s)"
    if errors:
        msg += f" with {len(errors)} error(s)"
    return jsonify({"success": True, "deleted": deleted, "errors": errors, "message": msg})

@app.route('/api/varsity-registrations/<user_id>/entry/<int:index>/status', methods=['POST'])
@api_auth_required
@api_perm_required('varsity.approve')
def api_update_varsity_status(user_id, index):
    """Update the status of a varsity registration entry"""
    filepath = os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json")
    if os.path.exists(filepath):
        try:
            data = request.json
            new_status = data.get('status')
            note = data.get('note', '')
            
            registrations = load_json_file(filepath, [])
            
            if isinstance(registrations, list) and 0 <= index < len(registrations):
                registrations[index]['status'] = new_status
                registrations[index]['moderation_note'] = note
                registrations[index]['moderated_at'] = datetime.now(timezone.utc).isoformat()
                registrations[index]['moderated_by'] = {'id': 'dashboard', 'name': 'Dashboard Admin'}
                
                safe_json_dump(registrations, filepath, indent=2)
                
                return jsonify({"success": True, "message": f"Status updated to {new_status}"})
            else:
                return jsonify({"success": False, "message": "Invalid index"})
        except Exception as e:
            return jsonify({"success": False, "message": str(e)})
    return jsonify({"success": False, "message": "Registration not found"})

@app.route('/api/varsity-registrations/<user_id>/entry/<int:index>/approve', methods=['POST'])
@api_auth_required
@api_perm_required('varsity.approve')
def api_approve_varsity(user_id, index):
    """Approve a varsity registration and queue Discord notification"""
    filepath = os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json")
    if not os.path.exists(filepath):
        return jsonify({"success": False, "message": "Registration not found"})
    
    try:
        registrations = load_json_file(filepath, [])
        
        if not isinstance(registrations, list) or index < 0 or index >= len(registrations):
            return jsonify({"success": False, "message": "Invalid index"})
        
        # Check if already processed
        current_status = registrations[index].get('status', 'Pending').lower()
        if current_status in ('approved', 'denied'):
            return jsonify({"success": False, "message": f"Registration already {current_status}"})
        
        # Get player data before updating status
        player_data = registrations[index].get('data', {})
        
        # Update status
        registrations[index]['status'] = 'Approved'
        registrations[index]['moderated_at'] = datetime.now(timezone.utc).isoformat()
        registrations[index]['moderated_by'] = {'id': 'dashboard', 'name': 'Dashboard Admin'}
        
        safe_json_dump(registrations, filepath, indent=2)
        
        # Add player to rosters.json
        if player_data:
            rosters = load_rosters()
            players = rosters.get("players", [])
            
            # Check if player already exists (use user_id from URL parameter)
            existing = next((p for p in players if str(p.get("discord_id")) == str(user_id)), None)
            if not existing:
                # Get Discord username from members cache
                members_cache = load_json_file(MEMBERS_CACHE_FILE, [])
                if isinstance(members_cache, dict):
                    members_list = members_cache.get("members", [])
                else:
                    members_list = members_cache
                member = next((m for m in members_list if str(m.get("id")) == str(user_id)), None)
                discord_username = member.get("username") or member.get("name") if member else None
                
                players.append({
                    "discord_id": str(user_id),
                    "full_name": player_data.get("Full Name"),
                    "discord_username": discord_username,
                    "player_type": player_data.get("player_type", "varsity"),
                    "game": player_data.get("Primary Game Title"),
                    "ign": player_data.get("IGN"),
                    "rank": player_data.get("Current Rank in Game"),
                    "role": player_data.get("Primary Role"),
                    "secondary_role": None,
                    "tracker": player_data.get("Tracker Link"),
                    # PII — encrypted at rest by save_rosters()
                    "purdue_email": player_data.get("Purdue Email"),
                    "personal_email": player_data.get("Personal Email"),
                    "puid": player_data.get("PUID"),
                    "phone": player_data.get("Phone Number"),
                    "hometown": player_data.get("Home Town/City (State)"),
                    "year_in_school": player_data.get("Year in School"),
                    "expected_graduation": player_data.get("Expected Graduation"),
                    "gpa": player_data.get("GPA"),
                    "major": player_data.get("Major"),
                    "jersey_details": player_data.get("Jersey Details"),
                    "additional_notes": player_data.get("Anything Else"),
                    "schedule_images": player_data.get("attachments_cdn", player_data.get("attachments", [])),
                    "is_captain": False,
                    "team_id": None,
                    "status": "active",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat()
                })
                rosters["players"] = players
                save_rosters(rosters)
            else:
                # Update existing player's data in case they re-registered with new info
                existing.update({
                    "full_name": player_data.get("Full Name", existing.get("full_name")),
                    "game": player_data.get("Primary Game Title", existing.get("game")),
                    "ign": player_data.get("IGN", existing.get("ign")),
                    "rank": player_data.get("Current Rank in Game", existing.get("rank")),
                    "role": player_data.get("Primary Role", existing.get("role")),
                    "tracker": player_data.get("Tracker Link", existing.get("tracker")),
                    "player_type": player_data.get("player_type", existing.get("player_type", "varsity")),
                    "purdue_email": player_data.get("Purdue Email", existing.get("purdue_email")),
                    "personal_email": player_data.get("Personal Email", existing.get("personal_email")),
                    "puid": player_data.get("PUID", existing.get("puid")),
                    "phone": player_data.get("Phone Number", existing.get("phone")),
                    "hometown": player_data.get("Home Town/City (State)", existing.get("hometown")),
                    "year_in_school": player_data.get("Year in School", existing.get("year_in_school")),
                    "expected_graduation": player_data.get("Expected Graduation", existing.get("expected_graduation")),
                    "gpa": player_data.get("GPA", existing.get("gpa")),
                    "major": player_data.get("Major", existing.get("major")),
                    "jersey_details": player_data.get("Jersey Details", existing.get("jersey_details")),
                    "additional_notes": player_data.get("Anything Else", existing.get("additional_notes")),
                    "schedule_images": player_data.get("attachments_cdn", player_data.get("attachments", existing.get("schedule_images", []))),
                    "updated_at": datetime.now(timezone.utc).isoformat()
                })
                save_rosters(rosters)
        
        # Queue Discord notification (thread-safe)
        notification_queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
        safe_queue_append(notification_queue_file, {
            "type": "varsity_approved",
            "user_id": user_id,
            "player_type": player_data.get("player_type", "varsity") if player_data else "varsity",
            "assign_role": True,
            "status": "pending",
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        
        return jsonify({"success": True, "message": "Registration approved successfully"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})

@app.route('/api/varsity-registrations/<user_id>/entry/<int:index>/deny', methods=['POST'])
@api_auth_required
@api_perm_required('varsity.deny')
def api_deny_varsity(user_id, index):
    """Deny a varsity registration with reason and queue Discord notification"""
    filepath = os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json")
    if not os.path.exists(filepath):
        return jsonify({"success": False, "message": "Registration not found"})
    
    try:
        req_data = request.json or {}
        reason = req_data.get('reason', 'Declined by admin')
        
        registrations = load_json_file(filepath, [])
        
        if not isinstance(registrations, list) or index < 0 or index >= len(registrations):
            return jsonify({"success": False, "message": "Invalid index"})
        
        # Check if already processed
        current_status = registrations[index].get('status', 'Pending').lower()
        if current_status in ('approved', 'denied'):
            return jsonify({"success": False, "message": f"Registration already {current_status}"})
        
        # Update status
        registrations[index]['status'] = 'Denied'
        registrations[index]['moderation_note'] = reason
        registrations[index]['moderated_at'] = datetime.now(timezone.utc).isoformat()
        registrations[index]['moderated_by'] = {'id': 'dashboard', 'name': 'Dashboard Admin'}
        
        safe_json_dump(registrations, filepath, indent=2)
        
        # Queue Discord notification (thread-safe)
        notification_queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
        safe_queue_append(notification_queue_file, {
            "type": "varsity_denied",
            "user_id": user_id,
            "reason": reason,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "pending"
        })
        
        return jsonify({"success": True, "message": "Registration denied successfully"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})
