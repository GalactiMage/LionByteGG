"""Reaction roles: react to a message to get a role, remove the reaction to drop it.

Panels can be managed from Nova (Reaction Roles page) through the dashboard queue, or
with /setup_reaction_role in Discord. The bot is the only writer of these files:
  data/reaction_roles.json       {message_id: {emoji: role_id}}   (format unchanged)
  data/reaction_roles_meta.json  where each message lives and what is on it, for Nova
"""
import asyncio
import os
import re
from datetime import datetime, timezone

import discord
from discord.ext import commands, tasks

from utils.safe_json import safe_json_dump, safe_json_load
from utils.constants import GUILD_ID

# Absolute path (was "data", which depended on the folder the bot was started from).
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
REACTION_ROLE_FILE = os.path.join(DATA_DIR, "reaction_roles.json")
META_FILE = os.path.join(DATA_DIR, "reaction_roles_meta.json")
PANEL_COLOR = 0xD4AF37
MAX_PER_MESSAGE = 20   # Discord allows 20 different reactions on one message
JOB_TYPES = {"rr_add", "rr_remove", "rr_create", "rr_edit", "rr_delete", "rr_refresh", "rr_reload"}


def _norm(emoji):
    """Same emoji written two ways (with/without the invisible variation selector) should match."""
    return str(emoji).replace("️", "").strip()


def _custom_id(emoji):
    m = re.fullmatch(r"<a?:\w+:(\d+)>", str(emoji).strip())
    return int(m.group(1)) if m else None


def _same_emoji(a, b):
    ca, cb = _custom_id(a), _custom_id(b)
    if ca or cb:
        return ca is not None and ca == cb
    return _norm(a) == _norm(b)


def _now():
    return datetime.now(timezone.utc).isoformat()


class ReactionRoles(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.reaction_role_messages = self.load_reaction_roles()
        self.meta = self._load_meta()
        self._lock = asyncio.Lock()
        # Rate limit tracking per user to prevent spam
        self._role_cooldowns = {}

    # ------------------------------------------------------------ files
    def load_reaction_roles(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        data = safe_json_load(REACTION_ROLE_FILE, {})
        if data:
            return {int(mid): {emoji: int(rid) for emoji, rid in emojis.items()} for mid, emojis in data.items()}
        return {}

    def save_reaction_roles(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        # Convert message IDs to str for JSON
        data = {str(mid): emojis for mid, emojis in self.reaction_role_messages.items()}
        safe_json_dump(data, REACTION_ROLE_FILE, indent=2)

    def _load_meta(self):
        m = safe_json_load(META_FILE, {}) or {}
        if not isinstance(m.get("panels"), dict):
            m["panels"] = {}
        return m

    def _save_meta(self):
        self.meta["updated_at"] = _now()
        safe_json_dump(self.meta, META_FILE, indent=2)

    def _panel_meta(self, mid):
        return self.meta["panels"].setdefault(str(mid), {})

    # ------------------------------------------------------------ lifecycle
    async def cog_load(self):
        self.refresh_loop.start()

    async def cog_unload(self):
        self.refresh_loop.cancel()

    @tasks.loop(minutes=15)
    async def refresh_loop(self):
        try:
            await self.refresh_meta()
        except Exception as e:
            print(f"[REACTION ROLES] refresh failed: {e}")

    @refresh_loop.before_loop
    async def _before_refresh(self):
        await self.bot.wait_until_ready()

    # ------------------------------------------------------------ role changes
    def _role_id_for(self, message_id, emoji):
        mapping = self.reaction_role_messages.get(message_id)
        if not mapping:
            return None
        rid = mapping.get(str(emoji))
        if rid:
            return rid
        for key, rid in mapping.items():   # custom emoji renamed, or a variation-selector difference
            if _same_emoji(key, emoji):
                return rid
        return None

    async def _handle_role_change(self, member, role, add=True, reason="Reaction role"):
        """Handle role change with rate limit protection"""
        try:
            if add:
                await member.add_roles(role, reason=reason)
            else:
                await member.remove_roles(role, reason=reason)
            # Small delay to prevent rate limiting when multiple reactions happen quickly
            await asyncio.sleep(0.5)
            return True
        except discord.HTTPException as e:
            if e.status == 429:  # Rate limited
                retry_after = getattr(e, 'retry_after', 5)
                print(f"[REACTION ROLES] Rate limited, waiting {retry_after}s...")
                await asyncio.sleep(retry_after + 1)
                try:
                    if add:
                        await member.add_roles(role, reason=f"{reason} (retry)")
                    else:
                        await member.remove_roles(role, reason=f"{reason} (retry)")
                    return True
                except Exception:
                    return False
            if e.status == 403:
                print(f"[REACTION ROLES] Not allowed to change '{role.name}' (is it above LionByteGG's role?)")
            return False
        except Exception:
            return False

    async def _member(self, guild, user_id, payload_member=None):
        if payload_member is not None:
            return payload_member
        m = guild.get_member(user_id)
        if m is None:
            try:
                m = await guild.fetch_member(user_id)
            except Exception:
                m = None
        return m

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        role_id = self._role_id_for(payload.message_id, payload.emoji)
        if not role_id or not payload.guild_id:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        member = await self._member(guild, payload.user_id, getattr(payload, "member", None))
        if not member or member.bot:
            return
        role = guild.get_role(role_id)
        if not role:
            print(f"[REACTION ROLES] Role {role_id} for {payload.emoji} no longer exists")
            return
        if role in member.roles:
            return
        if await self._handle_role_change(member, role, add=True, reason="Reaction role assigned"):
            try:
                await member.send(f"You are now subscribed to **{role.name}** and will receive notifications for this role.")
            except Exception:
                pass  # Ignore if DMs are closed

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload):
        role_id = self._role_id_for(payload.message_id, payload.emoji)
        if not role_id or not payload.guild_id:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        member = await self._member(guild, payload.user_id)
        if not member or member.bot:
            return
        role = guild.get_role(role_id)
        if not role or role not in member.roles:
            return
        if await self._handle_role_change(member, role, add=False, reason="Reaction role removed"):
            try:
                await member.send(f"You have been unsubscribed from **{role.name}** and will no longer receive notifications for this role.")
            except Exception:
                pass  # Ignore if DMs are closed

    # Called from admin_commands.py (/setup_reaction_role)
    def update_reaction_role(self, message_id, emoji, role_id, channel_id=None):
        if message_id not in self.reaction_role_messages:
            self.reaction_role_messages[message_id] = {}
        self.reaction_role_messages[message_id][emoji] = role_id
        self.save_reaction_roles()
        if channel_id:
            self._panel_meta(message_id)["channel_id"] = str(channel_id)
        try:
            self.bot.loop.create_task(self.refresh_meta([message_id]))
        except Exception:
            pass

    # ------------------------------------------------------------ finding messages / Nova info
    def _guild(self):
        return self.bot.get_guild(GUILD_ID)

    async def _find_message(self, message_id, channel_id=None):
        guild = self._guild()
        if not guild:
            return None
        tried = set()
        for cid in (channel_id, self.meta["panels"].get(str(message_id), {}).get("channel_id")):
            if not cid or str(cid) in tried:
                continue
            tried.add(str(cid))
            ch = guild.get_channel(int(cid)) or guild.get_thread(int(cid))
            if ch:
                try:
                    return await ch.fetch_message(int(message_id))
                except Exception:
                    pass
        # Unknown channel: look through the text channels once, then remember where it was.
        for ch in guild.text_channels:
            if str(ch.id) in tried or not ch.permissions_for(guild.me).read_message_history:
                continue
            try:
                return await ch.fetch_message(int(message_id))
            except Exception:
                continue
        return None

    def _bot_info(self):
        guild = self._guild()
        if not guild or not guild.me:
            return {}
        top = guild.me.top_role
        return {"id": str(guild.me.id), "name": guild.me.display_name, "top_role_id": str(top.id), "top_role_name": top.name,
                "top_role_position": top.position, "manage_roles": guild.me.guild_permissions.manage_roles}

    def _record(self, mid, msg):
        pm = self._panel_meta(mid)
        if msg is None:
            pm["missing"] = True
        else:
            embed = msg.embeds[0] if msg.embeds else None
            pm.update({
                "missing": False, "channel_id": str(msg.channel.id), "channel_name": getattr(msg.channel, "name", ""),
                "author_id": str(msg.author.id), "author_name": getattr(msg.author, "display_name", str(msg.author)),
                "by_bot": msg.author.id == self.bot.user.id, "content": (msg.content or "")[:600],
                "embed_title": (embed.title or "")[:200] if embed else "", "embed_description": (embed.description or "")[:600] if embed else "",
                "jump_url": msg.jump_url, "reactions": [str(r.emoji) for r in msg.reactions],
                "reaction_counts": {str(r.emoji): r.count for r in msg.reactions},
            })
        pm["checked_at"] = _now()

    async def refresh_meta(self, only=None):
        async with self._lock:
            await self._refresh_unlocked(only)

    async def _refresh_unlocked(self, only=None):
        if not self._guild():
            return
        ids = [int(m) for m in (only or list(self.reaction_role_messages.keys()))]
        for mid in ids:
            if mid not in self.reaction_role_messages:
                continue
            self._record(mid, await self._find_message(mid))
        if only is None:   # forget panels that are no longer tracked
            for k in list(self.meta["panels"]):
                if int(k) not in self.reaction_role_messages:
                    self.meta["panels"].pop(k, None)
        self.meta["bot"] = self._bot_info()
        self._save_meta()

    # ------------------------------------------------------------ panels made by LionByteGG
    def _panel_embed(self, mid):
        pm = self._panel_meta(mid)
        guild = self._guild()
        lines = []
        for emoji, rid in self.reaction_role_messages.get(int(mid), {}).items():
            role = guild.get_role(int(rid)) if guild else None
            lines.append(f"{emoji}  {role.mention if role else '(deleted role)'}")
        desc = (pm.get("description") or "").strip()
        body = (desc + "\n\n" if desc else "") + ("\n".join(lines) if lines else "*No roles yet.*")
        embed = discord.Embed(title=(pm.get("title") or "Pick your roles")[:256], description=body[:4000],
                              color=int(pm.get("color") or PANEL_COLOR))
        embed.set_footer(text="React to get a role · Remove your reaction to drop it")
        return embed

    async def _sync_panel_text(self, mid, msg):
        """Bot-made panels list their roles; keep that list up to date."""
        pm = self._panel_meta(mid)
        if pm.get("managed") and msg is not None and msg.author.id == self.bot.user.id:
            await msg.edit(embed=self._panel_embed(mid))

    def _role_problem(self, role_id):
        guild = self._guild()
        role = guild.get_role(int(role_id)) if guild else None
        if not role:
            return "That role doesn't exist anymore."
        if role.is_default() or role.managed:
            return f"{role.name} is a special role that can't be handed out."
        if not guild.me.guild_permissions.manage_roles:
            return "LionByteGG doesn't have the Manage Roles permission."
        if role >= guild.me.top_role:
            return (f"LionByteGG can't give out {role.name} because it's above LionByteGG's own role. "
                    f"In Discord: Server Settings > Roles, drag LionByteGG above {role.name}.")
        return None

    async def _add_one(self, msg, emoji, role_id):
        """Add one emoji/role pair to a message. Returns an error message or None."""
        mid = msg.id
        mapping = self.reaction_role_messages.get(mid, {})
        if any(_same_emoji(k, emoji) for k in mapping):
            return f"{emoji} is already used on this message."
        if len(mapping) >= MAX_PER_MESSAGE:
            return f"A message can only have {MAX_PER_MESSAGE} different reactions."
        problem = self._role_problem(role_id)
        if problem:
            return problem
        try:
            await msg.add_reaction(emoji)
        except discord.HTTPException:
            return f"Discord didn't accept {emoji} as a reaction. Server emojis must be from this server."
        self.reaction_role_messages.setdefault(mid, {})[emoji] = int(role_id)
        self.save_reaction_roles()
        return None

    # ------------------------------------------------------------ Nova jobs
    async def handle_job(self, job):
        """Run one Nova queue job. Sets job['status'] to done/failed and job['error'] to a plain message."""
        async with self._lock:
            try:
                err, result = await self._run_job(job)
            except Exception as e:
                print(f"[REACTION ROLES] job {job.get('type')} crashed: {e}")
                err, result = f"Something went wrong in LionByteGG: {e}", None
            job["status"] = "failed" if err else "done"
            job["error"] = err
            if result:
                job["result"] = result
            job["finished_at"] = _now()
            try:
                self.meta["bot"] = self._bot_info()
                self._save_meta()
            except Exception:
                pass

    async def _run_job(self, job):
        t = job.get("type")
        guild = self._guild()
        if not guild:
            return "LionByteGG isn't connected to the server right now.", None

        if t == "rr_reload":
            self.reaction_role_messages = self.load_reaction_roles()
            await self._refresh_unlocked()
            return None, None

        if t == "rr_refresh":
            await self._refresh_unlocked()
            return None, {"panels": len(self.reaction_role_messages)}

        if t == "rr_create":
            items = job.get("items") or []
            if job.get("mode") == "existing":
                msg = await self._find_message(job.get("message_id"), job.get("channel_id"))
                if not msg:
                    return "LionByteGG couldn't find that message. Check the link, and that LionByteGG can see that channel.", None
                if msg.id in self.reaction_role_messages:
                    return "That message already has reaction roles. Add more to it from its card instead.", None
                self._panel_meta(msg.id)["managed"] = False
            else:
                ch = guild.get_channel(int(job.get("channel_id") or 0))
                if not ch or not isinstance(ch, discord.TextChannel):
                    return "That channel doesn't exist anymore.", None
                perms = ch.permissions_for(guild.me)
                if not (perms.send_messages and perms.embed_links and perms.add_reactions):
                    return f"LionByteGG can't post in #{ch.name} (it needs Send Messages, Embed Links and Add Reactions).", None
                for it in items:
                    problem = self._role_problem(it.get("role_id"))
                    if problem:
                        return problem, None
                pm_cfg = {"managed": True, "title": (job.get("title") or "Pick your roles")[:256],
                          "description": (job.get("description") or "")[:2000], "color": int(job.get("color") or PANEL_COLOR)}
                tmp = discord.Embed(title=pm_cfg["title"], description="Setting up…", color=pm_cfg["color"])
                msg = await ch.send(embed=tmp)
                self._panel_meta(msg.id).update(pm_cfg)
            self.reaction_role_messages.setdefault(msg.id, {})
            errors = []
            for it in items:
                e = await self._add_one(msg, it.get("emoji"), it.get("role_id"))
                if e:
                    errors.append(e)
            self.save_reaction_roles()
            await self._sync_panel_text(msg.id, msg)
            msg = await msg.channel.fetch_message(msg.id)
            self._record(msg.id, msg)
            result = {"message_id": str(msg.id), "jump_url": msg.jump_url}
            return ("Some roles weren't added: " + " ".join(errors)) if errors else None, result

        mid = int(job.get("message_id") or 0)
        if mid not in self.reaction_role_messages:
            return "That panel isn't set up for reaction roles anymore. Refresh the page.", None
        msg = await self._find_message(mid, job.get("channel_id"))

        if t == "rr_add":
            if not msg:
                return "LionByteGG couldn't find that message. It may have been deleted.", None
            e = await self._add_one(msg, job.get("emoji"), job.get("role_id"))
            if e:
                return e, None
            await self._sync_panel_text(mid, msg)
            self._record(mid, await msg.channel.fetch_message(mid))
            return None, None

        if t == "rr_remove":
            mapping = self.reaction_role_messages.get(mid, {})
            key = next((k for k in mapping if _same_emoji(k, job.get("emoji"))), None)
            if key is None:
                return "That emoji isn't on this panel anymore.", None
            mapping.pop(key)   # stop handing out the role first, then take the reaction off the message
            self.save_reaction_roles()
            note = None
            if msg:
                try:
                    await msg.clear_reaction(key)
                except discord.HTTPException:
                    try:
                        await msg.remove_reaction(key, guild.me)
                        note = "Removed. Members' old reactions stay on the message (LionByteGG needs Manage Messages to clear them)."
                    except discord.HTTPException:
                        pass
                await self._sync_panel_text(mid, msg)
                self._record(mid, await msg.channel.fetch_message(mid))
            return None, ({"note": note} if note else None)

        if t == "rr_edit":
            pm = self._panel_meta(mid)
            if not (pm.get("managed") and msg and msg.author.id == self.bot.user.id):
                return "Only panels made by LionByteGG can have their text changed here.", None
            for k in ("title", "description"):
                if k in job:
                    pm[k] = (job.get(k) or "")[:256 if k == "title" else 2000]
            if job.get("color"):
                pm["color"] = int(job["color"])
            await self._sync_panel_text(mid, msg)
            self._record(mid, msg)
            return None, None

        if t == "rr_delete":
            self.reaction_role_messages.pop(mid, None)
            self.save_reaction_roles()
            pm = self.meta["panels"].pop(str(mid), {})
            if job.get("delete_message") and msg:
                try:
                    await msg.delete()
                except discord.HTTPException:
                    return None, {"note": "Reaction roles were turned off, but LionByteGG couldn't delete the message itself."}
            elif msg and not pm.get("managed"):
                pass   # someone else's message: leave it as it is
            return None, None

        return f"Unknown job {t}", None


async def setup(bot):
    await bot.add_cog(ReactionRoles(bot))
