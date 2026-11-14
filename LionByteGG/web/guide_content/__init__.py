"""Built-in Nova Guide content, split by section so it's easy to edit.

app.py calls sections() to build NOVA_GUIDE_SECTIONS. Admin edits made in the
guide editor are stored in nova_guide.db and layered on top of these pages.
"""
from . import getting_started, arena_staff_a, arena_staff_b, admins, setup, troubleshooting, bots


def sections(ARENA_STAFF_PERMS, ADMIN_GUIDE_PERMS):
    return [
        {"id": "getting-started", "title": "Getting Started", "icon": "fa-compass", "perm": None,
         "pages": list(getting_started.PAGES)},
        {"id": "arena-staff", "title": "Student Workers & Arena Staff", "icon": "fa-user-group",
         "perm": ARENA_STAFF_PERMS, "pages": list(arena_staff_a.PAGES) + list(arena_staff_b.PAGES)},
        {"id": "admins", "title": "Admins", "icon": "fa-user-tie", "perm": ADMIN_GUIDE_PERMS,
         "pages": list(admins.PAGES)},
        {"id": "setup", "title": "Setup & Configuration", "icon": "fa-toolbox", "perm": ADMIN_GUIDE_PERMS,
         "pages": list(setup.PAGES)},
        {"id": "troubleshooting", "title": "Troubleshooting", "icon": "fa-bug", "perm": ADMIN_GUIDE_PERMS,
         "pages": list(troubleshooting.PAGES)},
        {"id": "other-bots", "title": "What Each Bot Does", "icon": "fa-server", "perm": None,
         "pages": list(bots.PAGES)},
    ]
