"""Rosters, captains, audit log, player status, matches, role sync jobs, announcements, CSV.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from cryptography.fernet import Fernet
from datetime import datetime, timezone
from flask import jsonify, request, session
import copy
import json
import os
import threading

from utils.constants import VARSITY_REG_DIR
from utils.safe_json import safe_json_dump

from .core import (
    api_auth_required, api_perm_required, app, DATA_DIR, JOB_PROGRESS_FILE, load_json_file,
    MEMBERS_CACHE_FILE, safe_queue_append, save_json_file, transform_attachments_to_urls,
)
from .bot_control import TEAM_ROLE_SETTINGS_FILE
from .ggleap import load_ggleap_groupsync_settings, _run_ggleap_groupsync_job


# ============ Roster Management API ============

ROSTERS_FILE = os.path.join(DATA_DIR, "rosters.json")
TEAMS_FILE = os.path.join(DATA_DIR, "teams.json")

# PII fields that must be encrypted at rest in rosters.json
PLAYER_PII_FIELDS = [
    'purdue_email', 'personal_email', 'puid', 'phone', 'hometown',
    'year_in_school', 'gpa', 'major', 'jersey_details', 'additional_notes',
    'schedule_images', 'expected_graduation'
]

ROSTER_ENCRYPT_KEY_FILE = os.path.join(DATA_DIR, ".roster_encrypt_key")
_roster_fernet = None

def get_roster_fernet():
    """Load or generate the Fernet encryption key for roster PII."""
    global _roster_fernet
    if _roster_fernet is not None:
        return _roster_fernet
    if not os.path.exists(ROSTER_ENCRYPT_KEY_FILE):
        key = Fernet.generate_key()
        os.makedirs(os.path.dirname(ROSTER_ENCRYPT_KEY_FILE), exist_ok=True)
        with open(ROSTER_ENCRYPT_KEY_FILE, 'wb') as f:
            f.write(key)
    else:
        with open(ROSTER_ENCRYPT_KEY_FILE, 'rb') as f:
            key = f.read().strip()
    _roster_fernet = Fernet(key)
    return _roster_fernet

def encrypt_player_pii(pii_dict):
    """Encrypt a dict of PII fields to a Fernet token string."""
    f = get_roster_fernet()
    return f.encrypt(json.dumps(pii_dict, ensure_ascii=False).encode()).decode()

def decrypt_player_pii(token):
    """Decrypt a Fernet token string back to a PII fields dict."""
    try:
        f = get_roster_fernet()
        return json.loads(f.decrypt(token.encode()))
    except Exception:
        return {}

def load_rosters():
    data = load_json_file(ROSTERS_FILE, {"players": []})
    for player in data.get("players", []):
        if "encrypted_pii" in player:
            pii = decrypt_player_pii(player.pop("encrypted_pii"))
            player.update(pii)
    return data

def save_rosters(data):
    export = copy.deepcopy(data)
    for player in export.get("players", []):
        pii = {}
        for field in PLAYER_PII_FIELDS:
            if field in player:
                pii[field] = player.pop(field)
        if pii:
            player["encrypted_pii"] = encrypt_player_pii(pii)
    save_json_file(ROSTERS_FILE, export)

def migrate_rosters_pii():
    """One-time migration: encrypt any existing plaintext PII in rosters.json."""
    try:
        raw = load_json_file(ROSTERS_FILE, {"players": []})
        needs_migration = any(
            any(f in p for f in PLAYER_PII_FIELDS)
            for p in raw.get("players", [])
        )
        if needs_migration:
            # load_rosters() decrypts existing encrypted_pii, save_rosters() re-encrypts everything
            save_rosters(load_rosters())
            print("[Roster] PII migration complete — plaintext fields encrypted.")
    except Exception as e:
        print(f"[Roster] PII migration error: {e}")

def load_teams():
    return load_json_file(TEAMS_FILE, {"teams": []})

def save_teams(data):
    save_json_file(TEAMS_FILE, data)

# Audit Log Configuration
AUDIT_LOG_FILE = os.path.join(DATA_DIR, "roster_audit_log.json")

def add_audit_log(action_type, target_id, details, user_name=None):
    """Add an entry to the roster audit log"""
    audit_log = load_json_file(AUDIT_LOG_FILE, {"logs": []})
    
    entry = {
        "id": f"log_{datetime.now().strftime('%Y%m%d%H%M%S')}_{len(audit_log.get('logs', []))}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action_type,
        "target_id": str(target_id) if target_id else None,
        "details": details,
        "performed_by": user_name or session.get('user_name', 'Dashboard Admin')
    }
    
    logs = audit_log.get("logs", [])
    logs.insert(0, entry)  # Add to beginning
    
    # Keep only last 500 entries
    audit_log["logs"] = logs[:500]
    save_json_file(AUDIT_LOG_FILE, audit_log)
    
    return entry

@app.route('/api/rosters')
@api_auth_required
@api_perm_required('page.rosters')
def api_rosters():
    """Get all roster data including players, teams, and pending registrations"""
    rosters = load_rosters()
    teams = load_teams()
    
    # Load pending varsity registrations
    pending = []
    if os.path.exists(VARSITY_REG_DIR):
        for fname in os.listdir(VARSITY_REG_DIR):
            if fname.endswith("_varsity.json"):
                discord_id = fname.split("_")[0]
                filepath = os.path.join(VARSITY_REG_DIR, fname)
                try:
                    records = load_json_file(filepath, [])
                    for record in reversed(records):
                        if record.get("status", "").lower() == "pending":
                            record["discord_id"] = discord_id
                            # Transform attachments to proper URLs
                            if record.get('data'):
                                record['data']['attachments'] = transform_attachments_to_urls(record.get('data', {}))
                            pending.append(record)
                            break
                except:
                    pass
    
    # Enrich player data with Discord info from members cache
    members_cache = load_json_file(MEMBERS_CACHE_FILE, [])
    # Handle both list format and dict format
    if isinstance(members_cache, dict):
        members_list = members_cache.get("members", [])
    else:
        members_list = members_cache
    members_map = {str(m.get("id")): m for m in members_list}
    
    for player in rosters.get("players", []):
        member = members_map.get(str(player.get("discord_id")))
        if member:
            player["discord_username"] = member.get("username") or member.get("name")
            player["avatar"] = member.get("avatar")
    
    # Also enrich pending registrations with Discord info
    for reg in pending:
        member = members_map.get(str(reg.get("discord_id")))
        if member:
            reg["discord_username"] = member.get("username") or member.get("name")
            reg["avatar"] = member.get("avatar")
    
    players_out = rosters.get("players", [])
    teams_out = teams.get("teams", [])
    
    return jsonify({
        "players": players_out,
        "teams": teams_out,
        "pending": pending
    })

@app.route('/api/rosters/arena-suspensions')
@api_auth_required
@api_perm_required('page.rosters')
def api_rosters_arena_suspensions():
    """Read-only: roster players whose arena access is suspended right now (matched by their emails).
    The reason is only included for admins, like on the Students page."""
    try:
        import arena_db
        from .core import _is_full_access_user
        active = arena_db.suspended_hashes()
        if not active:
            return jsonify({"players": {}})
        show_reason = _is_full_access_user()
        out = {}
        for p in load_rosters().get("players", []):
            for em in (p.get("purdue_email"), p.get("personal_email")):
                if not em or arena_db._email_hash(em) not in active:
                    continue
                s = arena_db.suspension_active(em) or {}
                out[str(p.get("discord_id"))] = {
                    "since": s.get("suspended_at") or "",
                    "by": s.get("suspended_by") or "",
                    "reason": (s.get("reason") or "") if show_reason else "",
                }
                break
        return jsonify({"players": out})
    except Exception as e:
        print(f"[Roster] arena suspension lookup failed: {e}")
        return jsonify({"players": {}})

@app.route('/api/rosters/player', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.manage_players')
def api_add_player():
    """Add a new player to the roster"""
    data = request.json
    discord_id = data.get("discord_id")
    
    if not discord_id:
        return jsonify({"error": "Discord ID is required"}), 400
    
    rosters = load_rosters()
    players = rosters.get("players", [])
    
    # Check if player already exists
    existing = next((p for p in players if str(p.get("discord_id")) == str(discord_id)), None)
    is_update = existing is not None
    
    if existing:
        # Update existing player
        if data.get("status") and data.get("status") != existing.get("status", "active"):
            existing["status_updated_at"] = datetime.now(timezone.utc).isoformat()
        existing.update({
            "full_name": data.get("full_name", existing.get("full_name")),
            "player_type": data.get("player_type", existing.get("player_type")),
            "game": data.get("game", existing.get("game")),
            "ign": data.get("ign", existing.get("ign")),
            "rank": data.get("rank", existing.get("rank")),
            "tracker": data.get("tracker", existing.get("tracker")),
            "is_captain": data.get("is_captain", existing.get("is_captain", False)),
            "team_id": data.get("team_id", existing.get("team_id")),
            "purdue_email": data.get("purdue_email", existing.get("purdue_email")),
            "personal_email": data.get("personal_email", existing.get("personal_email")),
            "status": data.get("status", existing.get("status", "active")),
            "role": data.get("role", existing.get("role")),
            "secondary_role": data.get("secondary_role", existing.get("secondary_role")),
            "coach_title": data.get("coach_title", existing.get("coach_title")),
            "phone": data.get("phone", existing.get("phone")),
            "notes": data.get("notes", existing.get("notes")),
            "updated_at": datetime.now(timezone.utc).isoformat()
        })
    else:
        # Add new player
        players.append({
            "discord_id": str(discord_id),
            "full_name": data.get("full_name"),
            "player_type": data.get("player_type", "varsity"),
            "game": data.get("game"),
            "ign": data.get("ign"),
            "rank": data.get("rank"),
            "tracker": data.get("tracker"),
            "is_captain": data.get("is_captain", False),
            "team_id": data.get("team_id"),
            "purdue_email": data.get("purdue_email"),
            "personal_email": data.get("personal_email"),
            "status": data.get("status", "active"),
            "role": data.get("role"),
            "secondary_role": data.get("secondary_role"),
            "coach_title": data.get("coach_title"),
            "phone": data.get("phone"),
            "notes": data.get("notes"),
            "stats": {
                "matches_played": 0,
                "wins": 0,
                "losses": 0,
                "mvp_count": 0
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat()
        })
    
    rosters["players"] = players
    save_rosters(rosters)
    
    # Audit log
    player_name = data.get("full_name") or discord_id
    if is_update:
        add_audit_log("player_updated", discord_id, f"Updated player: {player_name}")
    else:
        add_audit_log("player_added", discord_id, f"Added player: {player_name}")
    
    return jsonify({"success": True, "message": "Player added/updated"})

@app.route('/api/rosters/player', methods=['DELETE'])
@api_auth_required
@api_perm_required('rosters.manage_players')
def api_remove_player():
    """Remove a player from the roster"""
    data = request.json
    discord_id = data.get("discord_id")
    
    if not discord_id:
        return jsonify({"error": "Discord ID is required"}), 400
    
    rosters = load_rosters()
    players = rosters.get("players", [])
    
    # Get player name for audit log
    removed_player = next((p for p in players if str(p.get("discord_id")) == str(discord_id)), None)
    player_name = removed_player.get("full_name") if removed_player else discord_id
    
    rosters["players"] = [p for p in players if str(p.get("discord_id")) != str(discord_id)]
    save_rosters(rosters)
    
    add_audit_log("player_removed", discord_id, f"Removed player: {player_name}")
    
    return jsonify({"success": True, "message": "Player removed"})

@app.route('/api/rosters/team', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.manage_teams')
def api_create_team():
    """Create a new team"""
    data = request.json
    
    if not data.get("name"):
        return jsonify({"error": "Team name is required"}), 400
    
    teams_data = load_teams()
    teams = teams_data.get("teams", [])
    
    # Generate ID
    team_id = f"team_{len(teams) + 1}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    teams.append({
        "id": team_id,
        "name": data.get("name"),
        "game": data.get("game"),
        "type": data.get("type", "varsity"),
        "color": data.get("color", "#d4af37"),
        "description": data.get("description"),
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    
    teams_data["teams"] = teams
    save_teams(teams_data)
    
    add_audit_log("team_created", team_id, f"Created team: {data.get('name')}")
    
    return jsonify({"success": True, "message": "Team created", "team_id": team_id})

@app.route('/api/rosters/team/update', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.manage_teams')
def api_update_team():
    """Update an existing team"""
    data = request.json
    team_id = data.get("team_id")
    
    if not team_id:
        return jsonify({"error": "Team ID is required"}), 400
    
    teams_data = load_teams()
    teams = teams_data.get("teams", [])
    
    team_found = False
    team_name = team_id
    for team in teams:
        if team.get("id") == team_id:
            team_name = team.get("name", team_id)
            if data.get("name"):
                team["name"] = data.get("name")
                team_name = data.get("name")
            if data.get("game"):
                team["game"] = data.get("game")
            if data.get("type"):
                team["type"] = data.get("type")
            if data.get("color"):
                team["color"] = data.get("color")
            if data.get("description") is not None:
                team["description"] = data.get("description")
            team["updated_at"] = datetime.now(timezone.utc).isoformat()
            team_found = True
            break
    
    if not team_found:
        return jsonify({"error": "Team not found"}), 404
    
    teams_data["teams"] = teams
    save_teams(teams_data)
    
    add_audit_log("team_updated", team_id, f"Updated team: {team_name}")
    
    return jsonify({"success": True, "message": "Team updated"})

@app.route('/api/rosters/teams/reorder', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.manage_teams')
def api_reorder_teams():
    """Reorder teams based on drag-and-drop"""
    data = request.json
    team_order = data.get("team_order", [])
    
    if not team_order:
        return jsonify({"error": "Team order is required"}), 400
    
    teams_data = load_teams()
    teams = teams_data.get("teams", [])
    
    # Create a map of teams by ID
    teams_map = {t.get("id"): t for t in teams}
    
    # Reorder teams based on the provided order
    reordered_teams = []
    for team_id in team_order:
        if team_id in teams_map:
            reordered_teams.append(teams_map[team_id])
    
    # Add any teams that weren't in the order list (just in case)
    for team in teams:
        if team not in reordered_teams:
            reordered_teams.append(team)
    
    teams_data["teams"] = reordered_teams
    save_teams(teams_data)
    
    add_audit_log("teams_reordered", None, f"Reordered {len(reordered_teams)} teams")
    
    return jsonify({"success": True, "message": "Team order saved"})

@app.route('/api/rosters/team', methods=['DELETE'])
@api_auth_required
@api_perm_required('rosters.manage_teams')
def api_delete_team():
    """Delete a team"""
    data = request.json
    team_id = data.get("team_id")
    
    if not team_id:
        return jsonify({"error": "Team ID is required"}), 400
    
    teams_data = load_teams()
    teams = teams_data.get("teams", [])
    
    # Get team name for audit log
    deleted_team = next((t for t in teams if t.get("id") == team_id), None)
    team_name = deleted_team.get("name") if deleted_team else team_id
    
    teams_data["teams"] = [t for t in teams if t.get("id") != team_id]
    save_teams(teams_data)
    
    # Remove team_id from all players
    rosters = load_rosters()
    for player in rosters.get("players", []):
        if player.get("team_id") == team_id:
            player["team_id"] = None
    save_rosters(rosters)
    
    add_audit_log("team_deleted", team_id, f"Deleted team: {team_name}")
    
    return jsonify({"success": True, "message": "Team deleted"})

@app.route('/api/rosters/send-registration', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.registrations')
def api_send_varsity_registration():
    """Send varsity registration to a Discord user"""
    data = request.json
    user_id = data.get("user_id")
    player_type = data.get("player_type", "varsity")
    note = data.get("note", "")
    
    if not user_id:
        return jsonify({"error": "User ID is required"}), 400
    
    # Generate a unique job ID for tracking
    import uuid
    job_id = f"reg_{user_id}_{uuid.uuid4().hex[:8]}"
    
    # Queue notification to bot to send registration (thread-safe)
    queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
    safe_queue_append(queue_file, {
        "type": "send_varsity_registration",
        "user_id": user_id,
        "player_type": player_type,
        "job_id": job_id,
        "note": note,
        "status": "pending",
        "dm_status": "pending",
        "timestamp": datetime.now(timezone.utc).isoformat()
    })
    
    return jsonify({
        "success": True, 
        "message": "Registration queued",
        "job_id": job_id
    })

@app.route('/api/rosters/registration-status/<job_id>', methods=['GET'])
@api_auth_required
def api_check_registration_status(job_id):
    """Check the status of a registration DM"""
    queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
    queue = load_json_file(queue_file, [])
    
    # Find the notification with this job_id
    for notif in queue:
        if notif.get("job_id") == job_id:
            return jsonify({
                "success": True,
                "status": notif.get("status", "pending"),
                "dm_status": notif.get("dm_status", "pending"),
                "dm_error": notif.get("dm_error"),
                "dm_username": notif.get("dm_username"),
                "dm_team": notif.get("dm_team"),
                "timestamp": notif.get("timestamp")
            })
    
    # Job not found - could mean it was cleaned up after being processed
    return jsonify({
        "success": True,
        "status": "not_found",
        "dm_status": "unknown",
        "dm_error": None
    })

@app.route('/api/rosters/approve', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.registrations')
def api_approve_registration():
    """Approve a pending varsity registration"""
    from .site_hooks import add_live_notification
    data = request.json
    discord_id = data.get("discord_id")
    
    if not discord_id:
        return jsonify({"error": "Discord ID is required"}), 400
    
    # Update registration status
    record_path = os.path.join(VARSITY_REG_DIR, f"{discord_id}_varsity.json")
    if not os.path.exists(record_path):
        return jsonify({"error": "Registration not found"}), 404
    
    try:
        records = load_json_file(record_path, [])
        
        # Find and update the pending registration
        player_data = None
        for record in reversed(records):
            if record.get("status", "").lower() == "pending":
                record["status"] = "Approved"
                record["moderated_at"] = datetime.now(timezone.utc).isoformat()
                record["moderated_by"] = {"name": "Dashboard Admin"}
                player_data = record.get("data", {})
                break
        
        safe_json_dump(records, record_path, indent=2)
        
        # Add to roster
        if player_data:
            rosters = load_rosters()
            players = rosters.get("players", [])
            
            # Check if player already exists (use user_id from URL parameter)
            existing = next((p for p in players if str(p.get("discord_id")) == str(discord_id)), None)
            if not existing:
                players.append({
                    "discord_id": str(discord_id),
                    "full_name": player_data.get("Full Name"),
                    "player_type": player_data.get("player_type", "varsity"),
                    "game": player_data.get("Primary Game Title"),
                    "ign": player_data.get("IGN"),
                    "rank": player_data.get("Current Rank in Game"),
                    "role": player_data.get("Primary Role"),
                    "tracker": player_data.get("Tracker Link"),
                    "purdue_email": player_data.get("Purdue Email"),
                    "personal_email": player_data.get("Personal Email"),
                    "coach_title": player_data.get("Coach Title") or ("Head Coach" if player_data.get("player_type") == "coach" else None),
                    "is_captain": False,
                    "team_id": None,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat()
                })
                rosters["players"] = players
                save_rosters(rosters)
        
        # Queue notification to bot to DM user and assign role (thread-safe)
        queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
        safe_queue_append(queue_file, {
            "type": "varsity_approved",
            "user_id": discord_id,
            "player_type": player_data.get("player_type", "varsity") if player_data else "varsity",
            "assign_role": True,
            "status": "pending",
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        
        # Add live notification
        player_name = player_data.get("Full Name", f"User {discord_id}") if player_data else f"User {discord_id}"
        add_live_notification(
            "registration",
            "Registration Approved",
            f"{player_name} has been approved for {player_data.get('player_type', 'varsity').upper() if player_data else 'Varsity'}",
            link='/rosters',
            target_id=discord_id
        )
        
        return jsonify({"success": True, "message": "Registration approved"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/rosters/deny', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.registrations')
def api_deny_registration():
    """Deny a pending varsity registration"""
    data = request.json
    discord_id = data.get("discord_id")
    reason = data.get("reason", "No reason provided")
    
    if not discord_id:
        return jsonify({"error": "Discord ID is required"}), 400
    
    # Update registration status
    record_path = os.path.join(VARSITY_REG_DIR, f"{discord_id}_varsity.json")
    if not os.path.exists(record_path):
        return jsonify({"error": "Registration not found"}), 404
    
    try:
        records = load_json_file(record_path, [])
        
        for record in reversed(records):
            if record.get("status", "").lower() == "pending":
                record["status"] = "Denied"
                record["moderated_at"] = datetime.now(timezone.utc).isoformat()
                record["moderated_by"] = {"name": "Dashboard Admin"}
                record["moderation_note"] = reason
                break
        
        safe_json_dump(records, record_path, indent=2)
        
        # Queue notification to bot (thread-safe)
        queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
        safe_queue_append(queue_file, {
            "type": "varsity_denied",
            "user_id": discord_id,
            "reason": reason,
            "status": "pending",
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        
        return jsonify({"success": True, "message": "Registration denied"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/rosters/captain', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.manage_players')
def api_set_captain():
    """Set or remove captain status for a player"""
    data = request.json
    discord_id = data.get("discord_id")
    is_captain = data.get("is_captain", False)
    
    if not discord_id:
        return jsonify({"error": "Discord ID is required"}), 400
    
    rosters = load_rosters()
    for player in rosters.get("players", []):
        if str(player.get("discord_id")) == str(discord_id):
            player["is_captain"] = is_captain
            player["updated_at"] = datetime.now(timezone.utc).isoformat()
            break
    
    save_rosters(rosters)
    return jsonify({"success": True, "message": "Captain status updated"})

@app.route('/api/rosters/assign-team', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.manage_players')
def api_assign_team():
    """Assign a player to a team (supports multiple teams) and queue role sync"""
    from .site_hooks import add_live_notification
    data = request.json
    discord_id = data.get("discord_id")
    team_id = data.get("team_id")
    action = data.get("action", "add")  # 'add', 'remove', or 'set' (replace all)
    player_type = data.get("player_type", "varsity")
    
    if not discord_id:
        return jsonify({"error": "Discord ID is required"}), 400
    
    rosters = load_rosters()
    
    # Get team info FIRST (before modifying anything) - teams are stored separately
    teams_data = load_teams()
    team = next((t for t in teams_data.get("teams", []) if t.get("id") == team_id), None) if team_id else None
    team_name = team.get("name", "Unknown Team") if team else "Unknown Team"
    team_game = team.get("game", "") if team else ""
    team_type = team.get("type", "varsity") if team else player_type
    
    player_found = False
    
    for player in rosters.get("players", []):
        if str(player.get("discord_id")) == str(discord_id):
            # Migrate old team_id to team_ids if needed
            if "team_ids" not in player:
                old_team_id = player.get("team_id")
                player["team_ids"] = [old_team_id] if old_team_id else []
            
            if action == "add" and team_id:
                # Add to team (if not already on it)
                if team_id not in player["team_ids"]:
                    player["team_ids"].append(team_id)
            elif action == "remove" and team_id:
                # Remove from specific team
                if team_id in player["team_ids"]:
                    player["team_ids"].remove(team_id)
            elif action == "set":
                # Replace all teams with this one (or clear if team_id is None)
                player["team_ids"] = [team_id] if team_id else []
            
            # Keep team_id for backward compatibility (use first team)
            player["team_id"] = player["team_ids"][0] if player["team_ids"] else None
            # Coaches keep their own type — they don't inherit the team's varsity/jv tier
            is_coach = player.get("player_type") == "coach" or player_type == "coach"
            if is_coach:
                player["player_type"] = "coach"
            else:
                player["player_type"] = team_type if team else player_type
            # Update game from team so role sync works correctly
            if team_game:
                player["game"] = team_game
            player["updated_at"] = datetime.now(timezone.utc).isoformat()
            player_found = True
            break
    
    # If player doesn't exist in roster, add them
    if not player_found:
        new_player = {
            "discord_id": str(discord_id),
            "team_ids": [team_id] if team_id else [],
            "team_id": team_id,  # backward compatibility
            "player_type": "coach" if player_type == "coach" else (team_type if team else player_type),
            "is_captain": False,
            "added_at": datetime.now(timezone.utc).isoformat()
        }
        # Set game from team so role sync works
        if team_game:
            new_player["game"] = team_game
        rosters.setdefault("players", []).append(new_player)
    
    save_rosters(rosters)
    
    # Log the action
    action_text = "added to" if action == "add" else ("removed from" if action == "remove" else "assigned to")
    add_audit_log("team_assignment", discord_id, f"{action_text.capitalize()} team {team_id} ({team_name})" if team_id else "Removed from team")
    
    # Queue role sync for the bot to handle
    if team_id and action != "remove":
        queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
        safe_queue_append(queue_file, {
            "type": "sync_team_roles",
            "discord_id": discord_id,
            "team_id": team_id,
            "player_type": "coach" if player_type == "coach" else team_type,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        
        # Add live notification for team assignment
        add_live_notification(
            "team",
            "Player Added to Team",
            f"User {discord_id} {action_text} {team_name}",
            link='/rosters',
            target_id=discord_id
        )
    
    return jsonify({"success": True, "message": f"Player {action_text} {team_name}. Roles will be synced shortly."})

# ============ Captains Management API Endpoints (admin-only) ============

@app.route('/api/rosters/coaches', methods=['GET'])
@api_auth_required
@api_perm_required('rosters.manage')
def api_get_coaches():
    """Get all coach roster entries. Coaches are admin-managed only — marking a
    player as Coach just tags their roster record so Discord role sync applies
    the Coach role; there is no separate website login for them."""
    rosters = load_rosters()
    teams = load_teams()
    team_names = {t.get("id"): t.get("name") for t in teams.get("teams", [])}
    
    coach_players = [p for p in rosters.get("players", []) if (p.get("player_type") or "").lower() == "coach"]
    
    result = []
    for player in coach_players:
        discord_id = str(player.get("discord_id"))
        team_ids = player.get("team_ids") or ([player["team_id"]] if player.get("team_id") else [])
        result.append({
            "discord_id": discord_id,
            "full_name": player.get("full_name"),
            "coach_title": player.get("coach_title"),
            "player_team_ids": team_ids,
            "player_team_names": [team_names.get(tid, tid) for tid in team_ids],
        })
    
    return jsonify({"coaches": result})

@app.route('/api/rosters/captains', methods=['GET'])
@api_auth_required
@api_perm_required('rosters.manage')
def api_get_captains():
    """Get all players marked as captain. Captains are admin-managed only —
    marking a player as Captain just tags their roster record so Discord role
    sync applies the Captain role; there is no separate website login for them."""
    rosters = load_rosters()
    teams = load_teams()
    team_names = {t.get("id"): t.get("name") for t in teams.get("teams", [])}
    
    captain_players = [p for p in rosters.get("players", []) if p.get("is_captain")]
    
    result = []
    for player in captain_players:
        discord_id = str(player.get("discord_id"))
        team_ids = player.get("team_ids") or ([player["team_id"]] if player.get("team_id") else [])
        result.append({
            "discord_id": discord_id,
            "full_name": player.get("full_name"),
            "game": player.get("game"),
            "player_team_ids": team_ids,
            "player_team_names": [team_names.get(tid, tid) for tid in team_ids],
        })
    
    return jsonify({"captains": result})

# ============ Audit Log API Endpoints ============

@app.route('/api/rosters/audit-log')
@api_auth_required
def api_get_audit_log():
    """Get the roster audit log with optional filtering"""
    audit_log = load_json_file(AUDIT_LOG_FILE, {"logs": []})
    
    # Optional filters
    action_filter = request.args.get('action')
    target_filter = request.args.get('target')
    limit = int(request.args.get('limit', 100))
    
    logs = audit_log.get("logs", [])
    
    if action_filter:
        logs = [l for l in logs if l.get("action") == action_filter]
    if target_filter:
        logs = [l for l in logs if str(l.get("target_id")) == str(target_filter)]
    
    return jsonify({
        "logs": logs[:limit],
        "total": len(audit_log.get("logs", []))
    })

# ============ Player Status API Endpoints ============

@app.route('/api/rosters/player/status', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.manage_players')
def api_update_player_status():
    """Update player status (active/inactive/bench/injured)"""
    data = request.json
    discord_id = data.get("discord_id")
    status = data.get("status", "active")
    availability = data.get("availability")
    notes = data.get("notes")
    
    if not discord_id:
        return jsonify({"error": "Discord ID is required"}), 400
    
    valid_statuses = ["active", "inactive", "bench", "injured", "leave", "suspended", "tryout"]
    if status not in valid_statuses:
        return jsonify({"error": f"Invalid status. Must be one of: {', '.join(valid_statuses)}"}), 400
    
    rosters = load_rosters()
    player_found = False
    
    for player in rosters.get("players", []):
        if str(player.get("discord_id")) == str(discord_id):
            old_status = player.get("status", "active")
            player["status"] = status
            if availability is not None:
                player["availability"] = availability
            if notes is not None:
                player["status_notes"] = notes
            player["status_updated_at"] = datetime.now(timezone.utc).isoformat()
            player["updated_at"] = datetime.now(timezone.utc).isoformat()
            player_found = True
            
            # Log the change
            add_audit_log("status_change", discord_id, f"Status changed from {old_status} to {status}")
            break
    
    if not player_found:
        return jsonify({"error": "Player not found"}), 404
    
    save_rosters(rosters)
    return jsonify({"success": True, "message": "Player status updated"})

# ============ Bulk Actions API Endpoints ============

@app.route('/api/rosters/bulk/status', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.bulk_actions')
def api_bulk_update_status():
    """Bulk update status for multiple players"""
    data = request.json
    player_ids = data.get("player_ids", [])
    status = data.get("status")
    
    if not player_ids:
        return jsonify({"error": "No players selected"}), 400
    if not status:
        return jsonify({"error": "Status is required"}), 400
    
    rosters = load_rosters()
    updated_count = 0
    
    for player in rosters.get("players", []):
        if str(player.get("discord_id")) in [str(p) for p in player_ids]:
            player["status"] = status
            player["status_updated_at"] = datetime.now(timezone.utc).isoformat()
            player["updated_at"] = datetime.now(timezone.utc).isoformat()
            updated_count += 1
    
    save_rosters(rosters)
    add_audit_log("bulk_status_change", None, f"Changed status to {status} for {updated_count} players")
    
    return jsonify({"success": True, "message": f"Updated {updated_count} players", "count": updated_count})

@app.route('/api/rosters/bulk/type', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.bulk_actions')
def api_bulk_update_type():
    """Bulk update player type for multiple players"""
    data = request.json
    player_ids = data.get("player_ids", [])
    player_type = data.get("player_type")
    
    if not player_ids:
        return jsonify({"error": "No players selected"}), 400
    if not player_type:
        return jsonify({"error": "Player type is required"}), 400
    
    rosters = load_rosters()
    updated_count = 0
    
    for player in rosters.get("players", []):
        if str(player.get("discord_id")) in [str(p) for p in player_ids]:
            player["player_type"] = player_type
            player["updated_at"] = datetime.now(timezone.utc).isoformat()
            updated_count += 1
    
    save_rosters(rosters)
    add_audit_log("bulk_type_change", None, f"Changed type to {player_type} for {updated_count} players")
    
    return jsonify({"success": True, "message": f"Updated {updated_count} players", "count": updated_count})

@app.route('/api/rosters/bulk/team', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.bulk_actions')
def api_bulk_assign_team():
    """Bulk assign players to a team (supports multi-team)"""
    data = request.json
    player_ids = data.get("player_ids", [])
    team_id = data.get("team_id")  # Can be null to remove from team
    action = data.get("action", "add")  # 'add', 'remove', or 'set'
    
    if not player_ids:
        return jsonify({"error": "No players selected"}), 400
    
    rosters = load_rosters()
    updated_count = 0
    
    for player in rosters.get("players", []):
        if str(player.get("discord_id")) in [str(p) for p in player_ids]:
            # Migrate old team_id to team_ids if needed
            if "team_ids" not in player:
                old_team_id = player.get("team_id")
                player["team_ids"] = [old_team_id] if old_team_id else []
            
            if action == "add" and team_id:
                if team_id not in player["team_ids"]:
                    player["team_ids"].append(team_id)
            elif action == "remove" and team_id:
                if team_id in player["team_ids"]:
                    player["team_ids"].remove(team_id)
            elif action == "set":
                player["team_ids"] = [team_id] if team_id else []
            
            # Keep team_id for backward compatibility
            player["team_id"] = player["team_ids"][0] if player["team_ids"] else None
            player["updated_at"] = datetime.now(timezone.utc).isoformat()
            updated_count += 1
    
    save_rosters(rosters)
    
    teams_data = load_teams()
    team_name = "no team"
    if team_id:
        team = next((t for t in teams_data.get("teams", []) if t.get("id") == team_id), None)
        team_name = team.get("name", team_id) if team else team_id
    
    action_text = "added to" if action == "add" else ("removed from" if action == "remove" else "assigned to")
    add_audit_log("bulk_team_assignment", None, f"{action_text.capitalize()} {updated_count} players to {team_name}")
    
    return jsonify({"success": True, "message": f"Updated {updated_count} players", "count": updated_count})

@app.route('/api/rosters/bulk/delete', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.bulk_actions')
def api_bulk_delete_players():
    """Bulk delete multiple players from roster"""
    data = request.json
    player_ids = data.get("player_ids", [])
    
    if not player_ids:
        return jsonify({"error": "No players selected"}), 400
    
    rosters = load_rosters()
    original_count = len(rosters.get("players", []))
    rosters["players"] = [p for p in rosters.get("players", []) if str(p.get("discord_id")) not in [str(pid) for pid in player_ids]]
    deleted_count = original_count - len(rosters.get("players", []))
    
    save_rosters(rosters)
    add_audit_log("bulk_delete", None, f"Deleted {deleted_count} players from roster")
    
    return jsonify({"success": True, "message": f"Deleted {deleted_count} players", "count": deleted_count})

# ============ Match History & Player Stats API ============

MATCH_HISTORY_FILE = os.path.join(DATA_DIR, "match_history.json")

def load_match_history():
    return load_json_file(MATCH_HISTORY_FILE, {"matches": []})

def save_match_history(data):
    save_json_file(MATCH_HISTORY_FILE, data)

@app.route('/api/rosters/matches', methods=['GET'])
@api_auth_required
def api_get_matches():
    """Get match history with optional filtering"""
    team_id = request.args.get('team_id')
    player_id = request.args.get('player_id')
    game = request.args.get('game')
    limit = int(request.args.get('limit', 50))
    
    match_history = load_match_history()
    matches = match_history.get("matches", [])
    
    # Apply filters
    if team_id:
        matches = [m for m in matches if m.get("team_id") == team_id]
    if player_id:
        matches = [m for m in matches if player_id in [str(p.get("discord_id")) for p in m.get("players", [])]]
    if game:
        matches = [m for m in matches if m.get("game", "").lower() == game.lower()]
    
    # Sort by date descending
    matches.sort(key=lambda x: x.get("date", ""), reverse=True)
    
    return jsonify({
        "matches": matches[:limit],
        "total": len(matches)
    })

@app.route('/api/rosters/matches', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.manage_matches')
def api_log_match():
    """Log a new match result"""
    data = request.json
    
    if not data.get("team_id"):
        return jsonify({"error": "Team ID is required"}), 400
    if not data.get("result"):
        return jsonify({"error": "Match result is required"}), 400
    
    match_history = load_match_history()
    matches = match_history.get("matches", [])
    
    # Generate match ID
    match_id = f"match_{datetime.now().strftime('%Y%m%d%H%M%S')}_{len(matches)}"
    
    # Get team info
    teams_data = load_teams()
    team = next((t for t in teams_data.get("teams", []) if t.get("id") == data.get("team_id")), None)
    team_name = team.get("name") if team else "Unknown Team"
    game = data.get("game") or (team.get("game") if team else "")
    
    # Build match record
    match_record = {
        "id": match_id,
        "team_id": data.get("team_id"),
        "team_name": team_name,
        "game": game,
        "opponent": data.get("opponent", "Unknown"),
        "result": data.get("result"),  # win, loss, draw
        "score": data.get("score", ""),  # e.g., "3-2"
        "map": data.get("map", ""),
        "tournament": data.get("tournament", ""),
        "notes": data.get("notes", ""),
        "date": data.get("date") or datetime.now(timezone.utc).isoformat(),
        "players": data.get("players", []),  # List of player participation with stats
        "mvp_id": data.get("mvp_id"),
        "logged_by": session.get('user_name', 'Dashboard Admin'),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    matches.append(match_record)
    match_history["matches"] = matches
    save_match_history(match_history)
    
    # Update player stats
    rosters = load_rosters()
    players = rosters.get("players", [])
    
    for player_data in data.get("players", []):
        player_id = str(player_data.get("discord_id"))
        player = next((p for p in players if str(p.get("discord_id")) == player_id), None)
        
        if player:
            # Initialize stats if not present
            if "stats" not in player:
                player["stats"] = {
                    "matches_played": 0,
                    "wins": 0,
                    "losses": 0,
                    "draws": 0,
                    "mvp_count": 0
                }
            
            player["stats"]["matches_played"] = player["stats"].get("matches_played", 0) + 1
            
            if data.get("result") == "win":
                player["stats"]["wins"] = player["stats"].get("wins", 0) + 1
            elif data.get("result") == "loss":
                player["stats"]["losses"] = player["stats"].get("losses", 0) + 1
            else:
                player["stats"]["draws"] = player["stats"].get("draws", 0) + 1
            
            # Track MVP
            if str(data.get("mvp_id")) == player_id:
                player["stats"]["mvp_count"] = player["stats"].get("mvp_count", 0) + 1
            
            # Update game-specific stats if provided
            if player_data.get("kills") is not None:
                game_stats = player.get("game_stats", {})
                game_stats[game] = game_stats.get(game, {"kills": 0, "deaths": 0, "assists": 0})
                game_stats[game]["kills"] = game_stats[game].get("kills", 0) + int(player_data.get("kills", 0))
                game_stats[game]["deaths"] = game_stats[game].get("deaths", 0) + int(player_data.get("deaths", 0))
                game_stats[game]["assists"] = game_stats[game].get("assists", 0) + int(player_data.get("assists", 0))
                player["game_stats"] = game_stats
            
            player["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    save_rosters(rosters)
    add_audit_log("match_logged", match_id, f"Logged match: {team_name} vs {data.get('opponent')} - {data.get('result')}")
    
    return jsonify({"success": True, "message": "Match logged successfully", "match_id": match_id})

@app.route('/api/rosters/matches/<match_id>', methods=['DELETE'])
@api_auth_required
@api_perm_required('rosters.manage_matches')
def api_delete_match(match_id):
    """Delete a match from history"""
    match_history = load_match_history()
    matches = match_history.get("matches", [])
    
    match = next((m for m in matches if m.get("id") == match_id), None)
    if not match:
        return jsonify({"error": "Match not found"}), 404
    
    match_history["matches"] = [m for m in matches if m.get("id") != match_id]
    save_match_history(match_history)
    
    add_audit_log("match_deleted", match_id, f"Deleted match: {match.get('team_name')} vs {match.get('opponent')}")
    
    return jsonify({"success": True, "message": "Match deleted"})

@app.route('/api/rosters/player/<player_id>/stats')
@api_auth_required
def api_get_player_stats(player_id):
    """Get detailed stats for a specific player"""
    rosters = load_rosters()
    player = next((p for p in rosters.get("players", []) if str(p.get("discord_id")) == str(player_id)), None)
    
    if not player:
        return jsonify({"error": "Player not found"}), 404
    
    # Get match history for this player
    match_history = load_match_history()
    player_matches = [
        m for m in match_history.get("matches", [])
        if str(player_id) in [str(p.get("discord_id")) for p in m.get("players", [])]
    ]
    
    # Calculate additional stats
    stats = player.get("stats", {})
    total_matches = stats.get("matches_played", 0)
    wins = stats.get("wins", 0)
    
    win_rate = (wins / total_matches * 100) if total_matches > 0 else 0
    
    # Get recent form (last 5 matches)
    recent_matches = sorted(player_matches, key=lambda x: x.get("date", ""), reverse=True)[:5]
    recent_form = [m.get("result", "")[0].upper() if m.get("result") else "?" for m in recent_matches]
    
    # Get game-specific stats
    game_stats = player.get("game_stats", {})
    
    return jsonify({
        "player": player,
        "stats": {
            **stats,
            "win_rate": round(win_rate, 1),
            "recent_form": recent_form
        },
        "game_stats": game_stats,
        "recent_matches": recent_matches[:10],
        "total_matches_logged": len(player_matches)
    })

@app.route('/api/rosters/leaderboard')
@api_auth_required
def api_get_leaderboard():
    """Get player leaderboard based on various stats"""
    sort_by = request.args.get('sort', 'wins')  # wins, matches_played, win_rate, mvp_count
    game = request.args.get('game')
    team_id = request.args.get('team_id')
    limit = int(request.args.get('limit', 20))
    
    rosters = load_rosters()
    players = rosters.get("players", [])
    
    # Filter
    if game:
        players = [p for p in players if p.get("game", "").lower() == game.lower()]
    if team_id:
        players = [p for p in players if p.get("team_id") == team_id]
    
    # Calculate win rate for sorting
    for player in players:
        stats = player.get("stats", {})
        total = stats.get("matches_played", 0)
        wins = stats.get("wins", 0)
        player["_win_rate"] = (wins / total * 100) if total > 0 else 0
    
    # Sort
    sort_key_map = {
        "wins": lambda p: p.get("stats", {}).get("wins", 0),
        "matches_played": lambda p: p.get("stats", {}).get("matches_played", 0),
        "win_rate": lambda p: p.get("_win_rate", 0),
        "mvp_count": lambda p: p.get("stats", {}).get("mvp_count", 0)
    }
    
    sort_key = sort_key_map.get(sort_by, sort_key_map["wins"])
    players.sort(key=sort_key, reverse=True)
    
    # Clean up temp field
    for player in players:
        player.pop("_win_rate", None)
    
    return jsonify({
        "leaderboard": players[:limit],
        "sort_by": sort_by
    })

# ============ Sync Roles API ============

# ============ Job Progress Tracking API ============

@app.route('/api/jobs/progress/<job_id>')
@api_auth_required
def api_job_progress(job_id):
    """Get the current progress of a background job"""
    progress_data = load_json_file(JOB_PROGRESS_FILE, {})
    job = progress_data.get(job_id)
    
    if not job:
        return jsonify({"error": "Job not found", "status": "not_found"}), 404
    
    return jsonify(job)

@app.route('/api/jobs/progress')
@api_auth_required
def api_all_jobs_progress():
    """Get progress for all active jobs"""
    progress_data = load_json_file(JOB_PROGRESS_FILE, {})
    
    # Filter to only active/recent jobs (last 5 minutes)
    now = datetime.now(timezone.utc)
    active_jobs = {}
    for job_id, job in progress_data.items():
        try:
            job_time = datetime.fromisoformat(job.get('updated_at', job.get('started_at', '')).replace('Z', '+00:00'))
            if (now - job_time).total_seconds() < 300:  # 5 minutes
                active_jobs[job_id] = job
        except:
            pass
    
    return jsonify(active_jobs)

@app.route('/api/jobs/cleanup', methods=['POST'])
@api_auth_required
def api_cleanup_jobs():
    """Clean up old completed jobs"""
    progress_data = load_json_file(JOB_PROGRESS_FILE, {})
    now = datetime.now(timezone.utc)
    
    # Remove jobs older than 10 minutes that are completed
    cleaned = 0
    for job_id in list(progress_data.keys()):
        job = progress_data[job_id]
        try:
            job_time = datetime.fromisoformat(job.get('updated_at', job.get('started_at', '')).replace('Z', '+00:00'))
            is_old = (now - job_time).total_seconds() > 600  # 10 minutes
            is_done = job.get('status') in ('completed', 'failed')
            if is_old and is_done:
                del progress_data[job_id]
                cleaned += 1
        except:
            pass
    
    if cleaned > 0:
        save_json_file(JOB_PROGRESS_FILE, progress_data)
    
    return jsonify({"cleaned": cleaned})

@app.route('/api/rosters/sync-roles/preview', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.sync_roles')
def api_sync_roles_preview():
    """Preview role sync changes without executing them"""
    data = request.json
    game_filter = data.get('game', 'all')
    type_filter = data.get('type', 'all')  # varsity, jv, or all
    
    # Load rosters, teams, and role settings
    rosters = load_rosters()
    teams_data = load_teams()
    teams = teams_data.get("teams", [])
    teams_by_id = {t.get("id"): t for t in teams}
    
    role_settings = load_json_file(TEAM_ROLE_SETTINGS_FILE, {
        "mapping": {},
        "varsity_role_id": None,
        "coach_role_id": None
    })
    
    players = rosters.get("players", [])
    role_mapping = role_settings.get("mapping", {})
    general_varsity_role = role_settings.get("varsity_role_id")  # This is now the general roster role for ALL players
    coach_role_id = role_settings.get("coach_role_id")
    
    to_add = []
    to_remove = []
    
    # Build expected role assignments from roster
    expected_roles = {}  # user_id -> set of role_ids
    
    for player in players:
        user_id = str(player.get("discord_id"))
        if not user_id:
            continue
        
        is_coach = (player.get("player_type") or "").lower() == "coach"
        
        # A player can be on multiple teams — sync roles for every team they're on,
        # not just the first (team_id is kept only for backward compatibility).
        player_team_ids = player.get("team_ids") or ([player["team_id"]] if player.get("team_id") else [])
        if not player_team_ids:
            continue
        
        for team_id in player_team_ids:
            team = teams_by_id.get(team_id)
            if not team:
                continue
            
            # Use team's game and type (coaches keep their own type — they don't
            # inherit the team's varsity/jv competitive tier)
            game = team.get("game", "")
            player_type = "coach" if is_coach else team.get("type", player.get("player_type", "")).lower()
            username = player.get("discord_name", player.get("name", user_id))
            team_name = team.get("name", "Unknown Team")
            
            # Apply filters based on team's game and type
            if game_filter != 'all' and game.lower() != game_filter.lower():
                continue
            if type_filter != 'all' and player_type != type_filter.lower():
                continue
            
            if user_id not in expected_roles:
                expected_roles[user_id] = {"roles": set(), "username": username}
            
            if is_coach:
                if coach_role_id:
                    expected_roles[user_id]["roles"].add(coach_role_id)
                    to_add.append({
                        "user_id": user_id,
                        "username": username,
                        "role_id": coach_role_id,
                        "role_name": f"{game} Coach" if game else "Coach",
                        "game": game,
                        "team_name": team_name,
                        "type": "Coach"
                    })
            else:
                # Case-insensitive lookup for game roles
                game_roles = {}
                for mapping_game, roles in role_mapping.items():
                    if mapping_game.lower() == game.lower():
                        game_roles = roles
                        break
                
                if player_type == "varsity" and game_roles.get("varsity"):
                    expected_roles[user_id]["roles"].add(game_roles["varsity"])
                    to_add.append({
                        "user_id": user_id,
                        "username": username,
                        "role_id": game_roles["varsity"],
                        "role_name": f"{game} Varsity",
                        "game": game,
                        "team_name": team_name,
                        "type": "Varsity"
                    })
                elif player_type == "jv" and game_roles.get("jv"):
                    expected_roles[user_id]["roles"].add(game_roles["jv"])
                    to_add.append({
                        "user_id": user_id,
                        "username": username,
                        "role_id": game_roles["jv"],
                        "role_name": f"{game} JV",
                        "game": game,
                        "team_name": team_name,
                        "type": "JV"
                    })
            
            # ALL roster players (including coaches) get the general roster role
            if general_varsity_role:
                expected_roles[user_id]["roles"].add(general_varsity_role)
                to_add.append({
                    "user_id": user_id,
                    "username": username,
                    "role_id": general_varsity_role,
                    "role_name": "Esports Team",
                    "game": game,
                    "team_name": team_name,
                    "type": "Roster (General)"
                })
    
    # Note: The actual check for which users have roles and which don't 
    # would require Discord API access. For now, we show what WOULD be synced.
    # The bot will handle the actual Discord role checks during execution.
    
    return jsonify({
        "success": True,
        "to_add": to_add,
        "to_remove": [],  # Bot will determine this based on current Discord roles
        "message": "Preview generated. Execute sync to apply changes via Discord bot."
    })

@app.route('/api/rosters/sync-roles/execute', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.sync_roles')
def api_sync_roles_execute():
    """Queue a role sync command for the Discord bot to execute"""
    import uuid
    
    data = request.json
    game_filter = data.get('game', 'all')
    type_filter = data.get('type', 'all')
    allow_removal = data.get('allow_removal', False)  # Must explicitly opt-in to role removal
    
    # Generate unique job ID
    job_id = f"sync_{uuid.uuid4().hex[:12]}"
    
    # Load rosters and teams for processing
    rosters = load_rosters()
    teams_data = load_teams()
    teams = teams_data.get("teams", [])
    
    # Build team lookup by ID
    teams_by_id = {t.get("id"): t for t in teams}
    
    role_settings = load_json_file(TEAM_ROLE_SETTINGS_FILE, {
        "mapping": {},
        "varsity_role_id": None,
        "captain_role_id": None,
        "coach_role_id": None
    })
    
    players = rosters.get("players", [])
    role_mapping = role_settings.get("mapping", {})
    general_varsity_role = role_settings.get("varsity_role_id")  # This is now the general roster role for ALL players
    captain_role_id = role_settings.get("captain_role_id")  # Role for team captains
    coach_role_id = role_settings.get("coach_role_id")  # Role for coaches
    
    # Build sync data with job_id for progress tracking
    sync_data = {
        "type": "bulk_sync_team_roles",
        "job_id": job_id,  # For progress tracking
        "status": "pending",  # CRITICAL: Must be 'pending' for bot to process
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "game_filter": game_filter,
        "type_filter": type_filter,
        "players": [],
        "role_mapping": role_mapping,
        "general_varsity_role": general_varsity_role,  # This is now the general roster role for ALL players
        "captain_role_id": captain_role_id,  # Role for team captains
        "coach_role_id": coach_role_id,  # Role for coaches
        "allow_removal": allow_removal  # Only remove roles if explicitly confirmed by user
    }
    
    for player in players:
        user_id = str(player.get("discord_id"))
        if not user_id:
            continue
        
        is_coach = (player.get("player_type") or "").lower() == "coach"
        
        # A player can be on multiple teams — collect roles for every team they're
        # on, not just the first (team_id is kept only for backward compatibility).
        player_team_ids = player.get("team_ids") or ([player["team_id"]] if player.get("team_id") else [])
        if not player_team_ids:
            print(f"[SYNC] Skipping player {user_id} - not assigned to any team")
            continue
        
        player_roles = set()
        matched_games = []
        matched_team_names = []
        matched_type = "coach" if is_coach else None
        
        for team_id in player_team_ids:
            team = teams_by_id.get(team_id)
            if not team:
                continue
            
            game = team.get("game", "") if team else player.get("game", "")
            player_type = "coach" if is_coach else (team.get("type", "") or player.get("player_type", "")).lower()
            
            # Apply filters based on team's game and type
            if game_filter != 'all' and game.lower() != game_filter.lower():
                continue
            if type_filter != 'all' and player_type != type_filter.lower():
                continue
            
            matched_games.append(game)
            matched_team_names.append(team.get("name", "Unknown"))
            if not is_coach:
                matched_type = player_type
            
            if is_coach:
                if coach_role_id:
                    player_roles.add(coach_role_id)
            else:
                # Case-insensitive lookup for game roles
                game_roles = {}
                for mapping_game, roles in role_mapping.items():
                    if mapping_game.lower() == game.lower():
                        game_roles = roles
                        break
                
                if player_type == "varsity" and game_roles.get("varsity"):
                    player_roles.add(game_roles["varsity"])
                elif player_type == "jv" and game_roles.get("jv"):
                    player_roles.add(game_roles["jv"])
            
            # ALL roster players (including coaches) get the general roster role
            if general_varsity_role:
                player_roles.add(general_varsity_role)
        
        if not matched_team_names:
            continue  # no team matched the game/type filters
        
        # Captains get the captain role
        is_captain = player.get("is_captain", False)
        if is_captain and captain_role_id:
            player_roles.add(captain_role_id)
        
        if player_roles:
            sync_data["players"].append({
                "user_id": user_id,
                "username": player.get("full_name") or player.get("discord_username") or "Unknown",
                "game": matched_games[0] if matched_games else "",
                "team_name": ", ".join(matched_team_names),
                "player_type": matched_type or (player.get("player_type") or "").lower(),
                "is_captain": is_captain,
                "expected_roles": list(player_roles)
            })
        else:
            print(f"[SYNC] Warning: Player {user_id} on team(s) {', '.join(matched_team_names)} has no matching role mapping")
    
    # Queue for bot to process (thread-safe)
    queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
    safe_queue_append(queue_file, sync_data)
    
    # Initialize job progress tracking (thread-safe via RLock)
    progress_data = load_json_file(JOB_PROGRESS_FILE, {})
    progress_data[job_id] = {
        "job_id": job_id,
        "type": "role_sync",
        "status": "queued",
        "game_filter": game_filter,
        "type_filter": type_filter,
        "total_players": len(sync_data["players"]),
        "total_operations": 0,  # Will be calculated by bot (adds + removes)
        "completed_operations": 0,
        "added_count": 0,
        "removed_count": 0,
        "skipped_count": 0,
        "errors": [],
        "current_step": "Waiting for bot to start processing...",
        "current_player": None,
        "rate_limit_cooldown": False,
        "rate_limit_wait_until": None,
        "queued_at": datetime.now(timezone.utc).isoformat(),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": None
    }
    save_json_file(JOB_PROGRESS_FILE, progress_data)
    
    # Log the action
    add_audit_log("role_sync_queued", None, f"Role sync queued for {len(sync_data['players'])} players (game: {game_filter}, type: {type_filter})")
    
    # Also sync GGLeap Varsity group membership, if that toggle is enabled — runs
    # independently of the Discord sync above (own job_id, own background thread,
    # rate-limited to GGLeap's 20 req/min so it never interferes with anything else).
    # This intentionally looks at EVERY current varsity player on the whole roster
    # (not just those matching this run's game/type filter) so an "allow removal"
    # pass never mistakes an unrelated game's varsity players for no-longer-rostered.
    gg_settings = load_ggleap_groupsync_settings()
    ggleap_sync_enabled = bool(data.get('ggleap_sync_enabled', gg_settings.get('enabled', False)))
    ggleap_allow_removal = bool(data.get('ggleap_allow_removal', False))

    ggleap_job_id = None
    ggleap_player_count = 0
    if ggleap_sync_enabled:
        def _player_is_esports_eligible(player):
            # Varsity AND JV players both get the Esports GGLeap group.
            if (player.get("player_type") or "").lower() == "coach":
                return False
            p_team_ids = player.get("team_ids") or ([player["team_id"]] if player.get("team_id") else [])
            for tid in p_team_ids:
                team = teams_by_id.get(tid)
                if not team:
                    continue
                if (team.get("type", "") or player.get("player_type", "")).lower() in ("varsity", "jv"):
                    return True
            return False

        varsity_players = []
        for player in players:
            user_id = str(player.get("discord_id"))
            if not user_id or not _player_is_esports_eligible(player):
                continue
            email = player.get("purdue_email") or ""
            if not email:
                continue
            varsity_players.append({
                "user_id": user_id,
                "username": player.get("full_name") or player.get("discord_username") or "Unknown",
                "email": email,
                "player_type": "esports",
            })

        ggleap_job_id = f"gg_sync_{uuid.uuid4().hex[:12]}"
        ggleap_player_count = len(varsity_players)
        progress_data = load_json_file(JOB_PROGRESS_FILE, {})
        progress_data[ggleap_job_id] = {
            "job_id": ggleap_job_id,
            "type": "ggleap_group_sync",
            "status": "queued",
            "total_players": ggleap_player_count,
            "completed_operations": 0,
            "moved_count": 0,
            "removed_count": 0,
            "not_found_count": 0,
            "not_found": [],
            "errors": [],
            "allow_removal": ggleap_allow_removal,
            "current_step": "Waiting to start (rate-limited to GGLeap's 20 requests/minute)...",
            "queued_at": datetime.now(timezone.utc).isoformat(),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
        }
        save_json_file(JOB_PROGRESS_FILE, progress_data)
        add_audit_log("ggleap_groupsync_queued", None, f"GGLeap Varsity group sync queued for {ggleap_player_count} player(s), removal={'on' if ggleap_allow_removal else 'off'}")
        threading.Thread(
            target=_run_ggleap_groupsync_job,
            args=(ggleap_job_id, varsity_players),
            kwargs={"allow_removal": ggleap_allow_removal},
            daemon=True
        ).start()
    
    return jsonify({
        "success": True,
        "job_id": job_id,
        "message": f"Role sync queued for {len(sync_data['players'])} players",
        "player_count": len(sync_data["players"]),
        "roles_added": len(sync_data["players"]),  # Estimated
        "roles_removed": 0,  # Bot will handle removal
        "ggleap_job_id": ggleap_job_id,
        "ggleap_player_count": ggleap_player_count,
        "ggleap_enabled": ggleap_sync_enabled,
        "ggleap_allow_removal": ggleap_allow_removal
    })

# ============ Team Announcements & Notifications API ============

ANNOUNCEMENTS_FILE = os.path.join(DATA_DIR, "team_announcements.json")
NOTIFICATION_SETTINGS_FILE = os.path.join(DATA_DIR, "notification_settings.json")

def load_announcements():
    return load_json_file(ANNOUNCEMENTS_FILE, {"announcements": []})

def save_announcements(data):
    save_json_file(ANNOUNCEMENTS_FILE, data)

def load_notification_settings():
    return load_json_file(NOTIFICATION_SETTINGS_FILE, {
        "discord_webhook_url": "",
        "roster_change_notifications": True,
        "match_notifications": True,
        "announcement_notifications": True
    })

def save_notification_settings(data):
    save_json_file(NOTIFICATION_SETTINGS_FILE, data)

@app.route('/api/rosters/announcements', methods=['GET'])
@api_auth_required
def api_get_announcements():
    """Get team announcements"""
    team_id = request.args.get('team_id')
    limit = int(request.args.get('limit', 20))
    
    announcements = load_announcements()
    items = announcements.get("announcements", [])
    
    if team_id:
        items = [a for a in items if a.get("team_id") == team_id or a.get("team_id") == "all"]
    
    # Sort by date descending
    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    
    return jsonify({
        "announcements": items[:limit],
        "total": len(items)
    })

@app.route('/api/rosters/announcements', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.announcements')
def api_create_announcement():
    """Create a team announcement and send notifications"""
    data = request.json
    
    if not data.get("title"):
        return jsonify({"error": "Title is required"}), 400
    if not data.get("message"):
        return jsonify({"error": "Message is required"}), 400

    announcements = load_announcements()
    items = announcements.get("announcements", [])
    
    announcement_id = f"ann_{datetime.now().strftime('%Y%m%d%H%M%S')}_{len(items)}"
    
    announcement = {
        "id": announcement_id,
        "title": data.get("title"),
        "message": data.get("message"),
        "team_id": data.get("team_id", "all"),
        "priority": data.get("priority", "normal"),
        "category": data.get("category", "general"),
        "image_url": data.get("image_url"),
        "link_text": data.get("link_text"),
        "link_url": data.get("link_url"),
        "created_by": session.get('user_name', 'Dashboard Admin'),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    items.append(announcement)
    announcements["announcements"] = items
    save_announcements(announcements)
    
    # Queue Discord notifications
    notification_settings = load_notification_settings()
    
    if notification_settings.get("announcement_notifications"):
        # Queue notification for Discord bot to send (thread-safe)
        queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
        
        # Use provided player_ids if available, otherwise calculate from team_id
        player_ids = data.get("player_ids")
        if not player_ids:
            rosters = load_rosters()
            players_to_notify = rosters.get("players", [])
            
            if data.get("team_id") and data.get("team_id") != "all":
                players_to_notify = [p for p in players_to_notify if p.get("team_id") == data.get("team_id")]
            
            player_ids = [p.get("discord_id") for p in players_to_notify]
        
        # Add to notification queue with status tracking and all options
        safe_queue_append(queue_file, {
            "type": "team_announcement",
            "status": "pending",
            "announcement_id": announcement_id,
            "title": data.get("title"),
            "message": data.get("message"),
            "priority": data.get("priority", "normal"),
            "category": data.get("category", "general"),
            "team_id": data.get("team_id", "all"),
            "player_ids": player_ids,
            "image_url": data.get("image_url"),
            "link_text": data.get("link_text"),
            "link_url": data.get("link_url"),
            "send_discord_dm": data.get("send_discord_dm", False),
            "send_webhook": data.get("send_webhook", True),
            "pin_message": data.get("pin_message", False),
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
    
    add_audit_log("announcement_created", announcement_id, f"Created announcement: {data.get('title')}")
    
    return jsonify({"success": True, "message": "Announcement created", "announcement_id": announcement_id})

@app.route('/api/rosters/announcements/<announcement_id>', methods=['DELETE'])
@api_auth_required
@api_perm_required('rosters.announcements')
def api_delete_announcement(announcement_id):
    """Delete an announcement"""
    announcements = load_announcements()
    items = announcements.get("announcements", [])
    
    announcement = next((a for a in items if a.get("id") == announcement_id), None)
    if not announcement:
        return jsonify({"error": "Announcement not found"}), 404
    
    announcements["announcements"] = [a for a in items if a.get("id") != announcement_id]
    save_announcements(announcements)
    
    add_audit_log("announcement_deleted", announcement_id, f"Deleted announcement: {announcement.get('title')}")
    
    return jsonify({"success": True, "message": "Announcement deleted"})

@app.route('/api/rosters/notification-settings', methods=['GET'])
@api_auth_required
def api_get_notification_settings():
    """Get notification settings"""
    return jsonify(load_notification_settings())

@app.route('/api/rosters/notification-settings', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.notification_settings')
def api_update_notification_settings():
    """Update notification settings"""
    data = request.json
    settings = load_notification_settings()
    
    if "discord_webhook_url" in data:
        settings["discord_webhook_url"] = data["discord_webhook_url"]
    if "roster_change_notifications" in data:
        settings["roster_change_notifications"] = data["roster_change_notifications"]
    if "match_notifications" in data:
        settings["match_notifications"] = data["match_notifications"]
    if "announcement_notifications" in data:
        settings["announcement_notifications"] = data["announcement_notifications"]
    
    save_notification_settings(settings)
    add_audit_log("settings_updated", None, "Updated notification settings")
    
    return jsonify({"success": True, "message": "Settings updated"})

@app.route('/api/rosters/send-webhook', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.announcements')
def api_send_webhook():
    """Send a Discord webhook notification immediately"""
    import requests as http_requests
    
    data = request.json
    settings = load_notification_settings()
    
    webhook_url = data.get("webhook_url") or settings.get("discord_webhook_url")
    
    if not webhook_url:
        return jsonify({"error": "No webhook URL configured"}), 400
    
    # Build Discord embed
    embed = {
        "title": data.get("title", "Team Announcement"),
        "description": data.get("message", ""),
        "color": data.get("color", 0xD4AF37),  # Gold color
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "footer": {
            "text": "PNW eSports Team Management"
        }
    }
    
    if data.get("team_name"):
        embed["author"] = {"name": data.get("team_name")}
    
    payload = {
        "embeds": [embed],
        "username": "PNW eSports Bot"
    }
    
    try:
        response = http_requests.post(webhook_url, json=payload, timeout=10)
        if response.status_code in [200, 204]:
            return jsonify({"success": True, "message": "Webhook sent successfully"})
        else:
            return jsonify({"error": f"Webhook failed: {response.status_code}"}), 500
    except Exception as e:
        return jsonify({"error": f"Webhook error: {str(e)}"}), 500

@app.route('/api/rosters/dm-players', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.dm_players')
def api_dm_players():
    """Queue Discord DM to selected players"""
    data = request.json
    player_ids = data.get("player_ids", [])
    message = data.get("message")
    title = data.get("title", "Team Message")
    
    if not player_ids:
        return jsonify({"error": "No players selected"}), 400
    if not message:
        return jsonify({"error": "Message is required"}), 400
    
    # Queue DM for bot to send (thread-safe)
    queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
    safe_queue_append(queue_file, {
        "type": "bulk_dm",
        "player_ids": player_ids,
        "title": title,
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat()
    })
    add_audit_log("dm_queued", None, f"Queued DM to {len(player_ids)} players")
    
    return jsonify({"success": True, "message": f"DM queued for {len(player_ids)} players"})

# ============ CSV Export/Import API Endpoints ============

@app.route('/api/rosters/export/csv')
@api_auth_required
@api_perm_required('rosters.import_export')
def api_export_rosters_csv():
    """Export roster data as CSV"""
    export_type = request.args.get('type', 'players')  # 'players' or 'teams'
    
    if export_type == 'players':
        rosters = load_rosters()
        teams_data = load_teams()
        teams_map = {t.get("id"): t.get("name") for t in teams_data.get("teams", [])}
        
        # Build a map of academic info from varsity registration files
        academic_map = {}  # discord_id -> {hometown, major, year_in_school}
        if os.path.exists(VARSITY_REG_DIR):
            for fname in os.listdir(VARSITY_REG_DIR):
                if fname.endswith("_varsity.json"):
                    uid = fname.replace("_varsity.json", "")
                    try:
                        records = load_json_file(os.path.join(VARSITY_REG_DIR, fname), [])
                        if isinstance(records, list):
                            # Use latest approved registration, fallback to latest overall
                            approved = [r for r in records if r.get("status", "").lower() == "approved"]
                            reg = approved[-1] if approved else records[-1]
                        else:
                            reg = records
                        d = reg.get("data", {})
                        academic_map[uid] = {
                            "hometown": d.get("Home Town/City (State)", ""),
                            "major": d.get("Major", ""),
                            "year_in_school": d.get("Year in School", ""),
                            "expected_graduation": d.get("Expected Graduation", "")
                        }
                    except:
                        pass
        
        # Build CSV
        headers = ["Discord ID", "Full Name", "Player Type", "Status", "Game", "IGN", "Rank", 
                   "Role", "Secondary Role", "Team", "Is Captain", "Purdue Email", "Personal Email", "Tracker", 
                   "Hometown", "Major", "Year in School", "Expected Graduation",
                   "Availability", "Status Notes", "Created At", "Updated At"]
        
        rows = [headers]
        for player in rosters.get("players", []):
            team_name = teams_map.get(player.get("team_id"), "")
            acad = academic_map.get(str(player.get("discord_id", "")), {})
            rows.append([
                player.get("discord_id", ""),
                player.get("full_name", ""),
                player.get("player_type", ""),
                player.get("status", "active"),
                player.get("game", ""),
                player.get("ign", ""),
                player.get("rank", ""),
                player.get("role", ""),
                player.get("secondary_role", ""),
                team_name,
                "Yes" if player.get("is_captain") else "No",
                player.get("purdue_email", ""),
                player.get("personal_email", ""),
                player.get("tracker", ""),
                acad.get("hometown", "") or player.get("hometown", ""),
                acad.get("major", "") or player.get("major", ""),
                acad.get("year_in_school", "") or player.get("year_in_school", ""),
                acad.get("expected_graduation", "") or player.get("expected_graduation", ""),
                player.get("availability", ""),
                player.get("status_notes", ""),
                player.get("created_at", ""),
                player.get("updated_at", "")
            ])
        
        # Convert to CSV string
        import io
        import csv
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerows(rows)
        csv_content = output.getvalue()
        
        add_audit_log("export", None, f"Exported {len(rows) - 1} players to CSV")
        
        from flask import Response
        return Response(
            csv_content,
            mimetype='text/csv',
            headers={"Content-Disposition": f"attachment;filename=roster_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"}
        )
    
    elif export_type == 'teams':
        teams_data = load_teams()
        rosters = load_rosters()
        
        # Count players per team
        team_player_counts = {}
        for player in rosters.get("players", []):
            tid = player.get("team_id")
            if tid:
                team_player_counts[tid] = team_player_counts.get(tid, 0) + 1
        
        headers = ["Team ID", "Team Name", "Game", "Type", "Color", "Player Count", "Description", "Created At"]
        
        rows = [headers]
        for team in teams_data.get("teams", []):
            rows.append([
                team.get("id", ""),
                team.get("name", ""),
                team.get("game", ""),
                team.get("type", ""),
                team.get("color", ""),
                team_player_counts.get(team.get("id"), 0),
                team.get("description", ""),
                team.get("created_at", "")
            ])
        
        import io
        import csv
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerows(rows)
        csv_content = output.getvalue()
        
        add_audit_log("export", None, f"Exported {len(rows) - 1} teams to CSV")
        
        from flask import Response
        return Response(
            csv_content,
            mimetype='text/csv',
            headers={"Content-Disposition": f"attachment;filename=teams_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"}
        )
    
    return jsonify({"error": "Invalid export type"}), 400

@app.route('/api/rosters/import/csv', methods=['POST'])
@api_auth_required
@api_perm_required('rosters.import_export')
def api_import_rosters_csv():
    """Import roster data from CSV"""
    import io
    import csv
    
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    if not file.filename.endswith('.csv'):
        return jsonify({"error": "File must be a CSV"}), 400
    
    import_type = request.form.get('type', 'players')
    mode = request.form.get('mode', 'merge')  # 'merge' or 'replace'
    
    try:
        content = file.read().decode('utf-8')
        reader = csv.DictReader(io.StringIO(content))
        
        if import_type == 'players':
            rosters = load_rosters() if mode == 'merge' else {"players": []}
            existing_ids = {str(p.get("discord_id")) for p in rosters.get("players", [])}
            
            imported_count = 0
            updated_count = 0
            
            for row in reader:
                discord_id = row.get("Discord ID", "").strip()
                if not discord_id:
                    continue
                
                player_data = {
                    "discord_id": discord_id,
                    "full_name": row.get("Full Name", ""),
                    "player_type": row.get("Player Type", "varsity").lower(),
                    "status": row.get("Status", "active").lower(),
                    "game": row.get("Game", ""),
                    "ign": row.get("IGN", ""),
                    "rank": row.get("Rank", ""),
                    "is_captain": row.get("Is Captain", "").lower() in ["yes", "true", "1"],
                    "purdue_email": row.get("Purdue Email", ""),
                    "personal_email": row.get("Personal Email", ""),
                    "tracker": row.get("Tracker", ""),
                    "availability": row.get("Availability", ""),
                    "status_notes": row.get("Status Notes", ""),
                    "updated_at": datetime.now(timezone.utc).isoformat()
                }
                
                if discord_id in existing_ids:
                    # Update existing
                    for player in rosters.get("players", []):
                        if str(player.get("discord_id")) == discord_id:
                            player.update(player_data)
                            updated_count += 1
                            break
                else:
                    # Add new
                    player_data["created_at"] = datetime.now(timezone.utc).isoformat()
                    rosters.setdefault("players", []).append(player_data)
                    existing_ids.add(discord_id)
                    imported_count += 1
            
            save_rosters(rosters)
            add_audit_log("import", None, f"Imported {imported_count} new players, updated {updated_count} existing (mode: {mode})")
            
            return jsonify({
                "success": True,
                "message": f"Imported {imported_count} new players, updated {updated_count} existing",
                "imported": imported_count,
                "updated": updated_count
            })
        
        elif import_type == 'teams':
            teams_data = load_teams() if mode == 'merge' else {"teams": []}
            existing_ids = {t.get("id") for t in teams_data.get("teams", [])}
            
            imported_count = 0
            
            for row in reader:
                team_name = row.get("Team Name", "").strip()
                if not team_name:
                    continue
                
                team_id = row.get("Team ID", "").strip()
                if not team_id:
                    team_id = f"team_{len(teams_data.get('teams', [])) + 1}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
                
                if team_id in existing_ids:
                    continue  # Skip existing teams
                
                teams_data.setdefault("teams", []).append({
                    "id": team_id,
                    "name": team_name,
                    "game": row.get("Game", ""),
                    "type": row.get("Type", "varsity").lower(),
                    "color": row.get("Color", "#d4af37"),
                    "description": row.get("Description", ""),
                    "created_at": datetime.now(timezone.utc).isoformat()
                })
                existing_ids.add(team_id)
                imported_count += 1
            
            save_teams(teams_data)
            add_audit_log("import", None, f"Imported {imported_count} teams (mode: {mode})")
            
            return jsonify({
                "success": True,
                "message": f"Imported {imported_count} teams",
                "imported": imported_count
            })
        
        return jsonify({"error": "Invalid import type"}), 400
        
    except Exception as e:
        return jsonify({"error": f"Import failed: {str(e)}"}), 500
