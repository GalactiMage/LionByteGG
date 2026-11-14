"""BoilerCraftGG Minecraft bot: settings, members, verified players, BoilerWatch, analytics.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta, timezone
from flask import jsonify, render_template, request, Response, send_file, session
import csv
import io
import os
import requests

from .core import (
    api_auth_required, api_perm_required, app, _APP_FILE, get_moderator_id, get_moderator_name,
    load_json_file, login_required, page_permission_required, save_json_file,
)


# ============ BoilerCraftGG Dashboard ============

BOILERCRAFT_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE)))), "BoilerCraftGG", "data")
BOILERCRAFT_TICKET_LOG = os.path.join(BOILERCRAFT_DATA_DIR, "ticket_log.json")
BOILERCRAFT_MEMBERS_CACHE = os.path.join(BOILERCRAFT_DATA_DIR, "members_cache.json")
BOILERCRAFT_USER_RECORDS_DIR = os.path.join(BOILERCRAFT_DATA_DIR, "user_records")
BOILERCRAFT_MODERATION_TEMPLATES = os.path.join(BOILERCRAFT_DATA_DIR, "moderation_templates.json")

def load_boilercraft_tickets():
    return load_json_file(BOILERCRAFT_TICKET_LOG, {"open": [], "closed": [], "blacklist": []})

def save_boilercraft_tickets(data):
    save_json_file(BOILERCRAFT_TICKET_LOG, data)

@app.route('/boilercraft/dashboard')
@login_required
@page_permission_required('page.boilercraft')
def boilercraft_dashboard():
    perms = list(session.get('dashboard_permissions', []))
    # Legacy admin gets full boilercraft access
    if session.get('legacy_login'):
        perms = perms + ['boilercraft.blacklist', 'boilercraft.settings']
    return render_template('boilercraft.html', bc_perms=perms)

@app.route('/boilercraft/faq')
@login_required
@page_permission_required('page.boilercraft_faq')
def boilercraft_faq():
    return render_template('boilercraft_faq.html')

@app.route('/api/boilercraft/server-status')
@api_auth_required
def api_boilercraft_server_status():
    """Fetch Minecraft server status from mcsrvstat.us API."""
    try:
        resp = requests.get('https://api.mcsrvstat.us/3/mc.esports.purdue.edu', timeout=5)
        data = resp.json()
        return jsonify({
            'success': True,
            'online': data.get('online', False),
            'ip': data.get('ip', ''),
            'port': data.get('port', 25565),
            'hostname': data.get('hostname', 'mc.esports.purdue.edu'),
            'players': {
                'online': data.get('players', {}).get('online', 0),
                'max': data.get('players', {}).get('max', 0),
                'list': [p.get('name', p) if isinstance(p, dict) else p for p in data.get('players', {}).get('list', [])][:50],
            },
            'version': data.get('version', 'Unknown'),
            'motd': data.get('motd', {}).get('clean', []),
            'icon': data.get('icon', ''),
            'software': data.get('software', ''),
        })
    except Exception as e:
        return jsonify({'success': False, 'online': False, 'error': str(e)})

@app.route('/api/boilercraft/tickets')
@api_auth_required
def api_boilercraft_tickets():
    data = load_boilercraft_tickets()
    return jsonify(data)

@app.route('/api/boilercraft/tickets/<ticket_id>/close', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.close_tickets')
def api_boilercraft_ticket_close(ticket_id):
    data = load_boilercraft_tickets()
    body = request.get_json() or {}
    reason = body.get('reason', 'Closed from dashboard')
    index = body.get('index')

    ticket = None
    if index is not None and 0 <= index < len(data.get('open', [])):
        ticket = data['open'][index]
        if str(ticket.get('id')) == str(ticket_id):
            data['open'].pop(index)
        else:
            ticket = None

    if not ticket:
        for i, t in enumerate(data.get('open', [])):
            if str(t.get('id')) == str(ticket_id):
                ticket = data['open'].pop(i)
                break

    if not ticket:
        return jsonify({"error": "Ticket not found"}), 404

    ticket['status'] = 'closed'
    ticket['closed_by'] = 'Dashboard'
    ticket['close_reason'] = reason
    ticket['closed_at'] = datetime.now(timezone.utc).isoformat()
    data.setdefault('closed', []).append(ticket)
    save_boilercraft_tickets(data)

    # Queue command for BoilerCraft bot (uses its own command queue)
    commands_list = load_json_file(BOILERCRAFT_COMMANDS_FILE, [])
    commands_list.append({
        "type": "ticket_close",
        "channel_name": ticket.get("channel_name"),
        "reason": reason,
        "user_id": ticket.get("user_id"),
        "status": "pending",
        "queued_at": datetime.now(timezone.utc).isoformat()
    })
    save_json_file(BOILERCRAFT_COMMANDS_FILE, commands_list)

    return jsonify({"success": True})

@app.route('/api/boilercraft/tickets/<ticket_id>/message', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.send_messages')
def api_boilercraft_ticket_message(ticket_id):
    data = load_boilercraft_tickets()
    body = request.get_json() or {}
    message = body.get('message', '')

    if not message:
        return jsonify({"error": "Message is required"}), 400

    ticket = None
    for t in data.get('open', []):
        if str(t.get('id')) == str(ticket_id):
            ticket = t
            break

    if not ticket:
        return jsonify({"error": "Ticket not found"}), 404

    # Queue command for BoilerCraft bot (uses its own command queue)
    commands_list = load_json_file(BOILERCRAFT_COMMANDS_FILE, [])
    commands_list.append({
        "type": "ticket_message",
        "channel_name": ticket.get("channel_name"),
        "message": message,
        "status": "pending",
        "queued_at": datetime.now(timezone.utc).isoformat()
    })
    save_json_file(BOILERCRAFT_COMMANDS_FILE, commands_list)

    return jsonify({"success": True})

@app.route('/api/boilercraft/tickets/blacklist/add', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.blacklist')
def api_boilercraft_blacklist_add():
    data = load_boilercraft_tickets()
    body = request.get_json() or {}
    user_id = body.get('user_id')
    username = body.get('username', 'Unknown')
    reason = body.get('reason', 'No reason provided')

    if not user_id:
        return jsonify({"error": "User ID is required"}), 400

    existing_ids = [str(entry.get("user_id")) for entry in data.get("blacklist", [])]
    if str(user_id) in existing_ids:
        return jsonify({"error": "User is already blacklisted"}), 400

    dashboard_user = session.get('dashboard_user', {}).get('username') or 'Dashboard'
    data.setdefault("blacklist", []).append({
        "user_id": str(user_id),
        "username": username,
        "reason": reason,
        "blacklisted_by": dashboard_user,
        "blacklisted_at": datetime.now(timezone.utc).isoformat()
    })
    save_boilercraft_tickets(data)
    return jsonify({"success": True})

@app.route('/api/boilercraft/tickets/blacklist/remove', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.blacklist')
def api_boilercraft_blacklist_remove():
    data = load_boilercraft_tickets()
    body = request.get_json() or {}
    user_id = body.get('user_id')

    if not user_id:
        return jsonify({"error": "User ID is required"}), 400

    original_len = len(data.get("blacklist", []))
    data["blacklist"] = [e for e in data.get("blacklist", []) if str(e.get("user_id")) != str(user_id)]

    if len(data["blacklist"]) == original_len:
        return jsonify({"error": "User not found in blacklist"}), 404

    save_boilercraft_tickets(data)
    return jsonify({"success": True})

@app.route('/api/boilercraft/tickets/closed/<ticket_id>/delete', methods=['DELETE'])
@api_auth_required
@api_perm_required('boilercraft.delete_closed')
def api_boilercraft_delete_closed(ticket_id):
    data = load_boilercraft_tickets()
    original_len = len(data.get("closed", []))
    data["closed"] = [t for t in data.get("closed", []) if str(t.get("id")) != str(ticket_id)]

    if len(data["closed"]) == original_len:
        return jsonify({"error": "Ticket not found"}), 404

    save_boilercraft_tickets(data)
    return jsonify({"success": True})

@app.route('/api/boilercraft/tickets/closed/delete-all', methods=['DELETE'])
@api_auth_required
@api_perm_required('boilercraft.delete_closed')
def api_boilercraft_delete_all_closed():
    data = load_boilercraft_tickets()
    count = len(data.get("closed", []))
    data["closed"] = []
    save_boilercraft_tickets(data)
    return jsonify({"success": True, "deleted": count})

# ---- BoilerCraftGG Settings API ----

BOILERCRAFT_CONFIG_FILE = os.path.join(BOILERCRAFT_DATA_DIR, "bot_config.json")
BOILERCRAFT_COMMANDS_FILE = os.path.join(BOILERCRAFT_DATA_DIR, "dashboard_commands.json")

BOILERCRAFT_FAQ_FILE = os.path.join(BOILERCRAFT_DATA_DIR, "faqs.json")

BOILERCRAFT_DEFAULT_CONFIG = {
    "staff_role_id": None,
    "ticket_panel_channel_id": None,
    "ticket_category_name": "MC Tickets",
    "ticket_channel_prefix": "mc-ticket-",
    "faq_channel_id": None,
    "support_categories": [
        {"label": "Player Support", "value": "Player Support", "emoji": "🎮", "description": "General gameplay help and questions"},
        {"label": "Server Bugs", "value": "Server Bugs", "emoji": "🐛", "description": "Report server issues or bugs"},
        {"label": "Report a Player", "value": "Report a Player", "emoji": "🛡️", "description": "Report rule-breaking behavior"},
        {"label": "Appeal / Unban", "value": "Appeal / Unban", "emoji": "⚖️", "description": "Appeal a ban or punishment"},
        {"label": "General Question", "value": "General Question", "emoji": "❓", "description": "Anything else not listed above"},
    ]
}

def load_boilercraft_config():
    data = load_json_file(BOILERCRAFT_CONFIG_FILE, BOILERCRAFT_DEFAULT_CONFIG)
    return {**BOILERCRAFT_DEFAULT_CONFIG, **data}

def save_boilercraft_config(data):
    save_json_file(BOILERCRAFT_CONFIG_FILE, data)

@app.route('/api/boilercraft/settings')
@api_auth_required
def api_boilercraft_settings_get():
    cfg = load_boilercraft_config()
    return jsonify(cfg)

@app.route('/api/boilercraft/settings', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.settings')
def api_boilercraft_settings_save():
    body = request.get_json() or {}
    cfg = load_boilercraft_config()

    # Update allowed fields
    allowed_fields = ["staff_role_id", "ticket_panel_channel_id", "ticket_category_name", "ticket_channel_prefix", "support_categories", "announce_channel_id", "minecraft_role_id", "faq_channel_id"]
    for field in allowed_fields:
        if field in body:
            cfg[field] = body[field]

    # Validate support_categories structure
    if "support_categories" in body:
        cats = body["support_categories"]
        if not isinstance(cats, list):
            return jsonify({"error": "support_categories must be a list"}), 400
        for cat in cats:
            if not isinstance(cat, dict) or "label" not in cat:
                return jsonify({"error": "Each category must have a 'label'"}), 400

    save_boilercraft_config(cfg)
    return jsonify({"success": True})

@app.route('/api/boilercraft/deploy-panel', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.deploy_panel')
def api_boilercraft_deploy_panel():
    cfg = load_boilercraft_config()
    channel_id = cfg.get("ticket_panel_channel_id")
    if not channel_id:
        return jsonify({"error": "No ticket panel channel configured. Set it in Settings first."}), 400

    # Queue a deploy command for the BoilerCraft bot to pick up
    try:
        commands_list = load_json_file(BOILERCRAFT_COMMANDS_FILE, [])
        commands_list.append({
            "type": "deploy_panel",
            "channel_id": int(channel_id),
            "status": "pending",
            "queued_at": datetime.now(timezone.utc).isoformat()
        })
        save_json_file(BOILERCRAFT_COMMANDS_FILE, commands_list)
    except Exception as e:
        return jsonify({"error": f"Failed to queue command: {str(e)}"}), 500

    return jsonify({"success": True, "message": "Panel deployment queued. The bot will deploy it shortly."})

@app.route('/api/boilercraft/refresh-panel', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.deploy_panel')
def api_boilercraft_refresh_panel():
    cfg = load_boilercraft_config()
    channel_id = cfg.get("ticket_panel_channel_id")
    if not channel_id:
        return jsonify({"error": "No ticket panel channel configured."}), 400

    try:
        commands_list = load_json_file(BOILERCRAFT_COMMANDS_FILE, [])
        commands_list.append({
            "type": "refresh_panel",
            "channel_id": int(channel_id),
            "status": "pending",
            "queued_at": datetime.now(timezone.utc).isoformat()
        })
        save_json_file(BOILERCRAFT_COMMANDS_FILE, commands_list)
    except Exception as e:
        return jsonify({"error": f"Failed to queue command: {str(e)}"}), 500

    return jsonify({"success": True, "message": "Panel refresh queued. The bot will update it shortly."})

# =========================================================================
# BoilerCraftGG FAQ API endpoints
# =========================================================================

def load_boilercraft_faqs():
    return load_json_file(BOILERCRAFT_FAQ_FILE, [])

def save_boilercraft_faqs(data):
    save_json_file(BOILERCRAFT_FAQ_FILE, data)

@app.route('/api/boilercraft/faqs')
@api_auth_required
def api_boilercraft_faqs_get():
    faqs = load_boilercraft_faqs()
    return jsonify(faqs)

@app.route('/api/boilercraft/faqs', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.faq_manage')
def api_boilercraft_faqs_add():
    body = request.get_json() or {}
    question = body.get('question', '').strip()
    answer = body.get('answer', '').strip()

    if not question or not answer:
        return jsonify({"error": "Question and answer are required"}), 400

    cfg = load_boilercraft_config()
    faq_channel_id = cfg.get("faq_channel_id")
    if not faq_channel_id:
        return jsonify({"error": "No FAQ channel configured. Set it first."}), 400

    faqs = load_boilercraft_faqs()
    new_faq = {
        "question": question,
        "answer": answer,
        "message_id": None
    }
    faqs.append(new_faq)
    save_boilercraft_faqs(faqs)

    # Queue bot command to post the FAQ embed
    faq_index = len(faqs) - 1
    commands_list = load_json_file(BOILERCRAFT_COMMANDS_FILE, [])
    commands_list.append({
        "type": "faq_post",
        "faq_index": faq_index,
        "channel_id": int(faq_channel_id),
        "status": "pending",
        "queued_at": datetime.now(timezone.utc).isoformat()
    })
    save_json_file(BOILERCRAFT_COMMANDS_FILE, commands_list)

    return jsonify({"success": True})

@app.route('/api/boilercraft/faqs/<int:index>', methods=['PUT'])
@api_auth_required
@api_perm_required('boilercraft.faq_manage')
def api_boilercraft_faqs_edit(index):
    body = request.get_json() or {}
    question = body.get('question', '').strip()
    answer = body.get('answer', '').strip()

    if not question or not answer:
        return jsonify({"error": "Question and answer are required"}), 400

    cfg = load_boilercraft_config()
    faq_channel_id = cfg.get("faq_channel_id")
    if not faq_channel_id:
        return jsonify({"error": "No FAQ channel configured."}), 400

    faqs = load_boilercraft_faqs()
    if index < 0 or index >= len(faqs):
        return jsonify({"error": "FAQ not found"}), 404

    faqs[index]["question"] = question
    faqs[index]["answer"] = answer
    save_boilercraft_faqs(faqs)

    # Queue bot command to edit the FAQ embed
    commands_list = load_json_file(BOILERCRAFT_COMMANDS_FILE, [])
    commands_list.append({
        "type": "faq_edit",
        "faq_index": index,
        "channel_id": int(faq_channel_id),
        "message_id": faqs[index].get("message_id"),
        "status": "pending",
        "queued_at": datetime.now(timezone.utc).isoformat()
    })
    save_json_file(BOILERCRAFT_COMMANDS_FILE, commands_list)

    return jsonify({"success": True})

@app.route('/api/boilercraft/faqs/<int:index>', methods=['DELETE'])
@api_auth_required
@api_perm_required('boilercraft.faq_manage')
def api_boilercraft_faqs_delete(index):
    cfg = load_boilercraft_config()
    faq_channel_id = cfg.get("faq_channel_id")

    faqs = load_boilercraft_faqs()
    if index < 0 or index >= len(faqs):
        return jsonify({"error": "FAQ not found"}), 404

    removed = faqs.pop(index)
    save_boilercraft_faqs(faqs)

    # Queue bot command to delete the message and re-number remaining
    commands_list = load_json_file(BOILERCRAFT_COMMANDS_FILE, [])
    commands_list.append({
        "type": "faq_delete",
        "message_id": removed.get("message_id"),
        "channel_id": int(faq_channel_id) if faq_channel_id else None,
        "status": "pending",
        "queued_at": datetime.now(timezone.utc).isoformat()
    })
    # Also queue a full re-number to update all remaining FAQ embeds
    commands_list.append({
        "type": "faq_renumber",
        "channel_id": int(faq_channel_id) if faq_channel_id else None,
        "status": "pending",
        "queued_at": datetime.now(timezone.utc).isoformat()
    })
    save_json_file(BOILERCRAFT_COMMANDS_FILE, commands_list)

    return jsonify({"success": True})

# ============ BoilerCraftGG Verified Players ============

BOILERCRAFT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE)))), "BoilerCraftGG", "data", "boilercraft.db")

@app.route('/boilercraft/verified-players')
@login_required
@page_permission_required('page.boilercraft')
def boilercraft_verified_players():
    return render_template('boilercraft_verified_players.html')

@app.route('/api/boilercraft/verified-players')
@api_auth_required
def api_boilercraft_verified_players():
    """Return all verified players from the BoilerCraft SQLite database."""
    import sqlite3
    players = []
    if os.path.exists(BOILERCRAFT_DB_PATH):
        conn = sqlite3.connect(BOILERCRAFT_DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            cursor = conn.execute("SELECT discord_id, minecraft_username, minecraft_uuid, first_name, email, campus, verified_at FROM verified_users ORDER BY verified_at DESC")
            for row in cursor:
                players.append({
                    "discord_id": str(row["discord_id"]),
                    "minecraft_username": row["minecraft_username"],
                    "minecraft_uuid": row["minecraft_uuid"],
                    "first_name": row["first_name"],
                    "email": row["email"],
                    "campus": row["campus"],
                    "verified_at": row["verified_at"],
                })
        finally:
            conn.close()

    # Enrich with Discord display names from members cache
    members_data = load_json_file(BOILERCRAFT_MEMBERS_CACHE, [])
    members_map = {str(m.get("id", "")): m for m in members_data}
    for p in players:
        member = members_map.get(p["discord_id"])
        if member:
            p["discord_name"] = member.get("display_name") or member.get("name", "Unknown")
            p["discord_avatar"] = member.get("avatar_url", "")
        else:
            p["discord_name"] = f"User#{p['discord_id'][-4:]}"
            p["discord_avatar"] = ""

    return jsonify({"players": players, "total": len(players)})

@app.route('/api/boilercraft/verified-players/export')
@api_auth_required
def api_boilercraft_verified_players_export():
    """Export verified players as Excel."""
    import sqlite3
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    players = []
    if os.path.exists(BOILERCRAFT_DB_PATH):
        conn = sqlite3.connect(BOILERCRAFT_DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            cursor = conn.execute("SELECT discord_id, minecraft_username, first_name, email, campus, verified_at FROM verified_users ORDER BY verified_at DESC")
            for row in cursor:
                players.append(dict(row))
        finally:
            conn.close()

    members_data = load_json_file(BOILERCRAFT_MEMBERS_CACHE, [])
    members_map = {str(m.get("id", "")): m for m in members_data}

    wb = Workbook()
    ws = wb.active
    ws.title = "Verified Players"
    ws.sheet_properties.tabColor = "CFA630"

    header_font = Font(name="Segoe UI", bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="CFA630", end_color="CFA630", fill_type="solid")
    header_align = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style="thin", color="3a3a4a"),
        right=Side(style="thin", color="3a3a4a"),
        top=Side(style="thin", color="3a3a4a"),
        bottom=Side(style="thin", color="3a3a4a"),
    )
    alt_fill = PatternFill(start_color="2a2a3a", end_color="2a2a3a", fill_type="solid")

    headers = ["Discord Name", "Minecraft IGN", "First Name", "Email", "Campus", "Verified Date"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = thin_border
    ws.freeze_panes = "A2"

    data_font = Font(name="Segoe UI", size=10, color="e0e0e0")
    for i, p in enumerate(players, 2):
        member = members_map.get(str(p["discord_id"]))
        discord_name = (member.get("display_name") or member.get("name", "Unknown")) if member else f"User#{str(p['discord_id'])[-4:]}"
        verified_str = ""
        if p["verified_at"]:
            try:
                dt = datetime.fromisoformat(str(p["verified_at"]).replace("Z", "+00:00"))
                verified_str = dt.strftime("%B %d, %Y %I:%M %p")
            except Exception:
                verified_str = str(p["verified_at"])
        row_data = [discord_name, p["minecraft_username"], p.get("first_name", ""), p.get("email", ""), p.get("campus", ""), verified_str]
        for col, val in enumerate(row_data, 1):
            cell = ws.cell(row=i, column=col, value=val or "")
            cell.font = data_font
            cell.border = thin_border
            if i % 2 == 0:
                cell.fill = alt_fill

    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 18
    ws.column_dimensions["D"].width = 30
    ws.column_dimensions["E"].width = 22
    ws.column_dimensions["F"].width = 24

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return send_file(output, download_name=f"verified_players_{datetime.now().strftime('%Y%m%d')}.xlsx",
                     as_attachment=True, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ============ BoilerWatch (Chat Monitor Flagged Logs) ============

BOILERWATCH_LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE)))), "BoilerCraftGG", "data", "flagged_log.json")
BOILERWATCH_CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE)))), "BoilerCraftGG", "data", "chat_monitor_config.json")
BOILERWATCH_WORDS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE)))), "BoilerCraftGG", "data", "flagged_words.json")

@app.route('/boilercraft/boilerwatch')
@login_required
@page_permission_required('page.boilercraft')
def boilercraft_boilerwatch():
    return render_template('boilercraft_boilerwatch.html')

@app.route('/api/boilercraft/boilerwatch/logs')
@api_auth_required
def api_boilerwatch_logs():
    """Return all flagged chat logs."""
    logs = load_json_file(BOILERWATCH_LOG_FILE, [])
    return jsonify(logs)

@app.route('/api/boilercraft/boilerwatch/stats')
@api_auth_required
def api_boilerwatch_stats():
    """Return stats for BoilerWatch dashboard."""
    logs = load_json_file(BOILERWATCH_LOG_FILE, [])
    config = load_json_file(BOILERWATCH_CONFIG_FILE, {})
    words = load_json_file(BOILERWATCH_WORDS_FILE, {"words": []})

    total = len(logs)
    whispers = sum(1 for l in logs if l.get("type") == "Whisper")
    public = total - whispers

    # Unique players flagged
    players = set(l.get("player", "") for l in logs)

    # Most flagged words
    word_counts = {}
    for l in logs:
        for w in l.get("flagged_words", []):
            word_counts[w] = word_counts.get(w, 0) + 1
    top_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)[:10]

    # Most flagged players
    player_counts = {}
    for l in logs:
        p = l.get("player", "Unknown")
        player_counts[p] = player_counts.get(p, 0) + 1
    top_players = sorted(player_counts.items(), key=lambda x: x[1], reverse=True)[:10]

    # Today's count
    today_str = datetime.now().strftime("%Y-%m-%d")
    today_count = sum(1 for l in logs if l.get("timestamp", "").startswith(today_str))

    return jsonify({
        "total": total,
        "whispers": whispers,
        "public": public,
        "unique_players": len(players),
        "today": today_count,
        "enabled": config.get("enabled", True),
        "flagged_words": words.get("words", []),
        "top_words": top_words,
        "top_players": top_players,
        "servers": config.get("servers", {})
    })

@app.route('/api/boilercraft/boilerwatch/logs/clear', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.admin')
def api_boilerwatch_clear_logs():
    """Clear all flagged logs."""
    save_json_file(BOILERWATCH_LOG_FILE, [])
    return jsonify({"success": True})

# ============ BoilerCraftGG Members ============

@app.route('/boilercraft/members')
@login_required
@page_permission_required('page.boilercraft')
def boilercraft_members():
    return render_template('boilercraft_members.html')

@app.route('/api/boilercraft/members')
@api_auth_required
def api_boilercraft_members():
    """Get all members from the BoilerCraftGG members cache"""
    members = load_json_file(BOILERCRAFT_MEMBERS_CACHE, [])
    return jsonify(members)

@app.route('/api/boilercraft/members/<user_id>')
@api_auth_required
def api_boilercraft_member_detail(user_id):
    """Get detailed info for a specific BoilerCraftGG member"""
    members = load_json_file(BOILERCRAFT_MEMBERS_CACHE, [])
    member = next((m for m in members if str(m.get('id')) == str(user_id)), None)
    
    if not member:
        return jsonify({"error": "Member not found"}), 404
    
    # Get user's moderation records
    records = load_json_file(os.path.join(BOILERCRAFT_USER_RECORDS_DIR, f"{user_id}_record.json"), [])
    
    # Get verification data from SQLite database
    import sqlite3
    verification = None
    if os.path.exists(BOILERCRAFT_DB_PATH):
        try:
            conn = sqlite3.connect(BOILERCRAFT_DB_PATH, timeout=10)
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT discord_id, minecraft_username, minecraft_uuid, first_name, email, phone, campus, verified_at FROM verified_users WHERE discord_id = ?",
                (int(user_id),)
            )
            row = cursor.fetchone()
            if row:
                verification = {
                    "discord_id": str(row["discord_id"]),
                    "minecraft_username": row["minecraft_username"],
                    "minecraft_uuid": row["minecraft_uuid"],
                    "first_name": row["first_name"],
                    "email": row["email"],
                    "phone": row["phone"],
                    "campus": row["campus"],
                    "verified_at": row["verified_at"],
                }
            conn.close()
        except Exception:
            pass
    
    return jsonify({
        "member": member,
        "records": records,
        "verification": verification
    })

@app.route('/api/boilercraft/members/<user_id>/action', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.admin')
def api_boilercraft_member_action(user_id):
    """Queue a moderation action for a BoilerCraftGG member"""
    data = request.json
    action = data.get('action')
    reason = data.get('reason', 'No reason provided')
    duration = data.get('duration')
    
    if action not in ['kick', 'ban', 'timeout', 'unban', 'warn']:
        return jsonify({"success": False, "message": "Invalid action"})
    
    moderator_name = get_moderator_name()
    moderator_id = get_moderator_id()
    
    members = load_json_file(BOILERCRAFT_MEMBERS_CACHE, [])
    target_member = next((m for m in members if str(m.get('id')) == str(user_id)), None)
    target_name = target_member.get('display_name') or target_member.get('name') if target_member else f"User {user_id}"
    
    if action == 'warn':
        os.makedirs(BOILERCRAFT_USER_RECORDS_DIR, exist_ok=True)
        record_file = os.path.join(BOILERCRAFT_USER_RECORDS_DIR, f"{user_id}_record.json")
        records = load_json_file(record_file, [])
        
        records.append({
            "user_id": str(user_id),
            "type": "Violation",
            "reason": reason,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "moderator": moderator_name,
            "moderator_id": moderator_id,
            "source": "website"
        })
        
        save_json_file(record_file, records)
        
        return jsonify({
            "success": True,
            "message": f"Violation issued to {target_name} and added to their record."
        })
    
    # For kick/ban/timeout/unban - queue for BoilerCraftGG bot
    commands_list = load_json_file(BOILERCRAFT_COMMANDS_FILE, [])
    commands_list.append({
        "type": f"member_{action}",
        "user_id": str(user_id),
        "reason": reason,
        "duration": duration,
        "moderator": moderator_name,
        "moderator_id": moderator_id,
        "status": "pending",
        "queued_at": datetime.now(timezone.utc).isoformat()
    })
    save_json_file(BOILERCRAFT_COMMANDS_FILE, commands_list)
    
    return jsonify({
        "success": True,
        "message": f"Action '{action}' queued for {target_name}. The bot will process this action."
    })

@app.route('/api/boilercraft/send-dm', methods=['POST'])
@api_auth_required
@api_perm_required('boilercraft.send_messages')
def api_boilercraft_send_dm():
    """Send a DM to a user via the BoilerCraftGG bot"""
    data = request.get_json()
    user_id = data.get('user_id')
    message = data.get('message', '')
    
    if not user_id:
        return jsonify({"success": False, "message": "User ID is required"})
    if not message.strip():
        return jsonify({"success": False, "message": "Message cannot be empty"})
    
    moderator = get_moderator_name()
    
    commands_list = load_json_file(BOILERCRAFT_COMMANDS_FILE, [])
    commands_list.append({
        "type": "send_dm",
        "user_id": str(user_id),
        "message": message,
        "moderator": moderator,
        "status": "pending",
        "queued_at": datetime.now(timezone.utc).isoformat()
    })
    save_json_file(BOILERCRAFT_COMMANDS_FILE, commands_list)
    
    members = load_json_file(BOILERCRAFT_MEMBERS_CACHE, [])
    member = next((m for m in members if str(m.get('id')) == str(user_id)), None)
    target_name = member.get('display_name') or member.get('name') if member else f"User {user_id}"
    
    return jsonify({"success": True, "message": f"DM queued for delivery to {target_name}"})

@app.route('/api/boilercraft/moderation/templates')
@api_auth_required
def api_boilercraft_moderation_templates():
    """Get moderation reason templates for BoilerCraftGG"""
    templates_data = load_json_file(BOILERCRAFT_MODERATION_TEMPLATES, {"templates": [], "categories": []})
    
    all_templates = templates_data.get("templates", []) + templates_data.get("custom_templates", [])
    
    return jsonify({
        "templates": all_templates,
        "categories": templates_data.get("categories", [])
    })

# ============ BoilerCraftGG Server Analytics ============

BOILERCRAFT_ANALYTICS_FILE = os.path.join(BOILERCRAFT_DATA_DIR, "server_analytics.json")

@app.route('/boilercraft/analytics')
@login_required
@page_permission_required('page.boilercraft')
def boilercraft_analytics():
    return render_template('boilercraft_analytics.html')

@app.route('/api/boilercraft/analytics')
@api_auth_required
def api_boilercraft_analytics():
    """Return server analytics data, optionally filtered by range."""
    data = load_json_file(BOILERCRAFT_ANALYTICS_FILE, [])
    return jsonify({"data": data})

@app.route('/api/boilercraft/analytics/export')
@api_auth_required
def api_boilercraft_analytics_export():
    """Export analytics data as an Excel (.xlsx) file."""
    range_param = request.args.get('range', '30d')
    range_hours = {'24h': 24, '7d': 168, '14d': 336, '30d': 720}.get(range_param, 720)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=range_hours)

    data = load_json_file(BOILERCRAFT_ANALYTICS_FILE, [])
    filtered = [d for d in data if datetime.fromisoformat(d['timestamp'].replace('Z', '+00:00')) >= cutoff]

    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    except ImportError:
        # Fallback to CSV if openpyxl is not installed
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Timestamp', 'Online', 'Players Online', 'Players Max', 'Player Names'])
        for entry in filtered:
            writer.writerow([
                entry.get('timestamp', ''),
                entry.get('online', False),
                entry.get('players_online', 0),
                entry.get('players_max', 0),
                ', '.join(entry.get('player_names', []))
            ])
        output.seek(0)
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename=boilercraft_analytics_{range_param}.csv'}
        )

    from openpyxl.chart import LineChart, BarChart, Reference
    from openpyxl.chart.series import SeriesLabel
    from openpyxl.chart.label import DataLabelList
    from openpyxl.utils import get_column_letter

    wb = Workbook()

    # ── Shared styles ──
    BRAND_COLOR = "5865F2"
    BRAND_DARK  = "4752C4"
    ACCENT_GREEN = "57F287"
    ACCENT_RED   = "ED4245"

    title_font     = Font(bold=True, color="FFFFFF", size=14)
    subtitle_font  = Font(bold=True, color="333333", size=11)
    header_font    = Font(bold=True, color="FFFFFF", size=11)
    header_fill    = PatternFill(start_color=BRAND_COLOR, end_color=BRAND_COLOR, fill_type="solid")
    header_fill_dk = PatternFill(start_color=BRAND_DARK, end_color=BRAND_DARK, fill_type="solid")
    stripe_fill    = PatternFill(start_color="F2F3F5", end_color="F2F3F5", fill_type="solid")
    online_fill    = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    offline_fill   = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    stat_value_font = Font(bold=True, color=BRAND_COLOR, size=20)
    stat_label_font = Font(color="666666", size=10)
    thin_border = Border(
        left=Side(style='thin', color='E0E0E0'),
        right=Side(style='thin', color='E0E0E0'),
        top=Side(style='thin', color='E0E0E0'),
        bottom=Side(style='thin', color='E0E0E0')
    )
    center_align = Alignment(horizontal='center', vertical='center')
    wrap_align   = Alignment(horizontal='center', vertical='center', wrap_text=True)

    def _apply_header_row(ws, headers, widths, row=1, fill=None):
        """Apply styled header row to a worksheet."""
        _fill = fill or header_fill
        for col, (hdr, w) in enumerate(zip(headers, widths), 1):
            cell = ws.cell(row=row, column=col, value=hdr)
            cell.font = header_font
            cell.fill = _fill
            cell.alignment = center_align
            cell.border = thin_border
            ws.column_dimensions[get_column_letter(col)].width = w
        ws.freeze_panes = ws.cell(row=row + 1, column=1).coordinate

    def _write_data_row(ws, row, values, is_striped=False):
        """Write a row of data with optional striping."""
        for col, val in enumerate(values, 1):
            cell = ws.cell(row=row, column=col, value=val)
            cell.border = thin_border
            cell.alignment = Alignment(horizontal='center')
            if is_striped:
                cell.fill = stripe_fill

    # ── Pre-compute all analytics ──
    hour_buckets = {h: [] for h in range(24)}
    day_buckets = {}
    player_stats = {}
    total_online_checks = 0
    total_offline_checks = 0
    all_counts = []

    for entry in filtered:
        count = entry.get('players_online', 0)
        all_counts.append(count)
        if entry.get('online'):
            total_online_checks += 1
        else:
            total_offline_checks += 1
        try:
            ts = datetime.fromisoformat(entry['timestamp'].replace('Z', '+00:00'))
            hour_buckets[ts.hour].append(count)
            day_key = ts.strftime('%Y-%m-%d')
            if day_key not in day_buckets:
                day_buckets[day_key] = {'counts': [], 'players': set()}
            day_buckets[day_key]['counts'].append(count)
            for name in entry.get('player_names', []):
                day_buckets[day_key]['players'].add(name)
        except (ValueError, KeyError):
            pass
        for name in entry.get('player_names', []):
            if name not in player_stats:
                player_stats[name] = {'count': 0, 'last_seen': entry['timestamp']}
            player_stats[name]['count'] += 1
            if entry['timestamp'] > player_stats[name]['last_seen']:
                player_stats[name]['last_seen'] = entry['timestamp']

    peak_players = max(all_counts) if all_counts else 0
    avg_players  = round(sum(all_counts) / len(all_counts), 1) if all_counts else 0
    total_unique = len(player_stats)
    uptime_pct   = round((total_online_checks / len(filtered)) * 100, 1) if filtered else 0
    peak_hour_val = 0
    peak_hour_label = "N/A"
    for h in range(24):
        arr = hour_buckets[h]
        if arr and (sum(arr) / len(arr)) > peak_hour_val:
            peak_hour_val = sum(arr) / len(arr)
            peak_hour_label = f"{h % 12 or 12}:00 {'AM' if h < 12 else 'PM'}"

    range_labels = {'24h': 'Last 24 Hours', '7d': 'Last 7 Days', '14d': 'Last 14 Days', '30d': 'Last 30 Days'}
    report_title = range_labels.get(range_param, 'Last 30 Days')

    # ════════════════════════════════════════════════════
    # Sheet 1: Executive Summary / Dashboard
    # ════════════════════════════════════════════════════
    ws_dash = wb.active
    ws_dash.title = "Dashboard"
    ws_dash.sheet_properties.tabColor = BRAND_COLOR

    # Title banner
    ws_dash.merge_cells('A1:H2')
    title_cell = ws_dash['A1']
    title_cell.value = f"BoilerCraft Server Analytics — {report_title}"
    title_cell.font = Font(bold=True, color="FFFFFF", size=18)
    title_cell.fill = PatternFill(start_color=BRAND_COLOR, end_color=BRAND_DARK, fill_type="solid")
    title_cell.alignment = Alignment(horizontal='center', vertical='center')

    ws_dash.merge_cells('A3:H3')
    gen_cell = ws_dash['A3']
    gen_cell.value = f"Generated {datetime.now(timezone.utc).strftime('%B %d, %Y at %I:%M %p UTC')}  •  {len(filtered)} data points"
    gen_cell.font = Font(italic=True, color="888888", size=10)
    gen_cell.alignment = Alignment(horizontal='center')

    # KPI Cards (row 5-7)
    kpi_data = [
        ("Peak Players", str(peak_players)),
        ("Avg Players", str(avg_players)),
        ("Unique Players", str(total_unique)),
        ("Server Uptime", f"{uptime_pct}%"),
        ("Peak Hour", peak_hour_label),
        ("Days Tracked", str(len(day_buckets))),
    ]
    for i, (label, value) in enumerate(kpi_data):
        col = i + 1
        ws_dash.column_dimensions[get_column_letter(col)].width = 18
        # Value cell
        val_cell = ws_dash.cell(row=5, column=col, value=value)
        val_cell.font = stat_value_font
        val_cell.alignment = center_align
        val_cell.border = Border(
            left=Side(style='thin', color='E0E0E0'),
            right=Side(style='thin', color='E0E0E0'),
            top=Side(style='medium', color=BRAND_COLOR),
        )
        # Label cell
        lbl_cell = ws_dash.cell(row=6, column=col, value=label)
        lbl_cell.font = stat_label_font
        lbl_cell.alignment = center_align
        lbl_cell.border = Border(
            left=Side(style='thin', color='E0E0E0'),
            right=Side(style='thin', color='E0E0E0'),
            bottom=Side(style='thin', color='E0E0E0'),
        )

    # Mini daily table on dashboard (row 8+)
    ws_dash.cell(row=8, column=1, value="Daily Overview").font = subtitle_font
    dash_headers = ['Date', 'Peak', 'Average', 'Unique Players', 'Uptime %', 'Samples']
    dash_widths  = [14, 10, 10, 16, 12, 10]
    for col, (hdr, w) in enumerate(zip(dash_headers, dash_widths), 1):
        cell = ws_dash.cell(row=9, column=col, value=hdr)
        cell.font = header_font
        cell.fill = header_fill_dk
        cell.alignment = center_align
        cell.border = thin_border
        ws_dash.column_dimensions[get_column_letter(col)].width = max(w, ws_dash.column_dimensions[get_column_letter(col)].width)

    sorted_days = sorted(day_buckets.keys())
    for r, day in enumerate(sorted_days, 10):
        info = day_buckets[day]
        day_online = sum(1 for e in filtered
                         if e.get('online') and e.get('timestamp', '').startswith(day))
        day_total = len(info['counts'])
        day_uptime = round((day_online / day_total) * 100, 1) if day_total else 0
        vals = [
            day,
            max(info['counts']) if info['counts'] else 0,
            round(sum(info['counts']) / len(info['counts']), 1) if info['counts'] else 0,
            len(info['players']),
            f"{day_uptime}%",
            day_total,
        ]
        _write_data_row(ws_dash, r, vals, is_striped=(r % 2 == 0))

    ws_dash.freeze_panes = 'A10'

    # ════════════════════════════════════════════════════
    # Sheet 2: Player Timeline (with Line Chart)
    # ════════════════════════════════════════════════════
    ws_timeline = wb.create_sheet("Player Timeline")
    ws_timeline.sheet_properties.tabColor = "57F287"

    tl_headers = ['Timestamp (UTC)', 'Players Online', 'Server Status']
    tl_widths  = [26, 16, 16]
    _apply_header_row(ws_timeline, tl_headers, tl_widths)

    for r, entry in enumerate(filtered, 2):
        ts_str = entry.get('timestamp', '')
        try:
            ts_dt = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
            display_ts = ts_dt.strftime('%Y-%m-%d %I:%M %p')
        except (ValueError, AttributeError):
            display_ts = ts_str
        online = entry.get('online', False)
        status_text = 'Online' if online else 'Offline'

        ws_timeline.cell(row=r, column=1, value=display_ts).border = thin_border
        c2 = ws_timeline.cell(row=r, column=2, value=entry.get('players_online', 0))
        c2.border = thin_border
        c2.alignment = center_align
        c3 = ws_timeline.cell(row=r, column=3, value=status_text)
        c3.border = thin_border
        c3.alignment = center_align
        c3.fill = online_fill if online else offline_fill
        if r % 2 == 0:
            ws_timeline.cell(row=r, column=1).fill = stripe_fill

    # Player Count Line Chart
    if len(filtered) > 1:
        chart = LineChart()
        chart.title = "Player Count Over Time"
        chart.style = 10
        chart.y_axis.title = "Players Online"
        chart.x_axis.title = "Time"
        chart.width = 32
        chart.height = 16
        chart.y_axis.numFmt = '0'
        chart.legend = None

        data_ref = Reference(ws_timeline, min_col=2, min_row=1, max_row=len(filtered) + 1)
        cats_ref = Reference(ws_timeline, min_col=1, min_row=2, max_row=len(filtered) + 1)
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)

        # Style the line
        s = chart.series[0]
        s.graphicalProperties.line.solidFill = BRAND_COLOR
        s.graphicalProperties.line.width = 22000  # ~2pt
        s.smooth = True

        # Place chart below data or at a reasonable position
        chart_row = min(len(filtered) + 3, 35)
        ws_timeline.add_chart(chart, f"A{chart_row}")

    # ════════════════════════════════════════════════════
    # Sheet 3: Peak Hours (with Bar Chart)
    # ════════════════════════════════════════════════════
    ws_hourly = wb.create_sheet("Peak Hours")
    ws_hourly.sheet_properties.tabColor = "FEE75C"

    h_headers = ['Hour (UTC)', 'Avg Players', 'Peak Players', 'Data Points']
    h_widths  = [14, 14, 14, 14]
    _apply_header_row(ws_hourly, h_headers, h_widths)

    for hour in range(24):
        row = hour + 2
        arr = hour_buckets[hour]
        h_label = f"{hour % 12 or 12}:00 {'AM' if hour < 12 else 'PM'}"
        avg_val = round(sum(arr) / len(arr), 1) if arr else 0
        peak_val = max(arr) if arr else 0
        _write_data_row(ws_hourly, row, [h_label, avg_val, peak_val, len(arr)], is_striped=(row % 2 == 0))

    # Peak Hours Bar Chart
    bar_chart = BarChart()
    bar_chart.type = "col"
    bar_chart.title = "Average Players by Hour (UTC)"
    bar_chart.style = 10
    bar_chart.y_axis.title = "Players"
    bar_chart.x_axis.title = "Hour of Day"
    bar_chart.width = 32
    bar_chart.height = 16
    bar_chart.y_axis.numFmt = '0'

    avg_ref  = Reference(ws_hourly, min_col=2, min_row=1, max_row=26)
    peak_ref = Reference(ws_hourly, min_col=3, min_row=1, max_row=26)
    cats_ref = Reference(ws_hourly, min_col=1, min_row=2, max_row=26)

    bar_chart.add_data(avg_ref, titles_from_data=True)
    bar_chart.add_data(peak_ref, titles_from_data=True)
    bar_chart.set_categories(cats_ref)

    bar_chart.series[0].graphicalProperties.solidFill = BRAND_COLOR
    bar_chart.series[1].graphicalProperties.solidFill = ACCENT_GREEN
    bar_chart.series[1].graphicalProperties.line.solidFill = ACCENT_GREEN

    ws_hourly.add_chart(bar_chart, "A28")

    # ════════════════════════════════════════════════════
    # Sheet 4: Daily Summary (with Line Chart)
    # ════════════════════════════════════════════════════
    ws_daily = wb.create_sheet("Daily Summary")
    ws_daily.sheet_properties.tabColor = "EB459E"

    d_headers = ['Date', 'Peak Players', 'Avg Players', 'Unique Players', 'Data Points']
    d_widths  = [14, 14, 14, 16, 14]
    _apply_header_row(ws_daily, d_headers, d_widths)

    for r, day in enumerate(sorted_days, 2):
        info = day_buckets[day]
        peak = max(info['counts']) if info['counts'] else 0
        avg  = round(sum(info['counts']) / len(info['counts']), 1) if info['counts'] else 0
        _write_data_row(ws_daily, r, [day, peak, avg, len(info['players']), len(info['counts'])], is_striped=(r % 2 == 0))

    # Daily Summary Chart
    if len(sorted_days) > 1:
        daily_chart = LineChart()
        daily_chart.title = "Daily Player Trends"
        daily_chart.style = 10
        daily_chart.y_axis.title = "Players"
        daily_chart.x_axis.title = "Date"
        daily_chart.width = 32
        daily_chart.height = 16
        daily_chart.y_axis.numFmt = '0'

        day_count = len(sorted_days)
        peak_ref = Reference(ws_daily, min_col=2, min_row=1, max_row=day_count + 1)
        avg_ref  = Reference(ws_daily, min_col=3, min_row=1, max_row=day_count + 1)
        cats_ref = Reference(ws_daily, min_col=1, min_row=2, max_row=day_count + 1)

        daily_chart.add_data(peak_ref, titles_from_data=True)
        daily_chart.add_data(avg_ref, titles_from_data=True)
        daily_chart.set_categories(cats_ref)

        daily_chart.series[0].graphicalProperties.line.solidFill = ACCENT_RED
        daily_chart.series[0].graphicalProperties.line.width = 22000
        daily_chart.series[1].graphicalProperties.line.solidFill = BRAND_COLOR
        daily_chart.series[1].graphicalProperties.line.width = 22000

        chart_row = day_count + 3
        ws_daily.add_chart(daily_chart, f"A{chart_row}")

    # ════════════════════════════════════════════════════
    # Sheet 5: Player Leaderboard
    # ════════════════════════════════════════════════════
    ws_players = wb.create_sheet("Player Leaderboard")
    ws_players.sheet_properties.tabColor = "ED4245"

    p_headers = ['Rank', 'Player Name', 'Times Seen', 'Est. Play Time', 'Last Seen (UTC)']
    p_widths  = [8, 22, 14, 16, 24]
    _apply_header_row(ws_players, p_headers, p_widths)

    sorted_players = sorted(player_stats.items(), key=lambda x: x[1]['count'], reverse=True)
    for r, (name, info) in enumerate(sorted_players, 2):
        # Each data point ≈ 5 min interval
        est_minutes = info['count'] * 5
        if est_minutes >= 60:
            est_time = f"{est_minutes // 60}h {est_minutes % 60}m"
        else:
            est_time = f"{est_minutes}m"
        try:
            last_dt = datetime.fromisoformat(info['last_seen'].replace('Z', '+00:00'))
            last_display = last_dt.strftime('%Y-%m-%d %I:%M %p')
        except (ValueError, AttributeError):
            last_display = info['last_seen']
        _write_data_row(ws_players, r, [r - 1, name, info['count'], est_time, last_display], is_striped=(r % 2 == 0))

    # Leaderboard bar chart (top 20)
    if sorted_players:
        top_n = min(len(sorted_players), 20)
        lb_chart = BarChart()
        lb_chart.type = "bar"
        lb_chart.title = f"Top {top_n} Most Active Players"
        lb_chart.style = 10
        lb_chart.x_axis.title = "Times Seen"
        lb_chart.y_axis.title = "Player"
        lb_chart.width = 28
        lb_chart.height = max(12, top_n * 0.6)
        lb_chart.legend = None

        data_ref = Reference(ws_players, min_col=3, min_row=1, max_row=top_n + 1)
        cats_ref = Reference(ws_players, min_col=2, min_row=2, max_row=top_n + 1)
        lb_chart.add_data(data_ref, titles_from_data=True)
        lb_chart.set_categories(cats_ref)
        lb_chart.series[0].graphicalProperties.solidFill = BRAND_COLOR

        chart_row = len(sorted_players) + 3
        ws_players.add_chart(lb_chart, f"A{chart_row}")

    # ════════════════════════════════════════════════════
    # Sheet 6: Raw Data (moved to last)
    # ════════════════════════════════════════════════════
    ws_raw = wb.create_sheet("Raw Data")
    ws_raw.sheet_properties.tabColor = "99AAB5"

    raw_headers = ['Timestamp (UTC)', 'Server Online', 'Players Online', 'Players Max', 'Player Names']
    raw_widths  = [26, 14, 16, 14, 40]
    _apply_header_row(ws_raw, raw_headers, raw_widths)

    for r, entry in enumerate(filtered, 2):
        ts_str = entry.get('timestamp', '')
        try:
            ts_dt = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
            display_ts = ts_dt.strftime('%Y-%m-%d %I:%M:%S %p')
        except (ValueError, AttributeError):
            display_ts = ts_str
        online = entry.get('online', False)
        vals = [
            display_ts,
            'Online' if online else 'Offline',
            entry.get('players_online', 0),
            entry.get('players_max', 0),
            ', '.join(entry.get('player_names', [])),
        ]
        _write_data_row(ws_raw, r, vals, is_striped=(r % 2 == 0))
        # Color the status column
        status_cell = ws_raw.cell(row=r, column=2)
        status_cell.fill = online_fill if online else offline_fill

    # Write to response
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return Response(
        output.getvalue(),
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': f'attachment; filename=BoilerCraft_Analytics_{range_param}.xlsx'}
    )

@app.route('/logs')
@login_required
@page_permission_required('page.logs')
def logs():
    return render_template('logs.html')

@app.route('/members')
@login_required
@page_permission_required('page.members')
def members():
    return render_template('members.html')

@app.route('/varsity')
@login_required
@page_permission_required('page.varsity')
def varsity():
    return render_template('varsity.html')

@app.route('/analytics')
@login_required
@page_permission_required('page.analytics')
def analytics():
    return render_template('analytics.html')

@app.route('/reaction-roles')
@login_required
@page_permission_required('page.reaction_roles')
def reaction_roles_page():
    return render_template('reaction_roles.html')

@app.route('/vc-system')
@login_required
@page_permission_required('page.vc_system')
def vc_system():
    return render_template('vc_system.html')

@app.route('/rosters')
@login_required
@page_permission_required('page.rosters')
def rosters():
    return render_template('rosters.html')
