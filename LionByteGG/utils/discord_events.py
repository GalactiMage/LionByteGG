"""Caches the Discord server's scheduled events for Nova's Digital Signage.

The web dashboard can't talk to Discord directly, so the bot periodically writes
the upcoming/live events (public fields only) to data/discord_events.json.
"""
import json
import os
import tempfile
from datetime import datetime, timezone


def _status_name(ev):
    s = getattr(ev, "status", None)
    return (getattr(s, "name", None) or str(s or "")).lower()


async def save_discord_events_cache(bot, guild_id, data_dir):
    guild = bot.get_guild(guild_id)
    if not guild:
        return 0
    try:
        events = await guild.fetch_scheduled_events(with_counts=True)
    except TypeError:
        events = await guild.fetch_scheduled_events()
    out = []
    for ev in events:
        status = _status_name(ev)
        if status in ("completed", "canceled", "cancelled", "ended"):
            continue
        channel = getattr(ev, "channel", None)
        cover = getattr(ev, "cover_image", None)
        out.append({
            "id": str(ev.id),
            "name": ev.name or "",
            "description": (ev.description or "")[:400],
            "start": ev.start_time.astimezone(timezone.utc).isoformat() if ev.start_time else None,
            "end": ev.end_time.astimezone(timezone.utc).isoformat() if getattr(ev, "end_time", None) else None,
            "location": getattr(ev, "location", None) or (channel.name if channel else ""),
            "status": status,
            "image": cover.url if cover else None,
            "interested": getattr(ev, "user_count", None),
        })
    out.sort(key=lambda e: e["start"] or "")
    payload = {"fetched_at": datetime.now(timezone.utc).isoformat(), "events": out}
    os.makedirs(data_dir, exist_ok=True)
    target = os.path.join(data_dir, "discord_events.json")
    fd, tmp = tempfile.mkstemp(dir=data_dir, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    os.replace(tmp, target)
    return len(out)
