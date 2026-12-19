"""Nova Guide (in-app manual / help drawer).

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from flask import jsonify, redirect, render_template, request, send_file, session, url_for
from datetime import datetime
from urllib.parse import quote
import html as html_lib
import os
import re
import time
import uuid

from .core import api_auth_required, app, DATA_DIR, has_perm, _is_full_access_user


# ============ NOVA GUIDE (in-app manual / help drawer) ============
# A permission-aware knowledge base shown in a slide-out drawer from the book
# icon in the header. Content is static (written once here); notes on each
# page are the only user-generated/editable part, and are intentionally
# "open source" — any staff member with access to a section can add, edit, or
# delete any note on it (not just their own), per the collaborative model
# requested for this feature.
NOVA_GUIDE_NOTES_FILE = os.path.join(DATA_DIR, "nova_guide_notes.json")  # legacy, migrated into SQLite on first boot
import nova_guide_db
nova_guide_db.init_guide_db()

def _nova_guide_user():
    """(display_name, id) for the current session, for note authorship."""
    du = session.get('dashboard_user')
    if du:
        return (du.get('display_name') or du.get('username') or 'Staff'), str(du.get('id') or '')
    dcu = session.get('discord_user')
    if dcu:
        return (dcu.get('global_name') or dcu.get('username') or 'Staff'), str(dcu.get('id') or '')
    if session.get('authenticated') and session.get('legacy_login'):
        return session.get('user_name', 'Admin'), 'legacy'
    return 'Unknown', None

def _ng_p(html):
    """Shorthand: wrap in a <p>."""
    return f'<p>{html}</p>'

# ---- Section access ----
# perm=None → visible to anyone logged in. Otherwise a list of permission keys,
# ANY of which grants access (full-access/legacy/admin accounts always see it).
def _nova_guide_section_visible(section):
    perms = section.get("perm")
    if not perms:
        return True
    if _is_full_access_user():
        return True
    return any(has_perm(p) for p in perms)

# Who sees which folder (full-access accounts always see everything):
#   Getting Started ............. everyone signed in
#   Student Workers & Arena Staff anyone with an Arena Staff page
#   Troubleshooting ............. the arena team and admins
#   Admins, Setup ............... admins, Directors and Supervisors (page.settings / settings.manage).
#                                 Not arena.manage: student workers hold it to control PCs.
#   What Each Bot Does .......... the Discord-side teams and admins (not student workers)
ARENA_STAFF_PERMS = ["page.arena_live", "page.arena_sessions", "page.arena_logs",
                      "page.arena_students", "page.arena_reports", "page.arena_controls"]
ADMIN_GUIDE_PERMS = ["page.settings", "settings.manage"]
TROUBLESHOOTING_PERMS = ARENA_STAFF_PERMS + ADMIN_GUIDE_PERMS
BOT_GUIDE_PERMS = ["section.lionbyte", "section.boilercraft", "section.lionbeats", "section.lionshift"] + ADMIN_GUIDE_PERMS

def _nova_guide_is_admin():
    """Only these accounts may add/edit/delete Guide folders & pages."""
    return _is_full_access_user() or has_perm('settings.manage')

def _ng_slugify(text, fallback="item"):
    slug = re.sub(r'[^a-z0-9]+', '-', (text or "").strip().lower()).strip('-')
    return slug or fallback

def _ng_sanitize_html(html):
    """Defense-in-depth cleanup for admin-authored Guide content — strips
    script/iframe tags, inline event-handler attributes, and javascript: URLs.
    Not a full HTML sanitizer, but Guide authoring is admin-only and this
    blocks the common stored-XSS vectors."""
    html = re.sub(r'(?is)<script.*?>.*?</script>', '', html)
    html = re.sub(r'(?is)<iframe.*?>.*?</iframe>', '', html)
    html = re.sub(r'(?is)\son\w+\s*=\s*(".*?"|\'.*?\'|[^\s>]+)', '', html)
    html = re.sub(r'(?is)(href|src)\s*=\s*(["\']).*?javascript:.*?\2', r'\1=\2#\2', html)
    return html

def _nova_guide_all_sections():
    """Static, hand-written sections (from NOVA_GUIDE_SECTIONS) merged with:
    admin-added manuals under ANY folder (built-in or admin-created), admin
    edits to built-in pages (stored as "overrides" that take precedence over
    the hand-written content without touching the source), and whole new
    admin-created folders."""
    overrides = nova_guide_db.all_overrides()

    def _apply(folder_id, page, dynamic):
        full_id = f'{folder_id}/{page["id"]}'
        ov = overrides.get(full_id)
        if ov:
            return {"id": page["id"], "title": ov["title"], "icon": ov["icon"], "content": ov["content"],
                    "dynamic": dynamic, "overridden": True}
        out = dict(page)
        out["dynamic"] = dynamic
        return out

    def _db_pages(folder_id):
        return [_apply(folder_id, {"id": p["id"], "title": p["title"], "icon": p["icon"] or "fa-file", "content": p["content"]}, True)
                for p in nova_guide_db.list_pages(folder_id)]

    sections = []
    for section in NOVA_GUIDE_SECTIONS:
        pages = [_apply(section["id"], p, False) for p in section["pages"]] + _db_pages(section["id"])
        sections.append({**section, "pages": pages})

    for f in nova_guide_db.list_folders():
        sections.append({
            "id": f["id"], "title": f["title"], "icon": f["icon"] or "fa-folder-open",
            "perm": ADMIN_GUIDE_PERMS if f.get("admin_only") else None,
            "pages": _db_pages(f["id"]), "dynamic": True,
        })
    return sections

# Built-in guide pages live in web/guide_content/ (one file per section).
import guide_content
NOVA_GUIDE_SECTIONS = guide_content.sections(ARENA_STAFF_PERMS, ADMIN_GUIDE_PERMS, TROUBLESHOOTING_PERMS, BOT_GUIDE_PERMS)

def _nova_guide_find_page(page_id):
    """Returns (section, page) or (None, None). Enforces section visibility."""
    for section in _nova_guide_all_sections():
        for page in section["pages"]:
            if page["id"] == page_id or f'{section["id"]}/{page["id"]}' == page_id:
                if not _nova_guide_section_visible(section):
                    return None, None
                return section, page
    return None, None

@app.route('/guide')
def nova_guide_window():
    """The guide on its own page, opened by its "New window" button so a worker can keep
    it beside Nova. /guide?page=<section/page> opens on that page. Same permission
    filtering as the drawer: everything still goes through the /api/nova-guide routes."""
    if not (session.get('dashboard_user') or (session.get('authenticated') and session.get('legacy_login'))):
        # Signed out (a saved link, or the session ran out): sign in, then come straight back
        # here. login() only accepts a /guide address from this, for 10 minutes.
        page = (request.args.get('page') or '').strip()[:200]
        session['after_login'] = {"to": '/guide' + ('?page=' + quote(page, safe='/') if page else ''), "at": time.time()}
        return redirect(url_for('login'))
    return render_template('nova_guide_window.html')

@app.route('/api/nova-guide/tree')
@api_auth_required
def api_nova_guide_tree():
    """Folder/page structure, filtered to what this account can see."""
    counts = nova_guide_db.note_counts()
    out = []
    for section in _nova_guide_all_sections():
        if not _nova_guide_section_visible(section):
            continue
        pages = []
        for p in section["pages"]:
            full_id = f'{section["id"]}/{p["id"]}'
            pages.append({"id": full_id, "title": p["title"], "icon": p["icon"], "note_count": counts.get(full_id, 0),
                          "dynamic": bool(p.get("dynamic"))})
        out.append({
            "id": section["id"], "title": section["title"], "icon": section["icon"],
            "pages": pages, "dynamic": bool(section.get("dynamic")),
        })
    return jsonify({"success": True, "sections": out, "is_admin": _nova_guide_is_admin()})

@app.route('/api/nova-guide/page/<path:page_id>')
@api_auth_required
def api_nova_guide_page(page_id):
    section, page = _nova_guide_find_page(page_id.split('/')[-1])
    if not page:
        return jsonify({"success": False, "error": "Not found or no access"}), 404
    full_id = f'{section["id"]}/{page["id"]}'
    notes = nova_guide_db.notes_for_page(full_id)
    is_admin = _nova_guide_is_admin()
    return jsonify({
        "success": True,
        "id": full_id, "title": page["title"], "icon": page["icon"], "content": page["content"],
        "section_title": section["title"], "notes": notes, "dynamic": bool(page.get("dynamic")),
        "overridden": bool(page.get("overridden")), "is_admin": is_admin,
        "media": [_ng_media_public(m) for m in nova_guide_db.media_for_page(full_id)],
        # e.g. Troubleshooting tells workers which fixes are for admins
        "section_note": "" if is_admin else (section.get("note") or ""),
    })

@app.route('/api/nova-guide/search')
@api_auth_required
def api_nova_guide_search():
    q = (request.args.get('q') or '').strip().lower()
    if len(q) < 2:
        return jsonify({"success": True, "results": []})
    # Every word has to appear somewhere on the page; title matches rank first.
    words = [w for w in re.split(r'\s+', q) if w] or [q]
    results = []
    for section in _nova_guide_all_sections():
        if not _nova_guide_section_visible(section):
            continue
        for page in section["pages"]:
            body = re.sub(r'(?is)<button\b.*?</button>', ' ', page["content"])   # "Show me" buttons
            text = html_lib.unescape(re.sub(r'\s+', ' ', re.sub('<[^<]+?>', ' ', body))).strip()
            title = page["title"].lower()
            low = text.lower()
            if not all(w in title or w in low for w in words):
                continue
            score = (40 if q in title else 0) + sum(12 for w in words if w in title) \
                + (8 if q in low else 0) + min(10, sum(low.count(w) for w in words))
            idx = low.find(q)
            if idx < 0:
                idx = min((low.find(w) for w in words if w in low), default=-1)
            snippet = ""
            if idx >= 0:
                a = max(0, idx - 50)
                snippet = ("…" if a else "") + text[a:idx + 90].strip() + ("…" if idx + 90 < len(text) else "")
            results.append({
                "id": f'{section["id"]}/{page["id"]}', "title": page["title"],
                "section_title": section["title"], "icon": page["icon"], "snippet": snippet, "_s": score,
            })
    results.sort(key=lambda r: -r["_s"])
    for r in results:
        r.pop("_s", None)
    return jsonify({"success": True, "results": results[:30]})

@app.route('/api/nova-guide/page/<path:page_id>/notes', methods=['POST'])
@api_auth_required
def api_nova_guide_add_note(page_id):
    section, page = _nova_guide_find_page(page_id.split('/')[-1])
    if not page:
        return jsonify({"success": False, "error": "Not found or no access"}), 404
    text = ((request.json or {}).get("text") or "").strip()[:2000]
    if not text:
        return jsonify({"success": False, "error": "Note text is required"}), 400
    full_id = f'{section["id"]}/{page["id"]}'
    author, author_id = _nova_guide_user()
    note = nova_guide_db.add_note(full_id, author, author_id, text)
    return jsonify({"success": True, "note": note})

@app.route('/api/nova-guide/notes/<note_id>', methods=['POST'])
@api_auth_required
def api_nova_guide_edit_note(note_id):
    text = ((request.json or {}).get("text") or "").strip()[:2000]
    if not text:
        return jsonify({"success": False, "error": "Note text is required"}), 400
    editor, _ = _nova_guide_user()
    note = nova_guide_db.edit_note(note_id, text, editor)
    if not note:
        return jsonify({"success": False, "error": "Note not found"}), 404
    return jsonify({"success": True, "note": note})

@app.route('/api/nova-guide/notes/<note_id>', methods=['DELETE'])
@api_auth_required
def api_nova_guide_delete_note(note_id):
    if nova_guide_db.delete_note(note_id):
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Note not found"}), 404

# ---- Admin authoring: folders & manuals (pages) — the "open source" part ----
# Only full-access/settings.manage admins can add, edit, or delete these.
# Built-in hand-written content in NOVA_GUIDE_SECTIONS is never touched by
# these routes — they only ever create/modify rows in guide_folders/guide_pages.

@app.route('/api/nova-guide/folders', methods=['POST'])
@api_auth_required
def api_nova_guide_add_folder():
    if not _nova_guide_is_admin():
        return jsonify({"success": False, "error": "Admins only"}), 403
    body = request.json or {}
    title = (body.get("title") or "").strip()[:80]
    if not title:
        return jsonify({"success": False, "error": "Folder title is required"}), 400
    icon = (body.get("icon") or "fa-folder-open").strip()[:40]
    admin_only = bool(body.get("admin_only"))
    base_slug = _ng_slugify(title, "folder")
    folder_id = base_slug
    existing_ids = {s["id"] for s in _nova_guide_all_sections()}
    n = 2
    while folder_id in existing_ids:
        folder_id = f"{base_slug}-{n}"
        n += 1
    author, _ = _nova_guide_user()
    folder = nova_guide_db.add_folder(folder_id, title, icon, admin_only, author)
    if not folder:
        return jsonify({"success": False, "error": "A folder with that name already exists"}), 409
    return jsonify({"success": True, "folder": folder})

@app.route('/api/nova-guide/folders/<folder_id>', methods=['DELETE'])
@api_auth_required
def api_nova_guide_delete_folder(folder_id):
    if not _nova_guide_is_admin():
        return jsonify({"success": False, "error": "Admins only"}), 403
    if not nova_guide_db.get_folder(folder_id):
        return jsonify({"success": False, "error": "Only admin-added folders can be deleted"}), 404
    nova_guide_db.delete_folder(folder_id)
    for m in nova_guide_db.delete_media_for_pages(folder_id=folder_id):
        _ng_remove_files(m.get("file"), m.get("poster"))
    return jsonify({"success": True})

@app.route('/api/nova-guide/folders/<folder_id>/pages', methods=['POST'])
@api_auth_required
def api_nova_guide_add_page(folder_id):
    if not _nova_guide_is_admin():
        return jsonify({"success": False, "error": "Admins only"}), 403
    matching = [s for s in _nova_guide_all_sections() if s["id"] == folder_id]
    if not matching:
        return jsonify({"success": False, "error": "Folder not found"}), 404
    body = request.json or {}
    title = (body.get("title") or "").strip()[:120]
    content = (body.get("content") or "").strip()
    if not title or not content:
        return jsonify({"success": False, "error": "Title and content are required"}), 400
    icon = (body.get("icon") or "fa-file-lines").strip()[:40]
    content = _ng_sanitize_html(content)
    base_slug = _ng_slugify(title, "page")
    page_id = base_slug
    existing_ids = {p["id"] for p in matching[0]["pages"]}
    n = 2
    while page_id in existing_ids:
        page_id = f"{base_slug}-{n}"
        n += 1
    author, _ = _nova_guide_user()
    page = nova_guide_db.add_page(folder_id, page_id, title, icon, content, author)
    if not page:
        return jsonify({"success": False, "error": "Could not create page"}), 409
    return jsonify({"success": True, "page": page})

@app.route('/api/nova-guide/folders/<folder_id>/pages/<page_id>', methods=['PUT'])
@api_auth_required
def api_nova_guide_edit_page(folder_id, page_id):
    if not _nova_guide_is_admin():
        return jsonify({"success": False, "error": "Admins only"}), 403
    body = request.json or {}
    title = (body.get("title") or "").strip()[:120]
    content = (body.get("content") or "").strip()
    if not title or not content:
        return jsonify({"success": False, "error": "Title and content are required"}), 400
    icon = (body.get("icon") or "fa-file-lines").strip()[:40]
    content = _ng_sanitize_html(content)
    editor, _ = _nova_guide_user()
    full_id = f'{folder_id}/{page_id}'
    if nova_guide_db.get_page(folder_id, page_id):
        # A manual admins added themselves — edit its row directly.
        page = nova_guide_db.edit_page(folder_id, page_id, title, icon, content, editor)
    else:
        # A built-in, hand-written manual — save the edit as an override that
        # takes precedence over the source, without touching app.py itself.
        matching = [s for s in _nova_guide_all_sections() if s["id"] == folder_id]
        if not matching or not any(p["id"] == page_id for p in matching[0]["pages"]):
            return jsonify({"success": False, "error": "Page not found"}), 404
        page = nova_guide_db.set_override(full_id, title, icon, content, editor)
    if not page:
        return jsonify({"success": False, "error": "Page not found"}), 404
    return jsonify({"success": True, "page": page})

@app.route('/api/nova-guide/folders/<folder_id>/pages/<page_id>', methods=['DELETE'])
@api_auth_required
def api_nova_guide_delete_page(folder_id, page_id):
    if not _nova_guide_is_admin():
        return jsonify({"success": False, "error": "Admins only"}), 403
    if nova_guide_db.get_page(folder_id, page_id):
        nova_guide_db.delete_page(folder_id, page_id)
        for m in nova_guide_db.delete_media_for_pages([f'{folder_id}/{page_id}']):
            _ng_remove_files(m.get("file"), m.get("poster"))
        return jsonify({"success": True})
    full_id = f'{folder_id}/{page_id}'
    if nova_guide_db.clear_override(full_id):
        return jsonify({"success": True, "reverted": True})
    return jsonify({"success": False, "error": "Nothing to delete — this built-in manual has no edits to remove"}), 404


# ---- Pictures & videos on guide pages ----
# Admins (the same accounts that can edit pages) upload them from a page's toolbar. Files
# live in data/guide_media under random names, never in git, and are only served to
# accounts that can open the page they belong to. A file's type is decided from its
# first bytes, never from its name or what the browser says.

_NG_MB = 1024 * 1024
_NG_MEDIA_LIMITS = {"image": 10 * _NG_MB, "video": 60 * _NG_MB}
_NG_POSTER_LIMIT = 2 * _NG_MB
_NG_MEDIA_PER_PAGE = 12
_NG_MIME = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp",
            "mp4": "video/mp4", "webm": "video/webm"}
_NG_MEDIA_NAME = re.compile(r'^[0-9a-f]{32}\.(png|jpg|gif|webp|mp4|webm)$')
# These start like an MP4 ("ftyp") but are photos or audio: HEIC/AVIF (phone pictures), M4A.
_NG_NOT_VIDEO_BRANDS = {b'heic', b'heix', b'hevc', b'hevx', b'heim', b'heis', b'hevm', b'hevs', b'mif1', b'msf1',
                        b'avif', b'avis', b'M4A ', b'M4B ', b'M4P ', b'crx ', b'qt  '}


def _ng_sniff(head):
    """(kind, extension) from a file's first bytes, or (None, None)."""
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return "image", "png"
    if head[:3] == b'\xff\xd8\xff':
        return "image", "jpg"
    if head[:6] in (b'GIF87a', b'GIF89a'):
        return "image", "gif"
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return "image", "webp"
    if head[4:8] == b'ftyp' and head[8:12] not in _NG_NOT_VIDEO_BRANDS:
        return "video", "mp4"
    if head[:4] == b'\x1a\x45\xdf\xa3':
        return "video", "webm"
    return None, None


def _ng_store_upload(fs, kinds, limits):
    """Saves an upload under a random name after checking what it is and its size.
    Returns (info, None) or (None, a message for the person uploading)."""
    head = fs.stream.read(16)
    kind, ext = _ng_sniff(head)
    if kind not in kinds:
        if head[4:8] == b'ftyp' and head[8:12] == b'qt  ':
            return None, "That's a QuickTime (.mov) video. Save or export it as MP4 and try again."
        if head[4:8] == b'ftyp' and head[8:12] in _NG_NOT_VIDEO_BRANDS:
            return None, "That's a HEIC or AVIF photo (or an audio file). Save pictures as PNG or JPG and try again."
        return None, ("Use a PNG, JPG, WebP or GIF picture" + (", or an MP4 or WebM video." if "video" in kinds else "."))
    limit = limits[kind]
    os.makedirs(nova_guide_db.MEDIA_DIR, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    path = os.path.join(nova_guide_db.MEDIA_DIR, name)
    tmp = path + ".part"
    size, too_big = len(head), False
    with open(tmp, "wb") as out:
        out.write(head)
        while True:
            chunk = fs.stream.read(_NG_MB)
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                too_big = True
                break
            out.write(chunk)
    if too_big:
        os.remove(tmp)
        return None, f"That {'video' if kind == 'video' else 'picture'} is too big. The limit is {limit // _NG_MB} MB."
    os.replace(tmp, path)
    return {"kind": kind, "file": name, "mime": _NG_MIME[ext], "size": size}, None


def _ng_store_poster(info):
    """The still frame the browser made for a video, if it sent one."""
    pf = request.files.get("poster")
    if info["kind"] != "video" or not pf:
        return None
    p, _ = _ng_store_upload(pf, ("image",), {"image": _NG_POSTER_LIMIT})
    return p["file"] if p else None


def _ng_remove_files(*names):
    for n in names:
        if n and _NG_MEDIA_NAME.match(n):
            try:
                os.remove(os.path.join(nova_guide_db.MEDIA_DIR, n))
            except OSError:
                pass


def _ng_day(value):
    v = (value or "").strip()[:10]
    return v if re.fullmatch(r'\d{4}-\d{2}-\d{2}', v) else datetime.now().strftime('%Y-%m-%d')


def _ng_duration(value):
    try:
        d = float(value)
    except (TypeError, ValueError):
        return None
    return round(d, 1) if 0 < d < 3600 else None


def _ng_media_public(m):
    base = f"/api/nova-guide/media/{m['id']}"
    v = "?v=" + (m.get("file") or "")[:8]          # a replaced file gets a new address
    return {"id": m["id"], "kind": m["kind"], "caption": m["caption"], "anchor": m.get("anchor") or "",
            "recorded_on": m.get("recorded_on") or "", "duration": m.get("duration"),
            "url": base + "/view" + v, "poster_url": (base + "/poster" + v) if m.get("poster") else ""}


def _ng_media_visible(m):
    section, page = _nova_guide_find_page(m["page_id"])
    return bool(page) and f'{section["id"]}/{page["id"]}' == m["page_id"]


@app.route('/api/nova-guide/page/<path:page_id>/media', methods=['POST'])
@api_auth_required
def api_nova_guide_add_media(page_id):
    if not _nova_guide_is_admin():
        return jsonify({"success": False, "error": "Admins only"}), 403
    # Videos are bigger than Nova's usual 16 MB upload limit; this route only.
    request.max_content_length = _NG_MEDIA_LIMITS["video"] + _NG_POSTER_LIMIT + _NG_MB
    section, page = _nova_guide_find_page(page_id.split('/')[-1])
    if not page:
        return jsonify({"success": False, "error": "Not found or no access"}), 404
    full_id = f'{section["id"]}/{page["id"]}'
    if len(nova_guide_db.media_for_page(full_id)) >= _NG_MEDIA_PER_PAGE:
        return jsonify({"success": False, "error": f"This page already has {_NG_MEDIA_PER_PAGE} pictures and videos. Remove one first."}), 400
    caption = (request.form.get("caption") or "").strip()[:160]
    if not caption:
        return jsonify({"success": False, "error": "Add a caption that says what it shows."}), 400
    f = request.files.get("file")
    if not f:
        return jsonify({"success": False, "error": "Choose a file to upload."}), 400
    info, err = _ng_store_upload(f, ("image", "video"), _NG_MEDIA_LIMITS)
    if err:
        return jsonify({"success": False, "error": err}), 400
    poster = _ng_store_poster(info)
    author, _ = _nova_guide_user()
    m = nova_guide_db.add_media(full_id, (request.form.get("anchor") or "").strip()[:200], info["kind"], info["file"],
                                poster, info["mime"], info["size"],
                                _ng_duration(request.form.get("duration")) if info["kind"] == "video" else None,
                                caption, _ng_day(request.form.get("recorded_on")), author)
    return jsonify({"success": True, "media": _ng_media_public(m)})


@app.route('/api/nova-guide/media/<media_id>/<which>')
@api_auth_required
def api_nova_guide_media_file(media_id, which):
    m = nova_guide_db.get_media(media_id) if which in ("view", "poster") else None
    if not m or not _ng_media_visible(m):
        return jsonify({"success": False, "error": "Not found or no access"}), 404
    name = m["file"] if which == "view" else m.get("poster")
    path = os.path.join(nova_guide_db.MEDIA_DIR, name) if name and _NG_MEDIA_NAME.match(name) else None
    if not path or not os.path.isfile(path):
        return jsonify({"success": False, "error": "File missing"}), 404
    # conditional=True answers Range requests, so videos can be scrubbed.
    resp = send_file(path, mimetype=_NG_MIME[name.rsplit(".", 1)[1]], conditional=True, max_age=3600)
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


@app.route('/api/nova-guide/media/<media_id>', methods=['POST'])
@api_auth_required
def api_nova_guide_edit_media(media_id):
    if not _nova_guide_is_admin():
        return jsonify({"success": False, "error": "Admins only"}), 403
    body = request.json or {}
    caption = (body.get("caption") or "").strip()[:160]
    if not caption:
        return jsonify({"success": False, "error": "Add a caption that says what it shows."}), 400
    m = nova_guide_db.update_media(media_id, caption, (body.get("anchor") or "").strip()[:200], _ng_day(body.get("recorded_on")))
    if not m:
        return jsonify({"success": False, "error": "Not found"}), 404
    return jsonify({"success": True, "media": _ng_media_public(m)})


@app.route('/api/nova-guide/media/<media_id>/file', methods=['POST'])
@api_auth_required
def api_nova_guide_replace_media(media_id):
    """A new recording for the same spot, e.g. after a screen changed."""
    if not _nova_guide_is_admin():
        return jsonify({"success": False, "error": "Admins only"}), 403
    request.max_content_length = _NG_MEDIA_LIMITS["video"] + _NG_POSTER_LIMIT + _NG_MB
    if not nova_guide_db.get_media(media_id):
        return jsonify({"success": False, "error": "Not found"}), 404
    f = request.files.get("file")
    if not f:
        return jsonify({"success": False, "error": "Choose a file to upload."}), 400
    info, err = _ng_store_upload(f, ("image", "video"), _NG_MEDIA_LIMITS)
    if err:
        return jsonify({"success": False, "error": err}), 400
    poster = _ng_store_poster(info)
    author, _ = _nova_guide_user()
    new, old = nova_guide_db.replace_media_file(
        media_id, info["kind"], info["file"], poster, info["mime"], info["size"],
        _ng_duration(request.form.get("duration")) if info["kind"] == "video" else None,
        _ng_day(request.form.get("recorded_on")), author)
    if not new:
        _ng_remove_files(info["file"], poster)
        return jsonify({"success": False, "error": "Not found"}), 404
    _ng_remove_files(old.get("file"), old.get("poster"))
    return jsonify({"success": True, "media": _ng_media_public(new)})


@app.route('/api/nova-guide/media/<media_id>', methods=['DELETE'])
@api_auth_required
def api_nova_guide_delete_media(media_id):
    if not _nova_guide_is_admin():
        return jsonify({"success": False, "error": "Admins only"}), 403
    m = nova_guide_db.delete_media(media_id)
    if not m:
        return jsonify({"success": False, "error": "Not found"}), 404
    _ng_remove_files(m.get("file"), m.get("poster"))
    return jsonify({"success": True})

