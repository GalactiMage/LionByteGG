"""LionByteGG bot API, server control, team role mapping, esports games.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta, timezone
from flask import jsonify, request
import os
import subprocess
import threading
import time

from utils import db as user_db
from utils.constants import GUEST_TIMES_DIR, VARSITY_REG_DIR
import arena_db

from .core import (
    ACTIVITY_LOG_FILE, api_auth_required, api_perm_required, app, DATA_DIR, get_bot_stats,
    get_members_lookup, get_moderator_name, has_perm, load_flagged_words, load_guest_times,
    load_json_file, load_user_records, log_activity, logger, MEMBERS_CACHE_FILE,
    queue_discord_notification, ROLES_CACHE_FILE, safe_queue_append, save_flagged_words, save_json_file,
    _sync_automod_bg,
)


# ============ API Routes ============

# Path for bot activity file
BOT_ACTIVITY_FILE = os.path.join(DATA_DIR, "bot_activity.json")

@app.route('/api/bot/activity', methods=['GET', 'POST'])
@api_auth_required
@api_perm_required('dashboard.bot_activity')
def api_bot_activity():
    """Get or set bot activity/status"""
    if request.method == 'GET':
        activity_data = load_json_file(BOT_ACTIVITY_FILE, {"activity": None, "status": "online"})
        return jsonify(activity_data)
    
    if request.method == 'POST':
        try:
            data = request.get_json() or {}
            activity_text = data.get('activity', '').strip()
            
            # Load current activity data
            activity_data = load_json_file(BOT_ACTIVITY_FILE, {"activity": None, "status": "online"})
            
            # Update activity
            if activity_text:
                activity_data['activity'] = activity_text
            else:
                activity_data['activity'] = None  # Reset to default
            
            activity_data['updated_at'] = datetime.now(timezone.utc).isoformat()
            activity_data['updated_by'] = get_moderator_name()
            
            # Save to file
            save_json_file(BOT_ACTIVITY_FILE, activity_data)
            
            # Queue notification to bot to update activity
            queue_discord_notification({
                'type': 'bot_activity',
                'activity': activity_text or None,
                'status': activity_data.get('status', 'online')
            })
            
            return jsonify({"success": True, "message": "Activity updated successfully"})
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 500

# ============ Server Control API ============
# "Server Control" on the Bot Settings page. These are real, destructive actions —
# not queued bot commands. Stop Server kills the LionByteGG bot + this web
# dashboard outright; Restart Server reboots the physical host machine. Both are
# gated behind the same permissions previously used for the (formerly stub) bot
# restart/stop buttons.

BOT_PID_FILE = os.path.join(DATA_DIR, "bot.pid")
LIONBYTE_PROJECT_DIR = os.path.dirname(DATA_DIR)  # .../LionByteGG (this bot's own project folder)

def _kill_lionbyte_services():
    """Kill every python process running from THIS project's folder (the
    LionByteGG bot's main.py and the web dashboard's run.py) — not LionShiftGG,
    BoilerCraftGG, LionBeatsGG, or Lavalink, which live in sibling folders and are
    left running. Matches on the process's actual working directory, not just a
    filename substring, so it can't accidentally hit a same-named script elsewhere."""
    from .console import psutil
    web_dir = os.path.join(LIONBYTE_PROJECT_DIR, "web")
    project_norm = os.path.normcase(os.path.abspath(LIONBYTE_PROJECT_DIR))
    web_norm = os.path.normcase(os.path.abspath(web_dir))
    killed_pids = []
    for proc in psutil.process_iter(['pid', 'name', 'cmdline', 'cwd']):
        try:
            info = proc.info
            name = (info.get('name') or '').lower()
            if 'python' not in name:
                continue
            cwd = info.get('cwd') or ''
            cwd_norm = os.path.normcase(os.path.abspath(cwd)) if cwd else ''
            if cwd_norm not in (project_norm, web_norm):
                continue
            cmdline = ' '.join(info.get('cmdline') or [])
            if 'main.py' in cmdline or 'run.py' in cmdline:
                killed_pids.append(info['pid'])
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    for pid in killed_pids:
        try:
            psutil.Process(pid).kill()
        except Exception:
            pass
    return killed_pids

@app.route('/api/server/control/stop', methods=['POST'])
@api_auth_required
@api_perm_required('dashboard.bot_stop')
def api_server_stop():
    """STOP SERVER — immediately kills the LionByteGG bot and this web dashboard.
    The only way back online is physically restarting the server."""
    log_activity(action="stop_server", category="admin",
                 details=f"{get_moderator_name()} triggered STOP SERVER — killing LionByteGG bot + web dashboard",
                 success=True)
    def _delayed_kill():
        time.sleep(1.0)   # give the HTTP response time to reach the browser first
        # Tell run_forever.bat not to bring these back (Start LionServices clears this flag).
        try:
            with open(os.path.join(DATA_DIR, ".services_stopped"), "w") as f:
                f.write(datetime.now().isoformat())
        except OSError as e:
            logger.error(f"Could not write the stop flag: {e}")
        _kill_lionbyte_services()
    threading.Thread(target=_delayed_kill, daemon=True).start()
    return jsonify({"success": True, "message": "Stopping LionByteGG and its services now — this page will go offline in a moment."})

@app.route('/api/server/control/restart', methods=['POST'])
@api_auth_required
@api_perm_required('dashboard.bot_restart')
def api_server_restart():
    """RESTART SERVER — reboots the physical host machine."""
    log_activity(action="restart_server", category="admin",
                 details=f"{get_moderator_name()} triggered RESTART SERVER — rebooting the host machine",
                 success=True)
    try:
        subprocess.Popen(['shutdown', '/r', '/t', '5', '/c', 'LionByteGG Nova: server restart requested from the dashboard'])
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    return jsonify({"success": True, "message": "Restarting the server in 5 seconds. Everything will need to come back up once it reboots."})


@app.route('/api/logs')
@api_auth_required
def api_logs():
    """Get aggregated activity logs from all sources"""
    try:
        logs = []
        members = get_members_lookup()
        
        # Load moderation logs from user records
        user_records = load_user_records()
        for user_id, records in user_records.items():
            member = members.get(user_id, {})
            for record in records:
                logs.append({
                    "type": "moderation",
                    "action": record.get('type', 'Unknown'),
                    "user_id": user_id,
                    "username": member.get('username', member.get('name', '')),
                    "display_name": member.get('display_name', member.get('username', member.get('name', ''))),
                    "avatar_url": member.get('avatar') or member.get('avatar_url'),
                    "reason": record.get('reason', 'No reason'),
                    "moderator": record.get('moderator', 'Unknown'),
                    "timestamp": record.get('timestamp'),
                    "message": f"{record.get('type', 'Action')}: {record.get('reason', 'No reason')}"
                })
        
        # Load ticket logs
        ticket_log_path = os.path.join(DATA_DIR, "ticket_log.json")
        if os.path.exists(ticket_log_path):
            ticket_data = load_json_file(ticket_log_path, {"open": [], "closed": []})
            
            # Add open tickets
            for ticket in ticket_data.get('open', []):
                uid = str(ticket.get('user_id', ''))
                tmember = members.get(uid, {})
                logs.append({
                    "type": "ticket",
                    "action": "Opened",
                    "user_id": uid,
                    "username": tmember.get('username', tmember.get('name', '')),
                    "display_name": tmember.get('display_name', tmember.get('username', tmember.get('name', ''))),
                    "avatar_url": tmember.get('avatar') or tmember.get('avatar_url'),
                    "reason": f"Ticket #{ticket.get('id')} - {ticket.get('type', 'General')}",
                    "moderator": ticket.get('user'),
                    "timestamp": ticket.get('created_at'),
                    "message": f"Ticket opened: {ticket.get('explanation', '')[:100]}"
                })
            
            # Add closed tickets
            for ticket in ticket_data.get('closed', []):
                uid = str(ticket.get('user_id', ''))
                tmember = members.get(uid, {})
                logs.append({
                    "type": "ticket",
                    "action": "Closed",
                    "user_id": uid,
                    "username": tmember.get('username', tmember.get('name', '')),
                    "display_name": tmember.get('display_name', tmember.get('username', tmember.get('name', ''))),
                    "avatar_url": tmember.get('avatar') or tmember.get('avatar_url'),
                    "reason": ticket.get('close_reason', 'Closed'),
                    "moderator": ticket.get('closed_by', 'Unknown'),
                    "timestamp": ticket.get('closed_at'),
                    "message": f"Ticket #{ticket.get('id')} closed: {ticket.get('close_reason', 'No reason')}"
                })
        
        # Load varsity registration logs
        if os.path.exists(VARSITY_REG_DIR):
            for filename in os.listdir(VARSITY_REG_DIR):
                if filename.endswith('.json'):
                    filepath = os.path.join(VARSITY_REG_DIR, filename)
                    try:
                        regs = load_json_file(filepath, [])
                        for reg in regs:
                            if reg.get('type') == 'VarsityRegistration':
                                status = reg.get('status', 'Pending')
                                vid = filename.replace('.json', '').split('_')[0]
                                vmember = members.get(vid, {})
                                logs.append({
                                    "type": "varsity",
                                    "action": status,
                                    "user_id": vid,
                                    "username": vmember.get('username', vmember.get('name', '')),
                                    "display_name": vmember.get('display_name', vmember.get('username', vmember.get('name', ''))),
                                    "avatar_url": vmember.get('avatar') or vmember.get('avatar_url'),
                                    "reason": f"{reg.get('data', {}).get('Full Name', 'Unknown')} - {reg.get('data', {}).get('Primary Game Title', 'Unknown')}",
                                    "moderator": reg.get('moderated_by', {}).get('name', 'System') if isinstance(reg.get('moderated_by'), dict) else 'System',
                                    "timestamp": reg.get('moderated_at') or reg.get('timestamp'),
                                    "message": f"Registration {status}: {reg.get('data', {}).get('Full Name', 'Unknown')}"
                                })
                    except:
                        pass
        
        # Load bot event logs from activity_log.json
        activity_log_path = os.path.join(DATA_DIR, "activity_log.json")
        if os.path.exists(activity_log_path):
            activity_logs = load_json_file(activity_log_path, [])
            if isinstance(activity_logs, list):
                for log in activity_logs:
                    logs.append({
                        "type": "bot",
                        "action": log.get('event', 'Event'),
                        "user_id": log.get('user_id'),
                        "reason": log.get('details', ''),
                        "moderator": log.get('source', 'Bot'),
                        "timestamp": log.get('timestamp'),
                        "message": log.get('message', log.get('details', ''))
                    })
        
        # Sort by timestamp (newest first)
        logs.sort(key=lambda x: x.get('timestamp') or '', reverse=True)
        
        # Limit to most recent 500 entries
        return jsonify(logs[:500])
        
    except Exception as e:
        print(f"[API] Error loading logs: {e}")
        return jsonify([])

@app.route('/api/activity-log')
@api_auth_required
def api_activity_log():
    """Get unified activity log with filtering options"""
    try:
        # Get filter parameters
        category = request.args.get('category')  # moderation, auth, admin, settings
        action = request.args.get('action')  # kick, ban, warn, login, etc.
        source = request.args.get('source')  # website, discord, bot
        target_id = request.args.get('target_id')
        limit = int(request.args.get('limit', 100))
        offset = int(request.args.get('offset', 0))
        
        activity_log = load_json_file(ACTIVITY_LOG_FILE, [])
        
        # Apply filters
        if category:
            activity_log = [l for l in activity_log if l.get('category') == category]
        if action:
            activity_log = [l for l in activity_log if l.get('action') == action]
        if source:
            activity_log = [l for l in activity_log if l.get('source') == source]
        if target_id:
            activity_log = [l for l in activity_log if str(l.get('target_id')) == str(target_id)]
        
        total = len(activity_log)
        
        # Apply pagination
        activity_log = activity_log[offset:offset + limit]
        
        return jsonify({
            "logs": activity_log,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + limit < total
        })
        
    except Exception as e:
        print(f"[API] Error loading activity log: {e}")
        return jsonify({"logs": [], "total": 0, "error": str(e)})

@app.route('/api/activity-log/stats')
@api_auth_required
def api_activity_log_stats():
    """Get statistics from the activity log"""
    try:
        activity_log = load_json_file(ACTIVITY_LOG_FILE, [])
        
        # Count by category
        categories = {}
        actions = {}
        sources = {}
        moderators = {}
        
        for log in activity_log:
            cat = log.get('category', 'unknown')
            categories[cat] = categories.get(cat, 0) + 1
            
            act = log.get('action', 'unknown')
            actions[act] = actions.get(act, 0) + 1
            
            src = log.get('source', 'unknown')
            sources[src] = sources.get(src, 0) + 1
            
            mod = log.get('user', {}).get('name', 'Unknown')
            moderators[mod] = moderators.get(mod, 0) + 1
        
        return jsonify({
            "total_entries": len(activity_log),
            "by_category": categories,
            "by_action": actions,
            "by_source": sources,
            "by_moderator": moderators,
            "recent_count": len([l for l in activity_log if l.get('timestamp', '')[:10] == datetime.now().strftime('%Y-%m-%d')])
        })
        
    except Exception as e:
        print(f"[API] Error loading activity log stats: {e}")
        return jsonify({"error": str(e)})

@app.route('/api/stats')
@api_auth_required
def api_stats():
    stats = get_bot_stats()
    
    # Add additional stats
    user_records = load_user_records()
    guest_times = load_guest_times()
    
    stats["total_violations"] = sum(len([r for r in records if r.get("type") in ("Warning", "Violation")]) 
                                   for records in user_records.values())
    stats["total_kicks"] = sum(len([r for r in records if r.get("type") == "Kick"]) 
                                for records in user_records.values())
    stats["total_bans"] = sum(len([r for r in records if r.get("type") == "Ban"]) 
                               for records in user_records.values())
    stats["active_guests"] = len(guest_times)
    stats["users_with_records"] = len(user_records)
    
    return jsonify(stats)

@app.route('/api/search')
@api_auth_required
def api_search():
    """Global search across members, users, and records"""
    from .arena_public import _norm_email
    try:
        query = request.args.get('q', '').strip().lower()
        
        if len(query) < 2:
            return jsonify({"results": []})
        
        results = []

        # Arena student profiles (name/email). On Arena Staff pages these come first.
        arena_scope = request.args.get('scope') == 'arena'
        if arena_scope and has_perm('page.arena_students'):
            try:
                watch = {_norm_email(w.get("email")): w.get("mode") for w in arena_db.watchlist_all()}
                for s in arena_db.list_students(query, limit=20000)[:8]:
                    results.append({
                        "type": "student",
                        "id": s.get("email") or "",
                        "name": s.get("name") or "",
                        "email": s.get("email") or "",
                        "visits": s.get("visits", 0),
                        "last_at": s.get("last_at"),
                        "status": watch.get(_norm_email(s.get("email")), ""),
                    })
            except Exception as e:
                print(f"Error searching arena students: {e}")
        
        # Search in members cache
        try:
            members_data = load_json_file(MEMBERS_CACHE_FILE, [])
            # Handle both list and dict formats
            if isinstance(members_data, dict):
                members = members_data.get('members', [])
            else:
                members = members_data if isinstance(members_data, list) else []
            
            for member in members:
                if not isinstance(member, dict):
                    continue
                member_id = str(member.get('id', ''))
                username = str(member.get('username', '')).lower()
                display_name = str(member.get('display_name', '')).lower()
                
                if (query in member_id or 
                    query in username or 
                    query in display_name):
                    results.append({
                        "type": "member",
                        "id": member_id,
                        "username": member.get('username', ''),
                        "display_name": member.get('display_name', ''),
                        "avatar_url": member.get('avatar_url'),
                        "bot": member.get('bot', False),
                        "roles": member.get('roles', [])
                    })
                    if len(results) >= 10:
                        break
        except Exception as e:
            print(f"Error searching members: {e}")
        
        # Search in user records
        if len(results) < 10:
            try:
                user_records = load_user_records()
                for user_id, records in user_records.items():
                    if query in user_id.lower():
                        # Calculate record stats
                        violations = len([r for r in records if r.get('type') in ('Warning', 'Violation')])
                        automod_flags = len([r for r in records if r.get('type') == 'AutoMod Flag'])
                        kicks = len([r for r in records if r.get('type') == 'Kick'])
                        bans = len([r for r in records if r.get('type') == 'Ban'])
                        results.append({
                            "type": "user_record",
                            "id": user_id,
                            "record_count": len(records),
                            "violations": violations,
                            "automod_flags": automod_flags,
                            "kicks": kicks,
                            "bans": bans,
                            "records": records[:3]  # Include first 3 records as preview
                        })
                        if len(results) >= 10:
                            break
            except Exception as e:
                print(f"Error searching user records: {e}")
        
        # Search in guest times
        if len(results) < 10:
            try:
                guest_times = load_guest_times()
                for user_id, guest_data in guest_times.items():
                    guest_name = str(guest_data.get('name', '')).lower() if isinstance(guest_data, dict) else ''
                    guest_username = str(guest_data.get('username', '')).lower() if isinstance(guest_data, dict) else ''
                    if query in user_id.lower() or query in guest_name or query in guest_username:
                        expires_at = guest_data.get('expires_at', '') if isinstance(guest_data, dict) else ''
                        results.append({
                            "type": "guest",
                            "id": user_id,
                            "name": guest_data.get('name', '') if isinstance(guest_data, dict) else '',
                            "username": guest_data.get('username', '') if isinstance(guest_data, dict) else '',
                            "expires_at": expires_at,
                            "data": guest_data
                        })
                        if len(results) >= 10:
                            break
            except Exception as e:
                print(f"Error searching guests: {e}")
        
        # Search in varsity registrations
        if len(results) < 10:
            try:
                if os.path.exists(VARSITY_REG_DIR):
                    for fname in os.listdir(VARSITY_REG_DIR):
                        if fname.endswith("_varsity.json"):
                            user_id = fname.replace("_varsity.json", "")
                            data = load_json_file(os.path.join(VARSITY_REG_DIR, fname), [])
                            if data:
                                latest = data[-1] if isinstance(data, list) else data
                                reg_data = latest.get('data', {}) if isinstance(latest, dict) else {}
                                full_name = reg_data.get('Full Name', '') if isinstance(reg_data, dict) else ''
                                game = reg_data.get('Primary Game Title', '') if isinstance(reg_data, dict) else ''
                                player_type = reg_data.get('player_type', 'varsity') if isinstance(reg_data, dict) else 'varsity'
                                status = latest.get('status', 'Pending') if isinstance(latest, dict) else 'Pending'
                                
                                # Search in user_id, full_name, and game
                                if (query in user_id.lower() or 
                                    query in full_name.lower() or 
                                    query in game.lower()):
                                    results.append({
                                        "type": "varsity",
                                        "id": user_id,
                                        "full_name": full_name,
                                        "status": status,
                                        "game": game,
                                        "player_type": player_type
                                    })
                                    if len(results) >= 10:
                                        break
            except Exception as e:
                print(f"Error searching varsity registrations: {e}")
        
        return jsonify({"results": results})
    except Exception as e:
        print(f"Search API error: {e}")
        return jsonify({"results": [], "error": str(e)})

@app.route('/api/analytics')
@api_auth_required
def api_analytics():
    """Get analytics data for the analytics dashboard"""
    # User records stats
    user_records = load_user_records()
    total_violations = sum(len([r for r in records if r.get("type") in ("Warning", "Violation")]) 
                         for records in user_records.values())
    total_kicks = sum(len([r for r in records if r.get("type") == "Kick"]) 
                      for records in user_records.values())
    total_bans = sum(len([r for r in records if r.get("type") == "Ban"]) 
                     for records in user_records.values())
    
    # Guest stats
    guest_times = load_guest_times()
    
    # Members stats from cache
    members = load_json_file(MEMBERS_CACHE_FILE, [])
    
    # Varsity stats
    varsity_stats = {"pending": 0, "approved": 0, "denied": 0}
    if os.path.exists(VARSITY_REG_DIR):
        for fname in os.listdir(VARSITY_REG_DIR):
            if fname.endswith("_varsity.json"):
                try:
                    data = load_json_file(os.path.join(VARSITY_REG_DIR, fname), [])
                    if isinstance(data, list):
                        for reg in data:
                            status = reg.get("status", "Pending").lower()
                            if status == "pending":
                                varsity_stats["pending"] += 1
                            elif status == "approved":
                                varsity_stats["approved"] += 1
                            elif status == "denied":
                                varsity_stats["denied"] += 1
                except:
                    pass
    
    # Get roles data from cache
    roles_data = load_json_file(ROLES_CACHE_FILE, [])
    top_roles = sorted(roles_data, key=lambda x: x.get('member_count', 0), reverse=True)[:10]
    top_roles_formatted = [{"name": r.get("name", "Unknown"), "count": r.get("member_count", 0)} for r in top_roles]
    
    return jsonify({
        "members": {
            "total": len(members),
            "humans": len([m for m in members if not m.get('bot', False)]),
            "bots": len([m for m in members if m.get('bot', False)]),
            "guests": len(guest_times)
        },
        "moderation": {
            "total_violations": total_violations,
            "total_kicks": total_kicks,
            "total_bans": total_bans,
            "users_with_records": len(user_records)
        },
        "varsity": varsity_stats,
        "roles": {
            "top_roles": top_roles_formatted
        }
    })

@app.route('/api/commands')
@api_auth_required
def api_commands():
    """Get list of available bot commands for the dashboard"""
    commands = [
        # General Commands
        {"name": "/about", "description": "Learn about LionByteGG and its features", "category": "General", "admin": False},
        {"name": "/help", "description": "Get help with bot commands and features", "category": "General", "admin": False},
        {"name": "/userinfo", "description": "View information about a user", "category": "General", "admin": False},
        {"name": "/ping", "description": "Check the bot's latency", "category": "General", "admin": False},
        
        # Moderation Commands
        {"name": "/warn", "description": "Warn a member for rule violations", "category": "Moderation", "admin": True},
        {"name": "/kick", "description": "Kick a member from the server", "category": "Moderation", "admin": True},
        {"name": "/ban", "description": "Ban a member from the server", "category": "Moderation", "admin": True},
        {"name": "/unban", "description": "Unban a previously banned member", "category": "Moderation", "admin": True},
        {"name": "/timeout", "description": "Temporarily timeout a member", "category": "Moderation", "admin": True},
        {"name": "/record", "description": "View a member's moderation history", "category": "Moderation", "admin": True},
        {"name": "/clear", "description": "Clear messages from a channel", "category": "Moderation", "admin": True},
        
        # Admin Commands
        {"name": "/setup_ticket_panel", "description": "Create the ticket support panel", "category": "Admin", "admin": True},
        {"name": "/setup_reaction_role", "description": "Attach a reaction role to a message (or use the Reaction Roles page in Nova)", "category": "Admin", "admin": True},
        {"name": "/setup_vc_generator", "description": "Set up voice channel generators", "category": "Admin", "admin": True},
        {"name": "/migrate_to_student", "description": "Migrate a guest to student role", "category": "Admin", "admin": True},
        {"name": "/send_varsity_registration", "description": "Send registration to a user", "category": "Admin", "admin": True},
        {"name": "/set_guest_time", "description": "Set guest pass expiration time", "category": "Admin", "admin": True},
        {"name": "/restart_service", "description": "Restart the bot service", "category": "Admin", "admin": True},
        {"name": "/sync", "description": "Sync slash commands with Discord", "category": "Admin", "admin": True},
        
        # Voice Channel Commands
        {"name": "/vc_name", "description": "Rename your voice channel", "category": "General", "admin": False},
        {"name": "/vc_limit", "description": "Set user limit for your voice channel", "category": "General", "admin": False},
        {"name": "/vc_lock", "description": "Lock your voice channel", "category": "General", "admin": False},
        {"name": "/vc_unlock", "description": "Unlock your voice channel", "category": "General", "admin": False},
        {"name": "/vc_permit", "description": "Allow a user into your locked channel", "category": "General", "admin": False},
        {"name": "/vc_reject", "description": "Remove a user's access to your channel", "category": "General", "admin": False},
        {"name": "/vc_claim", "description": "Claim ownership of an abandoned channel", "category": "General", "admin": False},
        {"name": "/vc_transfer", "description": "Transfer channel ownership to another user", "category": "General", "admin": False},
        
        # Ticket Commands
        {"name": "/ticket_add", "description": "Add a user to a ticket", "category": "Moderation", "admin": True},
        {"name": "/ticket_remove", "description": "Remove a user from a ticket", "category": "Moderation", "admin": True},
        {"name": "/ticket_close", "description": "Close a ticket channel", "category": "Moderation", "admin": True},
        
        # GGLeap Commands
        {"name": "/ggleap_status", "description": "Check PC availability in the arena", "category": "General", "admin": False},
        {"name": "/ggleap_games", "description": "View available games on arena PCs", "category": "General", "admin": False},
    ]
    
    return jsonify(commands)

@app.route('/api/flagged-words', methods=['GET', 'POST'])
@api_auth_required
def api_flagged_words():
    if request.method == 'GET':
        return jsonify(load_flagged_words())
    
    if request.method == 'POST':
        if not has_perm('moderation.flagged_words'):
            return jsonify({"error": "Permission denied"}), 403
        data = request.json
        words = load_flagged_words()
        
        action = data.get('action')
        category = data.get('category')
        word = data.get('word')
        
        if action == 'add' and category in words and word:
            if word not in words[category]:
                words[category].append(word.lower())
                save_flagged_words(words)
                _sync_automod_bg(words)
                return jsonify({"success": True, "message": f"Added '{word}' to {category}"})
        
        elif action == 'remove' and category in words and word:
            if word.lower() in words[category]:
                words[category].remove(word.lower())
                save_flagged_words(words)
                _sync_automod_bg(words)
                return jsonify({"success": True, "message": f"Removed '{word}' from {category}"})
        
        return jsonify({"success": False, "message": "Invalid action or word"})

@app.route('/api/user-records')
@api_auth_required
def api_user_records():
    records = load_user_records()
    members = get_members_lookup()
    
    # Format records for display with enriched member info
    formatted = []
    for user_id, user_records in records.items():
        member = members.get(user_id, {})
        formatted.append({
            "user_id": user_id,
            "username": member.get('username', member.get('name', '')),
            "display_name": member.get('display_name', member.get('username', member.get('name', ''))),
            "avatar_url": member.get('avatar') or member.get('avatar_url'),
            "records": user_records,
            "violation_count": len([r for r in user_records if r.get("type") in ("Warning", "Violation")]),
            "automod_count": len([r for r in user_records if r.get("type") == "AutoMod Flag"]),
            "kick_count": len([r for r in user_records if r.get("type") == "Kick"]),
            "ban_count": len([r for r in user_records if r.get("type") == "Ban"])
        })
    
    return jsonify(formatted)

@app.route('/api/user-records/<user_id>')
@api_auth_required
def api_user_record(user_id):
    records = user_db.get_records(user_id)
    return jsonify({"user_id": user_id, "records": records})

@app.route('/api/user-records/<user_id>/clear', methods=['POST'])
@api_auth_required
@api_perm_required('moderation.user_records')
def api_clear_user_record(user_id):
    user_db.clear_records(user_id)
    return jsonify({"success": True, "message": f"Cleared records for user {user_id}"})

@app.route('/api/send-dm', methods=['POST'])
@api_auth_required
@api_perm_required('members.send_dm')
def api_send_dm():
    """Send a direct message to a user via the bot"""
    data = request.get_json()
    user_id = data.get('user_id')
    message = data.get('message', '')
    
    if not user_id:
        return jsonify({"success": False, "message": "User ID is required"})
    
    if not message.strip():
        return jsonify({"success": False, "message": "Message cannot be empty"})
    
    moderator = get_moderator_name()
    
    # Queue notification to bot to DM the user
    queue_discord_notification({
        "type": "send_dm",
        "user_id": str(user_id),
        "message": message,
        "moderator": moderator
    })
    
    # Log activity
    members = load_json_file(MEMBERS_CACHE_FILE, [])
    member = next((m for m in members if str(m.get('id')) == str(user_id)), None)
    target_name = member.get('display_name') or member.get('name') if member else f"User {user_id}"
    
    log_activity(
        action="send_dm",
        category="communication",
        details=f"Sent DM: {message[:50]}{'...' if len(message) > 50 else ''}",
        target_id=user_id,
        target_name=target_name,
        success=True
    )
    
    return jsonify({"success": True, "message": f"DM queued for delivery to {target_name}"})

@app.route('/api/warn-user', methods=['POST'])
@api_auth_required
@api_perm_required('members.warn')
def api_warn_user():
    """Send a warning to a user - bot will DM them"""
    data = request.get_json()
    user_id = data.get('user_id')
    reason = data.get('reason', 'No reason provided')
    moderator = data.get('moderator', 'Dashboard')
    
    if not user_id:
        return jsonify({"success": False, "message": "User ID is required"})
    
    # Add record to DB
    user_db.add_record(
        user_id=str(user_id),
        type_="Violation",
        reason=reason,
        moderator=moderator,
        source="website"
    )
    
    # Queue notification to bot to DM the user
    queue_discord_notification({
        "type": "warn_user",
        "user_id": str(user_id),
        "reason": reason,
        "moderator": moderator
    })
    
    return jsonify({"success": True, "message": f"Violation issued to user {user_id}"})

@app.route('/api/user-records/<user_id>/remove-warning', methods=['POST'])
@api_auth_required
@api_perm_required('moderation.user_records')
def api_remove_warning(user_id):
    """Remove a specific warning from a user's record"""
    data = request.get_json()
    violation_index = data.get('index')
    
    if violation_index is None:
        return jsonify({"success": False, "message": "Violation index is required"})
    
    removed = user_db.remove_warning_by_index(user_id, violation_index)
    if removed is None:
        return jsonify({"success": False, "message": "Invalid violation index"})
    
    return jsonify({
        "success": True,
        "message": f"Removed violation: {removed.get('reason', 'No reason')}"
    })

@app.route('/api/user-records/<user_id>/remove-record', methods=['POST'])
@api_auth_required
@api_perm_required('moderation.user_records')
def api_remove_record(user_id):
    """Remove a specific record (any type) from a user's record by index"""
    data = request.get_json()
    record_index = data.get('index')
    
    if record_index is None:
        return jsonify({"success": False, "message": "Record index is required"})
    
    removed = user_db.remove_record_by_index(user_id, record_index)
    if removed is None:
        return jsonify({"success": False, "message": "Invalid record index"})
    
    return jsonify({
        "success": True,
        "message": f"Removed {removed.get('type', 'record')}: {removed.get('reason', 'No reason')}"
    })

@app.route('/api/user/<user_id>/full-profile')
@api_auth_required
def api_user_full_profile(user_id):
    """Get comprehensive user profile including member info, records, guest status, and varsity"""
    try:
        profile = {
            "user_id": user_id,
            "member": None,
            "records": [],
            "guest_time": None,
            "varsity_registrations": [],
            "stats": {
                "violations": 0,
                "automod_flags": 0,
                "kicks": 0,
                "bans": 0,
                "timeouts": 0
            }
        }
        
        # Get member info from cache
        members_data = load_json_file(MEMBERS_CACHE_FILE, [])
        if isinstance(members_data, dict):
            members = members_data.get('members', [])
        else:
            members = members_data if isinstance(members_data, list) else []
        
        member = next((m for m in members if str(m.get('id')) == str(user_id)), None)
        if member:
            # Get avatar URL - check both 'avatar' and 'avatar_url' for compatibility
            avatar_url = member.get('avatar') or member.get('avatar_url')
            
            profile["member"] = {
                "id": str(member.get('id', '')),
                "username": member.get('username', member.get('name', '')),
                "display_name": member.get('display_name', member.get('username', member.get('name', ''))),
                "avatar": avatar_url,
                "avatar_url": avatar_url,  # Duplicate for frontend compatibility
                "bot": member.get('bot', False),
                "roles": member.get('roles', []),
                "joined_at": member.get('joined_at'),
                "created_at": member.get('created_at')
            }
        
        # Get user records and calculate stats
        records = user_db.get_records(user_id)
        profile["records"] = records
        
        # Calculate stats from records
        for record in records:
            record_type = record.get('type', '').lower()
            if record_type in ('warning', 'violation'):
                profile["stats"]["violations"] += 1
            elif record_type == 'automod flag':
                profile["stats"]["automod_flags"] += 1
            elif record_type == 'kick':
                profile["stats"]["kicks"] += 1
            elif record_type == 'ban':
                profile["stats"]["bans"] += 1
            elif record_type == 'timeout':
                profile["stats"]["timeouts"] += 1
        
        # Get guest info (frontend expects 'guest_time')
        guest_filepath = os.path.join(GUEST_TIMES_DIR, f"{user_id}_guest_time.json")
        if os.path.exists(guest_filepath):
            guest_data = load_json_file(guest_filepath, {})
            if guest_data:
                try:
                    now = datetime.now(timezone.utc)
                    expires_at = datetime.fromisoformat(guest_data.get("expires_at", "").replace("Z", "+00:00"))
                    remaining = expires_at - now
                    profile["guest_time"] = {
                        "username": guest_data.get("username", "Unknown"),
                        "joined_at": guest_data.get("joined_at"),
                        "expires_at": guest_data.get("expires_at"),
                        "days_remaining": max(0, remaining.days),
                        "expired": remaining.total_seconds() < 0
                    }
                except:
                    profile["guest_time"] = guest_data
        
        # Get varsity registrations (frontend expects array 'varsity_registrations')
        varsity_filepath = os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json")
        if os.path.exists(varsity_filepath):
            varsity_data = load_json_file(varsity_filepath, [])
            if varsity_data:
                if isinstance(varsity_data, list):
                    for reg in varsity_data:
                        reg_data = reg.get('data', {}) if isinstance(reg, dict) else {}
                        profile["varsity_registrations"].append({
                            "full_name": reg_data.get('Full Name', ''),
                            "game": reg_data.get('Primary Game Title', ''),
                            "player_type": reg_data.get('player_type', 'varsity'),
                            "ign": reg_data.get('IGN', ''),
                            "rank": reg_data.get('Current Rank in Game', ''),
                            "status": reg.get('status', 'Pending') if isinstance(reg, dict) else 'Pending',
                            "timestamp": reg.get('timestamp') if isinstance(reg, dict) else None
                        })
                else:
                    reg_data = varsity_data.get('data', {}) if isinstance(varsity_data, dict) else {}
                    profile["varsity_registrations"].append({
                        "full_name": reg_data.get('Full Name', ''),
                        "game": reg_data.get('Primary Game Title', ''),
                        "player_type": reg_data.get('player_type', 'varsity'),
                        "ign": reg_data.get('IGN', ''),
                        "rank": reg_data.get('Current Rank in Game', ''),
                        "status": varsity_data.get('status', 'Pending') if isinstance(varsity_data, dict) else 'Pending',
                        "timestamp": varsity_data.get('timestamp') if isinstance(varsity_data, dict) else None
                    })
        
        return jsonify(profile)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/user/<user_id>/add-note', methods=['POST'])
@api_auth_required
@api_perm_required('members.add_notes')
def api_add_user_note(user_id):
    """Add a note/record to a user's moderation history"""
    try:
        data = request.json or {}
        note_type = data.get('type', 'Note')
        note_content = data.get('note', '')
        
        if not note_content:
            return jsonify({"success": False, "message": "Note content is required"})
        
        user_db.add_record(
            user_id=user_id,
            type_=note_type,
            reason=note_content,
            moderator="Dashboard Admin",
            source="website"
        )
        
        return jsonify({"success": True, "message": "Note added successfully"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})

@app.route('/api/guests')
@api_auth_required
def api_guests():
    guests = load_guest_times()
    
    formatted = []
    now = datetime.now(timezone.utc)
    
    for user_id, data in guests.items():
        try:
            expires_at = datetime.fromisoformat(data.get("expires_at", "").replace("Z", "+00:00"))
            remaining = expires_at - now
            
            formatted.append({
                "user_id": user_id,
                "username": data.get("username", "Unknown"),
                "joined_at": data.get("joined_at"),
                "expires_at": data.get("expires_at"),
                "days_remaining": max(0, remaining.days),
                "expired": remaining.total_seconds() < 0
            })
        except:
            formatted.append({
                "user_id": user_id,
                "username": data.get("username", "Unknown"),
                "joined_at": data.get("joined_at"),
                "expires_at": data.get("expires_at"),
                "days_remaining": 0,
                "expired": True
            })
    
    return jsonify(formatted)

@app.route('/api/guests/<user_id>/cancel', methods=['POST'])
@api_auth_required
@api_perm_required('users.remove_guest')
def api_cancel_guest(user_id):
    filepath = os.path.join(GUEST_TIMES_DIR, f"{user_id}_guest_time.json")
    if os.path.exists(filepath):
        os.remove(filepath)
        return jsonify({"success": True, "message": f"Cancelled guest timer for user {user_id}"})
    return jsonify({"success": False, "message": "Guest timer not found"})

@app.route('/api/guests/<user_id>/reset', methods=['POST'])
@api_auth_required
@api_perm_required('users.reset_timer')
def api_reset_guest(user_id):
    filepath = os.path.join(GUEST_TIMES_DIR, f"{user_id}_guest_time.json")
    if os.path.exists(filepath):
        data = load_json_file(filepath)
        expires_at = datetime.now(timezone.utc) + timedelta(days=30)
        data["expires_at"] = expires_at.isoformat()
        save_json_file(filepath, data)
        return jsonify({"success": True, "message": f"Reset guest timer for user {user_id}"})
    return jsonify({"success": False, "message": "Guest timer not found"})

@app.route('/api/arena-hours', methods=['GET', 'POST'])
@api_auth_required
def api_arena_hours():
    hours_file = os.path.join(DATA_DIR, "arena_hours.json")
    
    default_hours = {
        "monday": {"open": "10:00", "close": "17:00", "closed": False},
        "tuesday": {"open": "10:00", "close": "17:00", "closed": False},
        "wednesday": {"open": "10:00", "close": "17:00", "closed": False},
        "thursday": {"open": "10:00", "close": "17:00", "closed": False},
        "friday": {"open": "10:00", "close": "17:00", "closed": False},
        "saturday": {"open": "10:00", "close": "17:00", "closed": True},
        "sunday": {"open": "10:00", "close": "14:00", "closed": False}
    }
    
    if request.method == 'GET':
        return jsonify(load_json_file(hours_file, default_hours))
    
    if request.method == 'POST':
        if not has_perm('settings.arena_hours'):
            return jsonify({"error": "Permission denied"}), 403
        # One schedule: these hours are also the kiosk hours (and vice versa).
        from .arena_kiosk import clean_discord_hours, day_hours_from_discord_hours, load_arena_config, save_arena_config
        hours, err = clean_discord_hours(request.get_json(silent=True), load_json_file(hours_file, default_hours))
        if err:
            return jsonify({"success": False, "error": err}), 400
        save_json_file(hours_file, hours)
        cfg = load_arena_config()
        cfg["day_hours"] = day_hours_from_discord_hours(hours, cfg.get("day_hours"))
        save_arena_config(cfg)
        return jsonify({"success": True, "message": "Arena hours updated (kiosks and Discord status)"})

# ============ Team Role Mapping API ============

TEAM_ROLE_SETTINGS_FILE = os.path.join(DATA_DIR, "team_role_settings.json")

@app.route('/api/settings/team-roles', methods=['GET', 'POST'])
@api_auth_required
def api_team_role_settings():
    """Get or set team role mapping configuration"""
    
    if request.method == 'GET':
        settings = load_json_file(TEAM_ROLE_SETTINGS_FILE, {
            "mapping": {},
            "varsity_role_id": None,
            "captain_role_id": None,
            "jv_role_id": None,
            "coach_role_id": None
        })
        return jsonify(settings)
    
    if request.method == 'POST':
        if not has_perm('settings.team_roles'):
            return jsonify({"error": "Permission denied"}), 403
        data = request.json
        
        settings = {
            "mapping": data.get("mapping", {}),
            "varsity_role_id": data.get("varsity_role_id"),
            "captain_role_id": data.get("captain_role_id"),
            "jv_role_id": data.get("jv_role_id"),
            "coach_role_id": data.get("coach_role_id"),
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        save_json_file(TEAM_ROLE_SETTINGS_FILE, settings)
        
        # Also queue an update for the bot to reload settings
        queue_file = os.path.join(DATA_DIR, "discord_notification_queue.json")
        safe_queue_append(queue_file, {
            "type": "reload_team_role_settings",
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        
        return jsonify({"success": True, "message": "Team role settings saved"})

# ============ Esports Games Management API ============

ESPORTS_GAMES_FILE = os.path.join(DATA_DIR, "esports_games.json")

# Default games list if file doesn't exist
DEFAULT_ESPORTS_GAMES = {
    "games": [
        {"name": "Valorant", "icon": "fa-crosshairs", "color": "#ff4655"},
        {"name": "Overwatch 2", "icon": "fa-shield-alt", "color": "#fa9c1e"},
        {"name": "League of Legends", "icon": "fa-chess-queen", "color": "#c89b3c"},
        {"name": "Rocket League", "icon": "fa-car", "color": "#0088ff"},
        {"name": "Super Smash Bros", "icon": "fa-fist-raised", "color": "#e60012"},
        {"name": "Counter-Strike 2", "icon": "fa-bomb", "color": "#de9b35"},
        {"name": "Apex Legends", "icon": "fa-skull", "color": "#da292a"},
        {"name": "Call of Duty", "icon": "fa-helicopter", "color": "#1e7b1e"},
        {"name": "Fortnite", "icon": "fa-hammer", "color": "#9d4dbb"},
        {"name": "Rainbow Six Siege", "icon": "fa-shield-virus", "color": "#ffffff"},
        {"name": "Marvel Rivals", "icon": "fa-mask", "color": "#ed1d24"},
        {"name": "iRacing", "icon": "fa-flag-checkered", "color": "#005aff"}
    ]
}

@app.route('/api/settings/games', methods=['GET', 'POST'])
@api_auth_required
def api_esports_games():
    """Manage esports game titles for team creation"""
    
    if request.method == 'GET':
        data = load_json_file(ESPORTS_GAMES_FILE, DEFAULT_ESPORTS_GAMES)
        # Return just game names for backward compatibility
        game_names = [g["name"] if isinstance(g, dict) else g for g in data.get("games", [])]
        return jsonify({
            "games": game_names,
            "games_data": data.get("games", [])  # Full data with icons/colors
        })
    
    if request.method == 'POST':
        if not has_perm('settings.games'):
            return jsonify({"error": "Permission denied"}), 403
        action = request.json.get("action")
        game_name = request.json.get("game")
        
        if not game_name:
            return jsonify({"success": False, "error": "Game name is required"}), 400
        
        data = load_json_file(ESPORTS_GAMES_FILE, DEFAULT_ESPORTS_GAMES)
        games = data.get("games", [])
        
        # Normalize to list of dicts
        games = [g if isinstance(g, dict) else {"name": g, "icon": "fa-gamepad", "color": "#5865F2"} for g in games]
        game_names = [g["name"].lower() for g in games]
        
        if action == "add":
            if game_name.lower() in game_names:
                return jsonify({"success": False, "error": "Game already exists"}), 400
            
            game_icon = request.json.get("icon", "fa-gamepad")
            game_color = request.json.get("color", "#5865F2")
            
            games.append({
                "name": game_name,
                "icon": game_icon,
                "color": game_color,
                "added_at": datetime.now(timezone.utc).isoformat()
            })
            
            data["games"] = games
            data["updated_at"] = datetime.now(timezone.utc).isoformat()
            save_json_file(ESPORTS_GAMES_FILE, data)
            
            return jsonify({"success": True, "message": f"Added {game_name}"})
        
        elif action == "remove":
            if game_name.lower() not in game_names:
                return jsonify({"success": False, "error": "Game not found"}), 404
            
            games = [g for g in games if g["name"].lower() != game_name.lower()]
            
            data["games"] = games
            data["updated_at"] = datetime.now(timezone.utc).isoformat()
            save_json_file(ESPORTS_GAMES_FILE, data)
            
            return jsonify({"success": True, "message": f"Removed {game_name}"})
        
        else:
            return jsonify({"success": False, "error": "Invalid action. Use 'add' or 'remove'"}), 400
