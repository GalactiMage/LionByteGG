"""Discord channels, equipment check-out API and QR codes.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime
from flask import jsonify, redirect, request, Response, session
import csv
import io
import os

import arena_db

from .core import api_auth_required, api_perm_required, app, DATA_DIR, load_json_file
from .ggleap import _arena_live_sessions_by_email


# ============ EQUIPMENT MANAGEMENT ============
# All inventory data lives in data/equipment.db (see equipment_db.py).

# ============ DISCORD CHANNELS API ============

@app.route('/api/discord/channels')
@api_auth_required
def api_get_discord_channels():
    """Get all text channels from Discord for announcement selection"""
    try:
        # Load members cache to get guild info, or use a channels cache
        channels_cache_file = os.path.join(DATA_DIR, "channels_cache.json")
        
        if os.path.exists(channels_cache_file):
            channels = load_json_file(channels_cache_file, [])
            return jsonify({"channels": channels})
        
        # Fallback - return empty or suggest manual setup
        return jsonify({
            "channels": [],
            "message": "Channel cache not available. Channels will be loaded when bot syncs."
        })
    except Exception as e:
        return jsonify({"error": str(e), "channels": []}), 500

# ============ EQUIPMENT API (SQLite) ============
from equipment_db import (
    init_equipment_db, get_all_items, get_item, add_item, update_item, delete_item as db_delete_item,
    checkout_item, checkin_item, arena_use_item, report_item, get_all_reports, resolve_report,
    get_activity_log, get_full_export, get_active_checkouts, get_all_checkouts, get_checkouts_for_student,
    create_qr_code, get_qr_code, get_qr_codes_for_item, get_all_qr_codes, delete_qr_code,
    add_checkout_note, get_after_close_flag, set_after_close_flag,
)
init_equipment_db()


def _get_username():
    user = session.get('dashboard_user') or {}
    return user.get('display_name') or user.get('username') or 'Unknown'


@app.route('/api/equipment')
@api_auth_required
def api_get_equipment():
    """Get all equipment inventory"""
    items = get_all_items()
    reports = get_all_reports()
    checkouts = get_active_checkouts()
    live = _arena_live_sessions_by_email()
    for co in checkouts:
        lv = live.get(co.get("student_email") or "")
        co["live_machine"] = lv["machine_name"] if lv else ""
    resp = jsonify({"items": items, "reports": reports, "active_checkouts": checkouts})
    resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    return resp


@app.route('/api/equipment/students')
@api_perm_required('equipment.checkout')
def api_equipment_students():
    """Student picker for check-outs. With no query it lists who is on a PC right now
    (the most likely borrowers); otherwise searches sign-in history by name/email."""
    from .arena_public import _norm_email
    q = (request.args.get("q") or "").strip().lower()[:80]
    live = _arena_live_sessions_by_email()
    if len(q) < 2 and not live:
        return jsonify({"success": True, "students": []})
    try:
        rows = arena_db.list_students(q if len(q) >= 2 else "", limit=20000)
        watch = {_norm_email(w.get("email")): w.get("mode") for w in arena_db.watchlist_all()}
    except Exception as e:
        print(f"Error loading students for equipment picker: {e}")
        return jsonify({"success": False, "students": []}), 500
    if len(q) < 2:
        rows = [s for s in rows if _norm_email(s.get("email")) in live]
    rows.sort(key=lambda s: _norm_email(s.get("email")) not in live)
    out = []
    for s in rows[:8]:
        em = _norm_email(s.get("email"))
        lv = live.get(em)
        out.append({
            "name": s.get("name") or "",
            "email": em,
            "visits": s.get("visits", 0),
            "machine": lv["machine_name"] if lv else "",
            "status": watch.get(em, ""),
        })
    return jsonify({"success": True, "students": out})


@app.route('/api/equipment', methods=['POST'])
@api_auth_required
@api_perm_required('equipment.manage')
def api_add_equipment():
    """Add a new equipment item"""
    req = request.json
    if not req:
        return jsonify({"success": False, "message": "Invalid request"}), 400
    name = (req.get("name") or "").strip()
    if not name:
        return jsonify({"success": False, "message": "Item name is required"}), 400
    try:
        expected_qty = int(req.get("expected_quantity") or 0)
        current_qty = int(req.get("current_quantity") or 0)
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Quantities must be numbers"}), 400
    item = add_item(name, req.get("category", "other"), expected_qty, current_qty, req.get("notes", ""), _get_username())
    return jsonify({"success": True, "item": item})


@app.route('/api/equipment/<item_id>', methods=['PUT'])
@api_auth_required
@api_perm_required('equipment.manage')
def api_update_equipment(item_id):
    """Update an equipment item"""
    req = request.json
    if not req:
        return jsonify({"success": False, "message": "Invalid request"}), 400
    try:
        expected_qty = int(req.get("expected_quantity") or 0)
        current_qty = int(req.get("current_quantity") or 0)
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Quantities must be numbers"}), 400
    item = update_item(item_id, (req.get("name") or "").strip(), req.get("category", "other"), expected_qty, current_qty, req.get("notes", ""), _get_username())
    if not item:
        return jsonify({"success": False, "message": "Item not found"}), 404
    return jsonify({"success": True, "item": item})


@app.route('/api/equipment/<item_id>', methods=['DELETE'])
@api_auth_required
@api_perm_required('equipment.manage')
def api_delete_equipment(item_id):
    """Remove an equipment item (refused while any of it is still checked out)"""
    ok, err = db_delete_item(item_id, _get_username())
    if ok:
        return jsonify({"success": True})
    return jsonify({"success": False, "message": err}), (404 if err == "Item not found" else 409)


@app.route('/api/equipment/<item_id>/checkout', methods=['POST'])
@api_auth_required
@api_perm_required('equipment.checkout')
def api_checkout_equipment(item_id):
    """Check out equipment"""
    from .arena_public import _norm_email
    req = request.json or {}
    try:
        quantity = int(req.get("quantity") or 1)
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Invalid quantity"}), 400
    checked_out_to = (req.get("checked_out_to") or "").strip()
    if not checked_out_to:
        return jsonify({"success": False, "message": "Name of person is required"}), 400
    person_id = (req.get("person_id") or "").strip()[:40]
    if not person_id:
        return jsonify({"success": False, "message": "ID number is required"}), 400
    if req.get("id_held") is not True:
        return jsonify({"success": False, "message": "Take their ID and hold it at the desk before checking anything out"}), 400
    id_type = req.get("id_type", "")
    purpose = req.get("purpose", "")
    student_email = _norm_email(req.get("student_email"))
    if student_email and "@" not in student_email:
        return jsonify({"success": False, "message": "Invalid student link"}), 400
    item, err = checkout_item(item_id, quantity, checked_out_to, (req.get("notes") or "").strip()[:500], _get_username(), person_id, id_type, purpose, student_email, id_held=True)
    if err:
        code = 404 if err == "Item not found" else 400
        return jsonify({"success": False, "message": err}), code
    return jsonify({"success": True, "item": item})


@app.route('/api/equipment/<item_id>/checkin', methods=['POST'])
@api_auth_required
@api_perm_required('equipment.checkin')
def api_checkin_equipment(item_id):
    """Check in equipment"""
    req = request.json or {}
    try:
        quantity = int(req.get("quantity") or 1)
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Invalid quantity"}), 400
    checkout_id = req.get("checkout_id", "")
    condition = req.get("condition", "good")
    item, err = checkin_item(item_id, quantity, (req.get("notes") or "").strip()[:500], _get_username(), checkout_id, condition,
                             id_returned=req.get("id_returned") is True)
    if err:
        code = 404 if err == "Item not found" else 400
        return jsonify({"success": False, "message": err}), code
    return jsonify({"success": True, "item": item})


@app.route('/api/equipment/<item_id>/arena-use', methods=['POST'])
@api_auth_required
@api_perm_required('equipment.use')
def api_arena_use_equipment(item_id):
    """Pull equipment for arena purposes (event setup, staff use) instead of a
    named person's checkout — no ID verification needed, just a reason. Stopping
    arena use reuses the same /checkin route with this record's checkout_id."""
    req = request.json or {}
    try:
        quantity = int(req.get("quantity") or 1)
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Invalid quantity"}), 400
    reason = (req.get("reason") or "").strip()
    if not reason:
        return jsonify({"success": False, "message": "A reason is required"}), 400
    item, err = arena_use_item(item_id, quantity, reason, _get_username(), req.get("notes", ""))
    if err:
        code = 404 if err == "Item not found" else 400
        return jsonify({"success": False, "message": err}), code
    return jsonify({"success": True, "item": item})


@app.route('/api/equipment/checkouts/<checkout_id>/notes', methods=['POST'])
@api_auth_required
@api_perm_required(['equipment.checkout', 'equipment.checkin', 'equipment.use'])
def api_equipment_checkout_note(checkout_id):
    """Add a note to a checkout or arena-use record. Every note is signed and timed,
    and shows up for every worker on the Checked Out / Arena Use cards and in the log."""
    req = request.json or {}
    note, err = add_checkout_note(checkout_id, req.get("text", ""), _get_username())
    if err:
        return jsonify({"success": False, "message": err}), (404 if err == "Checkout not found" else 400)
    return jsonify({"success": True, "note": note})


@app.route('/api/equipment/<item_id>/report', methods=['POST'])
@api_auth_required
@api_perm_required('equipment.reports')
def api_report_equipment(item_id):
    """Report equipment as missing or stolen"""
    req = request.json or {}
    try:
        quantity = int(req.get("quantity") or 1)
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Invalid quantity"}), 400
    report, item, err = report_item(item_id, req.get("type", "missing"), quantity, req.get("notes", ""), _get_username())
    if err:
        return jsonify({"success": False, "message": err}), (404 if err == "Item not found" else 400)
    return jsonify({"success": True, "report": report, "item": item})


@app.route('/api/equipment/reports/<report_id>/resolve', methods=['POST'])
@api_auth_required
@api_perm_required('equipment.reports')
def api_resolve_report(report_id):
    """Resolve a missing/stolen report"""
    req = request.json or {}
    if resolve_report(report_id, req.get("resolution", ""), req.get("recovered", False), _get_username()):
        return jsonify({"success": True})
    return jsonify({"success": False, "message": "Report not found"}), 404


@app.route('/api/equipment/history')
@api_auth_required
def api_equipment_history():
    """Get equipment activity log"""
    log = get_activity_log(200)
    resp = jsonify({"history": log})
    resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    return resp


@app.route('/api/equipment/export')
@api_auth_required
@api_perm_required('equipment.export')
def api_export_equipment():
    """Export equipment inventory to CSV for Excel"""
    export = get_full_export()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["Item Name", "Category", "Expected Qty", "Current Qty", "Checked Out", "Missing", "Status", "Notes"])
    for item in export["items"]:
        if item["missing"] > 0:
            status = "Has Missing/Stolen"
        elif item["checked_out"] > 0:
            status = "Partially Checked Out"
        elif item["current_quantity"] >= item["expected_quantity"]:
            status = "All Accounted For"
        else:
            status = "Low Stock"
        writer.writerow([item["name"], item["category"].title(), item["expected_quantity"], item["current_quantity"], item["checked_out"], item["missing"], status, item.get("notes", "")])

    writer.writerow([])
    writer.writerow(["--- Active Checkouts ---"])
    writer.writerow(["Item", "Qty", "Checked Out To", "ID Type", "Person ID", "Purpose", "Checked Out By", "Checked Out At", "Status", "Notes"])
    for co in export.get("checkouts", []):
        writer.writerow([co["item_name"], co["quantity"], co["checked_out_to"], co.get("id_type", ""), co.get("person_id", ""), co.get("purpose", ""), co["checked_out_by"], co["checked_out_at"][:19].replace("T", " "), co["status"], co.get("notes", "")])

    writer.writerow([])
    writer.writerow(["--- Reports ---"])
    writer.writerow(["Item", "Type", "Quantity", "Reported By", "Date", "Notes", "Resolved"])
    for r in export["reports"]:
        writer.writerow([r["item_name"], r["type"].title(), r["quantity"], r["reported_by"], r["timestamp"][:10], r.get("notes", ""), "Yes" if r.get("resolved") else "No"])

    writer.writerow([])
    writer.writerow(["--- Activity Log ---"])
    writer.writerow(["Item", "Action", "Performed By", "Date/Time", "Details"])
    for entry in export["log"]:
        writer.writerow([entry.get("item_name", ""), entry.get("action", "").replace("_", " ").title(), entry.get("performed_by", ""), entry.get("timestamp", "")[:19].replace("T", " "), entry.get("details", entry.get("notes", ""))])

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename=equipment_inventory_{datetime.now().strftime("%Y%m%d")}.csv'}
    )


# ============ QR CODE MANAGEMENT ============

import qrcode
from io import BytesIO
import base64

@app.route('/api/equipment/<item_id>/qrcode', methods=['POST'])
@api_auth_required
@api_perm_required('equipment.manage')
def api_create_equipment_qr(item_id):
    """Generate a persistent QR code for an equipment item."""
    item = get_item(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    qr = create_qr_code(item_id, _get_username())
    return jsonify(qr), 201


@app.route('/api/equipment/<item_id>/qrcodes')
@api_auth_required
def api_get_equipment_qrcodes(item_id):
    """Get all QR codes for an equipment item."""
    codes = get_qr_codes_for_item(item_id)
    return jsonify(codes)


@app.route('/api/equipment/qrcodes')
@api_auth_required
def api_get_all_qrcodes():
    """Get all QR codes across all equipment."""
    codes = get_all_qr_codes()
    return jsonify(codes)


@app.route('/api/equipment/qrcode/<qr_id>', methods=['DELETE'])
@api_auth_required
@api_perm_required('equipment.manage')
def api_delete_equipment_qr(qr_id):
    """Delete a QR code (permanently deactivates it)."""
    qr = get_qr_code(qr_id)
    if not qr:
        return jsonify({"error": "QR code not found"}), 404
    delete_qr_code(qr_id)
    return jsonify({"success": True})


@app.route('/api/equipment/qrcode/<qr_id>/image')
@api_auth_required
def api_get_qr_image(qr_id):
    """Generate and return a QR code PNG image."""
    qr = get_qr_code(qr_id)
    if not qr:
        return jsonify({"error": "QR code not found"}), 404

    item = get_item(qr['item_id'])
    item_name = item['name'] if item else 'Unknown'

    # Build the checkout URL
    base_url = request.host_url.rstrip('/')
    checkout_url = f"{base_url}/onduty/equipment?checkout={qr['item_id']}&qr={qr_id}"

    img = qrcode.make(checkout_url, box_size=10, border=2)
    buf = BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)

    return Response(buf.getvalue(), mimetype='image/png',
                    headers={'Content-Disposition': f'inline; filename=qr_{item_name}_{qr_id}.png'})


@app.route('/api/equipment/qrcode/<qr_id>/data')
@api_auth_required
def api_get_qr_data(qr_id):
    """Get QR code image as base64 + metadata."""
    qr = get_qr_code(qr_id)
    if not qr:
        return jsonify({"error": "QR code not found"}), 404

    item = get_item(qr['item_id'])
    item_name = item['name'] if item else 'Unknown'

    base_url = request.host_url.rstrip('/')
    checkout_url = f"{base_url}/onduty/equipment?checkout={qr['item_id']}&qr={qr_id}"

    img = qrcode.make(checkout_url, box_size=10, border=2)
    buf = BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    b64 = base64.b64encode(buf.getvalue()).decode('utf-8')

    return jsonify({
        "id": qr_id,
        "item_id": qr['item_id'],
        "item_name": item_name,
        "url": checkout_url,
        "image_base64": b64,
        "created_at": qr['created_at'],
        "created_by": qr['created_by'],
    })


@app.route('/qr/<qr_id>')
def qr_redirect(qr_id):
    """Public QR redirect — validates the QR code then redirects to checkout page."""
    qr = get_qr_code(qr_id)
    if not qr:
        # QR was deleted — show a simple error
        return "<h2>This QR code is no longer active.</h2><p>It may have been deleted by an admin.</p>", 404

    return redirect(f"/onduty/equipment?checkout={qr['item_id']}&qr={qr_id}")
