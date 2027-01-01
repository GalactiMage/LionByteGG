"""
LionByteGG Web Dashboard (Nova)
A Flask app for managing the arena, the Discord bots and staff through a web interface.

The code lives in the nova/ package, one module per area. This file creates the app
(nova.core) and imports every area module in a fixed order: importing a module registers
its routes, and the order keeps request hooks, startup work and background threads
running exactly as they always have. run.py and run_combined.py import `app` from here.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from nova.core import app, set_bot_instance, set_bot_process  # noqa: E402,F401  (run_combined.py uses these)
from nova import (  # noqa: E402,F401  - order matters, see above
    pages,          # Page routes, login/logout, admin panel and self-service accounts.
    music,          # LionBeatsGG music bot dashboard and API proxy.
    tickets,        # Ticket system API.
    lionshift,      # LionShiftGG: schedules, workers, offers, trades, time off, logs, tasks.
    boilercraft,    # BoilerCraftGG Minecraft bot: settings, members, verified players, BoilerWatch, analytics.
    bot_control,    # LionByteGG bot API, server control, team role mapping, esports games.
    ggleap,         # GGLeap: API tokens, PC states and usage tracking, PC locks, wellness timers, group sync.
    rosters,        # Rosters, captains, audit log, player status, matches, role sync jobs, announcements, CSV.
    discord_admin,  # VC generators, moderation templates, watchlist, members, Varsity registrations.
    varsity_web,    # Website Varsity sign-up: private /join/<link> form sent by DM.
    reaction_roles_admin,  # Reaction Roles page: create panels and add/remove emoji roles via LionByteGG.
    equipment,      # Discord channels, equipment check-out API and QR codes.
    site_hooks,     # Live notifications, security headers, error handlers, slow-request log.
    arena_kiosk,    # Arena kiosk config, hours and sign-in records.
    bookings,       # Online station bookings: public site, kiosk check-in, staff tab.
    arena_pages,    # WebClock link and the Arena Staff pages.
    kiosk_power,    # Kiosk shutdown timer: kiosk PCs turn themselves off at a set time.
    kiosk_admin,    # Kiosk Admin Panel: per-kiosk admin log, Restart / Shut down from the kiosk.
    kiosk_scanner,  # Kiosk card scanners: is it plugged in, and Reset scanner (kiosk + Settings).
    signage,        # Digital signage for the arena TVs.
    restart_screen, # /pulse: tells Nova pages and the TVs when the server is restarting (Be right back).
    arena_api,      # Arena Staff API: live feed, PCs, kiosks, stats and controls.
    arena_people,   # Student profiles, incident reports (+ email notices), wellness checks.
    arena_public,   # Public kiosk endpoints and sign-in protection (guards, ban/watch list, flags).
    settings_hub,   # The Settings page backend and settings change history.
    shift_clock,    # Nova clock in/out, worker account links, My Shift and Student Workers.
    startup,        # Health check and one-time startup work (migrations, permission grants, PC lock thread).
    console,        # Master Terminal (admin-only live server console).
    guide,          # Nova Guide (in-app manual / help drawer).
    suite_alerts,   # Update Manager notices (update applied / undone) for the Directors' bell.
)


if __name__ == '__main__':
    import sys
    
    # Check for production mode
    is_production = os.environ.get('FLASK_ENV') == 'production'
    debug_mode = os.environ.get('FLASK_DEBUG', 'true').lower() == 'true' and not is_production
    
    print("=" * 60)
    print("LionByteGG Web Dashboard")
    print("=" * 60)
    print(f"Mode: {'PRODUCTION' if is_production else 'DEVELOPMENT'}")
    print(f"Debug: {'Enabled' if debug_mode else 'Disabled'}")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=5000, debug=debug_mode)
