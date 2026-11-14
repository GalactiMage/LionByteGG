from ._h import tip, warn, link, page

PAGES = [
    page("lionbytegg-core", "LionByteGG Core Bot: Onboarding & Moderation", "fa-shield-halved", f"""
<h2>LionByteGG Core Bot</h2>
<p><b>In short: the LionByteGG Discord bot is the beating heart of the operation.</b> It welcomes new members,
sorts them into Student or Guest, enforces the server's word rules, runs Varsity/JV registration and role syncs, and
keeps an eye on the arena's PCs through GGLeap.</p>
<h3>New member flow</h3>
<ul>
  <li>A welcome message offers <b>Student</b> or <b>Guest Access</b>.</li>
  <li><b>Students</b> set their nickname to "First Name (IGN)" and get the Student role.</li>
  <li><b>Guests</b> get <b>30 days</b>, then a warning DM, then they're removed automatically.</li>
  <li>Anyone who never picks either is removed after <b>4 days</b> for an incomplete account.</li>
</ul>
<h3>Moderation &amp; AutoMod</h3>
<p>Three tiers of flagged words: <b>bannable</b> (instant ban), <b>kickable</b> (instant kick) and <b>warning</b>
(DM only). It works alongside Discord's own AutoMod, and every warning, kick, ban and AutoMod hit goes into one shared
record that Nova reads.</p>
<p>Its settings are in <b>Settings → LionByteGG</b>. Registration details:
{link("admins/rosters-behind-scenes", "Rosters &amp; Varsity: Behind the Scenes")}.</p>
"""),

    page("lionshiftgg", "LionShiftGG (Shift Scheduling)", "fa-calendar-check", f"""
<h2>LionShiftGG</h2>
<p>Runs arena staffing: schedules, clock in/out, shift offers and trades, time off and late alerts, mostly through
Discord button panels.</p>
<h3>Key features</h3>
<ul>
  <li><b>Clocking in</b> is guided: clock in on Purdue WebClock, then work through that shift's task checklist. Openers also submit the opening-checklist form. In Nova, the tasks live on <b>My Shift</b>.</li>
  <li><b>Offer, pick up or trade</b> shifts. A trade needs both the other worker and the director to approve.</li>
  <li><b>Time-off requests</b> go to the director to approve or decline.</li>
  <li><b>Reminders</b> before a shift, and a <b>late alert</b> to the worker and director if nobody clocks in within the grace period.</li>
</ul>
<h3>Works with Nova's clock button</h3>
<p>Once a worker's Nova account is linked, Nova's clock button follows the same rules as the Discord panel. Nova
clock-ins are saved to the same shift log and posted in the shift-log channel as <b>"via Nova WebClock"</b>. Only
<b>published</b> schedules count, never drafts. See {link("setup/setup-clock-in", "Setting Up Nova Clock-In")}.</p>
<p>Its settings (reminders, late alerts, trading, Nova clock-in rules, worker accounts) are in <b>Settings → LionShift</b>.
Directors run everything (schedules, workers, tasks and requests) on the <b>LionShift</b> page in Nova
({link("admins/student-workers-admin", "The LionShift Page")}).</p>
{warn("After any LionShift update, restart it: Master Terminal → <code>restart shift</code>.", "fa-rotate")}
"""),

    page("lionbeatsgg", "LionBeatsGG (Music Bot)", "fa-music", f"""
<h2>LionBeatsGG</h2>
<p>Plays music from YouTube, Spotify and SoundCloud with a live control panel, bass boost, synced lyrics and a music quiz
game. It relies on a separate audio service called <b>Lavalink</b>.</p>
{warn("If Lavalink isn't running, the bot looks online but every song fails. That's the first thing to check when \"music doesn't work\": <code>status</code>, then <code>restart lavalink</code>.", "fa-triangle-exclamation")}
<h3>Key features</h3>
<ul>
  <li><code>/lock-channel</code> turns a text channel into a request channel with a live control panel. Anything typed there is searched as a song.</li>
  <li>Real 4-band bass boost, synced lyrics, and <code>/quiz &lt;genre&gt; &lt;rounds&gt;</code> with forgiving guess matching and a leaderboard.</li>
  <li>Nova talks to it live, so the Music Dashboard always shows what's playing.</li>
</ul>
<p>Its settings (volume, idle disconnect, status) are in <b>Settings → LionBeats</b>.</p>
{tip("YouTube playback stopped working? YouTube may need the bot signed in again. Run <code>LionBeatsGG\\lavalink\\youtube-login.bat</code> on the server and follow <code>YOUTUBE_LOGIN.md</code>.", "fab fa-youtube")}
"""),

    page("boilercraftgg", "BoilerCraftGG (Minecraft / Purdue Network)", "fa-cubes", f"""
<h2>BoilerCraftGG</h2>
<p>The Discord bot for Purdue Network, the club's Minecraft server. It links Discord and Minecraft accounts, alerts staff
to flagged in-game chat, runs support tickets and makes temporary voice channels. It uses slash commands only.</p>
<h3>Key features</h3>
<ul>
  <li><b>Verification:</b> members link their Minecraft username (checked with Mojang) using an approved Purdue email, then pick their campus for roles.</li>
  <li><b>Temporary voice channels:</b> up to 4 generators, with Lock, Unlock, Hide and Rename controls and <code>/vc claim</code> for abandoned channels.</li>
  <li><b>BoilerWatch:</b> watches the Minecraft chat relay, including whispers, and turns flagged words into staff alerts.</li>
  <li><b>Tickets:</b> a support panel with categories, managed from Nova.</li>
</ul>
<p>Manage it from the <b>BoilerCraft</b> panel in Nova. Its settings (tickets, channels, roles, support categories) are in <b>Settings → BoilerCraft</b>.</p>
"""),
]
