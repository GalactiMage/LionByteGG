from ._h import lead, tip, warn, link, table, related, page

PAGES = [
    page("lionbytegg-core", "LionByteGG Core Bot: Onboarding & Moderation", "fa-shield-halved", f"""
<h2>LionByteGG Core Bot</h2>
{lead("The main PNW Esports Discord bot. It welcomes new members, sorts them into Student or Guest, enforces the server's word rules, "
      "runs Varsity registration and role syncs, tickets, reaction roles and voice channels, and shows the arena's status.")}

<h3>New member flow</h3>
<ul>
  <li>A welcome message offers <b>Student</b> or <b>Guest Access</b>.</li>
  <li><b>Students</b> set their nickname to "First Name (IGN)" and get the Student role.</li>
  <li><b>Guests</b> get <b>30 days</b>, then a warning DM, then they're removed automatically. <code>/time</code> tells a guest how long they have left.
      Guests are tracked on {link("admins/members-moderation", "Guest Management")}.</li>
  <li>Anyone who never picks either is removed after <b>4 days</b> for an incomplete account.</li>
</ul>

<h3>Moderation and AutoMod</h3>
<p>Three tiers of flagged words: <b>bannable</b> (instant ban), <b>kickable</b> (instant kick) and <b>warning</b> (DM only). It works alongside
Discord's own AutoMod, and every warning, kick, ban and AutoMod hit goes into one shared record that Nova reads.</p>

<h3>Other things it runs</h3>
<ul>
  <li><b>Support tickets.</b> {link("admins/ticket-system", "The Ticket System")}</li>
  <li><b>Varsity registration</b> and the role sync from Team Manager. {link("admins/team-manager", "Team Manager")}</li>
  <li><b>Reaction role panels.</b> {link("setup/setup-reaction-roles", "Reaction Roles")}</li>
  <li><b>Voice channel generators</b> with a control panel (Lock, Unlock, Limit, Rename, Transfer). {link("setup/setup-vc-system", "The Voice Channel System")}</li>
  <li><b>Arena status</b> in its Discord activity, following the arena hours.</li>
</ul>

<h3>Commands</h3>
{table(("For everyone", ""),
       ("<code>/help</code>", "Every command the bot has"),
       ("<code>/arena-hours</code>", "The arena's hours"),
       ("<code>/club</code>", "The link to join the PNW Esports Club"),
       ("<code>/time</code>", "How long a guest has left"),
       ("<code>/serverinfo</code> · <code>/ping</code> · <code>/about</code>", "Server info, the bot's latency, about the bot"))}
{table(("For staff", ""),
       ("<code>/warn</code> · <code>/mute</code> · <code>/kick</code> · <code>/ban</code> · <code>/unban</code>", "Moderation (also in Nova)"),
       ("<code>/clear</code>", "Delete recent messages in a channel"),
       ("<code>/lock</code> · <code>/unlock</code>", "Stop or allow messages in a channel"),
       ("<code>/addword</code> · <code>/removeword</code>", "Flagged words"),
       ("<code>/announce</code> · <code>/say</code>", "Post as the bot"),
       ("<code>/blacklist-tickets</code> · <code>/whitelist-tickets</code>", "Block or allow a user's tickets"),
       ("<code>/download-transcript</code>", "A user's moderation record as a file"),
       ("<code>/pending-registrations</code>", "Varsity registrations waiting for review"),
       ("<code>/admin-help</code>", "Every admin command and what it does"))}
<p>Its settings are in <b>Settings → LionByteGG</b>. Registration details: {link("admins/rosters-behind-scenes", "Rosters &amp; Varsity: Behind the Scenes")}.</p>
"""),

    page("lionshiftgg", "LionShiftGG (Shift Scheduling)", "fa-calendar-days", f"""
<h2>LionShiftGG</h2>
{lead("Runs arena staffing in Discord: schedules, clock in and out, shift offers and trades, time off, reminders and late alerts, "
      "mostly through button panels.")}
<h3>For student workers</h3>
<ul>
  <li><b>Clocking in</b> from the ClockHub panel: clock in on Purdue WebClock, then work through the shift's task list. In Nova, the same
      tasks are on <b>My Shift</b>, and Nova's clock button does the same thing. {link("arena-staff/clock-in-out", "Clocking In &amp; Out")}</li>
  <li><b>Offer a shift</b> (<code>/offer_shift</code>) for someone else to pick up, and <b>pick up</b> an offered one (<code>/pickup_shift</code>) from the shift board.</li>
  <li><b>Trade a shift</b> (<code>/trade_shift</code>). A trade needs both the other worker and the director to approve.</li>
  <li><b>Time-off requests</b> go to the director to approve or decline.</li>
  <li><b>Reminders</b> before each shift, and a <b>late alert</b> to the worker and director if nobody clocks in within the grace period.</li>
  <li>When a director publishes a schedule, each worker can get their own shifts by DM.</li>
</ul>
<h3>Works with Nova</h3>
<p>Nova and the bot share one set of data. A linked worker's Nova clock button follows the same rules as the Discord panel, and Nova clock-ins are
saved to the same shift log and posted in the shift-log channel as <b>via Nova WebClock</b>. Only <b>published</b> schedules count.</p>
<p>Directors run schedules, workers, tasks, requests and timesheets on the <b>LionShift</b> page in Nova
({link("admins/student-workers-admin", "The LionShift Page")}). Bot settings (reminders, late alerts, trading, Nova clock-in rules, worker accounts)
are in <b>Settings → LionShift</b> and apply as soon as you save.</p>
{warn("After a LionShift code update, restart it: Master Terminal → <code>restart shift</code>.", "fa-rotate")}
"""),

    page("lionbeatsgg", "LionBeatsGG (Music Bot)", "fa-music", f"""
<h2>LionBeatsGG</h2>
{lead("Plays music in Discord voice channels from YouTube, Spotify and SoundCloud, with a live control panel, bass boost, lyrics and a music quiz. "
      "It needs a separate audio program called <b>Lavalink</b>.")}

<h3>In Discord</h3>
{table(("Command", "What it does"),
       ("<code>/play</code>", "Play a song by name or link"),
       ("<code>/skip</code> · <code>/previous</code> · <code>/stop</code>", "Skip, go back, or stop and clear the queue"),
       ("<code>/queue</code> · <code>/nowplaying</code> · <code>/clearqueue</code>", "See or clear the queue"),
       ("<code>/loop</code> · <code>/volume</code> · <code>/bassboost</code>", "Loop mode, volume (0–200), bass boost"),
       ("<code>/quiz</code>", "A music quiz game: pick a genre and 1 to 10 rounds"),
       ("<code>/lock-channel</code> · <code>/unlock-channel</code>", "Make a text channel the music request channel, with a live control panel (admins)"))}
<p>In the request channel, anything typed is searched as a song. The bot leaves after 20 minutes with nothing playing.</p>

<h3>In Nova</h3>
<ul>
  <li><b>Music Dashboard:</b> a health line at the top (<b>Music is working</b>, <b>Songs are failing to play</b>, <b>YouTube songs may not play</b> or
      <b>LionBeatsGG is offline</b>, plus whether the music server is connected), <b>Playing now</b> with pause, skip, stop and clear, shuffle,
      clear queue and volume, the <b>Up next</b> queue, songs today and all time, songs per day for 30 days, when people listen, top songs,
      top DJs, and recently played (with the full history).</li>
  <li><b>All Features:</b> the quiz song manager (title, artist, genre, anime name), statistics, play history, player controls and music panels.</li>
  <li><b>Settings → LionBeats:</b> volume, idle disconnect, status and the rest.</li>
</ul>

<h3>YouTube fixes itself</h3>
<p>LionBeatsGG doesn't need a Google account. Every few hours, and after repeated YouTube errors, it quietly test-plays a song. If YouTube is broken,
it downloads the newest official YouTube add-on for Lavalink (checked before use), restarts Lavalink <b>only when nobody is listening</b>, keeps the
version that works, and goes back to the old one if the new one doesn't help.</p>
<p>Sometimes YouTube blocks this server's internet address ("sign in to confirm you're not a bot"). The music page then says YouTube is <b>blocked</b>,
and the bot stops trying to fix it, because nothing on this side can. Spotify and SoundCloud links still work while it's blocked.</p>
{warn("If Lavalink isn't running, the bot looks online but every song fails. Check <code>status</code> in the Master Terminal, then <code>restart lavalink</code>.", "fa-triangle-exclamation")}
{related(("troubleshooting/discord-bot", "Troubleshooting the Discord Bots"),)}
"""),

    page("boilercraftgg", "BoilerCraftGG (Minecraft / Purdue Network)", "fa-cubes", f"""
<h2>BoilerCraftGG</h2>
{lead("The Discord bot for Purdue Network, the club's Minecraft server. It links Discord and Minecraft accounts, alerts staff to flagged in-game chat, "
      "runs support tickets and makes temporary voice channels. Slash commands only.")}
<h3>In Discord</h3>
<ul>
  <li><b>Verification:</b> members link their Minecraft username (checked with Mojang) using an approved Purdue email, then pick their campus for roles.</li>
  <li><b>Temporary voice channels:</b> up to 4 generators, with Lock, Unlock, Hide and Rename controls, and <code>/vc claim</code> for abandoned channels.</li>
  <li><b>BoilerWatch:</b> watches the Minecraft chat relay, including whispers, and turns flagged words into staff alerts.</li>
  <li><b>Tickets:</b> a support panel with categories.</li>
</ul>
<h3>In Nova</h3>
{table(("Page", "What it's for"),
       ("<b>Dashboard</b>", "Open tickets, replies, closing, and the ticket blacklist"),
       ("<b>FAQ</b>", "The questions and answers the bot offers"),
       ("<b>Server Members</b>", "The Minecraft Discord's members, with the shared member window"),
       ("<b>Verified Players</b>", "Who has linked a Minecraft account, and their campus"),
       ("<b>Server Analytics</b>", "Growth and activity"),
       ("<b>BoilerWatch</b>", "Flagged Minecraft chat and whispers"))}
<p>Its settings (tickets, channels, roles, support categories) are in <b>Settings → BoilerCraft</b>. The MC Staff group is set up for these pages.</p>
"""),
]
