import discord
from discord.ext import commands, tasks
from discord import app_commands, Interaction, Embed
from discord.ui import View
import os
import json
import asyncio
import traceback
from utils.safe_json import safe_json_dump, safe_json_load

# Absolute path — never depends on CWD
_SCRIPT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VC_GENERATORS_FILE = os.path.join(_SCRIPT_DIR, "data", "vc-generators.json")


# ---------------------------------------------------------------------------
# Persistent JSON helpers
# ---------------------------------------------------------------------------

def _load_json():
    """Load generator config from disk. Always returns a dict with all keys."""
    default = {"normal": [], "tryout": [], "generated": []}
    data = safe_json_load(VC_GENERATORS_FILE, default)
    for key in default:
        if key not in data:
            data[key] = default[key]
    return data


def _save_json(data):
    """Atomic-write generator config to disk."""
    os.makedirs(os.path.dirname(VC_GENERATORS_FILE), exist_ok=True)
    safe_json_dump(data, VC_GENERATORS_FILE, indent=2)


# ---------------------------------------------------------------------------
# VC control panel: posted in the voice channel's own chat when it's created.
# Only the owner (whoever made it, or got it transferred to them) can use it,
# plus anyone with Administrator or one of the staff roles below, always.
# ---------------------------------------------------------------------------

STAFF_ROLE_NAMES = {"admin", "staff", "director", "assistant director"}   # lower-case role names


def is_staff(member) -> bool:
    if not isinstance(member, discord.Member):
        return False
    if member.guild_permissions.administrator:
        return True
    extra = {str(n).strip().lower() for n in _load_json().get("staff_role_names", [])}
    names = STAFF_ROLE_NAMES | extra
    return any(r.name.strip().lower() in names for r in member.roles)


def _staff_roles(guild):
    extra = {str(n).strip().lower() for n in _load_json().get("staff_role_names", [])}
    names = STAFF_ROLE_NAMES | extra
    return [r for r in guild.roles if r.permissions.administrator or r.name.strip().lower() in names]


def is_locked(vc) -> bool:
    ow = vc.overwrites_for(vc.guild.default_role)
    return ow.connect is False


def panel_embed(vc, owner_id):
    locked = is_locked(vc)
    limit = vc.user_limit or 0
    e = Embed(
        title="\U0001f39b\ufe0f  Voice Channel Controls",
        description=(f"**{vc.name}** belongs to {f'<@{owner_id}>' if owner_id else 'nobody yet'}.\n"
                     "Only the owner can use these buttons. Admins and Staff can always help."),
        color=0xEF4444 if locked else 0x22C55E)
    e.add_field(name="Status", value="\U0001f512 Locked\nonly admins & staff can join" if locked else "\U0001f513 Open\nanyone can join", inline=True)
    e.add_field(name="Limit", value=f"\U0001f465 {limit} people" if limit else "\U0001f465 No limit", inline=True)
    e.add_field(name="Owner", value=f"\U0001f451 <@{owner_id}>" if owner_id else "\u2014", inline=True)
    e.set_footer(text="Lock \u00b7 Unlock \u00b7 Limit \u00b7 Rename \u00b7 Transfer   |   The channel deletes itself when everyone leaves.")
    return e


def _cog(interaction):
    return interaction.client.get_cog("VCSystem")


async def _check(interaction) -> bool:
    """Owner, admins and staff only. Everyone else gets a quiet 'not yours' message."""
    vc = interaction.channel
    cog = _cog(interaction)
    if not isinstance(vc, discord.VoiceChannel) or not cog or vc.id not in cog.generated_vc_ids:
        await interaction.response.send_message("This control panel isn't active any more.", ephemeral=True)
        return False
    owner_id = cog.owners.get(vc.id)
    if interaction.user.id == owner_id or is_staff(interaction.user):
        return True
    await interaction.response.send_message(
        f"Only <@{owner_id}> (the owner) or an Admin/Staff member can control this channel." if owner_id
        else "Only an Admin or Staff member can control this channel.", ephemeral=True)
    return False


async def _refresh_panel(interaction, vc):
    cog = _cog(interaction)
    owner_id = cog.owners.get(vc.id) if cog else None
    msg = interaction.message if (interaction.message is not None and cog and interaction.message.id == cog.panels.get(vc.id)) else None
    if msg is None and cog and cog.panels.get(vc.id):
        try:
            msg = await vc.fetch_message(cog.panels[vc.id])
        except Exception:
            msg = None
    if msg is not None:
        try:
            await msg.edit(embed=panel_embed(vc, owner_id), view=VCPanel())
        except Exception as e:
            print(f"[VCSystem] panel refresh failed: {e}")


class LimitModal(discord.ui.Modal, title="Limit how many people can join"):
    amount = discord.ui.TextInput(label="Max people (0 = no limit)", placeholder="e.g. 5", max_length=2, required=True)

    async def on_submit(self, interaction: Interaction):
        vc = interaction.channel
        try:
            n = int(str(self.amount.value).strip())
            if not 0 <= n <= 99:
                raise ValueError
        except ValueError:
            await interaction.response.send_message("Please enter a number from 0 to 99 (0 = no limit).", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        await vc.edit(user_limit=n, reason=f"VC limit set by {interaction.user}")
        await interaction.followup.send(f"\U0001f465 Limit set to **{n} people**." if n else "\U0001f465 Limit removed.", ephemeral=True)
        await _refresh_panel(interaction, vc)


class RenameModal(discord.ui.Modal, title="Rename your voice channel"):
    name = discord.ui.TextInput(label="New name", max_length=100, required=True)

    def __init__(self, current: str):
        super().__init__()
        self.name.default = current[:100]

    async def on_submit(self, interaction: Interaction):
        vc = interaction.channel
        new = str(self.name.value).strip()
        if not new:
            await interaction.response.send_message("The name can't be empty.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        try:
            await asyncio.wait_for(vc.edit(name=new, reason=f"VC renamed by {interaction.user}"), timeout=8)
        except asyncio.TimeoutError:
            await interaction.followup.send("Discord only lets a channel be renamed twice every 10 minutes. Try again in a few minutes.", ephemeral=True)
            return
        except discord.HTTPException as e:
            await interaction.followup.send(f"Couldn't rename it: {e.text or e}", ephemeral=True)
            return
        await interaction.followup.send(f"\u270f\ufe0f Renamed to **{new}**.", ephemeral=True)
        await _refresh_panel(interaction, vc)


class TransferSelect(discord.ui.Select):
    def __init__(self, vc, members):
        self.vc_id = vc.id
        super().__init__(placeholder="Pick who gets the controls", min_values=1, max_values=1,
                         options=[discord.SelectOption(label=m.display_name[:100], value=str(m.id), description=f"@{m.name}"[:100]) for m in members[:25]])

    async def callback(self, interaction: Interaction):
        vc = interaction.guild.get_channel(self.vc_id)
        cog = _cog(interaction)
        if not vc or not cog or vc.id not in cog.generated_vc_ids:
            await interaction.response.edit_message(content="That channel is gone.", view=None)
            return
        if interaction.user.id != cog.owners.get(vc.id) and not is_staff(interaction.user):
            await interaction.response.edit_message(content="Only the owner or staff can transfer the controls.", view=None)
            return
        new = interaction.guild.get_member(int(self.values[0]))
        if not new or new not in vc.members:
            await interaction.response.edit_message(content="They're not in the channel any more. Try again.", view=None)
            return
        await interaction.response.edit_message(content=f"\U0001f451 {new.mention} now controls this channel.", view=None)
        await cog.set_owner(vc, new)
        try:
            await vc.send(f"\U0001f451 {new.mention} now has the controls for this channel.")
        except Exception:
            pass
        await _refresh_panel(interaction, vc)


class VCPanel(View):
    """Persistent: the buttons keep working after the bot restarts (fixed custom_ids)."""
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Lock", emoji="\U0001f512", style=discord.ButtonStyle.danger, custom_id="lbvc:lock", row=0)
    async def lock(self, interaction: Interaction, button: discord.ui.Button):
        if not await _check(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        vc = interaction.channel
        ow = dict(vc.overwrites)
        d = ow.get(vc.guild.default_role, discord.PermissionOverwrite())
        d.connect = False
        ow[vc.guild.default_role] = d
        for r in _staff_roles(vc.guild):
            o = ow.get(r, discord.PermissionOverwrite()); o.connect = True; o.view_channel = True; ow[r] = o
        owner = vc.guild.get_member(_cog(interaction).owners.get(vc.id) or 0)
        if owner:
            o = ow.get(owner, discord.PermissionOverwrite()); o.connect = True; o.view_channel = True; ow[owner] = o
        await vc.edit(overwrites=ow, reason=f"VC locked by {interaction.user}")
        await interaction.followup.send("\U0001f512 Locked. Only admins and staff (and you) can join now. People already inside can stay.", ephemeral=True)
        await _refresh_panel(interaction, vc)

    @discord.ui.button(label="Unlock", emoji="\U0001f513", style=discord.ButtonStyle.success, custom_id="lbvc:unlock", row=0)
    async def unlock(self, interaction: Interaction, button: discord.ui.Button):
        if not await _check(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        vc = interaction.channel
        ow = dict(vc.overwrites)
        d = ow.get(vc.guild.default_role, discord.PermissionOverwrite())
        d.connect = None if d.view_channel is False else True     # tryout VCs stay hidden, just joinable by invite/drag
        ow[vc.guild.default_role] = d
        await vc.edit(overwrites=ow, reason=f"VC unlocked by {interaction.user}")
        await interaction.followup.send("\U0001f513 Unlocked. Anyone can join again.", ephemeral=True)
        await _refresh_panel(interaction, vc)

    @discord.ui.button(label="Limit", emoji="\U0001f465", style=discord.ButtonStyle.secondary, custom_id="lbvc:limit", row=0)
    async def limit(self, interaction: Interaction, button: discord.ui.Button):
        if not await _check(interaction):
            return
        await interaction.response.send_modal(LimitModal())

    @discord.ui.button(label="Rename", emoji="\u270f\ufe0f", style=discord.ButtonStyle.secondary, custom_id="lbvc:rename", row=1)
    async def rename(self, interaction: Interaction, button: discord.ui.Button):
        if not await _check(interaction):
            return
        await interaction.response.send_modal(RenameModal(interaction.channel.name))

    @discord.ui.button(label="Transfer", emoji="\U0001f451", style=discord.ButtonStyle.primary, custom_id="lbvc:transfer", row=1)
    async def transfer(self, interaction: Interaction, button: discord.ui.Button):
        if not await _check(interaction):
            return
        vc = interaction.channel
        owner_id = _cog(interaction).owners.get(vc.id)
        others = [m for m in vc.members if not m.bot and m.id != owner_id]
        if not others:
            await interaction.response.send_message("Nobody else is in the channel to hand the controls to.", ephemeral=True)
            return
        v = View(timeout=120)
        v.add_item(TransferSelect(vc, others))
        await interaction.response.send_message("Who should get the controls?", view=v, ephemeral=True)


# kept so older imports don't break
VCControls = VCPanel


# ---------------------------------------------------------------------------
# The Cog
# ---------------------------------------------------------------------------

class VCSystem(commands.Cog):
    """Reliable VC generator system — creates temp VCs and deletes them when empty."""

    def __init__(self, bot):
        self.bot = bot
        # In-memory sets (source of truth between disk reloads)
        self.generator_vc_ids: set[int] = set()
        self.tryout_generator_vc_ids: set[int] = set()
        self.generated_vc_ids: set[int] = set()
        self.owners: dict[int, int] = {}      # generated VC id -> owner's user id
        self.panels: dict[int, int] = {}      # generated VC id -> control panel message id
        # Load from disk
        self._load_from_disk()
        self._print_status()

    # ------------------------------------------------------------------
    # Disk I/O
    # ------------------------------------------------------------------

    def _load_from_disk(self):
        """Refresh all three sets from the JSON file."""
        data = _load_json()
        self.generator_vc_ids = set(int(x) for x in data.get("normal", []))
        self.tryout_generator_vc_ids = set(int(x) for x in data.get("tryout", []))
        self.generated_vc_ids = set(int(x) for x in data.get("generated", []))
        self.owners = {int(k): int(v) for k, v in (data.get("owners") or {}).items()}
        self.panels = {int(k): int(v) for k, v in (data.get("panels") or {}).items()}

    def _save_to_disk(self):
        """Persist all three sets to the JSON file."""
        data = _load_json()                       # keep anything else in the file (e.g. staff_role_names)
        data.update({
            "normal": [int(x) for x in self.generator_vc_ids],
            "tryout": [int(x) for x in self.tryout_generator_vc_ids],
            "generated": [int(x) for x in self.generated_vc_ids],
            "owners": {str(k): v for k, v in self.owners.items() if k in self.generated_vc_ids},
            "panels": {str(k): v for k, v in self.panels.items() if k in self.generated_vc_ids},
        })
        _save_json(data)

    def _track(self, vc_id: int):
        """Start tracking a generated VC and save to disk."""
        self.generated_vc_ids.add(vc_id)
        self._save_to_disk()

    def _untrack(self, vc_id: int):
        """Stop tracking a generated VC and save to disk."""
        self.generated_vc_ids.discard(vc_id)
        self.owners.pop(vc_id, None)
        self.panels.pop(vc_id, None)
        self._save_to_disk()

    async def set_owner(self, vc, member):
        """Hand the channel to someone else: they get the channel's manage rights, the old owner loses them."""
        old = vc.guild.get_member(self.owners.get(vc.id) or 0)
        ow = dict(vc.overwrites)
        if old and old in ow and not is_staff(old):
            o = ow[old]; o.manage_channels = None; o.move_members = None
            ow[old] = o
        o = ow.get(member, discord.PermissionOverwrite())
        o.manage_channels = True; o.connect = True; o.view_channel = True
        if vc.name.endswith("'s Tryout VC"):
            o.move_members = True
        ow[member] = o
        try:
            await vc.edit(overwrites=ow, reason=f"VC controls transferred to {member}")
        except Exception as e:
            print(f"[VCSystem] transfer overwrite failed: {e}")
        self.owners[vc.id] = member.id
        self._save_to_disk()

    async def _post_panel(self, vc, member):
        """The control panel, in the voice channel's own chat, as soon as it's made."""
        self.owners[vc.id] = member.id
        try:
            msg = await vc.send(content=f"{member.mention} this is your channel. Here are your controls:",
                                embed=panel_embed(vc, member.id), view=VCPanel())
            self.panels[vc.id] = msg.id
        except Exception as e:
            print(f"[VCSystem] couldn't post the control panel in {vc.name}: {e}")
        self._save_to_disk()

    # ------------------------------------------------------------------
    # Delete helper
    # ------------------------------------------------------------------

    async def _try_delete(self, channel_id: int, reason: str = "Auto-deleted empty generated VC") -> bool:
        """Delete a generated VC if it is empty. Returns True if deleted/gone."""
        try:
            channel = self.bot.get_channel(channel_id)
            if channel is None:
                self._untrack(channel_id)
                return True
            if not isinstance(channel, discord.VoiceChannel):
                self._untrack(channel_id)
                return True
            if all(m.bot for m in channel.members):       # empty (or only bots)
                await channel.delete(reason=reason)
                self._untrack(channel_id)
                print(f"[VCSystem] Deleted empty VC: {channel.name} ({channel_id})")
                return True
        except discord.NotFound:
            self._untrack(channel_id)
            return True
        except discord.Forbidden:
            print(f"[VCSystem] No permission to delete VC {channel_id}")
        except Exception as e:
            print(f"[VCSystem] Error deleting VC {channel_id}: {e}")
        return False

    # ------------------------------------------------------------------
    # Status helper
    # ------------------------------------------------------------------

    def _print_status(self):
        print("=" * 60)
        print("[VCSystem] Status Report")
        print(f"  Normal generators : {list(self.generator_vc_ids)}")
        print(f"  Tryout generators : {list(self.tryout_generator_vc_ids)}")
        print(f"  Tracked generated : {len(self.generated_vc_ids)}")
        if not self.generator_vc_ids and not self.tryout_generator_vc_ids:
            print("  WARNING: No generators configured! Use /setup_vc_generator or /setup_tryout_vc")
        else:
            print("  VC generator system is READY.")
        print("=" * 60)

    # ------------------------------------------------------------------
    # Slash commands (setup / list)
    # ------------------------------------------------------------------

    @app_commands.command(name="setup_vc_generator",
                          description="Setup a VC generator with a voice channel and category.")
    @app_commands.describe(voice_channel="The voice channel to use as generator",
                           category="The category for generated VCs")
    async def setup_vc_generator(self, interaction: Interaction,
                                  voice_channel: discord.VoiceChannel,
                                  category: discord.CategoryChannel):
        self._load_from_disk()
        self.generator_vc_ids.add(voice_channel.id)
        self._save_to_disk()
        await voice_channel.edit(category=category)
        await interaction.response.send_message(
            f"Set up {voice_channel.mention} as a generator in category {category.name}.",
            ephemeral=True,
        )
        self._print_status()

    @app_commands.command(name="setup_tryout_vc",
                          description="Setup a tryout VC generator with a voice channel and category.")
    @app_commands.describe(voice_channel="The voice channel to use as tryout generator",
                           category="The category for generated tryout VCs")
    async def setup_tryout_vc(self, interaction: Interaction,
                               voice_channel: discord.VoiceChannel,
                               category: discord.CategoryChannel):
        self._load_from_disk()
        self.tryout_generator_vc_ids.add(voice_channel.id)
        self._save_to_disk()
        await voice_channel.edit(category=category)
        await interaction.response.send_message(
            f"Set up {voice_channel.mention} as a tryout generator in category {category.name}.",
            ephemeral=True,
        )
        self._print_status()

    @app_commands.command(name="list_vc_generators",
                          description="List all current VC generators.")
    async def list_vc_generators(self, interaction: Interaction):
        self._load_from_disk()
        normal = ", ".join(f"<#{v}>" for v in self.generator_vc_ids) or "None"
        tryout = ", ".join(f"<#{v}>" for v in self.tryout_generator_vc_ids) or "None"
        embed = Embed(title="VC Generator Status",
                      description="Current generator voice channels.",
                      color=discord.Color.blue())
        embed.add_field(name="Normal Generators", value=normal, inline=False)
        embed.add_field(name="Tryout Generators", value=tryout, inline=False)
        embed.add_field(name="Tracked Generated VCs",
                        value=str(len(self.generated_vc_ids)), inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ------------------------------------------------------------------
    # Voice state handler — the core logic
    # ------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        """Fires every time anyone joins / leaves / moves voice channels."""
        try:
            # Refresh generator IDs from disk every event (cheap file read,
            # guarantees we always respect setup changes immediately).
            self._load_from_disk()

            # 1. GENERATE — user joined a generator channel
            if after.channel:
                if after.channel.id in self.tryout_generator_vc_ids:
                    await self._create_tryout_vc(member, after.channel)
                    return
                if after.channel.id in self.generator_vc_ids:
                    await self._create_normal_vc(member, after.channel)
                    return

            # 2. DELETE — user left a generated channel (check if now empty)
            if before.channel and before.channel != after.channel:
                if before.channel.id in self.generated_vc_ids:
                    await self._try_delete(before.channel.id)

        except Exception as e:
            print(f"[VCSystem] ERROR in on_voice_state_update: {e}")
            traceback.print_exc()

    # ------------------------------------------------------------------
    # VC creation helpers
    # ------------------------------------------------------------------

    async def _create_tryout_vc(self, member: discord.Member, generator: discord.VoiceChannel):
        category = generator.category
        overwrites = {
            member.guild.default_role: discord.PermissionOverwrite(
                connect=False, view_channel=False),
            member: discord.PermissionOverwrite(
                manage_channels=True, connect=True, view_channel=True, move_members=True),
        }
        for role in member.guild.roles:
            if role.permissions.administrator:
                overwrites[role] = discord.PermissionOverwrite(
                    view_channel=True, connect=True, move_members=True)

        new_vc = await category.create_voice_channel(
            f"{member.display_name}'s Tryout VC", overwrites=overwrites)
        self._track(new_vc.id)

        try:
            await member.move_to(new_vc)
        except Exception as e:
            print(f"[VCSystem] move_to failed (tryout), cleaning up: {e}")
            try:
                await new_vc.delete(reason="Cleanup: move_to failed")
            except Exception:
                pass
            self._untrack(new_vc.id)
            return

        await self._post_panel(new_vc, member)
        try:
            await member.send(embed=Embed(
                title="Tryout VC Created",
                description="You can now drag players from the waiting room into your Tryout VC. Its control panel is in the channel's chat.",
                color=0x00ff00))
        except Exception:
            pass

    async def _create_normal_vc(self, member: discord.Member, generator: discord.VoiceChannel):
        category = generator.category
        overwrites = {
            member.guild.default_role: discord.PermissionOverwrite(
                connect=True, view_channel=True),
            member: discord.PermissionOverwrite(
                manage_channels=True, connect=True, view_channel=True),
        }

        new_vc = await category.create_voice_channel(
            f"{member.display_name}'s VC", overwrites=overwrites)
        self._track(new_vc.id)

        try:
            await member.move_to(new_vc)
        except Exception as e:
            print(f"[VCSystem] move_to failed (normal), cleaning up: {e}")
            try:
                await new_vc.delete(reason="Cleanup: move_to failed")
            except Exception:
                pass
            self._untrack(new_vc.id)
            return

        # The voice channel has its own chat: post the control panel there.
        await self._post_panel(new_vc, member)

    # ------------------------------------------------------------------
    # Lifecycle events
    # ------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_ready(self):
        print("[VCSystem] on_ready fired.")
        self._load_from_disk()
        self._print_status()
        await self._startup_cleanup()
        # Ensure the background cleanup loop is running
        if not self.periodic_cleanup.is_running():
            self.periodic_cleanup.start()
            print("[VCSystem] periodic_cleanup task started.")

    @commands.Cog.listener()
    async def on_connect(self):
        print("[VCSystem] Connected to Discord gateway.")

    @commands.Cog.listener()
    async def on_disconnect(self):
        print("[VCSystem] WARNING: Disconnected from Discord gateway. Will auto-reconnect.")

    @commands.Cog.listener()
    async def on_resumed(self):
        print("[VCSystem] Resumed connection to Discord.")
        self._load_from_disk()
        # Make sure the cleanup loop survived the disconnect
        if not self.periodic_cleanup.is_running():
            print("[VCSystem] Restarting periodic_cleanup after resume.")
            self.periodic_cleanup.start()

    # ------------------------------------------------------------------
    # Startup cleanup
    # ------------------------------------------------------------------

    async def _startup_cleanup(self):
        """Delete empty tracked VCs and scan for orphans after bot (re)start."""
        # 1. Delete known-empty generated VCs
        if self.generated_vc_ids:
            print(f"[VCSystem] Startup: checking {len(self.generated_vc_ids)} tracked VCs...")
            stale = list(self.generated_vc_ids)
            cleaned = 0
            for vc_id in stale:
                if await self._try_delete(vc_id, reason="Startup cleanup"):
                    cleaned += 1
                await asyncio.sleep(0.5)
            print(f"[VCSystem] Startup cleanup: {cleaned}/{len(stale)} removed.")

        # 2. Scan categories for orphaned VCs not in tracking
        await self._scan_orphans()

    async def _scan_orphans(self):
        """Find generated-looking VCs that aren't tracked and clean/re-track them."""
        all_gens = self.generator_vc_ids | self.tryout_generator_vc_ids
        categories_done: set[int] = set()
        for guild in self.bot.guilds:
            for gen_id in all_gens:
                ch = guild.get_channel(gen_id)
                if not ch or not ch.category or ch.category.id in categories_done:
                    continue
                categories_done.add(ch.category.id)
                for vc in ch.category.voice_channels:
                    if vc.id in all_gens:
                        continue
                    if vc.name.endswith("'s VC") or vc.name.endswith("'s Tryout VC"):
                        humans = [m for m in vc.members if not m.bot]
                        if not humans:
                            try:
                                await vc.delete(reason="Orphan cleanup")
                                self.generated_vc_ids.discard(vc.id)
                                print(f"[VCSystem] Orphan deleted: {vc.name} ({vc.id})")
                            except Exception as e:
                                print(f"[VCSystem] Orphan delete failed: {vc.name}: {e}")
                            await asyncio.sleep(0.5)
                        elif vc.id not in self.generated_vc_ids:
                            self.generated_vc_ids.add(vc.id)
                            print(f"[VCSystem] Re-tracking orphan: {vc.name} ({vc.id})")
        self._save_to_disk()

    # ------------------------------------------------------------------
    # Background cleanup loop — catches anything the event handler missed
    # ------------------------------------------------------------------

    @tasks.loop(minutes=2)
    async def periodic_cleanup(self):
        """Every 2 minutes, delete any tracked generated VCs that are empty."""
        if not self.generated_vc_ids:
            return
        for vc_id in list(self.generated_vc_ids):
            await self._try_delete(vc_id, reason="Periodic cleanup")
            await asyncio.sleep(0.3)

    @periodic_cleanup.before_loop
    async def _before_cleanup(self):
        await self.bot.wait_until_ready()

    @periodic_cleanup.error
    async def _cleanup_error(self, error):
        print(f"[VCSystem] periodic_cleanup crashed: {error}")
        traceback.print_exc()
        # Always restart — this loop must never stay dead
        await asyncio.sleep(15)
        if not self.periodic_cleanup.is_running():
            print("[VCSystem] Restarting periodic_cleanup after crash.")
            self.periodic_cleanup.start()


async def setup(bot):
    bot.add_view(VCPanel())          # persistent: old panels keep working after a restart
    await bot.add_cog(VCSystem(bot))

