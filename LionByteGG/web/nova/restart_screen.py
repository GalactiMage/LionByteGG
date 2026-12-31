"""/pulse: the tiny "are you there?" check behind the Be right back screens.

Part of Nova (see app.py). Open Nova pages (_nova_restart.html) and the arena TVs
(_signage_brb.html) ask this in the background. It touches no database and says nothing
private: that Nova is up, which build it is, and whether a restart is about to happen
(suite/restart_notice.py). Cloudflare's error page fails the "app" check, so it never counts
as Nova being up."""

import hashlib
import os

from flask import jsonify

from suite import restart_notice

from .core import app, SERVER_BOOT_ID

_build = None


def nova_build():
    """Changes whenever a page, script or style changes, so an open page knows it's an old copy.
    Worked out once: the running server also keeps the templates it started with."""
    global _build
    if _build is None:
        h = hashlib.sha256()
        for top, exts in ((app.template_folder, (".html", ".js")), (app.static_folder, (".js", ".css"))):
            root = os.path.join(app.root_path, top)
            for d, dirs, files in os.walk(root):
                dirs.sort()
                for fn in sorted(files):
                    if fn.endswith(exts):
                        h.update(fn.encode())
                        with open(os.path.join(d, fn), "rb") as f:
                            h.update(f.read())
        _build = h.hexdigest()[:12]
    return _build


app.jinja_env.globals["nova_build"] = nova_build


@app.route('/pulse')
def server_pulse():
    resp = jsonify({"ok": True, "app": "nova", "boot": SERVER_BOOT_ID, "build": nova_build(),
                    "notice": restart_notice.current()})
    resp.headers["Cache-Control"] = "no-store"
    return resp


restart_notice.clear_if_due()
