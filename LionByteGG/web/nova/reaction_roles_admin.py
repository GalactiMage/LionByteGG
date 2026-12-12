"""Reaction Roles page: manage reaction role panels from Nova.

Nova never edits the reaction role files itself (the bot keeps them in memory and is the
only writer). Every change is a queued job that LionByteGG runs within ~10 seconds:
  rr_create  post a new panel (or use an existing message) with emoji -> role pairs
  rr_add     add one emoji -> role to a panel (the bot reacts with it)
  rr_remove  take one off (the bot removes the reaction)
  rr_edit    change the title/text of a panel LionByteGG posted
  rr_delete  stop a panel (optionally delete LionByteGG's message)
  rr_refresh re-check every panel in Discord
The page polls /api/reaction-roles/jobs/<id> to show the result.
"""
import os
import re
import unicodedata
import uuid
from datetime import datetime, timezone

from flask import jsonify, request

from .core import (
    DATA_DIR, GUILD_ID, api_auth_required, api_perm_required, app, get_moderator_name,
    load_json_file, logger, safe_queue_append,
)

RR_FILE = os.path.join(DATA_DIR, "reaction_roles.json")
META_FILE = os.path.join(DATA_DIR, "reaction_roles_meta.json")
ROLES_FILE = os.path.join(DATA_DIR, "roles_cache.json")
CHANNELS_FILE = os.path.join(DATA_DIR, "channels_cache.json")
EMOJIS_FILE = os.path.join(DATA_DIR, "emojis_cache.json")
BOT_STATUS_FILE = os.path.join(DATA_DIR, "bot_status.json")
QUEUE_FILE = os.path.join(DATA_DIR, "discord_notification_queue.json")
MAX_PER_MESSAGE = 20
_CUSTOM_RE = re.compile(r"^<(a?):(\w{2,32}):(\d{15,21})>$")


def _now():
    return datetime.now(timezone.utc)


def _parse(iso):
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _norm(e):
    return str(e).replace("️", "").strip()


def _same_emoji(a, b):
    ma, mb = _CUSTOM_RE.match(str(a).strip()), _CUSTOM_RE.match(str(b).strip())
    if ma or mb:
        return bool(ma and mb and ma.group(3) == mb.group(3))
    return _norm(a) == _norm(b)


def _emoji_info(text, emojis_by_id):
    m = _CUSTOM_RE.match(str(text).strip())
    if m:
        e = emojis_by_id.get(m.group(3))
        ext = "gif" if m.group(1) else "png"
        return {"text": text, "custom": True, "id": m.group(3), "name": m.group(2),
                "url": (e or {}).get("url") or f"https://cdn.discordapp.com/emojis/{m.group(3)}.{ext}?size=64",
                "on_server": bool(e)}
    return {"text": text, "custom": False}


def _bot_online():
    st = load_json_file(BOT_STATUS_FILE, {}) or {}
    t = _parse(st.get("last_update"))
    return bool(t and (_now() - t).total_seconds() < 120 and st.get("status") == "online")


def _roles():
    roles = load_json_file(ROLES_FILE, []) or []
    return [r for r in roles if isinstance(r, dict) and r.get("id")]


def _emojis():
    data = load_json_file(EMOJIS_FILE, {}) or {}
    return data.get("emojis", []) if isinstance(data, dict) else [], (data.get("bot") or {}) if isinstance(data, dict) else {}


def _mapping():
    data = load_json_file(RR_FILE, {}) or {}
    return data if isinstance(data, dict) else {}


def _queue():
    q = load_json_file(QUEUE_FILE, []) or []
    return q if isinstance(q, list) else []


def _queue_job(job):
    job.update({"job_id": f"rr_{uuid.uuid4().hex[:12]}", "status": "pending",
                "requested_by": get_moderator_name(), "timestamp": _now().isoformat()})
    safe_queue_append(QUEUE_FILE, job)
    logger.info(f"[ReactionRoles] {job['requested_by']} queued {job['type']} {job.get('message_id', '')} {job.get('emoji', '')}")
    return job["job_id"]


def _role_check(role_id, roles_by_id, bot):
    """None if LionByteGG can hand this role out, otherwise a plain reason."""
    r = roles_by_id.get(str(role_id))
    if not r:
        return "That role doesn't exist anymore."
    if r.get("managed"):
        return f"{r['name']} belongs to a bot or integration and can't be handed out."
    pos = bot.get("top_role_position")
    if pos is not None and int(r.get("position", 0)) >= int(pos):
        return (f"LionByteGG can't give out {r['name']} because it's above LionByteGG's own role. "
                f"In Discord: Server Settings > Roles, drag LionByteGG above {r['name']}.")
    if bot and bot.get("manage_roles") is False:
        return "LionByteGG doesn't have the Manage Roles permission in Discord."
    return None


def _clean_emoji(raw, emojis_by_id):
    """Returns (emoji_text, error)."""
    e = str(raw or "").strip()
    if not e:
        return None, "Pick an emoji."
    m = _CUSTOM_RE.match(e)
    if m:
        if m.group(3) not in emojis_by_id:
            return None, "That custom emoji isn't from this server, so LionByteGG can't use it."
        return e, None
    keycap = "\u20e3" in e   # 1️⃣ #️⃣ etc. start with a plain digit/symbol
    if len(e) > 16 or any(ch.isspace() for ch in e) or (not keycap and any(unicodedata.category(ch)[0] in "LNP" and ord(ch) < 0x2000 for ch in e)):
        return None, "That doesn't look like a single emoji. Pick one from the list or paste just one emoji."
    return e, None


# ---------------------------------------------------------------- read
@app.route("/api/reaction-roles/panels")
@api_auth_required
@api_perm_required("page.reaction_roles")
def api_rr_panels():
    mapping = _mapping()
    meta = load_json_file(META_FILE, {}) or {}
    pmeta = meta.get("panels", {}) if isinstance(meta, dict) else {}
    roles = _roles()
    roles_by_id = {str(r["id"]): r for r in roles}
    emojis, bot = _emojis()
    bot = bot or (meta.get("bot") if isinstance(meta, dict) else {}) or {}
    emojis_by_id = {str(e.get("id")): e for e in emojis}
    pending = [q for q in _queue() if str(q.get("type", "")).startswith("rr_") and q.get("status") == "pending"]

    panels = []
    for mid, em in mapping.items():
        pm = pmeta.get(str(mid), {})
        present = pm.get("reactions")
        counts = pm.get("reaction_counts") or {}
        items = []
        for emoji, rid in (em or {}).items():
            r = roles_by_id.get(str(rid))
            problem = _role_check(rid, roles_by_id, bot)
            on_msg = None if present is None else any(_same_emoji(emoji, p) for p in present)
            cnt = next((c for k, c in counts.items() if _same_emoji(k, emoji)), None)
            items.append({
                "emoji": _emoji_info(emoji, emojis_by_id),
                "role": {"id": str(rid), "name": r["name"], "color": r.get("color") or "#99aab5",
                         "members": r.get("member_count"), "position": r.get("position")} if r else {"id": str(rid), "name": None},
                "problem": problem,
                "reaction_missing": on_msg is False,
                "reacted": max(0, (cnt or 0) - 1) if cnt is not None else None,   # minus LionByteGG's own reaction
            })
        panels.append({
            "message_id": str(mid), "items": items,
            "channel_id": pm.get("channel_id"), "channel_name": pm.get("channel_name"),
            "jump_url": pm.get("jump_url") or (f"https://discord.com/channels/{GUILD_ID}/{pm['channel_id']}/{mid}" if pm.get("channel_id") else None),
            "by_bot": bool(pm.get("by_bot")), "managed": bool(pm.get("managed")),
            "author_name": pm.get("author_name"), "missing": bool(pm.get("missing")),
            "title": pm.get("title") if pm.get("managed") else (pm.get("embed_title") or ""),
            "description": pm.get("description") if pm.get("managed") else "",
            "preview": pm.get("content") or pm.get("embed_description") or "",
            "color": pm.get("color"), "checked_at": pm.get("checked_at"), "known": bool(pm),
            "pending": [{"type": q["type"], "emoji": q.get("emoji"), "role_id": q.get("role_id"), "job_id": q.get("job_id")}
                        for q in pending if str(q.get("message_id")) == str(mid)],
        })

    channels = [c for c in (load_json_file(CHANNELS_FILE, []) or []) if isinstance(c, dict)]
    role_list = sorted(
        [{"id": str(r["id"]), "name": r["name"], "color": r.get("color") or "#99aab5", "members": r.get("member_count", 0),
          "position": r.get("position", 0), "blocked": _role_check(r["id"], roles_by_id, bot)}
         for r in roles if not r.get("managed") and r.get("name") != "@everyone"],
        key=lambda r: -int(r["position"] or 0))
    return jsonify({
        "panels": panels,
        "roles": role_list,
        "emojis": [{"id": str(e.get("id")), "name": e.get("name"), "text": e.get("text") or f"<{'a' if e.get('animated') else ''}:{e.get('name')}:{e.get('id')}>",
                    "url": e.get("url"), "animated": bool(e.get("animated"))} for e in emojis if e.get("available", True)],
        "channels": [{"id": str(c["id"]), "name": c.get("name"), "category": c.get("category")} for c in channels],
        "bot": {"online": _bot_online(), "top_role_name": bot.get("top_role_name"), "top_role_position": bot.get("top_role_position"),
                "manage_roles": bot.get("manage_roles"), "known": bool(bot)},
        "creating": [{"job_id": q.get("job_id"), "title": q.get("title")} for q in pending if q.get("type") == "rr_create"],
        "meta_updated_at": meta.get("updated_at") if isinstance(meta, dict) else None,
        "max_per_message": MAX_PER_MESSAGE,
    })


@app.route("/api/reaction-roles/jobs/<job_id>")
@api_auth_required
@api_perm_required("page.reaction_roles")
def api_rr_job(job_id):
    for q in _queue():
        if q.get("job_id") == job_id:
            return jsonify({"status": q.get("status"), "error": q.get("error"), "result": q.get("result"),
                            "bot_online": _bot_online()})
    return jsonify({"status": "gone", "bot_online": _bot_online()})


# ---------------------------------------------------------------- changes
def _items_from(body, emojis_by_id, roles_by_id, bot, existing=None):
    items, errors, seen = [], [], list(existing or [])
    for it in body.get("items") or []:
        emoji, err = _clean_emoji(it.get("emoji"), emojis_by_id)
        rid = str(it.get("role_id") or "")
        if err:
            errors.append(err); continue
        if not re.fullmatch(r"\d{5,21}", rid):
            errors.append("Pick a role."); continue
        if any(_same_emoji(emoji, s) for s in seen):
            errors.append(f"{emoji} is used twice. Each emoji can only be used once per message."); continue
        problem = _role_check(rid, roles_by_id, bot)
        if problem:
            errors.append(problem); continue
        seen.append(emoji)
        items.append({"emoji": emoji, "role_id": rid})
    return items, errors


def _ctx():
    roles_by_id = {str(r["id"]): r for r in _roles()}
    emojis, bot = _emojis()
    return roles_by_id, {str(e.get("id")): e for e in emojis}, bot or {}


@app.route("/api/reaction-roles/panels", methods=["POST"])
@api_auth_required
@api_perm_required("reaction_roles.manage")
def api_rr_create():
    body = request.get_json(silent=True) or {}
    roles_by_id, emojis_by_id, bot = _ctx()
    items, errors = _items_from(body, emojis_by_id, roles_by_id, bot)
    if errors:
        return jsonify({"success": False, "message": errors[0]}), 400
    if len(items) > MAX_PER_MESSAGE:
        return jsonify({"success": False, "message": f"A message can have at most {MAX_PER_MESSAGE} reactions."}), 400
    job = {"type": "rr_create", "items": items}
    if body.get("mode") == "existing":
        m = re.search(r"discord(?:app)?\.com/channels/(\d+)/(\d+)/(\d+)", str(body.get("link") or ""))
        if not m:
            return jsonify({"success": False, "message": "Paste the message link (right-click the message in Discord > Copy Message Link)."}), 400
        if str(m.group(1)) != str(GUILD_ID):
            return jsonify({"success": False, "message": "That message is in a different server."}), 400
        if m.group(3) in _mapping():
            return jsonify({"success": False, "message": "That message already has reaction roles. Add more from its card."}), 400
        job.update({"mode": "existing", "channel_id": m.group(2), "message_id": m.group(3)})
    else:
        cid = str(body.get("channel_id") or "")
        chans = {str(c.get("id")) for c in (load_json_file(CHANNELS_FILE, []) or []) if isinstance(c, dict)}
        if cid not in chans:
            return jsonify({"success": False, "message": "Pick a channel."}), 400
        title = str(body.get("title") or "").strip()[:256]
        if not title:
            return jsonify({"success": False, "message": "Give the panel a title."}), 400
        color = str(body.get("color") or "#d4af37").lstrip("#")
        job.update({"mode": "new", "channel_id": cid, "title": title,
                    "description": str(body.get("description") or "").strip()[:2000],
                    "color": int(color, 16) if re.fullmatch(r"[0-9a-fA-F]{6}", color) else 0xD4AF37})
    return jsonify({"success": True, "job_id": _queue_job(job)})


@app.route("/api/reaction-roles/panels/<message_id>/items", methods=["POST"])
@api_auth_required
@api_perm_required("reaction_roles.manage")
def api_rr_add(message_id):
    mapping = _mapping()
    if str(message_id) not in mapping:
        return jsonify({"success": False, "message": "That panel isn't set up anymore. Refresh the page."}), 404
    body = request.get_json(silent=True) or {}
    roles_by_id, emojis_by_id, bot = _ctx()
    existing = list(mapping[str(message_id)].keys())
    pend = [q.get("emoji") for q in _queue() if q.get("type") == "rr_add" and q.get("status") == "pending" and str(q.get("message_id")) == str(message_id)]
    if len(existing) + len(pend) >= MAX_PER_MESSAGE:
        return jsonify({"success": False, "message": f"This message already has {MAX_PER_MESSAGE} reactions, the most Discord allows."}), 400
    items, errors = _items_from({"items": [body]}, emojis_by_id, roles_by_id, bot, existing=existing + [p for p in pend if p])
    if errors:
        return jsonify({"success": False, "message": errors[0].replace("is used twice. Each emoji can only be used once per message.", "is already on this panel.")}), 400
    it = items[0]
    meta = (load_json_file(META_FILE, {}) or {}).get("panels", {}).get(str(message_id), {})
    job_id = _queue_job({"type": "rr_add", "message_id": str(message_id), "channel_id": meta.get("channel_id"),
                         "emoji": it["emoji"], "role_id": it["role_id"]})
    return jsonify({"success": True, "job_id": job_id})


@app.route("/api/reaction-roles/panels/<message_id>/items/remove", methods=["POST"])
@api_auth_required
@api_perm_required("reaction_roles.manage")
def api_rr_remove(message_id):
    mapping = _mapping().get(str(message_id))
    if mapping is None:
        return jsonify({"success": False, "message": "That panel isn't set up anymore. Refresh the page."}), 404
    emoji = (request.get_json(silent=True) or {}).get("emoji")
    if not any(_same_emoji(emoji, k) for k in mapping):
        return jsonify({"success": False, "message": "That emoji isn't on this panel."}), 404
    return jsonify({"success": True, "job_id": _queue_job({"type": "rr_remove", "message_id": str(message_id), "emoji": emoji})})


@app.route("/api/reaction-roles/panels/<message_id>/edit", methods=["POST"])
@api_auth_required
@api_perm_required("reaction_roles.manage")
def api_rr_edit(message_id):
    if str(message_id) not in _mapping():
        return jsonify({"success": False, "message": "That panel isn't set up anymore. Refresh the page."}), 404
    body = request.get_json(silent=True) or {}
    title = str(body.get("title") or "").strip()[:256]
    if not title:
        return jsonify({"success": False, "message": "Give the panel a title."}), 400
    job = {"type": "rr_edit", "message_id": str(message_id), "title": title, "description": str(body.get("description") or "").strip()[:2000]}
    color = str(body.get("color") or "").lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", color):
        job["color"] = int(color, 16)
    return jsonify({"success": True, "job_id": _queue_job(job)})


@app.route("/api/reaction-roles/panels/<message_id>/delete", methods=["POST"])
@api_auth_required
@api_perm_required("reaction_roles.manage")
def api_rr_delete(message_id):
    if str(message_id) not in _mapping():
        return jsonify({"success": False, "message": "That panel isn't set up anymore. Refresh the page."}), 404
    body = request.get_json(silent=True) or {}
    return jsonify({"success": True, "job_id": _queue_job({"type": "rr_delete", "message_id": str(message_id),
                                                           "delete_message": bool(body.get("delete_message"))})})


@app.route("/api/reaction-roles/refresh", methods=["POST"])
@api_auth_required
@api_perm_required("page.reaction_roles")
def api_rr_refresh():
    if any(q.get("type") == "rr_refresh" and q.get("status") == "pending" for q in _queue()):
        return jsonify({"success": True, "job_id": next(q["job_id"] for q in _queue() if q.get("type") == "rr_refresh" and q.get("status") == "pending")})
    return jsonify({"success": True, "job_id": _queue_job({"type": "rr_refresh"})})


def queue_reload():
    """After someone saves reaction_roles.json directly, have the bot load it (it keeps it in memory)."""
    try:
        _queue_job({"type": "rr_reload"})
    except Exception as e:
        logger.warning(f"[ReactionRoles] reload queue failed: {e}")
