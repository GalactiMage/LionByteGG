"""Varsity sign-up on the website (recommended; the Discord form still works too).

Staff send a person a private link in a Discord DM ("Congratulations ... you have been
selected to join the <team> team"). The link opens a phone- and computer-friendly form at
/join/<token> with every question the Discord form asks, plus the schedule picture.
The answers are saved in exactly the same place and shape as the Discord form, so the
Varsity Registrations page, approvals and Team Manager all work the same way.

Safety:
  * The form page stands alone: no menus, no links into Nova, never sends anyone to the
    staff login, and nothing on it needs a Nova account.
  * Only a hash of each link's secret is stored, so the data files can't be used to
    rebuild a working link.
  * One person per link. A link works once (after the form is sent the link is wiped,
    so it is dead for good and only shows an error page), runs out after LINK_DAYS days, and sending a
    new one cancels the older ones (only the newest link works).
  * Staff get warned before sending again to someone who already sent a sign-up, and a
    double click can't send two.
  * If the DM can't be delivered (DMs closed), staff get the link to share another way.
  * Per-visitor rate limits, size/type checks on pictures, no caching, no framing.
"""
import hashlib
import os
import re
import secrets
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timedelta, timezone

from flask import jsonify, make_response, render_template, request

from utils.constants import SCHEDULE_IMAGES_DIR as _SCHEDULE_DIR, VARSITY_REG_DIR as _REG_DIR
from utils.safe_json import safe_json_dump

from .core import (
    DATA_DIR, MEMBERS_CACHE_FILE, api_auth_required, api_perm_required, app, get_moderator_id,
    get_moderator_name, load_json_file, logger, safe_queue_append,
)

# Paths live in module globals so tests can point them at throwaway folders.
INVITES_FILE = os.path.join(DATA_DIR, "varsity_invites.json")
QUEUE_FILE = os.path.join(DATA_DIR, "discord_notification_queue.json")
GAMES_FILE = os.path.join(DATA_DIR, "esports_games.json")
VARSITY_REG_DIR = _REG_DIR
SCHEDULE_IMAGES_DIR = _SCHEDULE_DIR
PUBLIC_URL = (os.environ.get("NOVA_PUBLIC_URL") or "https://lionbytegg.magenetwork.org").rstrip("/")

LINK_DAYS = 7
RESEND_COOLDOWN_S = 20
MAX_FILES = 5
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 15 * 1024 * 1024
# The Common Sense Agreement at the end of the form (varsity_join.html). Change this label when its wording changes,
# so each registration records which version the student agreed to.
AGREEMENT_VERSION = "Common Sense Agreement, Dec 2026"

PLAYER_TYPES = {"varsity": "Varsity", "jv": "JV", "sub_varsity": "Substitute Varsity", "sub_jv": "Substitute JV"}
YEARS = ["Freshman", "Sophomore", "Junior", "Senior", "Fifth year or more", "Graduate student"]
JERSEY_SIZES = ["XS", "S", "M", "L", "XL", "2XL", "3XL", "4XL"]
GRAD_TERMS = ["Spring", "Summer", "Fall"]
GRAD_YEARS_AHEAD = 8          # graduation years offered: this year through 8 years out
DEFAULT_GAMES = ["Valorant", "Overwatch 2", "League of Legends", "Rocket League", "Super Smash Bros", "Counter-Strike 2",
                 "Apex Legends", "Call of Duty", "Fortnite", "Rainbow Six Siege", "Marvel Rivals", "iRacing"]

# The form's questions: (form field, saved key, label, max length). Saved keys match the
# Discord form exactly so every page that reads sign-ups keeps working.
TEXT_FIELDS = [
    ("full_name", "Full Name", "Full name", 100),
    ("purdue_email", "Purdue Email", "Purdue email", 254),
    ("personal_email", "Personal Email", "Personal email", 254),
    ("phone", "Phone Number", "Phone number", 30),
    ("puid", "PUID", "PUID", 20),
    ("gpa", "GPA", "GPA", 10),
    ("hometown", "Home Town/City (State)", "Hometown", 100),
    ("year", "Year in School", "Year in school", 40),
    ("major", "Major", "Major", 100),
    ("ign", "IGN", "In-game name", 100),
    ("rank", "Current Rank in Game", "Current rank", 100),
    ("role", "Primary Role", "Main role", 100),
    ("tracker", "Tracker Link", "Stats tracker link", 300),
]
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_lock = threading.RLock()


# ---------------------------------------------------------------- helpers
def _now():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.isoformat()


def _parse(iso):
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _load():
    data = load_json_file(INVITES_FILE, {"invites": []})
    if not isinstance(data, dict) or not isinstance(data.get("invites"), list):
        data = {"invites": []}
    return data


def _save(data):
    # keep the file from growing forever: drop finished links older than 180 days
    cutoff = _now() - timedelta(days=180)
    data["invites"] = [i for i in data["invites"]
                       if i.get("status") == "active" or (_parse(i.get("created_at")) or _now()) > cutoff]
    os.makedirs(os.path.dirname(INVITES_FILE), exist_ok=True)
    safe_json_dump(data, INVITES_FILE, indent=2)


def _effective_status(inv):
    if inv.get("status") == "active" and (_parse(inv.get("expires_at")) or _now()) <= _now():
        return "expired"
    return inv.get("status") or "active"


def _member(user_id):
    try:
        members = load_json_file(MEMBERS_CACHE_FILE, [])
        if isinstance(members, dict):
            members = members.get("members", [])
        return next((m for m in members if str(m.get("id")) == str(user_id)), None)
    except Exception:
        return None


def _games():
    data = load_json_file(GAMES_FILE, None)
    games = []
    if isinstance(data, dict):
        for g in data.get("games", []):
            n = g.get("name") if isinstance(g, dict) else g
            if n and str(n).strip():
                games.append(str(n).strip())
    return games or list(DEFAULT_GAMES)


def _registrations(user_id):
    path = os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json")
    data = load_json_file(path, [])
    if isinstance(data, dict):
        data = [data] if data else []
    return data if isinstance(data, list) else []


def _queue_status(job_id):
    """What the bot did with a DM job: pending | sent | failed | skipped | gone."""
    if not job_id:
        return "gone", None
    for n in load_json_file(QUEUE_FILE, []) or []:
        if n.get("job_id") == job_id:
            if n.get("dm_status") == "success" or n.get("status") == "sent":
                return "sent", None
            if n.get("dm_status") == "failed" or n.get("status") in ("dm_failed", "failed"):
                return "failed", n.get("dm_error") or n.get("error")
            if n.get("status") == "skipped":
                return "skipped", None
            return "pending", None
    return "gone", None


def _summary(inv):
    st = _effective_status(inv)
    dm, err = _queue_status(inv.get("job_id"))
    if dm == "gone":
        dm = inv.get("dm_status") or "unknown"
    return {
        "id": inv.get("id"), "status": st, "player_type": inv.get("player_type"),
        "team": PLAYER_TYPES.get(inv.get("player_type"), inv.get("player_type")),
        "created_at": inv.get("created_at"), "expires_at": inv.get("expires_at"),
        "created_by": (inv.get("created_by") or {}).get("name"),
        "opened_at": inv.get("opened_at"), "open_count": inv.get("open_count", 0),
        "submitted_at": inv.get("submitted_at"), "dm_status": dm, "dm_error": err,
    }


def invite_summary(user_id):
    """Newest web sign-up link for this person (for the member window), or None."""
    with _lock:
        mine = [i for i in _load()["invites"] if str(i.get("user_id")) == str(user_id)]
    if not mine:
        return None
    mine.sort(key=lambda i: i.get("created_at") or "")
    return _summary(mine[-1])


# ---------------------------------------------------------------- rate limits (public pages)
_hits = {}
_hits_lock = threading.Lock()


def _client_ip():
    ip = request.remote_addr or "unknown"
    if ip in ("127.0.0.1", "::1"):
        ip = (request.headers.get("CF-Connecting-IP") or ip).strip()[:64]
    return ip


def _limited(kind, limit, window_s):
    key = (kind, _client_ip())
    now = time.monotonic()
    with _hits_lock:
        q = _hits.setdefault(key, deque())
        while q and now - q[0] > window_s:
            q.popleft()
        if len(q) >= limit:
            return True
        q.append(now)
        if len(_hits) > 5000:   # don't let the table grow without bound
            for k in list(_hits)[:1000]:
                _hits.pop(k, None)
    return False


def _public(resp, status=200):
    """Headers for the public form: never cached, never framed, never indexed, no referrer
    (so the private link can't leak to other sites)."""
    r = make_response(resp, status)
    r.headers["Cache-Control"] = "no-store, max-age=0"
    r.headers["Pragma"] = "no-cache"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "no-referrer"
    r.headers["X-Robots-Tag"] = "noindex, nofollow"
    r.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                                            "script-src 'self' 'unsafe-inline'; connect-src 'self'; form-action 'self'; "
                                            "frame-ancestors 'none'; base-uri 'none'")
    return r


def _page(state, **ctx):
    return render_template("varsity_join.html", state=state, **ctx)


# ---------------------------------------------------------------- staff API
@app.route("/api/members/<user_id>/send-varsity-link", methods=["POST"])
@api_auth_required
@api_perm_required("varsity.send_registration")
def api_send_varsity_link(user_id):
    """Create a private sign-up link for this person and have LionByteGG DM it to them."""
    user_id = str(user_id).strip()
    if not re.fullmatch(r"\d{15,21}", user_id):
        return jsonify({"success": False, "message": "That isn't a valid Discord ID."}), 400
    body = request.get_json(silent=True) or {}
    player_type = body.get("player_type", "varsity")
    if player_type not in PLAYER_TYPES:
        return jsonify({"success": False, "message": "Pick a player type."}), 400
    confirmed = bool(body.get("confirm"))
    now = _now()

    with _lock:
        data = _load()
        mine = [i for i in data["invites"] if str(i.get("user_id")) == user_id]
        newest = max(mine, key=lambda i: i.get("created_at") or "", default=None)
        # 1) a double click / two staff at once: refuse a second link within a few seconds
        if newest and (now - (_parse(newest.get("created_at")) or now)).total_seconds() < RESEND_COOLDOWN_S:
            return jsonify({"success": False, "code": "too_soon",
                            "message": "A link was just sent to them a moment ago. Give it a few seconds before sending another."}), 429
        # 2) they already sent a sign-up: make staff confirm on purpose
        if not confirmed:
            regs = _registrations(user_id)
            open_regs = [r for r in regs if str(r.get("status", "")).lower() in ("pending", "approved")]
            if open_regs:
                last = open_regs[-1]
                return jsonify({"success": False, "code": "needs_confirm",
                                "message": f"They already have a {str(last.get('status')).lower()} sign-up from "
                                           f"{(_parse(last.get('timestamp')) or now).strftime('%b %d, %Y')}. Send a new link anyway?"}), 409
            active = [i for i in mine if _effective_status(i) == "active"]
            if active:
                a = max(active, key=lambda i: i.get("created_at") or "")
                dm, _ = _queue_status(a.get("job_id"))
                return jsonify({"success": False, "code": "needs_confirm",
                                "message": ("Their last link never reached them (DM failed). " if dm == "failed" else
                                            "They already have a working link from "
                                            f"{(_parse(a.get('created_at')) or now).strftime('%b %d')}. ") +
                                           "Sending a new one cancels the old link. Continue?"}), 409
        # 3) only the newest link works: cancel the older ones
        token = secrets.token_urlsafe(32)
        inv_id = "inv_" + uuid.uuid4().hex[:12]
        job_id = f"vlink_{user_id}_{uuid.uuid4().hex[:8]}"
        replaced = 0
        for i in mine:
            if _effective_status(i) == "active":
                i["status"] = "replaced"
                i["replaced_by"] = inv_id
                i["replaced_at"] = _iso(now)
                replaced += 1
        m = _member(user_id) or {}
        inv = {
            "id": inv_id, "user_id": user_id,
            "user_name": m.get("display_name") or m.get("name") or "",
            "player_type": player_type, "token_hash": _hash(token),
            "created_at": _iso(now), "expires_at": _iso(now + timedelta(days=LINK_DAYS)),
            "created_by": {"id": str(get_moderator_id() or ""), "name": get_moderator_name()},
            "status": "active", "job_id": job_id, "open_count": 0,
        }
        data["invites"].append(inv)
        _save(data)

    link = f"{PUBLIC_URL}/join/{token}"
    safe_queue_append(QUEUE_FILE, {
        "type": "send_varsity_link", "user_id": user_id, "player_type": player_type,
        "team_name": PLAYER_TYPES[player_type], "invite_id": inv_id, "link": link,
        "expires_at": inv["expires_at"], "job_id": job_id,
        "status": "pending", "dm_status": "pending", "timestamp": _iso(now),
    })
    logger.info(f"[VarsityWeb] {get_moderator_name()} sent a {player_type} sign-up link to {user_id} (replaced {replaced})")
    return jsonify({"success": True, "job_id": job_id, "link": link, "invite": _summary(inv), "replaced": replaced,
                    "message": f"{PLAYER_TYPES[player_type]} sign-up link will be sent shortly."})


@app.route("/api/varsity-invites/<user_id>")
@api_auth_required
@api_perm_required("varsity.send_registration")
def api_varsity_invite_status(user_id):
    return jsonify({"invite": invite_summary(user_id)})


@app.route("/api/varsity-invites/<user_id>/cancel", methods=["POST"])
@api_auth_required
@api_perm_required("varsity.send_registration")
def api_varsity_invite_cancel(user_id):
    """Turn off this person's working link(s)."""
    n = 0
    with _lock:
        data = _load()
        for i in data["invites"]:
            if str(i.get("user_id")) == str(user_id) and _effective_status(i) == "active":
                i["status"] = "cancelled"
                i["cancelled_at"] = _iso(_now())
                i["cancelled_by"] = get_moderator_name()
                n += 1
        if n:
            _save(data)
    return jsonify({"success": True, "cancelled": n,
                    "message": "Link cancelled." if n else "They had no working link."})


# ---------------------------------------------------------------- public form
def _find(token):
    """(invite, data) for a token, or (None, data). Caller holds _lock."""
    data = _load()
    if not token or len(token) > 200 or not re.fullmatch(r"[A-Za-z0-9_\-]+", token):
        return None, data
    h = _hash(token)
    for i in data["invites"]:
        if secrets.compare_digest(i.get("token_hash", ""), h):
            return i, data
    return None, data


def _closed_state(inv):
    st = _effective_status(inv) if inv else "invalid"
    return None if st == "active" else st


@app.route("/join/<token>", methods=["GET"])
def varsity_join_page(token):
    if _limited("join_get", 60, 600):
        return _public(_page("slow"), 429)
    try:
        with _lock:
            inv, data = _find(token)
            closed = _closed_state(inv)
            if closed:
                return _public(_page(closed, submitted_at=_parse(inv.get("submitted_at")) if inv else None),
                               404 if closed == "invalid" else 410)
            inv["open_count"] = int(inv.get("open_count") or 0) + 1
            inv.setdefault("opened_at", _iso(_now()))
            inv["last_opened_at"] = _iso(_now())
            _save(data)
            ctx = dict(team=PLAYER_TYPES.get(inv["player_type"], "Varsity"), player_type=inv["player_type"],
                       name=inv.get("user_name") or "", expires=_parse(inv["expires_at"]),
                       games=_games(), years=YEARS, sizes=JERSEY_SIZES, max_files=MAX_FILES,
                       grad_terms=GRAD_TERMS, grad_years=_grad_years(),
                       max_mb=MAX_FILE_BYTES // (1024 * 1024))
        return _public(_page("form", **ctx))
    except Exception as e:
        logger.error(f"[VarsityWeb] join page error: {e}", exc_info=True)
        return _public(_page("error"), 500)


def _sniff_image(head):
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    return None


def _grad_years():
    y = datetime.now().year
    return [str(y + i) for i in range(GRAD_YEARS_AHEAD + 1)]


def _clean(v, n):
    v = (v or "").replace("\r\n", "\n").strip()
    v = "".join(ch for ch in v if ch == "\n" or ch >= " ")   # drop control characters
    return v[:n]


@app.route("/join/<token>/submit", methods=["POST"])
def varsity_join_submit(token):
    if _limited("join_post", 12, 600):
        return _public(jsonify({"ok": False, "message": "Too many tries. Wait a few minutes and try again."}), 429)
    f = request.form
    errors = {}
    vals = {}
    for field, _key, label, n in TEXT_FIELDS:
        vals[field] = _clean(f.get(field), n)
        if not vals[field]:
            errors[field] = f"{label} is required."
    vals["notes"] = _clean(f.get("notes"), 2000)
    game = _clean(f.get("game"), 100)
    size = _clean(f.get("jersey_size"), 10)
    jname = _clean(f.get("jersey_name"), 40)
    if game not in _games():
        errors["game"] = "Pick your game."
    for fld in ("purdue_email", "personal_email"):
        if vals.get(fld) and not _EMAIL_RE.match(vals[fld]):
            errors[fld] = "That doesn't look like an email address."
    if vals.get("phone") and len(re.sub(r"\D", "", vals["phone"])) < 10:
        errors["phone"] = "Enter a full phone number with area code."
    if vals.get("puid") and (not re.fullmatch(r"\d{8,10}", vals["puid"].replace(" ", ""))
                             or not vals["puid"].replace(" ", "").strip("0")):
        errors["puid"] = "Your PUID is the 8 to 10 digit number on your student ID."
    if vals.get("gpa"):
        try:
            g = float(vals["gpa"])
            if not 0 <= g <= 4.0:
                raise ValueError
        except ValueError:
            errors["gpa"] = "Enter your GPA as a number from 0 to 4.0, like 3.2."
    if vals.get("year") and vals["year"] not in YEARS:
        errors["year"] = "Pick your year in school."
    grad_term = _clean(f.get("grad_term"), 10)
    grad_year = _clean(f.get("grad_year"), 4)
    # last year still accepted, so a form opened before New Year can be sent after it
    if grad_term not in GRAD_TERMS or grad_year not in [str(datetime.now().year - 1)] + _grad_years():
        errors["graduation"] = "Pick the semester and year you expect to graduate."
    if size not in JERSEY_SIZES:
        errors["jersey_size"] = "Pick a jersey size."
    if not jname:
        errors["jersey_name"] = "Enter the name for the back of the jersey."

    files = [x for x in request.files.getlist("schedule") if x and x.filename]
    pics = []
    if not files:
        errors["schedule"] = "Add a picture or screenshot of your class schedule."
    elif len(files) > MAX_FILES:
        errors["schedule"] = f"Up to {MAX_FILES} pictures."
    else:
        total = 0
        for x in files:
            blob = x.read(MAX_FILE_BYTES + 1)
            total += len(blob)
            ext = _sniff_image(blob[:16])
            if len(blob) > MAX_FILE_BYTES:
                errors["schedule"] = f"Each picture must be under {MAX_FILE_BYTES // (1024 * 1024)} MB."
            elif not ext:
                errors["schedule"] = "Pictures must be PNG, JPG, GIF or WEBP. A screenshot works great."
            pics.append((blob, ext))
        if total > MAX_TOTAL_BYTES:
            errors["schedule"] = "Those pictures are too big together. Try fewer or smaller ones."
    if (f.get("agree") or "") != "yes":
        errors["agree"] = "Tick the box to agree to the Common Sense Agreement before you submit."
    if errors:
        return _public(jsonify({"ok": False, "errors": errors, "message": "Please fix the highlighted answers."}), 400)

    saved_files = []
    try:
        with _lock:
            inv, data = _find(token)
            closed = _closed_state(inv)
            if closed:
                msg = {"submitted": "This link no longer works. It was already used to send a registration.",
                       "replaced": "This link was replaced by a newer one. Check your Discord DMs from LionByteGG.",
                       "cancelled": "This link was cancelled. Please contact PNW Esports staff.",
                       "expired": "This link has expired. Ask PNW Esports staff to send you a new one."}.get(closed, "This link no longer works. Sign-up links can only be used once.")
                return _public(jsonify({"ok": False, "closed": closed, "message": msg}), 410)
            user_id = str(inv["user_id"])
            os.makedirs(SCHEDULE_IMAGES_DIR, exist_ok=True)
            os.makedirs(VARSITY_REG_DIR, exist_ok=True)
            stamp = _now().strftime("%Y%m%d_%H%M%S")
            for idx, (blob, ext) in enumerate(pics):
                name = f"{user_id}_{stamp}_{idx}{ext}"
                with open(os.path.join(SCHEDULE_IMAGES_DIR, name), "wb") as fh:
                    fh.write(blob)
                saved_files.append(name)

            jersey = f"{size} - {jname}"
            reg = {"Primary Game Title": game}
            for field, key, _label, _n in TEXT_FIELDS:
                reg[key] = vals[field]
            reg["PUID"] = vals["puid"].replace(" ", "")
            reg["Expected Graduation"] = f"{grad_term} {grad_year}"     # e.g. "Spring 2029"
            reg["Jersey Details"] = jersey
            reg["Anything Else"] = vals["notes"]
            reg["Common Sense Agreement"] = f"Agreed {_iso(_now())} ({AGREEMENT_VERSION})"
            reg["admin_user"] = {"id": (inv.get("created_by") or {}).get("id") or "", "name": (inv.get("created_by") or {}).get("name") or "Nova"}
            reg["player_type"] = inv["player_type"]
            reg["attachments"] = saved_files
            reg["source"] = "web_form"
            reg["invite_id"] = inv["id"]
            entry = {"type": "VarsityRegistration", "status": "Pending", "data": reg, "timestamp": _iso(_now())}
            path = os.path.join(VARSITY_REG_DIR, f"{user_id}_varsity.json")
            existing = _registrations(user_id)
            existing.append(entry)
            safe_json_dump(existing, path, indent=2)

            inv["status"] = "submitted"
            inv["submitted_at"] = entry["timestamp"]
            inv["token_hash"] = ""   # kill the link for good: it can never match again
            _save(data)
        team = PLAYER_TYPES.get(inv["player_type"], "Varsity")
    except Exception as e:
        logger.error(f"[VarsityWeb] submit failed: {e}", exc_info=True)
        for name in saved_files:   # don't leave half a sign-up behind
            try:
                os.remove(os.path.join(SCHEDULE_IMAGES_DIR, name))
            except OSError:
                pass
        return _public(jsonify({"ok": False, "message": "Something went wrong saving your form. Nothing was lost on your side: try Submit again."}), 500)

    # After saving: tell staff (bell) and have the bot post it for review + thank the student.
    try:
        _notify(reg.get("Full Name") or "Someone", team, user_id)
    except Exception as e:
        logger.warning(f"[VarsityWeb] bell notification failed: {e}")
    try:
        safe_queue_append(QUEUE_FILE, {"type": "varsity_web_submitted", "user_id": user_id, "player_type": inv["player_type"],
                                       "invite_id": inv["id"],
                                       "status": "pending", "timestamp": _iso(_now())})
    except Exception as e:
        logger.warning(f"[VarsityWeb] bot queue failed: {e}")
    return _public(jsonify({"ok": True}))


def _notify(full_name, team, user_id):
    from .site_hooks import add_live_notification
    add_live_notification("registration", "New Registration (website form)",
                          f"{full_name} submitted a {team} registration", link="/varsity", target_id=user_id)
