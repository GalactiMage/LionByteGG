"""Builds the data behind the LionByteGG Analytics page (/api/analytics).

Read-only: this only reads the caches and logs the bot and Nova already keep.
Everything is aggregated; no names, emails or other student details are sent,
only dates, counts, categories and staff (moderator) names.

The old response keys (members.total/humans/bots/guests, moderation.total_*,
moderation.users_with_records, varsity.pending/approved/denied,
roles.top_roles) are kept exactly as before so nothing that used them breaks.
"""
import os
from datetime import datetime, timezone

from utils.constants import VARSITY_REG_DIR

from .core import (
    DATA_DIR, MEMBERS_CACHE_FILE, ROLES_CACHE_FILE, load_guest_times, load_json_file,
    load_user_records,
)

try:
    from zoneinfo import ZoneInfo
    _TZ = ZoneInfo("America/Chicago")
except Exception:  # pragma: no cover - tzdata missing
    _TZ = timezone.utc

TICKET_LOG_FILE = os.path.join(DATA_DIR, "ticket_log.json")
VC_LIVE_CACHE_FILE = os.path.join(DATA_DIR, "vc_live_cache.json")
CHANNELS_CACHE_FILE = os.path.join(DATA_DIR, "channels_cache.json")
EMOJIS_CACHE_FILE = os.path.join(DATA_DIR, "emojis_cache.json")
BOT_STATUS_FILE = os.path.join(DATA_DIR, "bot_status.json")
PENDING_VARSITY_FILE = os.path.join(DATA_DIR, "pending_varsity_registrations.json")
VARSITY_INVITES_FILE = os.path.join(DATA_DIR, "varsity_invites.json")
REACTION_ROLES_META_FILE = os.path.join(DATA_DIR, "reaction_roles_meta.json")

# Fixed order for moderation types, so each type always keeps the same color.
MOD_TYPES = ["Warning", "Violation", "AutoMod Flag", "Timeout", "Kick", "Ban"]

# Roles shown in the "Who's here" breakdown, if they exist on the server.
COMMUNITY_ROLES = ["Students", "Esports Team", "Club Member", "eSports", "Minecraft",
                   "Alumni", "Guest", "Intramurals", "Tryouts", "Captain", "Staff"]

PLAYER_TYPE_LABELS = {"varsity": "Varsity", "jv": "JV", "sub_varsity": "Varsity sub",
                      "sub_jv": "JV sub"}


def _parse(ts):
    """ISO string -> aware datetime (UTC assumed when no zone). None if bad."""
    if not ts or not isinstance(ts, str):
        return None
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def _day(ts):
    """ISO string -> 'YYYY-MM-DD' in campus time, or None."""
    d = _parse(ts)
    return d.astimezone(_TZ).strftime("%Y-%m-%d") if d else None


def _hours_between(a, b):
    da, db = _parse(a), _parse(b)
    if not da or not db:
        return None
    h = (db - da).total_seconds() / 3600.0
    return round(h, 2) if h >= 0 else None


def _list(v):
    return v if isinstance(v, list) else []


def _year(v):
    """Free-typed 'Year in School' -> a tidy group."""
    t = str(v or "").strip().lower()
    if not t:
        return "Not given"
    for key, label in (("fresh", "Freshman"), ("soph", "Sophomore"), ("junior", "Junior"),
                       ("super", "Senior"), ("senior", "Senior"), ("grad", "Graduate"),
                       ("master", "Graduate"), ("phd", "Graduate"), ("post", "Graduate")):
        if key in t:
            return label
    return {"1": "Freshman", "1st": "Freshman", "first": "Freshman", "2": "Sophomore", "2nd": "Sophomore",
            "second": "Sophomore", "3": "Junior", "3rd": "Junior", "third": "Junior", "4": "Senior",
            "4th": "Senior", "fourth": "Senior"}.get(t.split()[0], "Other")


def _members():
    data = load_json_file(MEMBERS_CACHE_FILE, [])
    if isinstance(data, dict):
        data = data.get("members", [])
    return [m for m in _list(data) if isinstance(m, dict)]


def _roles():
    return [r for r in _list(load_json_file(ROLES_CACHE_FILE, [])) if isinstance(r, dict)]


def _role_color(c):
    c = (c or "").strip()
    return c if c.startswith("#") and c.lower() not in ("#000000", "#000") else None


def _member_section(members, roles):
    humans = [m for m in members if not m.get("bot")]
    status = {"online": 0, "idle": 0, "dnd": 0, "offline": 0}
    joins = []
    for m in humans:
        s = str(m.get("status") or "offline").lower()
        status[s if s in status else "offline"] += 1
        d = _day(m.get("joined_at"))
        if d:
            joins.append(d)
    joins.sort()

    # New Discord accounts (made < 30 days before they joined) - a spam/alt signal.
    new_accounts = 0
    for m in humans:
        j, c = _parse(m.get("joined_at")), _parse(m.get("created_at"))
        if j and c and (j - c).days < 30:
            new_accounts += 1

    by_name = {}
    for r in roles:
        by_name.setdefault(str(r.get("name", "")), r)
    groups = []
    for name in COMMUNITY_ROLES:
        r = by_name.get(name)
        if r:
            groups.append({"name": name, "count": int(r.get("member_count") or 0),
                           "color": _role_color(r.get("color"))})
    guest_role = int((by_name.get("Guest") or {}).get("member_count") or 0)
    return humans, status, joins, new_accounts, groups, guest_role


def _game_sections(roles):
    """Game interest roles (under the '--Games--' divider) and team roster roles."""
    ordered = sorted(roles, key=lambda r: -int(r.get("position") or 0))
    games, in_games = {}, False
    for r in ordered:
        name = str(r.get("name") or "").strip()
        if name.startswith("-") and "game" in name.lower():
            in_games = True
            continue
        if not in_games:
            continue
        if r.get("managed") or name.startswith("-") or name.lower() in ("new role", "@everyone"):
            continue
        # Same game can exist twice (e.g. two 'IRacing' roles) - add them together.
        key = name.lower()
        g = games.setdefault(key, {"name": name, "count": 0, "color": _role_color(r.get("color"))})
        g["count"] += int(r.get("member_count") or 0)
    games = sorted(games.values(), key=lambda g: -g["count"])

    teams = {}
    for r in roles:
        name = str(r.get("name") or "").strip()
        low = name.lower()
        for suffix, key in ((" varsity", "varsity"), (" jv", "jv")):
            if low.endswith(suffix) and len(name) > len(suffix):
                game = name[: -len(suffix)].strip()
                t = teams.setdefault(game.lower(), {"game": game, "varsity": 0, "jv": 0})
                t[key] += int(r.get("member_count") or 0)
    teams = sorted(teams.values(), key=lambda t: -(t["varsity"] + t["jv"]))
    return games, teams


def _moderation_section():
    user_records = load_user_records() or {}
    items, per_user = [], {}
    for uid, recs in user_records.items():
        for r in _list(recs):
            if not isinstance(r, dict):
                continue
            t = str(r.get("type") or "Other")
            if t == "Unban":
                continue  # an undo, not an action against someone
            per_user[uid] = per_user.get(uid, 0) + 1
            items.append({
                "d": _day(r.get("timestamp")),
                "t": t if t in MOD_TYPES else "Other",
                "m": (str(r.get("moderator") or "").strip() or "Unknown")[:60],
                "s": str(r.get("source") or "discord")[:20],
            })
    items.sort(key=lambda x: x["d"] or "")
    totals = {
        "total_violations": sum(len([r for r in recs if r.get("type") in ("Warning", "Violation")])
                                for recs in user_records.values()),
        "total_kicks": sum(len([r for r in recs if r.get("type") == "Kick"]) for recs in user_records.values()),
        "total_bans": sum(len([r for r in recs if r.get("type") == "Ban"]) for recs in user_records.values()),
        "users_with_records": len(user_records),
    }
    repeat = sum(1 for n in per_user.values() if n >= 2)
    return items, totals, repeat


def _varsity_section():
    stats = {"pending": 0, "approved": 0, "denied": 0}
    items = []
    if os.path.exists(VARSITY_REG_DIR):
        for fname in os.listdir(VARSITY_REG_DIR):
            if not fname.endswith("_varsity.json"):
                continue
            try:
                data = load_json_file(os.path.join(VARSITY_REG_DIR, fname), [])
            except Exception:
                continue
            if not isinstance(data, list):
                continue
            for reg in data:
                if not isinstance(reg, dict):
                    continue
                status = str(reg.get("status") or "Pending").lower()
                if status in stats:
                    stats[status] += 1
                form = reg.get("data") if isinstance(reg.get("data"), dict) else {}
                ptype = str(form.get("player_type") or "").lower()
                items.append({
                    "d": _day(reg.get("timestamp")),
                    "st": status if status in stats else "pending",
                    "pt": PLAYER_TYPE_LABELS.get(ptype, "Not set"),
                    "g": (str(form.get("Primary Game Title") or "").strip() or "Not given")[:40],
                    "y": _year(form.get("Year in School")),
                    "src": "Website" if form.get("source") == "web_form" else "Discord",
                    "rh": _hours_between(reg.get("timestamp"), reg.get("moderated_at"))
                    if status in ("approved", "denied") else None,
                })
    items.sort(key=lambda x: x["d"] or "")

    waiting = 0
    pend = load_json_file(PENDING_VARSITY_FILE, {})
    if isinstance(pend, dict):
        waiting += len(pend)
    inv = load_json_file(VARSITY_INVITES_FILE, {})
    now = datetime.now(timezone.utc)
    for i in _list(inv.get("invites") if isinstance(inv, dict) else None):
        if isinstance(i, dict) and i.get("status") == "active":
            exp = _parse(i.get("expires_at"))
            if not exp or exp > now:
                waiting += 1
    return stats, items, waiting


def _ticket_section():
    log = load_json_file(TICKET_LOG_FILE, {})
    if not isinstance(log, dict):
        log = {}
    items = []
    for t in _list(log.get("closed")) + _list(log.get("open")):
        if not isinstance(t, dict):
            continue
        is_open = t in _list(log.get("open")) or str(t.get("status")).lower() == "open"
        items.append({
            "d": _day(t.get("created_at")),
            "t": (str(t.get("type") or "Other").strip() or "Other")[:50],
            "h": None if is_open else _hours_between(t.get("created_at"), t.get("closed_at")),
            "open": bool(is_open),
        })
    items.sort(key=lambda x: x["d"] or "")
    return items, len(_list(log.get("open")))


def _server_section(roles):
    bot = load_json_file(BOT_STATUS_FILE, {})
    bot = bot if isinstance(bot, dict) else {}
    upd = _parse(bot.get("last_update"))
    online = bool(upd and (datetime.now(timezone.utc) - upd).total_seconds() < 120
                  and str(bot.get("status", "")).lower() == "online")
    channels = _list(load_json_file(CHANNELS_CACHE_FILE, []))
    emojis = load_json_file(EMOJIS_CACHE_FILE, {})
    emojis = _list(emojis.get("emojis")) if isinstance(emojis, dict) else []
    vc = load_json_file(VC_LIVE_CACHE_FILE, {})
    vstats = vc.get("stats", {}) if isinstance(vc, dict) else {}
    rr = load_json_file(REACTION_ROLES_META_FILE, {})
    panels = rr.get("panels", {}) if isinstance(rr, dict) else {}
    rr_roles = sum(len(p.get("reactions") or {}) for p in panels.values() if isinstance(p, dict)) \
        if isinstance(panels, dict) else 0
    return {
        "bot_online": online,
        "latency_ms": bot.get("latency"),
        "updated_at": bot.get("last_update"),
        "channels": len(channels),
        "roles": len([r for r in roles if not str(r.get("name", "")).startswith("-")]),
        "emojis": len(emojis),
        "voice_users": int(vstats.get("total_users") or 0),
        "voice_channels": int(vstats.get("active_vcs") or 0),
        "reaction_panels": len(panels) if isinstance(panels, dict) else 0,
        "reaction_roles": rr_roles,
    }


def build_analytics():
    members = _members()
    roles = _roles()
    humans, status, joins, new_accounts, groups, guest_role = _member_section(members, roles)
    games, teams = _game_sections(roles)
    mod_items, mod_totals, repeat = _moderation_section()
    v_stats, v_items, v_waiting = _varsity_section()
    t_items, t_open = _ticket_section()

    top_roles = sorted(roles, key=lambda x: x.get("member_count", 0), reverse=True)[:10]
    all_roles = sorted(
        [r for r in roles if not r.get("managed") and not str(r.get("name", "")).startswith("-")
         and str(r.get("name", "")) != "@everyone"],
        key=lambda x: -int(x.get("member_count") or 0))

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "today": datetime.now(_TZ).strftime("%Y-%m-%d"),
        "members": {
            "total": len(members),
            "humans": len(humans),
            "bots": len(members) - len(humans),
            "guests": len(load_guest_times()),
            "guest_role": guest_role,
            "status": status,
            "joins": joins,
            "new_accounts": new_accounts,
            "groups": groups,
        },
        "games": games,
        "teams": teams,
        "moderation": dict(mod_totals, items=mod_items, types=MOD_TYPES + ["Other"],
                           repeat_users=repeat),
        "varsity": dict(v_stats, items=v_items, waiting=v_waiting),
        "tickets": {"items": t_items, "open": t_open},
        "roles": {
            "top_roles": [{"name": r.get("name", "Unknown"), "count": r.get("member_count", 0)}
                          for r in top_roles],
            "all": [{"name": str(r.get("name", ""))[:100], "count": int(r.get("member_count") or 0),
                     "color": _role_color(r.get("color"))} for r in all_roles],
        },
        "server": _server_section(roles),
    }
