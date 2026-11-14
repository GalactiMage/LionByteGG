"""Ticket system API.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timezone
from flask import jsonify, request, session
import os

from .core import (
    api_auth_required, api_perm_required, app, DATA_DIR, load_json_file, queue_discord_notification,
    save_json_file,
)


# ============ TICKET API ENDPOINTS ============

TICKET_LOG_FILE = os.path.join(DATA_DIR, "ticket_log.json")

def load_ticket_log():
    """Load ticket log data"""
    return load_json_file(TICKET_LOG_FILE, {"open": [], "closed": [], "blacklist": []})

def save_ticket_log(data):
    """Save ticket log data"""
    save_json_file(TICKET_LOG_FILE, data)

@app.route('/api/tickets')
@api_auth_required
def api_tickets():
    """Get all ticket data"""
    ticket_data = load_ticket_log()
    
    # Calculate stats
    stats = {
        "total_open": len(ticket_data.get("open", [])),
        "total_closed": len(ticket_data.get("closed", [])),
        "total_created": len(ticket_data.get("open", [])) + len(ticket_data.get("closed", [])),
        "blacklisted_users": len(ticket_data.get("blacklist", []))
    }
    
    return jsonify({
        "open": ticket_data.get("open", []),
        "closed": ticket_data.get("closed", []),
        "blacklist": ticket_data.get("blacklist", []),
        "stats": stats
    })

@app.route('/api/tickets/<ticket_id>')
@api_auth_required
def api_ticket_detail(ticket_id):
    """Get details for a specific ticket"""
    ticket_data = load_ticket_log()
    
    # Search in open tickets (compare as strings to handle both int and string IDs)
    for ticket in ticket_data.get("open", []):
        if str(ticket.get("id")) == str(ticket_id) or ticket.get("channel_name") == ticket_id:
            return jsonify(ticket)
    
    # Search in closed tickets
    for ticket in ticket_data.get("closed", []):
        if str(ticket.get("id")) == str(ticket_id) or ticket.get("channel_name") == ticket_id:
            return jsonify(ticket)
    
    return jsonify({"error": "Ticket not found"}), 404

@app.route('/api/tickets/transcripts/<ticket_id>')
@api_auth_required
def api_ticket_transcript(ticket_id):
    """Get transcript for a specific ticket"""
    ticket_data = load_ticket_log()
    
    # Search in closed tickets (transcripts are usually for closed tickets)
    for ticket in ticket_data.get("closed", []):
        if str(ticket.get("id")) == str(ticket_id) or ticket.get("channel_name") == ticket_id:
            # Return flattened structure that frontend expects
            return jsonify({
                "id": ticket.get("id"),
                "channel_name": ticket.get("channel_name"),
                "user": ticket.get("user"),
                "user_id": ticket.get("user_id"),
                "type": ticket.get("type"),
                "first_name": ticket.get("first_name"),
                "email": ticket.get("email"),
                "explanation": ticket.get("explanation"),
                "status": ticket.get("status"),
                "staff_assisting": ticket.get("staff_assisting"),
                "created_at": ticket.get("created_at"),
                "closed_at": ticket.get("closed_at"),
                "closed_by": ticket.get("closed_by"),
                "close_reason": ticket.get("close_reason"),
                "messages": ticket.get("messages", []),
                "transcript": ticket.get("transcript", [])
            })
    
    # Also check open tickets
    for ticket in ticket_data.get("open", []):
        if str(ticket.get("id")) == str(ticket_id) or ticket.get("channel_name") == ticket_id:
            return jsonify({
                "id": ticket.get("id"),
                "channel_name": ticket.get("channel_name"),
                "user": ticket.get("user"),
                "user_id": ticket.get("user_id"),
                "type": ticket.get("type"),
                "first_name": ticket.get("first_name"),
                "email": ticket.get("email"),
                "explanation": ticket.get("explanation"),
                "status": ticket.get("status"),
                "staff_assisting": ticket.get("staff_assisting"),
                "created_at": ticket.get("created_at"),
                "messages": ticket.get("messages", []),
                "transcript": ticket.get("transcript", [])
            })
    
    return jsonify({"error": "Transcript not found"}), 404

@app.route('/api/tickets/<ticket_id>/close', methods=['POST'])
@api_auth_required
@api_perm_required('tickets.close')
def api_close_ticket(ticket_id):
    """Close a ticket from dashboard"""
    data = request.json or {}
    reason = data.get("reason", "Closed from dashboard")
    closed_by = session.get('user_name', 'Dashboard Admin')
    
    ticket_data = load_ticket_log()
    
    # Find and move ticket from open to closed (compare as strings)
    open_tickets = ticket_data.get("open", [])
    for i, ticket in enumerate(open_tickets):
        if str(ticket.get("id")) == str(ticket_id) or ticket.get("channel_name") == ticket_id:
            # Move to closed
            ticket["status"] = "closed"
            ticket["closed_at"] = datetime.now(timezone.utc).isoformat()
            ticket["closed_by"] = closed_by
            ticket["close_reason"] = reason
            
            closed_tickets = ticket_data.get("closed", [])
            closed_tickets.insert(0, ticket)
            ticket_data["closed"] = closed_tickets
            
            # Remove from open
            open_tickets.pop(i)
            ticket_data["open"] = open_tickets
            
            save_ticket_log(ticket_data)
            
            # Queue Discord notification to close the channel
            queue_discord_notification({
                "type": "close_ticket",
                "channel_name": ticket.get("channel_name"),
                "reason": reason,
                "closed_by": closed_by
            })
            
            return jsonify({"success": True, "message": "Ticket closed"})
    
    return jsonify({"error": "Ticket not found"}), 404

@app.route('/api/tickets/blacklist/add', methods=['POST'])
@api_auth_required
@api_perm_required('tickets.blacklist')
def api_add_to_blacklist():
    """Add a user to the ticket blacklist"""
    data = request.json
    user_id = data.get("user_id")
    reason = data.get("reason", "Added from dashboard")
    
    if not user_id:
        return jsonify({"error": "User ID required"}), 400
    
    ticket_data = load_ticket_log()
    blacklist = ticket_data.get("blacklist", [])
    
    # Check if already blacklisted
    for entry in blacklist:
        if str(entry.get("user_id")) == str(user_id):
            return jsonify({"error": "User already blacklisted"}), 400
    
    # Add to blacklist
    blacklist.append({
        "user_id": str(user_id),
        "reason": reason,
        "added_at": datetime.now(timezone.utc).isoformat(),
        "added_by": session.get('user_name', 'Dashboard Admin')
    })
    
    ticket_data["blacklist"] = blacklist
    save_ticket_log(ticket_data)
    
    # Queue Discord notification
    queue_discord_notification({
        "type": "ticket_blacklist_add",
        "user_id": str(user_id)
    })
    
    return jsonify({"success": True, "message": "User added to blacklist"})

@app.route('/api/tickets/blacklist/remove', methods=['POST'])
@api_auth_required
@api_perm_required('tickets.blacklist')
def api_remove_from_blacklist():
    """Remove a user from the ticket blacklist"""
    data = request.json
    user_id = data.get("user_id")
    
    if not user_id:
        return jsonify({"error": "User ID required"}), 400
    
    ticket_data = load_ticket_log()
    blacklist = ticket_data.get("blacklist", [])
    
    # Find and remove user
    for i, entry in enumerate(blacklist):
        if str(entry.get("user_id")) == str(user_id):
            blacklist.pop(i)
            ticket_data["blacklist"] = blacklist
            save_ticket_log(ticket_data)
            
            # Queue Discord notification
            queue_discord_notification({
                "type": "ticket_blacklist_remove",
                "user_id": str(user_id)
            })
            
            return jsonify({"success": True, "message": "User removed from blacklist"})
    
    return jsonify({"error": "User not found in blacklist"}), 404

@app.route('/api/tickets/closed/<ticket_id>/delete', methods=['DELETE'])
@api_auth_required
@api_perm_required('tickets.delete_closed')
def api_delete_closed_ticket(ticket_id):
    """Delete a closed ticket from the log"""
    ticket_data = load_ticket_log()
    closed = ticket_data.get("closed", [])
    
    # Find and remove the ticket
    for i, ticket in enumerate(closed):
        if str(ticket.get("id")) == str(ticket_id):
            deleted_ticket = closed.pop(i)
            ticket_data["closed"] = closed
            save_ticket_log(ticket_data)
            return jsonify({
                "success": True, 
                "message": f"Ticket #{ticket_id} deleted",
                "deleted": deleted_ticket
            })
    
    return jsonify({"error": "Ticket not found in closed tickets"}), 404

@app.route('/api/tickets/closed/delete-all', methods=['DELETE'])
@api_auth_required
@api_perm_required('tickets.delete_closed')
def api_delete_all_closed_tickets():
    """Delete all closed tickets from the log"""
    ticket_data = load_ticket_log()
    deleted_count = len(ticket_data.get("closed", []))
    ticket_data["closed"] = []
    save_ticket_log(ticket_data)
    return jsonify({
        "success": True,
        "message": f"Deleted {deleted_count} closed tickets",
        "deleted_count": deleted_count
    })

@app.route('/api/tickets/<ticket_id>/message', methods=['POST'])
@api_auth_required
@api_perm_required('tickets.send_message')
def api_send_ticket_message(ticket_id):
    """Send a message to a ticket channel via the bot"""
    data = request.json or {}
    message = data.get("message", "").strip()
    mention_user = data.get("mention_user", True)
    index = data.get("index")
    
    if not message:
        return jsonify({"error": "Message is required"}), 400
    
    ticket_data = load_ticket_log()
    
    # Find the ticket
    ticket = None
    if index is not None and index < len(ticket_data.get("open", [])):
        ticket = ticket_data["open"][index]
    else:
        for t in ticket_data.get("open", []):
            if str(t.get("id")) == str(ticket_id):
                ticket = t
                break
    
    if not ticket:
        return jsonify({"error": "Ticket not found"}), 404
    
    sender_name = session.get('user_name', 'Dashboard Admin')
    
    # Queue Discord notification to send message
    queue_discord_notification({
        "type": "ticket_message",
        "channel_name": ticket.get("channel_name"),
        "message": message,
        "mention_user": mention_user,
        "user_id": ticket.get("user_id"),
        "sender": sender_name
    })
    
    return jsonify({"success": True, "message": "Message queued for delivery"})

@app.route('/api/tickets/<ticket_id>/assign', methods=['POST'])
@api_auth_required
@api_perm_required('tickets.assign')
def api_assign_ticket(ticket_id):
    """Assign a ticket to the current user"""
    data = request.json or {}
    index = data.get("index")
    
    ticket_data = load_ticket_log()
    assigned_to = session.get('user_name', 'Dashboard Admin')
    
    # Find and update the ticket
    updated = False
    if index is not None and index < len(ticket_data.get("open", [])):
        ticket_data["open"][index]["staff_assisting"] = assigned_to
        updated = True
        ticket = ticket_data["open"][index]
    else:
        for t in ticket_data.get("open", []):
            if str(t.get("id")) == str(ticket_id):
                t["staff_assisting"] = assigned_to
                ticket = t
                updated = True
                break
    
    if not updated:
        return jsonify({"error": "Ticket not found"}), 404
    
    save_ticket_log(ticket_data)
    
    # Queue Discord notification
    queue_discord_notification({
        "type": "ticket_assign",
        "channel_name": ticket.get("channel_name"),
        "assigned_to": assigned_to,
        "user_id": ticket.get("user_id")
    })
    
    return jsonify({"success": True, "message": f"Ticket assigned to {assigned_to}"})
