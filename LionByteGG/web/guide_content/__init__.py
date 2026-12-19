"""Built-in Nova Guide content, split by section so it's easy to edit.

app.py calls sections() to build NOVA_GUIDE_SECTIONS. Admin edits made in the
guide editor are stored in nova_guide.db and layered on top of these pages.
"""
from . import getting_started, arena_staff_a, arena_staff_b, admins, setup, troubleshooting, bots


def sections(ARENA_STAFF_PERMS, ADMIN_GUIDE_PERMS, TROUBLESHOOTING_PERMS, BOT_GUIDE_PERMS):
    """perm = any one of these permission keys shows the folder (None = everyone signed in).
    nova/guide.py explains who that is for each list."""
    return [
        {"id": "getting-started", "title": "Getting Started", "icon": "fa-compass", "perm": None,
         "pages": list(getting_started.PAGES)},
        {"id": "arena-staff", "title": "Student Workers & Arena Staff", "icon": "fa-user-group",
         "perm": ARENA_STAFF_PERMS, "pages": list(arena_staff_a.PAGES) + list(arena_staff_b.PAGES)},
        {"id": "admins", "title": "Admins", "icon": "fa-user-tie", "perm": ADMIN_GUIDE_PERMS,
         "pages": list(admins.PAGES)},
        {"id": "setup", "title": "Setup & Configuration", "icon": "fa-toolbox", "perm": ADMIN_GUIDE_PERMS,
         "pages": list(setup.PAGES)},
        {"id": "troubleshooting", "title": "Troubleshooting", "icon": "fa-bug", "perm": TROUBLESHOOTING_PERMS,
         "note": "Some fixes here use Settings, the Master Terminal or Server Control, which only admins can open. "
                 "If a fix needs one of those, tell a supervisor or Jay (Mage).",
         "pages": list(troubleshooting.PAGES)},
        {"id": "other-bots", "title": "What Each Bot Does", "icon": "fa-server", "perm": BOT_GUIDE_PERMS,
         "pages": list(bots.PAGES)},
    ]
