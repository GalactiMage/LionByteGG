"""Health check and one-time startup work (migrations, permission grants, PC lock thread).

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timezone
from flask import jsonify
import os

import arena_db
import auth_db
import puid_db
import shift_track_db

from .core import app, load_json_file, logger, save_json_file
from .ggleap import _start_pc_lock_thread
from .rosters import migrate_rosters_pii
from .arena_kiosk import ARENA_CONFIG_FILE, ARENA_SIGNINS_FILE
from .arena_public import _ARENA_FLAGS_FILE


# ============ Health Check Endpoint ============

@app.route('/health')
def health_check():
    """Health check endpoint for monitoring"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "1.0.0"
    })

# ============ Main ============

# Migrate any existing plaintext PII to encrypted form on startup
migrate_rosters_pii()

# Initialize the encrypted arena sign-in database (migrates arena_signins.json once)
arena_db.init_arena_db(ARENA_SIGNINS_FILE)

# Initialize the secure Pride Card store (also upgrades a first-version store once)
try:
    puid_db.init_puid_db()
except Exception as _e:
    logger.error(f"Could not initialise the Pride Card store: {_e}")

# Shift tracking (My Shift tasks + Student Workers history)
try:
    shift_track_db.init_db()
except Exception as _e:
    logger.warning(f"Could not initialise shift tracking: {_e}")

# Student Workers (and Supervisors / Directors) can email a student from their profile.
try:
  if auth_db.run_once("grant_email_students_v1"):
    for _grp in ("Student Workers", "Supervisors", "Directors"):
        auth_db.ensure_group_permissions(_grp, ["arena.email_students"])
except Exception as _e:
    logger.warning(f"Could not grant arena.email_students: {_e}")

# Ensure Student Workers can view + manage arena students (edit / reset / notes).
try:
  if auth_db.run_once("grant_student_workers_students_v1"):
    auth_db.ensure_group_permissions("Student Workers",
        ["section.arena", "page.arena_students", "arena.notes", "arena.students_manage"])
except Exception as _e:
    logger.warning(f"Could not grant arena student perms to Student Workers: {_e}")

# Sessions (PC room map) is its own permission, split out from page.arena_live. Student
# Workers, Supervisors, and Directors all need full view + control of PC sessions
# (lock/unlock/check-in/restart/shutdown), same as an admin.
try:
  if auth_db.run_once("grant_arena_sessions_v1"):
    for _grp in ("Student Workers", "Supervisors", "Directors"):
        auth_db.ensure_group_permissions(_grp, ["page.arena_sessions", "arena.manage"])
except Exception as _e:
    logger.warning(f"Could not grant page.arena_sessions/arena.manage: {_e}")

# Wellness Checks — student workers run these day-to-day, so grant view + action to
# every arena-facing group. Staff Log stays admin-only (not granted here). Additive
# only: never revokes anything an admin set.
try:
  if auth_db.run_once("grant_wellness_stafflog_v1"):
    for _grp in ("Student Workers", "Supervisors", "Directors"):
        auth_db.ensure_group_permissions(_grp, ["section.arena", "page.arena_wellness", "arena.wellness"])
    # Supervisors & Directors also get the admin-only Staff Log audit view.
    for _grp in ("Supervisors", "Directors"):
        auth_db.ensure_group_permissions(_grp, ["arena.staff_log"])
except Exception as _e:
    logger.warning(f"Could not grant wellness/staff-log perms: {_e}")

# Bookings tab — every arena-facing group can view and run bookings (check in,
# cancel, extend). Changing booking *settings* additionally needs arena.booking_settings.
try:
  if auth_db.run_once("grant_bookings_v1"):
    for _grp in ("Student Workers", "Supervisors", "Directors"):
        auth_db.ensure_group_permissions(_grp, ["page.arena_bookings", "arena.bookings"])
except Exception as _e:
    logger.warning(f"Could not grant booking perms: {_e}")

# Permission split (Nov 2026): settings, signage and booking settings used to ride on
# arena.manage. Everyone who had arena.manage keeps those abilities via the new keys
# (granted once), and admins can now remove them separately in Admin > Groups.
try:
    if auth_db.run_once("split_arena_manage_v1"):
        _n = auth_db.grant_to_holders("arena.manage", ["arena.settings", "arena.signage", "arena.booking_settings"])
        _n += auth_db.grant_to_holders(["section.arena", "section.lionshift"], ["arena.webclock"])
        logger.info(f"[PERMS] split arena.manage: granted {_n} new permission(s) to existing groups")
except Exception as _e:
    logger.warning(f"Could not split arena.manage permissions: {_e}")


def _migrate_arena_json_to_db():
    """One-time move of the watch/ban list and sign-in flags from JSON into the
    encrypted DB, then delete the plaintext files."""
    # Watch/ban list (was stored inside arena_kiosk_config.json)
    try:
        raw = load_json_file(ARENA_CONFIG_FILE, {}) or {}
        wl = raw.get("watchlist")
        if isinstance(wl, list) and wl:
            arena_db.migrate_watchlist(wl)
        if "watchlist" in raw:
            raw.pop("watchlist", None)
            save_json_file(ARENA_CONFIG_FILE, raw)  # rewrite config without the PII list
    except Exception as e:
        logger.warning(f"[ARENA] watchlist migration skipped: {e}")
    # Sign-in flags (was arena_signin_flags.json)
    try:
        if os.path.exists(_ARENA_FLAGS_FILE):
            flags = load_json_file(_ARENA_FLAGS_FILE, []) or []
            if isinstance(flags, list) and flags and arena_db.recent_flags(1) == []:
                arena_db.migrate_flags(flags)
            os.replace(_ARENA_FLAGS_FILE, _ARENA_FLAGS_FILE + ".migrated")
    except Exception as e:
        logger.warning(f"[ARENA] flags migration skipped: {e}")


_migrate_arena_json_to_db()

# Start the background loop that keeps kiosk PCs locked/unlocked per check-ins.
_start_pc_lock_thread()
