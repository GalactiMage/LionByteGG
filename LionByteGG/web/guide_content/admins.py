from ._h import steps, lead, tip, warn, fix, link, legend, table, related, page

PAGES = [
    page("admin-overview", "Nova Overview for Admins", "fa-crown", f"""
<h2>Nova Overview for Admins</h2>
{lead("Nova is the control panel for every LionByte system: the arena's kiosks, PCs, bookings and TVs; the student worker team; "
      "and the Discord server, its bots, the teams and Varsity sign-ups.")}

<h3>Where everything lives</h3>
{table(("Area", "Pages", "Read"),
       ("<b>Arena</b>", "Live Feed, PC Manager, Students, Wellness, Incident Reports, Equipment, Bookings, Staff Log",
        link("arena-staff/first-shift", "Arena Staff folder")),
       ("<b>Arena TVs</b>", "Signage Editor, Launch Signage", link("admins/signage-editor", "The Signage Editor")),
       ("<b>Student workers</b>", "LionShift: Overview, Schedule, Workers, Tasks, Requests, Timesheets", link("admins/student-workers-admin", "The LionShift Page")),
       ("<b>Discord server</b>", "Dashboard, Analytics, Server Members, Guest Management, Moderation, Activity Logs, Tickets",
        link("admins/members-moderation", "Members &amp; Moderation") + ", " + link("admins/ticket-system", "Tickets")),
       ("<b>Teams</b>", "Team Manager, Varsity Registrations", link("admins/team-manager", "Team Manager")),
       ("<b>Discord tools</b>", "Reaction Roles, VC Generators", link("setup/setup-reaction-roles", "Reaction Roles") + ", " + link("setup/setup-vc-system", "VC Generators")),
       ("<b>Music</b>", "LionBeatsGG Music Dashboard, All Features", link("other-bots/lionbeatsgg", "LionBeatsGG")),
       ("<b>Minecraft</b>", "BoilerCraftGG pages", link("other-bots/boilercraftgg", "BoilerCraftGG")),
       ("<b>Everything else</b>", "Settings, Master Terminal, Users &amp; Groups", link("admins/settings-hub", "The Settings Page")))}

<h3>What only admins can do</h3>
<ul>
  <li><b>Settings:</b> every setting for Nova, the arena, booking and all the bots. {link("admins/settings-hub", "The Settings Page")}</li>
  <li><b>Master Terminal:</b> the live server console. {link("admins/master-console", "The Master Terminal")}</li>
  <li><b>Users &amp; Groups:</b> accounts, permission groups, and linking student workers. {link("setup/add-staff-account", "Adding a New Staff Account")}</li>
  <li><b>Suspend</b> students and lift suspensions; clear a student's records.</li>
  <li>The <b>Demo Kiosk</b>. {link("admins/demo-kiosk", "The Demo Kiosk")}</li>
</ul>
{tip("This folder, and Setup &amp; Configuration, show for admins, Directors and Supervisors: any account with <code>page.settings</code> "
     "or <code>settings.manage</code>. Student workers don't see them, even though they hold <code>arena.manage</code> to control PCs. "
     "Who sees which folder: " + link("admins/permissions", "Permissions &amp; Roles") + ".", "fa-eye")}

<h3>Admin accounts</h3>
<p>An <b>admin</b> account (the Admin box in Users &amp; Groups, or the legacy security-code login) can do everything. Everyone else gets
exactly what their permission group allows. Keep admin accounts to the few people who need them.</p>

<h3>Two limits to keep in mind</h3>
<ul>
  <li><b>GGLeap allows about 10,000 requests a day.</b> Nova shares one copy of the PC status between every page, kiosk and TV, and
      the games board asks GGLeap only once a day. Don't add anything that calls GGLeap on a timer.
      {link("admins/kiosk-architecture-deep-dive", "Kiosk Architecture")}</li>
  <li><b>Purdue's email filter is strict.</b> Keep email subjects plain. {link("admins/email-notifications", "Emails")}</li>
</ul>
"""),

    page("settings-hub", "The Settings Page", "fa-sliders", f"""
<h2>The Settings Page</h2>
{lead("<b>Settings</b> holds every setting for Nova, the arena, booking and every bot on one page. It's <b>admins-only</b>, and that's "
      "enforced on the server.")}
<p><b>Open it from</b> the LionByteGG sidebar (<b>Settings</b>), Arena Staff (<b>Arena &amp; Booking Settings</b>), any bot's <b>Bot Settings</b>
link, or <kbd>Ctrl</kbd> <kbd>K</kbd>. The sidebar stays on whichever system you came from.</p>

<h3>What's inside</h3>
{table(("Service", "Pages"),
       ("<b>Start</b>", "Overview: quick switches, live status and recent changes"),
       ("<b>Nova</b>", "Master Terminal; GGLeap &amp; Integrations (API keys, Group Sync, Sync Issues); Email &amp; Notifications; Users &amp; Access (Users &amp; Permissions, WebClock)"),
       ("<b>Arena</b>", "General &amp; Sign-in, Hours, Kiosks, Kiosk Announcement, Disclaimers, PCs &amp; Play, Wellness, Sign-in Protection, Signage"),
       ("<b>Booking</b>", "Site, Times &amp; Limits, Stations &amp; Blackouts"),
       ("<b>LionByteGG</b>", "Bot &amp; Status, Discord Hours, Games &amp; Team Roles, Alerts, Server Control"),
       ("<b>LionBeats</b>, <b>LionShift</b>, <b>BoilerCraft</b>", "Each bot's settings (Worker Accounts and clock-in rules are under LionShift)"),
       ("<b>History</b>", "Change History of every setting"))}
<p>Each service has its own color, a page count and, for the bots, a green or red dot showing if it's online. An <b>orange dot</b> means
unsaved changes. On phones, the services become a row of pills with a page picker underneath.</p>

<h3>The Overview</h3>
<p>Settings opens on <b>Overview</b>: switches for the things you change most (arena open, online booking, kiosk announcement, PC locks,
sign-in guards, name check, team check-in, wellness timers), live status of every bot and kiosk, today's GGLeap API use, shortcuts and
recent changes. <b>Overview switches save straight away</b>, and closing the arena asks first.</p>

<h3>Working with settings</h3>
<ul>
  <li><b>Search:</b> press <kbd>/</kbd> and type, for example "cooldown" or "DJ role". It jumps to the setting and highlights it.</li>
  <li><b>(i) buttons</b> explain what a setting does, its default, allowed values and <b>when it takes effect</b>.</li>
  <li><b>Unsaved changes</b> get an <b>UNSAVED</b> tag and a bar at the bottom with <b>Discard</b> and <b>Save changes</b> (or <kbd>Ctrl</kbd> <kbd>S</kbd>).
      Each page saves on its own, and you're warned before leaving with unsaved changes.</li>
  <li><b>CUSTOM</b> marks a setting changed from its default, with a <i class="fas fa-rotate-left"></i> button to reset it.</li>
  <li><b>Changed by Sam · 2h ago</b> under a setting shows who changed it last. Each page has a <b>Recent changes</b> list.</li>
</ul>

<h3>Built to be safe</h3>
<ul>
  <li><b>Two people editing at once:</b> if someone saved the same setting while you were editing, you'll see <b>Someone else changed this too</b>
      and choose <b>Use their version</b> or <b>Save mine anyway</b>.</li>
  <li><b>Adjusted values:</b> if the server corrects a value (one outside the allowed range, for example), you're told what it was set to.</li>
  <li><b>Login expired:</b> you get a clear message and your unsaved edits stay on screen.</li>
  <li><b>Change History</b> records every change from Settings, other pages or the terminal: who, when, old and new value. Export it as CSV.
      Passwords and keys show as "(hidden)".</li>
</ul>
"""),

    page("master-console", "The Master Terminal", "fa-terminal", f"""
<h2>The Master Terminal</h2>
{lead("A live console for the whole server. Open it from <b>Settings → Nova → Master Terminal</b>, or press <kbd>Ctrl</kbd> <kbd>`</kbd> "
      "anywhere in Nova to open it full screen (admins only).")}
<h3>What you see</h3>
<ul>
  <li><b>Live output</b> from the LionByteGG bot and Nova (switch tabs, view <b>Combined</b>, or just your <b>Commands</b>). Errors are red, warnings amber.</li>
  <li><b>Services:</b> every bot, Lavalink and Nova with a CPU graph, memory and uptime, plus restart and start buttons. A pop-up tells you when a service goes down or comes back.</li>
  <li><b>Server:</b> CPU, memory and disk, plus <b>Signals</b> (bot heartbeat, Discord latency, GGLeap budget, kiosks, sessions).</li>
  <li><b>Quick actions:</b> Quick Fix, health check, errors, today's stats, network test, kiosks, who's on, backup, reload TVs.</li>
</ul>
<h3>Commands</h3>
<p>Type <code>help</code> for the full clickable list. The ones you'll use most:</p>
{table(("Command", "What it does"),
       ("<code>status</code> · <code>health</code>", "Services and a full health check"),
       ("<code>stats</code>", "Today's check-ins, sessions, bookings, incidents"),
       ("<code>errors</code> · <code>grep &lt;text&gt;</code>", "Find problems in the logs"),
       ("<code>who &lt;name|email&gt;</code>", "Look up an arena visitor"),
       ("<code>pc &lt;name&gt;</code> · <code>sessions</code>", "Who's on which PC"),
       ("<code>kiosks</code> · <code>bookings</code> · <code>flags</code>", "Arena status"),
       ("<code>incidents</code> · <code>wellness</code>", "Open reports and checks"),
       ("<code>activity</code> · <code>changes</code>", "Who did what, and settings history"),
       ("<code>arena open|close</code>", "Flip the master switch (asks first)"),
       ("<code>announce &lt;text&gt;|off</code>", "Set the kiosk banner"),
       ("<code>kiosk reload|unlock &lt;id|all&gt;</code>", "Control kiosks"),
       ("<code>signage reload</code>", "Reload every TV"),
       ("<code>jobs</code>", "Background jobs (role syncs). Check it before restarting the bot."),
       ("<code>fix</code>", "Quick Fix: restart crashed services and repair common problems"),
       ("<code>restart &lt;service&gt;</code>", "Restart one service (asks first)"),
       ("<code>backup</code> · <code>backups</code>", "Back up or list the databases"),
       ("<code>reboot</code> · <code>shutdown</code> · <code>cancel</code>", "Server power, with a countdown you can cancel"))}
<h3>Power features</h3>
<ul>
  <li><b>Chain</b> commands: <code>status &amp;&amp; kiosks</code> (stops on an error) or <code>a ; b</code> (always continues).</li>
  <li><b>Aliases:</b> <code>alias morning=status &amp;&amp; kiosks &amp;&amp; stats</code>, then type <code>morning</code>.</li>
  <li><b>Watch:</b> <code>watch 5 status</code> re-runs a read-only command every 5 seconds. <kbd>Esc</kbd> or <code>unwatch</code> stops it.</li>
  <li><b>History:</b> <kbd>↑</kbd> / <kbd>↓</kbd>, <code>!!</code> repeats the last command, <code>!3</code> runs #3, <code>history clear</code> wipes it.</li>
  <li><b>Pins:</b> the pin icon on any result turns that command into a one-click button.</li>
  <li><b>Tools:</b> filter by all, warnings or errors; pause the stream; timestamps; wrapping; text size (<kbd>Ctrl</kbd> <kbd>+</kbd> / <kbd>−</kbd>); export to a .txt file.</li>
</ul>
{warn("Restarts, reboots and shutdowns always ask first, and a reboot or shutdown can be cancelled during its countdown with <code>cancel</code>. "
      "Every command is recorded in the activity log, and commands that change settings appear in Change History.", "fa-shield-halved")}
{tip("For privacy, look-ups like <code>who</code> and <code>grep</code> are never saved in the browser's command history.", "fa-user-secret")}
"""),

    page("student-workers-admin", "The LionShift Page (Directors)", "fa-calendar-check", f"""
<h2>The LionShift Page</h2>
{lead("<b>LionShift</b> is where directors run the student worker team: schedules, workers, tasks, requests and hours. "
      "The LionShiftGG Discord bot uses the same data, so a change here applies in Discord straight away.")}
{table(("Section", "What it's for"),
       ("<b>Overview</b>", "Today at a glance: who's on shift, today's shifts, the next 7 days, what needs attention"),
       ("<b>Schedule</b>", "The calendar, every schedule, and the schedule builder"),
       ("<b>Workers</b>", "Your team: setup, hours, availability, and each worker's details"),
       ("<b>Tasks</b>", "Role checklists and one-off tasks for a single worker"),
       ("<b>Requests</b>", "Shift offers, trades and time off waiting on you"),
       ("<b>Timesheets</b>", "Hours worked against hours scheduled, and the clock-in log"))}
<p>Bot settings (reminders, late alerts, trading, clock-in rules) are in <b>Settings → LionShift</b>. Changes apply to the bot as soon as
you save; no restart needed.</p>

<h3>Overview</h3>
<ul>
  <li><b>On shift now:</b> everyone clocked in, how long they've been on and their task progress.</li>
  <li><b>Today's shifts</b> with a live status: <b>On shift</b>, <b>Starts in…</b>, <b>Late</b>, <b>Up for grabs</b>, <b>Covered</b>, <b>Done</b> or <b>No clock-in</b>.</li>
  <li><b>Next 7 days:</b> shifts per day and who's working.</li>
  <li><b>Needs attention:</b> late workers, requests, open shifts, workers who still need a Nova account, and unpublished drafts. <b>All caught up.</b> means nothing is waiting.</li>
  <li><b>Recent activity:</b> clock-ins, clock-outs and finished tasks as they happen, with a link to Timesheets.</li>
</ul>

<h3>Schedule</h3>
<p>Three views:</p>
<ul>
  <li><b>Calendar:</b> week or month view, jump to today, filter by room, and click a person to see only their shifts.</li>
  <li><b>All schedules:</b> every schedule, marked <b>Draft</b> or <b>Published</b>.</li>
  <li><b>Schedule builder:</b> a grid of people by days. Drag a shift to move it; <kbd>Ctrl</kbd>-drag copies it. Add another person at the
      same time, show rooms side by side, color by role or person, undo and redo. A schedule covers up to 14 days.</li>
</ul>
<p>Shift types are <b>Opener</b> (opens up and gets things ready), <b>Mid-Shift</b> and <b>Closer</b>. Mark a shift type as <b>Required</b> and the
builder warns you when a day doesn't have one.</p>
<h4>Quick actions in the builder</h4>
{table(("Action", "What it does"),
       ("<b>Fill open shifts</b>", "Suggests who's free, booked least and under their hour limit"),
       ("<b>Cover gaps in arena hours</b>", "Adds open shifts wherever nobody is scheduled during opening hours"),
       ("<b>Copy shifts from another schedule</b>", "Same weekdays; keep the same people or leave the shifts open"),
       ("<b>Clear all shifts</b> / <b>Start this schedule over</b>", "Empties the schedule"))}
<h4>Publishing</h4>
{steps("Press <b>Publish schedule</b>. You get a full preview and a list of checks: double-bookings, time-off clashes, gaps and open shifts.",
       "Fix anything flagged, or publish anyway if it's intentional.",
       "Choose whether to <b>DM workers on Discord</b>. Each worker gets their own shifts.",
       "<b>Print</b> gives a clean landscape copy for the wall.")}
{warn("Only <b>published</b> schedules count for clock-in and appear on workers' My Shift. A draft is invisible to workers.", "fa-eye-slash")}

<h3>Workers</h3>
<p>Three views: <b>Team</b>, <b>Hours</b> and <b>Availability</b> (with <b>Set Availability</b>). <b>Team</b> lists each worker with their status
and last 30 days: hours, shifts, task completion and wellness checks.</p>
<h4>Adding a student worker</h4>
{steps("<b>Give them the Student Worker role in Discord.</b> Wait about a minute, then press <b>Refresh</b>. They appear under <b>Needs setup</b>.",
       "<b>Link a Nova account.</b> Press <b>Set up</b> on their row and pick their Nova account (a <b>suggested</b> match is chosen when Nova finds one), "
       "or press <b>Create new account</b>. Nova makes a Student Workers account, links it, and shows the username and a <b>temporary password once</b>. "
       "Give it to them in person.",
       "<b>Add them to the schedule</b> and publish it.",
       "They log in, land on " + link("arena-staff/my-shift", "My Shift") + ", and clock in. Point them to " +
       link("arena-staff/first-shift", "Your First Shift: Start Here") + ".")}
<h4>A worker's details</h4>
<ul>
  <li><b>Shifts:</b> every shift with clock-in and clock-out times. Open one to see each task, when it was done, and any <b>missed</b>. "via Discord" means they used the bot.</li>
  <li><b>Assigned tasks:</b> give this worker a one-off task, or remove an open one.</li>
  <li><b>Wellness checks:</b> completed, on hold, pushed back and refused over the last 90 days.</li>
  <li><b>Account:</b> their Discord profile and linked Nova account, with <b>Change</b> and <b>Unlink</b> (admins).</li>
  <li><b>Activity:</b> their recent Staff Log actions (for people who can see the Staff Log).</li>
</ul>

<h3>Tasks</h3>
<ul>
  <li><b>Role checklists:</b> the tasks every Opener, Mid-Shift and Closer gets, per room. Choose whether each shows at the <b>start</b> of the shift or
      <b>before clock-out</b>, mark critical ones required, then <b>Save All Changes</b>. Workers see them on My Shift and in Discord.</li>
  <li><b>Assigned to workers:</b> one-off jobs for one person. Pick the worker, type the task, optionally choose a date, and press <b>Assign task</b>.
      Unfinished ones carry over to their next shift.</li>
</ul>
<p>When a worker clocks in, Nova saves a copy of their tasks for that shift, so editing a checklist later never changes an old shift's record.</p>
{warn("Nova blocks clock-out until every task is done, but <b>clocking out with the Discord bot can't be blocked</b>. Those shifts are still "
      "tracked, and unfinished tasks show as missed.", "fa-triangle-exclamation")}

<h3>Requests</h3>
<p>One inbox for <b>offers</b> (shifts up for grabs), <b>trades</b> and <b>time off</b>. Approve or decline each one. The count of open
requests shows in the header.</p>

<h3>Timesheets</h3>
<ul>
  <li><b>Per person:</b> this week or this month, hours <b>worked</b> against <b>scheduled</b>, plus <b>Missed</b>, <b>No clock-in</b> and
      <b>No clock-out</b>. Tick <b>Show finished</b> to include completed shifts.</li>
  <li><b>Clock-in log:</b> every clock-in and clock-out from Discord and Nova. Search, and filter by Start/End Shift and shift type.</li>
  <li><b>Export CSV</b> for payroll checks.</li>
</ul>
{tip("Purdue WebClock is the official record of hours. Use Timesheets to spot missed clock-ins and outs before they become a payroll problem.", "fa-clock")}
"""),

    page("worker-accounts", "Worker Accounts & Clock-In (Admin)", "fa-id-badge", f"""
<h2>Worker Accounts &amp; Clock-In</h2>
{lead("Linking a student worker's <b>Nova account</b> to their <b>LionShift worker profile</b> (their Discord account with the Student Worker "
      "role) is what lets Nova's clock button know who they are and follow their real schedule.")}
<p>Full setup: {link("setup/setup-clock-in", "Setting Up Nova Clock-In for Student Workers")}. Help for workers:
{link("arena-staff/clock-in-out", "Clocking In &amp; Out")}.</p>
<h3>Where to manage links</h3>
<ul>
  <li><b>LionShift → Workers</b> (easiest): <b>Set up</b> on anyone who needs it, and <b>Change</b> / <b>Unlink</b> in each worker's Account tab.</li>
  <li><b>Settings → LionShift → Worker Accounts</b>: every worker with their link status, today's shift and whether they're clocked in.
      <b>Link all suggested</b> links name matches at once. <b>Create account</b> makes a Student Workers account and shows a temporary password once.</li>
  <li><b>Users &amp; Groups → Create/Edit User</b>: the <b>LionShift worker (Discord)</b> picker suggests the worker as you type.</li>
</ul>
<h3>The rules Nova enforces</h3>
<ul>
  <li>Linked workers can clock in only with a shift today: scheduled, picked up from the board, or covering an approved trade. Shifts they gave away don't count.</li>
  <li>Draft schedules never count, and schedule changes apply immediately.</li>
  <li>Every clock-in and clock-out writes the same LionShift log the Discord bot uses, and posts in the Discord shift-log channel.</li>
  <li><b>No clock-out until every task is done</b>, enforced on the server too. A forgotten clock-in from an earlier day is never blocked.</li>
</ul>
<h3>Admin switches</h3>
<p><b>Settings → LionShift → Nova clock-in rules</b>:</p>
<ul>
  <li><b>Only allow clock-in with a shift today</b> (on by default). Turn it off only in an emergency, such as the schedule not being posted.</li>
  <li><b>Student workers must be linked to clock in</b> (on by default). Admins and other staff aren't affected.</li>
</ul>
"""),

    page("signage-editor", "The Signage Editor", "fa-display", f"""
<h2>The Signage Editor</h2>
{lead("<b>Arena Staff → Signage Editor</b> controls everything the arena TVs show. Change things, check the live preview, then "
      "<b>Publish to TVs</b> to update every screen at once.")}
<p>Anyone who can open the page sees a view-only copy. Editing and publishing need the <code>arena.signage</code> permission
(Supervisors and Directors have it). For what's on the screen and how staff deal with the TVs day to day, see
{link("arena-staff/arena-tvs", "The Arena TVs")}.</p>

<h3>How publishing works</h3>
<ul>
  <li>Changes stay in the editor, marked <b>UNPUBLISHED CHANGES</b> above the preview, until you press <b>Publish to TVs</b>. <b>Discard</b> throws them away.</li>
  <li>The <b>live preview</b> shows exactly what the TVs will show. <b>Full screen</b> makes it bigger.</li>
  <li>The <b>Screens</b> card lists every TV that has the page open, whether it's online, and a reload button for each. <b>Reload All</b> reloads every TV.</li>
  <li>Two things apply without publishing: <b>Hide a Student</b>, and the leaderboard data itself.</li>
</ul>

<h3>The tabs</h3>
{table(("Tab", "What's in it"),
       ("<b>Slides</b>", "The slideshow: add slides, seconds per slide, background darkness. Drop pictures or videos on the drop zone to make new slides. "
        "In headlines, wrap words in <code>&lt;em&gt;…&lt;/em&gt;</code> for the accent color and use <code>&lt;br&gt;</code> for a new line. A video slide set to 0 seconds plays to the end."),
       ("<b>Brand &amp; Theme</b>", "<b>Screen design</b> (below), <b>Branding</b> (top line, arena name, logo; a transparent PNG looks best) and <b>Colors</b> "
        "(accent, background, cards, quick presets; Default design only)."),
       ("<b>Layout</b>", "<b>Header counters</b> (Available, In Use, Reserved, Offline, Consoles, Total PCs, Clock &amp; date), <b>Sections</b> to show or hide, "
        "<b>Screen care</b> and <b>Section titles</b>."),
       ("<b>Ticker &amp; Sponsors</b>", "The <b>News Ticker</b> (items, scroll speed, include the kiosk announcement and the next 3 Discord events) and "
        "<b>Sponsors</b> (up to 16; give one a logo to show the image instead of its name)."),
       ("<b>Radio</b>", "<b>Arena Radio</b>: a YouTube link or video ID, the \"Now Playing\" label, and volume. Leave the link blank to turn the radio off."),
       ("<b>Weather &amp; Events</b>", "<b>Arena Hours extras</b>, <b>Weather</b>, <b>QR Codes</b> and <b>Upcoming Events</b> (below)."),
       ("<b>Leaderboard</b>", "<b>Leaderboards</b> and <b>Hide a Student</b> (below)."),
       ("<b>Closing</b>", "<b>Closing Screens</b> (below)."),
       ("<b>Media</b>", "The <b>Media Library</b>: images (PNG, JPG, WEBP, GIF up to 12 MB) and videos (MP4 or WebM up to 95 MB). Drag one onto a slide, "
        "the logo or a sponsor. <b>IN USE</b> marks what's on screen now."))}

<h3>How a slide fits on the TV</h3>
<p>The slideshow box in the middle of the TV is nearly square, so a wide (16:9) picture or video doesn't fit it exactly.
Each slide has an <b>On the TV</b> choice:</p>
{table(("Choice", "What the TV does"),
       ("<b>Auto</b> (new slides)", "Videos get the Wide box. Pictures that would lose a lot to cropping show whole; the rest fill the box."),
       ("<b>Fill</b>", "Fills the box. The edges of a wide picture are cut off."),
       ("<b>Whole</b>", "Shows the whole picture or video. The space around it is a soft, blurred, darker copy of itself, never black bars."),
       ("<b>Wide</b>", "The side panels shrink to about two thirds of their size and slide aside, so the box is nearly 16:9, and the picture shows whole. "
        "Nothing on the panels is removed: each card re-fits itself (bigger text, every leaderboard row and event still shown). When the next slide isn't Wide, they slide back."))}
{tip("Made a slide in Canva or PowerPoint at 1920×1080? Pick <b>Wide</b>. For a square or portrait poster, <b>Auto</b> or <b>Whole</b>.", "fa-arrows-left-right")}

<h3>Screen design and effects</h3>
{table(("Design", "Looks like"),
       ("<b>Default</b>", "Clean Purdue gold: the everyday look"),
       ("<b>Halloween</b>", "Swinging spiders, bats, lightning and horror sounds (with a <b>Spooky sound volume</b>)"),
       ("<b>Christmas</b>", "Falling snow, twinkling lights, Santa's sleigh and a holiday countdown"))}
<p>Publishing a different design reloads every TV into it automatically. <b>Effects quality</b> controls the moving effects:</p>
<ul>
  <li><b>Auto</b> (recommended): lighter effects on Smart TVs and slow screens.</li>
  <li><b>High</b>: every effect, for PCs and fast screens. <b>Lite</b>: smoother on Samsung and LG TVs. <b>Off</b>: no moving effects.</li>
  <li>One TV still stutters? Add <code>?fx=lite</code> or <code>?fx=off</code> to the end of that TV's address. It overrides the setting for that screen only.</li>
  <li>Name a TV in the Screens list by adding <code>?name=Lobby%20TV</code> to its address.</li>
</ul>
<p><b>Screen care</b> (Layout tab, on by default) moves the whole picture 1 pixel at a time so the logo, clock and numbers don't burn a
ghost image into the TVs. It only moves as one slide changes to the next, never while a video is playing, so you won't see it happen. It's off in the preview.</p>

<h3>Weather &amp; Events tab</h3>
<ul>
  <li><b>Arena Hours extras</b> take turns with the Arena Hours card: a <b>closing countdown</b> ring (green, yellow in the last hour, red in the last
      15 minutes with "Start wrapping up your games"; a moon and "Opens tomorrow at 10 AM" when closed) and <b>How to check in</b> (Go to the kiosk,
      Pick a PC &amp; sign in, Log in &amp; play). Set how long each stays up. How to check in hides itself once the kiosks stop new PC sign-ins before closing.
      Both follow the hours in Settings → Arena → Hours.</li>
  <li><b>Weather</b> uses the National Weather Service, with animated icons, <b>Feels Like</b> (wind chill or heat index), sunrise and sunset, and the next 5 hours with the chance of rain (left out on a card too short for it). Set the card title and
      location, or press <b>Use PNW Hammond campus</b>.</li>
  <li><b>QR Codes</b> take turns with the Weather card: <b>Book a PC</b> (hidden while online booking is off) and <b>Discord</b>. The Discord code
      appears once you paste an invite link. Make that invite in Discord with <b>Expire after: Never</b> and <b>Max uses: No limit</b>, or the code will stop working.</li>
  <li><b>Upcoming Events</b> come from the PNW Esports Discord's events and update within seconds of a change (with a full re-sync every 2 minutes).
      Times are in Central time. Show every event and scroll, or only a set number.</li>
</ul>

<h3>Leaderboard tab</h3>
<ul>
  <li>Boards: <b>Most visits</b>, <b>Longest sessions</b> and <b>Most popular games</b>, each with its own switch. They take turns with Upcoming Events.</li>
  <li><b>Count visits and sessions from:</b> this month, this semester or all time. <b>Names on the TVs:</b> "Alex R." or "Alex". Set how many students
      per board (3 to 12) and how long each board stays up.</li>
  <li>Several sign-ins on one day count as one visit, and PCs left logged in overnight don't count as sessions. Suspended and banned students never
      appear. A board only shows once it has at least 3 students.</li>
  <li><b>Most popular games</b> shows the top 5 games by GGLeap's ranking, with cover art. Nova asks GGLeap <b>once a day</b> (from 7 AM, up to 3 tries
      2 hours apart if GGLeap is down), saves the pictures on the server, and the TVs never call GGLeap themselves. If GGLeap is paused, the board keeps yesterday's list.</li>
  <li><b>Hide a Student</b> removes a student from every board within a minute, with no need to publish. Use it whenever a student asks.</li>
</ul>

<h3>Closing tab</h3>
<p><b>Closing Screens</b> show automatically from today's hours: a <b>30-minute warning</b>, a <b>15-minute warning</b>, then the <b>Closed</b> screen at
closing time. Set the titles, the warning message, the closed message (<code>{{day}}</code> becomes today's weekday) and how long each stays up.
Closing early with the arena's Open/Closed switch shows the Closed screen right away. Staff can also trigger the screens on a TV with
<kbd>Alt</kbd> <kbd>3</kbd>, <kbd>Alt</kbd> <kbd>1</kbd> and <kbd>Alt</kbd> <kbd>C</kbd>, and preview them with the buttons in the editor.</p>

{warn("When Nova itself is updated, the TVs only pick up the new version after Nova restarts and the TVs reload (<b>Reload All</b>). "
      "Ordinary edits in the editor don't need either: just publish.", "fa-rotate")}
{related(("arena-staff/arena-tvs", "The Arena TVs"), ("setup/setup-signage-tv", "Setting Up a New Signage TV"),
         ("troubleshooting/signage-troubleshooting", "Troubleshooting the TVs"), ("admins/signage-tv-displays", "Signage TV Displays (team notes)"))}
"""),

    page("server-analytics", "Server Analytics", "fa-chart-pie", f"""
<h2>Server Analytics</h2>
{lead("<b>LionByteGG → Analytics</b> shows how the PNW Esports Discord is growing, who's in it, and what staff are handling.")}
<p>Pick a period at the top (<b>7 days</b>, <b>30 days</b>, <b>90 days</b>, <b>12 months</b> or <b>All time</b>) and press <b>Refresh</b> for the latest numbers.
Every chart has <b>Show as a table</b> if you need the exact figures.</p>
{table(("Section", "What it shows"),
       ("<b>Members</b>", "People (not bots) right now; who's online by status; main roles; how long people have been in the server; new members per period "
        "(only people still in the server); game-interest roles; every role"),
       ("<b>Varsity</b>", "Team sizes by Varsity and JV role; Varsity sign-ups over time and by game; year in school; how sign-ups went (result and how fast they were reviewed)"),
       ("<b>Moderation</b>", "Actions over time, by type, and who took them (AutoMod included), with a summary"),
       ("<b>Tickets</b>", "Tickets opened, and what they're about by type"))}
{tip("Arena numbers (check-ins, busy times, stations) are on <b>Arena Staff → Activity &amp; Logs</b>, not here. "
     "See " + link("arena-staff/activity-logs", "Activity &amp; Sign-in Logs") + ".", "fa-chart-line")}
"""),

    page("members-moderation", "Server Members, the Member Window & Moderation", "fa-users", f"""
<h2>Server Members, the Member Window &amp; Moderation</h2>
{lead("The Discord server's people tools: the member list, the member window used everywhere in Nova, guest passes, and moderation.")}

<h3>Server Members</h3>
<p><b>LionByteGG → Server Members</b> is the live member list. Search by name, username, nickname or Discord ID; filter by People, Bots, any role or
Esports; and sort by joined (newest or oldest), name, or online first. The header shows who's online and the total. Click anyone to open the member window.</p>

<h3>The member window</h3>
<p>The same window opens from Server Members, Moderation, Tickets, the Dashboard and BoilerCraft, so it always looks and works the same. It shows:</p>
<ul>
  <li>Their profile, roles, status, Discord account age and when they joined.</li>
  <li>Team info (Varsity, JV or JV Sub; coach; Active, Benched, Inactive or Injured), their guest pass, and an <b>Arena access suspended</b> flag if it applies.</li>
  <li>Their warnings and bans, and staff <b>Notes</b> (<b>Add a note</b>).</li>
  <li>Their Varsity form or link status (form sent, cancel the link, copy the link).</li>
</ul>
{table(("Button", "What it does"),
       ("<b>Send Message</b>", "Sends them a Discord DM from the bot"),
       ("<b>Add to watchlist</b>", "<b>Low</b> (quiet tracking), <b>Normal</b>, or <b>High</b> (alert right away)"),
       ("<b>Issue violation</b>", "An official notice, sent to them by DM and recorded"),
       ("<b>Apply timeout</b>", "Mutes them for a while"),
       ("<b>Kick</b> / <b>Ban</b>", "Removes them from the server, or bans them"),
       ("<b>Copy Discord ID</b>", "For tickets, blacklists and bot settings"))}

<h3>Guest Management</h3>
<p><b>LionByteGG → Guest Management</b> tracks guest passes. Guests get <b>30 days</b>. Filter by All Guests, Active, Expiring Soon, Critical or
Expired, and see the days left on each. The Dashboard also lists active guests.</p>

<h3>Moderation</h3>
<ul>
  <li><b>Records:</b> every violation, kick and ban.</li>
  <li><b>Actions:</b> Violation, Timeout, Kick, Ban, Unban, and <b>Bulk delete</b> messages.</li>
  <li><b>Watchlist</b> with alert levels.</li>
  <li><b>Flagged Words:</b> <b>Bannable</b> (immediate ban), <b>Kickable</b> (immediate kick) or warning. Plus <b>AutoMod Flags</b>.</li>
</ul>

<h3>Activity Logs</h3>
<p><b>LionByteGG → Activity Logs</b> has tabs for <b>Moderation</b>, <b>Tickets</b>, <b>Varsity</b> and <b>Bot Events</b>, with totals for bans, kicks,
warnings and unique users.</p>
{warn("Moderation actions are public in the server's eyes and permanent in the records. Kicks and bans should follow the server's rules and, "
      "for anything unclear, a director's decision.", "fa-gavel")}
{related(("admins/how-to-obtain-a-discord-id-from-a-user", "How to Obtain a Discord ID From a User"), ("admins/ticket-system", "The Ticket System"))}
"""),

    page("ticket-system", "The Ticket System", "fa-ticket", f"""
<h2>The Ticket System</h2>
{lead("Members open support tickets in Discord. <b>LionByteGG → Ticket System</b> lets staff read and answer them from Nova.")}
<h3>Ticket types</h3>
{table(("Type", "For"),
       ("<b>Arena PCs</b>", "Technician and PC problems"),
       ("<b>Discord</b>", "Server help"),
       ("<b>Clubs</b>", "Events, membership and general club questions"),
       ("<b>Varsity</b>", "Competitive team questions"),
       ("<b>Minecraft</b>", "The Minecraft server, whitelist and plugins"),
       ("<b>Bot Commands</b>", "Help using the bots"),
       ("<b>Other</b>", "Anything else"))}
<h3>Working a ticket</h3>
<ul>
  <li>Filter <b>Open</b> or <b>Closed</b>, and open a ticket to read the conversation.</li>
  <li><b>Send Message</b> posts into the ticket's Discord channel.</li>
  <li><b>Close</b> asks for a reason. The Discord channel is deleted and a transcript is saved.</li>
  <li><b>Transcripts:</b> read any closed ticket, or <b>Export All</b>.</li>
  <li><b>Blacklist a user</b> to stop them opening tickets. See {link("admins/blacklisting-a-user-from-the-ticket-system", "Blacklisting a User from the Ticket System")}.</li>
</ul>
{tip("Arena PC tickets often mean a station needs attention. Check it in PC Manager and leave a handoff note for the next shift.", "fa-desktop")}
"""),

    page("team-manager", "Team Manager & Varsity Sign-ups", "fa-people-group", f"""
<h2>Team Manager &amp; Varsity Sign-ups</h2>
{lead("<b>LionByteGG → Team Manager</b> holds every team, player and coach. It drives Discord roles, GGLeap after-hours access and Team Check-In at the kiosks.")}

<h3>Teams and players</h3>
<ul>
  <li><b>Coaching staff:</b> Head Coach, Assistant Coach, Analyst. A player can be marked <b>Captain</b>.</li>
  <li><b>Player types:</b> Varsity, JV, JV Sub. <b>Statuses:</b> Active, Benched, Inactive, Injured, Suspended.</li>
  <li>Players whose arena access is suspended show <b>Arena access suspended</b>.</li>
  <li>A player can belong to several teams. See {link("admins/rosters-behind-scenes", "Rosters &amp; Varsity: Behind the Scenes")}.</li>
</ul>
{table(("Tool", "What it does"),
       ("<b>Add Player</b>, <b>Create</b> / <b>Edit</b> / <b>Reorder</b> teams", "Build the rosters"),
       ("<b>Bulk actions</b>", "Change status, type or team, or delete, for several players at once"),
       ("<b>Import CSV</b> / <b>Export</b>", "Add new and update existing players, or clear and import fresh"),
       ("<b>Send Team Announcement</b>", "Message a team in Discord"),
       ("<b>Log Match Result</b>", "Record a match"),
       ("<b>Player Profile</b>", "A printable profile (or PDF), marked \"Confidential · staff use only\""),
       ("<b>Start Varsity Registration</b>", "Send someone the sign-up (below)"),
       ("<b>Sync Roles</b>", "Updates Discord roles from the rosters, and optionally runs GGLeap Group Sync. See " + link("admins/ggleap-sync", "GGLeap Group Sync") + "."),
       ("<b>Sync issues</b>", "Players GGLeap couldn't match or move"))}

<h3>Varsity sign-ups</h3>
<p>There are two ways for a recruit to sign up. The <b>web form</b> is recommended.</p>
<ul>
  <li><b>Web form:</b> staff send a private link by Discord DM. It opens a phone-friendly form with the same questions plus a schedule picture and
      <b>when they expect to graduate</b> (semester and year, like Spring 2029). Graduation shows as <b>Expected Graduation</b> on the registration and the player's profile.
      At the end, the recruit must tick the <b>Common Sense Agreement</b>: take care of the arena's gear, report anything broken, put things back the way they found them,
      follow the arena rules, and play fair. The registration records that they agreed and when.
      The link is for one person, works once, and expires after 7 days. Sending a newer link cancels the older one, and Nova warns you before re-sending.
      If the DM can't be delivered, you get the link to share another way.</li>
  <li><b>Discord form:</b> still works. The recruit fills in the forms in Discord, then has to DM the bot a photo of their class schedule within 3 minutes.</li>
</ul>
<p>Either way the registration lands in <b>LionByteGG → Varsity Registrations</b>, grouped into Personal, Contact, Academic, Gaming and Additional.
<b>Approve</b>, <b>Deny</b> or <b>Delete</b> each one, or <b>Remove All</b>.</p>
{warn("<b>Never restart the LionByteGG bot while Sync Roles is running.</b> Run <code>jobs</code> in the Master Terminal first.", "fa-ban")}
"""),

    page("email-notifications", "Emails, the Delivery Log & the Weekly Report", "fa-envelope-open-text", f"""
<h2>Emails, the Delivery Log &amp; the Weekly Report</h2>
{lead("Nova emails students and directors about incident reports, suspensions, bookings and the weekly report. "
      "Everything is set in <b>Settings → Nova → Email &amp; Notifications</b>.")}
{table(("Card", "What it controls"),
       ("<b>Email account</b>", "The Gmail account Nova sends from (set on the server, not in Nova), its status, and a box to send yourself a test"),
       ("<b>Delivery log</b>", "Every email Nova sent or failed to send. Check it first when someone says an email never arrived."),
       ("<b>Incident reports</b>", "<b>Email the student</b> named in a report (never includes the staff description); <b>Email the directors</b>; "
        "the <b>Director emails</b> list (up to 25); and whether to include the staff description"),
       ("<b>Weekly report</b>", "Every Monday at 8 AM, last week's numbers go to the director emails (below). Off by default."),
       ("<b>Bookings</b>", "Booking confirmations, cancellations, and event request decisions"),
       ("<b>Links &amp; footer</b>", "The contact email (pnwesports@purdue.edu), the Discord invite button, and an optional footer line"),
       ("<b>Preview the emails</b>", "The real email designs filled with made-up details"))}

<h3>The weekly report</h3>
<p>Last week's check-ins, busiest times, new and returning players, top stations, wellness checks, incidents, suspensions, play time and kiosk help
requests, in one email to the director list every Monday at 8 AM. Turn it on under <b>Weekly report</b>, and use <b>Preview the emails</b> to see it first.</p>

<h3>Other emails Nova sends</h3>
<ul>
  <li>Suspension and lifted-suspension notices, and the automatic wellness suspension email (students and directors).</li>
  <li>Emails staff send from a student's profile. See {link("arena-staff/emailing-students", "Emailing a Student")}.</li>
</ul>

<h3>Keeping emails out of spam</h3>
{warn("Purdue's Outlook silently drops some messages. Subjects like \"Urgent…\" combined with a link to Nova are the usual trigger. "
      "Nova's emails use plain subjects and no outside links for that reason. If you change email wording, keep it plain, and test with a real "
      "Purdue address.", "fa-filter")}
{tip("Every email asks people not to reply and to write to the contact email instead, so no replies go to the sending account.", "fa-reply")}
{related(("setup/setup-email", "Setting Up Email"), ("troubleshooting/email-troubleshooting", "When Emails Don't Arrive"),
         ("admins/director-notifications", "Director Notifications"))}
"""),

    page("demo-kiosk", "The Demo Kiosk", "fa-flask", f"""
<h2>The Demo Kiosk</h2>
{lead("A kiosk for admins to try new features before they reach the floor. Open it from <b>Launch → Demo Kiosk</b> in the Arena Staff sidebar (marked ADMIN).")}
<ul>
  <li>It opens in a new tab and works like the PC room kiosk, in a room called <b>Testing (PCs)</b>.</li>
  <li>Only admins can open it, and it's hidden from the kiosk picker for everyone else.</li>
  <li><b>Restart all PCs</b> and <b>Shut down all PCs</b> in Settings skip it.</li>
</ul>
<h3>Trying out the Pride Card scanner</h3>
<p>Pride Card check-in works on every kiosk, the Demo Kiosk included. Plug a scanner into the PC you open it on to try a new scanner
or a change before it reaches the floor. How it works: {link("arena-staff/pride-card", "Pride Card Check-In")}.</p>
{warn("It's a real kiosk connected to real data: check-ins on it are recorded like any other. Test with your own details, not a student's.", "fa-flask")}
"""),

    page("guide-media", "Pictures, Videos & Show Me in the Guide", "fa-photo-film", f"""
<h2>Pictures, Videos &amp; Show Me in the Guide</h2>
{lead("A short clip or a screenshot helps a new worker more than a paragraph. Admins add them to any guide page from the page itself; "
      "they never need a code change. <b>Show me</b> buttons are the other kind of help: they point at the real button in Nova.")}

<h3>What to record first</h3>
<p>These are the pages new workers get stuck on. One short clip each makes the biggest difference:</p>
{table(("Page", "Record this"),
       (link("arena-staff/wellness-checks", "Wellness Checks"), "Resolving a check: Completed, then Push back, then Unable to complete with a hold"),
       (link("arena-staff/pc-manager", "PC Manager"), "Unlocking a station, checking someone in to it, ending a session"),
       (link("arena-staff/manual-checkin", "Manual Check-In"), "Checking a visitor in from the Live Feed"),
       (link("arena-staff/kiosk-admin-panel", "The Kiosk Admin Panel"), "Opening the panel and unlocking a station (cut the passcode out: see the rules)"),
       (link("arena-staff/incident-reports", "Incident Reports"), "Filing a report from a student's profile"),
       (link("arena-staff/clock-in-out", "Clocking In &amp; Out"), "The clock button, start to finish"),
       (link("arena-staff/help-requests", "When a Kiosk Asks for Help"), "The alert on the Live Feed and pressing Dismiss"))}

<h3>The rules</h3>
<ul>
  <li><b>No real students.</b> The Live Feed, PC Manager and wellness lists show names, so record when the arena is closed, or
      use the {link("admins/demo-kiosk", "Demo Kiosk")} with your own details. Check-ins there are real records: delete the test record
      afterwards (profile → <b>More</b> → <b>Delete record</b>). If a real name shows up anywhere in a clip, record it again.</li>
  <li><b>Never show the kiosk staff passcode</b>, or anyone typing it. Start recording after the Admin Panel is open.</li>
  <li><b>One task per video, 10 to 40 seconds.</b> Long clips don't get watched.</li>
  <li><b>Keep the written steps on the page.</b> Search can't read a video, and steps are quicker to skim mid-shift.</li>
</ul>

<h3>Recording a clip</h3>
{steps("Open <b>Snipping Tool</b> (it comes with Windows) and switch it to <b>Record</b> (the video camera icon).",
       "Press <b>New</b> and drag a box around just the part of the screen you need. Smaller boxes make clearer clips.",
       "Press <b>Start</b>, do the task at a steady pace, then press the red <b>Stop</b> button.",
       "Save it (<kbd>Ctrl</kbd> <kbd>S</kbd>). It saves as an <b>MP4</b>, which is what the guide wants. Leave sound off.")}

<h3>Taking a screenshot</h3>
<p>Press <kbd>Windows</kbd> <kbd>Shift</kbd> <kbd>S</kbd>, drag a box, then click the notification that appears and save it as a <b>PNG</b>.
Crop to the part that matters: a screenshot of one button is easier to follow than a whole screen.</p>

<h3>Adding it to a page</h3>
{steps("Open the guide page and press <b>Add picture or video</b> at the top (admins only).",
       "Choose the file. Pictures: PNG, JPG, WebP or GIF up to 10 MB. Videos: MP4 or WebM up to 60 MB.",
       "Write a <b>caption</b> that says what it shows, for example <i>Resolving a wellness check</i>. Videos are shown as <b>Watch:</b> and the caption.",
       "Pick <b>Where it goes</b>: the top of the page, or under one of its headings.",
       "Set <b>Recorded on</b> (today by default) and press <b>Upload</b>.")}
<p>Videos only download when someone presses play, so a page with clips still opens quickly. Pictures open full size when clicked.
The browser checks a video can play before it's uploaded; if it can't, save it again as MP4.</p>
{tip("Pictures and videos sit beside the page text, not inside it. Editing the page, or an update to a built-in page, never removes them. "
     "If the heading a clip sits under is renamed, the clip moves to the top of the page until you pick a new spot.", "fa-layer-group")}

<h3>When a screen changes</h3>
<p>Every clip shows <b>Recorded</b> and a date, so an old one is easy to spot. Press <b>Replace file</b> under it to upload a new recording
for the same spot, <b>Edit</b> to change the caption, place or date, or <b>Remove</b> to delete it. Up to 12 per page.</p>

<h3>Show me buttons</h3>
<p>Some steps have a <b>Show me</b> button. It points at the real button in Nova: from the guide panel it closes the guide and highlights it
on the page; from the guide's own window (<b>New window</b>) it highlights it in the main Nova window, opening the right page first if needed.
They're built into the pages (in the code), for the clock button, the Live Feed's Check In, PC Manager's Needs attention and the
Wellness Checks list. If one says it couldn't find something, a Nova page has changed: tell Jay (Mage).</p>

<h3>Where the files are</h3>
<p>On the Nova server in <code>LionByteGG/data/guide_media</code>, under random names. They aren't in git, so include that folder
in any backup of the data folder. Only accounts that can open a page can load its pictures and videos.</p>
{related(("admins/demo-kiosk", "The Demo Kiosk"), ("getting-started/welcome", "Welcome to Nova"))}
"""),

    page("login-security", "Login Security & Protection", "fa-shield-halved", f"""
<h2>Login Security &amp; Protection</h2>
{lead("How Nova protects logins and settings, and what to do when someone is locked out.")}
<h3>Login lockouts</h3>
<ul>
  <li>After <b>7 wrong passwords</b> from the same device, sign-in pauses for <b>1 minute</b> (with a countdown).</li>
  <li>Each repeat lockout doubles the wait (2, 4, 8 minutes…) up to <b>15 minutes</b>. An hour without failures resets it.</li>
  <li>It's per device (the real visitor address, even through Cloudflare), so one person mistyping can't lock everyone out.</li>
</ul>
<p>Someone locked out? Have them wait out the countdown. Restarting Nova also clears lockouts.</p>
<h3>Other protections</h3>
<ul>
  <li><b>Settings are admins-only</b>, checked on the server, so a hidden button isn't the only thing stopping a change.</li>
  <li><b>Other websites can't act as you.</b> Nova only accepts changes from its own pages and its public address. If you reach Nova through a new
      address and saves fail with <b>Cross-site request blocked</b>, add that address to <code>NOVA_CORS_ORIGINS</code> in the server's <code>.env</code> file.</li>
  <li><b>Settings and terminal pages aren't cached</b> by the browser and can't be embedded in other sites.</li>
  <li>The <b>kiosk name check</b> pauses an email after 5 wrong names in 15 minutes.</li>
  <li>Every failed login, lockout, setting change and terminal command is logged.</li>
</ul>
<p class="ng-small">Nova uses its own accounts only. Signing in with Discord is no longer supported.</p>
"""),

    page("staff-log", "The Staff Log (Admin Audit Trail)", "fa-clipboard-list", f"""
<h2>The Staff Log</h2>
{lead("A record of everything staff do in Arena Staff: <b>who</b> did <b>what</b>, and <b>when</b>. Find it under <b>People → Staff Log</b> (marked ADMIN).")}
<p>It covers wellness checks, PC locks and unlocks, ended sessions, incident reports, student edits, ban and watch changes, emails to students,
kiosk help requests and who answered them, clock-ins and more. Rows are color-coded by category. Filter by action type, check the summary cards,
or go <b>Full Screen</b> for long reviews.</p>
{tip("The log is encrypted and append-only: no edits, no deletes. That's what makes it trustworthy.", "fa-lock")}
<p class="ng-small">Settings changes have their own record: Settings → History → Change History. Each kiosk also keeps its own admin log
(open it from the kiosk's Admin Panel).</p>
"""),

    page("director-notifications", "Director Notifications (the Bell)", "fa-bell", f"""
<h2>Director Notifications</h2>
{lead("Admins and the <b>Directors</b> group get a notification in the <i class='fas fa-bell'></i> bell whenever something needs a director. "
      "A card pops up under the bell with an <b>Open</b> button that goes straight to it.")}
<h3>What you're notified about</h3>
<ul>
  <li><b>Every new incident report</b>, with who filed it and who it's about. High-severity reports say <b>Urgent</b>.</li>
  <li><b>Wellness problems:</b> a refused check, a check nobody did in time (the station locked itself), and a hold that ran out and became a refusal.</li>
  <li><b>Automatic suspensions</b> after 3 wellness refusals (the student and the director list are emailed too).</li>
  <li><b>Suspensions</b> and lifted suspensions made by another admin.</li>
</ul>
<p>You never get a notification for something you did yourself, and student workers never see these.</p>
<h3>Your bell is yours</h3>
<ul>
  <li><b>Mark all as read</b> and <b>Clear all</b> only affect your own bell.</li>
  <li>Clicking a notification marks only that one as read.</li>
  <li><b>Test</b> sends a test notification only you can see.</li>
</ul>
{tip("Incident reports are also emailed to the director list in Settings → Nova → Email &amp; Notifications. The bell is the in-Nova copy.", "fa-envelope")}
"""),

    page("permissions", "Permissions & Roles", "fa-key", f"""
<h2>Permissions &amp; Roles</h2>
{lead("Every account belongs to a <b>permission group</b> (Users &amp; Groups). Page permissions (<code>page.*</code>) decide which pages appear; "
      "action permissions decide which buttons work.")}
<h3>The groups</h3>
{table(("Group", "Meant for"),
       ("<b>Student Workers</b>", "Arena Staff pages for running a shift: PC control (<code>arena.manage</code>), wellness checks, bookings, "
        "student profiles and notes, emailing students, reports and equipment. No settings, signage editing or booking settings."),
       ("<b>Student Worker RESTRICTED</b>", "A limited worker profile: Live Feed, logs, student profiles and notes, reports, equipment, kiosk unlock and the clock. No PC Manager or wellness checks."),
       ("<b>Supervisors</b>", "Everything a worker has, plus settings for the arena, signage and booking, moderation, tickets, shift oversight and guests"),
       ("<b>Moderators</b>", "Discord moderation: member actions, tickets, logs, VC management, reaction roles"),
       ("<b>MC Staff</b>", "BoilerCraft tickets and FAQ"),
       ("<b>Directors</b>", "Full operational access across every bot and feature"))}
<p class="ng-small">These are the starting groups. Admins can change any group's permissions, so check Users &amp; Groups for what a group has today.
On Dec 19, 2026, <code>arena.settings</code>, <code>arena.signage</code> and <code>arena.booking_settings</code> were taken off Student Workers:
they had come along by accident when <code>arena.manage</code> was split up in November.</p>

<h3>Who sees which folder of this guide</h3>
{table(("Folder", "Shows for"),
       ("Getting Started", "Everyone signed in"),
       ("Student Workers &amp; Arena Staff", "Anyone with an Arena Staff page (<code>page.arena_live</code>, <code>page.arena_sessions</code> and the like)"),
       ("Troubleshooting", "The arena team and admins. Workers see a note that fixes needing Settings are for admins."),
       ("Admins, Setup &amp; Configuration", "<code>page.settings</code> or <code>settings.manage</code>: Directors, Supervisors and admins"),
       ("What Each Bot Does", "The Discord-side teams (<code>section.lionbyte</code>, <code>section.boilercraft</code>, <code>section.lionbeats</code>, "
        "<code>section.lionshift</code>) and admins. Not student workers."),
       ("Folders you add marked <b>Admins only</b>", "Same as Admins"))}
<p>Admin accounts see everything. When a page links to one the reader can't open, the link shows as plain text and drops out of
<b>Related pages</b>, so nobody lands on a dead end.</p>

<h3>Arena permissions</h3>
{table(("Permission", "Allows"),
       ("<code>section.arena</code>", "Shows Arena Staff in the sidebar"),
       ("<code>page.arena_live</code>", "Live Feed (and answering kiosk help requests)"),
       ("<code>page.arena_sessions</code>", "PC Manager"),
       ("<code>arena.manage</code>", "Controlling PCs and kiosks: lock, unlock, restart, check in, end sessions, reload kiosks, bulk select, Lock idle"),
       ("<code>arena.unlock</code>", "Unlocking a locked kiosk remotely"),
       ("<code>page.arena_logs</code>", "Activity &amp; Logs"),
       ("<code>page.arena_students</code>", "Student profiles, visit history and notes"),
       ("<code>arena.notes</code>", "Adding and removing notes on students"),
       ("<code>arena.email_students</code>", "Emailing a student from their profile"),
       ("<code>arena.ban</code>", "Banning and watch-listing students"),
       ("<code>arena.students_manage</code>", "Editing a student's name or email, resetting a saved card, and deleting a student's record"),
       ("<code>page.arena_reports</code>", "Incident reports (your own by default)"),
       ("<code>arena.reports_all</code>", "Everyone's incident reports"),
       ("<code>arena.reports</code>", "Filing, resolving and deleting reports"),
       ("<code>page.arena_wellness</code>", "The Wellness Checks page"),
       ("<code>arena.wellness</code>", "Resolving and pushing back wellness checks"),
       ("<code>page.arena_bookings</code>", "The Bookings page"),
       ("<code>arena.bookings</code>", "Checking in, cancelling, extending and creating bookings"),
       ("<code>page.arena_inventory</code>", "The Equipment page"),
       ("<code>equipment.use</code> / <code>equipment.manage</code>", "Checking equipment out and in / adding items, reports and export"),
       ("<code>arena.webclock</code>", "The clock button and My Shift"),
       ("<code>page.arena_controls</code>", "Opening the Signage Editor (view only)"),
       ("<code>arena.signage</code>", "Editing and publishing the signage"),
       ("<code>arena.staff_log</code>", "The Staff Log, and pushing back a wellness check a second time"),
       ("<code>arena.settings</code> / <code>arena.booking_settings</code>", "Arena and booking settings (Settings itself is admins-only)"))}

<h3>Other systems</h3>
{table(("Area", "Permissions"),
       ("<b>LionByteGG</b>", "<code>page.dashboard</code>, <code>dashboard.bot_controls</code>, <code>page.analytics</code>, <code>page.members</code>, "
        "<code>members.moderate</code>, <code>members.communicate</code> (DMs and notes), <code>page.users</code>, <code>users.manage</code>, "
        "<code>page.varsity</code>, <code>varsity.manage</code>, <code>page.rosters</code>, <code>rosters.manage</code>, <code>rosters.admin</code> "
        "(bulk, sync, import/export, announce), <code>page.moderation</code>, <code>moderation.manage</code>, <code>page.logs</code>, "
        "<code>page.tickets</code>, <code>tickets.manage</code>, <code>tickets.admin</code> (delete closed, blacklist), <code>page.reaction_roles</code>, "
        "<code>reaction_roles.manage</code>, <code>page.vc_system</code>, <code>vc.manage</code>, <code>vc.generators</code>"),
       ("<b>LionShift</b>", "<code>section.lionshift</code>, <code>page.shift_dashboard</code>, <code>page.shift_schedules</code>, <code>schedules.manage</code>, "
        "<code>page.shift_offers</code>, <code>page.shift_trades</code>, <code>page.shift_timeoff</code>, <code>page.shift_logs</code>, "
        "<code>page.shift_workers</code> (also lets directors delete any handoff note), <code>page.shift_settings</code>"),
       ("<b>LionBeatsGG</b>", "<code>section.lionbeats</code>, <code>page.music_dashboard</code>, <code>page.music_features</code>, <code>music.controls</code>, <code>music.manage</code>"),
       ("<b>BoilerCraftGG</b>", "<code>section.boilercraft</code>, <code>page.boilercraft</code>, <code>boilercraft.tickets</code>, <code>boilercraft.admin</code>, "
        "<code>page.boilercraft_faq</code>, <code>boilercraft.faq_manage</code>"),
       ("<b>Admin</b>", "<code>admin.panel</code>, <code>admin.manage</code> (users, groups, password resets)"))}

<h3>About Settings</h3>
<p>The Settings page is <b>admins-only</b> whatever a group's permissions are. Keys like <code>arena.settings</code> or <code>settings.manage</code>
no longer let a non-admin change settings.</p>
{tip("<b>Start narrow.</b> It's easy to add a missing permission later and much harder to walk back access that was too broad.", "fa-seedling")}
"""),

    page("kiosk-settings-admin", "Where Did Arena Manager Go?", "fa-table-columns", f"""
<h2>Where Did Arena Manager Go?</h2>
{lead("<b>Arena Manager</b> is no longer in the Arena Staff sidebar. Everything it did now lives somewhere more natural, mostly in " +
      link("admins/settings-hub", "Settings") + ".")}
{table(("You want to…", "Go to"),
       ("See kiosk status, unlock, reload, add or remove kiosks", "Settings → Arena → Kiosks (and the Kiosks card on the Live Feed)"),
       ("Restart or shut down a kiosk PC, or set its power schedule", "Settings → Arena → Kiosks, or the kiosk's own Admin Panel"),
       ("Make, print again, rename, switch off or delete kiosk staff cards", "Settings → Arena → Kiosks → Staff cards (" + link("setup/setup-staff-cards", "how") + ")"),
       ("Lock idle PCs, unlock all, see lock counts", "Settings → Arena → PCs &amp; Play"),
       ("Manage the ban and watch list, see recent sign-in flags", "Settings → Arena → Sign-in Protection"),
       ("Reload the TVs or edit the signage", "Settings → Arena → Signage, Arena Staff → Signage Editor, Launch Signage"),
       ("Check GGLeap API usage", "Settings → Overview"),
       ("Change hours, kiosk text, disclaimers, wellness, booking", "Settings → Arena / Booking"))}
{tip("The old page still opens at <code>/arena/controls</code> for admins, but you shouldn't need it.", "fa-link")}
"""),

    page("ggleap-sync", "GGLeap Group Sync", "fa-users-gear", f"""
<h2>GGLeap Group Sync</h2>
{lead("<b>Team Manager → Sync Roles</b> can also move Varsity and JV players into a GGLeap group for after-hours access, using a switch in the same menu.")}
<ul>
  <li>Players are matched to their GGLeap account by roster email (both @purdue.edu and @pnw.edu are tried).</li>
  <li>An optional switch moves anyone no longer on the roster back to the Default group.</li>
  <li>GGLeap allows 20 requests a minute, shared with kiosk locking, so a full sync takes a few minutes. That's expected.</li>
  <li>Problems (not found, failed moves) show as <b>Issues</b> on the sync screen and in <b>Settings → Nova → GGLeap &amp; Integrations</b>, with Resolve and Dismiss.</li>
  <li>The group names (Esports group and Default group) are set in <b>Settings → Nova → GGLeap &amp; Integrations → GGLeap Group Sync</b> and must match real GGLeap groups exactly.</li>
</ul>
{warn("A sync runs <b>two separate jobs</b> in the background (Discord roles and GGLeap groups). Let both finish before pressing <b>Done</b>.", "fa-hourglass-half")}
"""),

    page("server-control", "Server Control & Security", "fa-server", f"""
<h2>Server Control</h2>
{lead("<b>Settings → LionByteGG → Server Control</b> can restart or fully stop the server that runs Nova and every bot.")}
<ul>
  <li><b>Restart the server</b> reboots the machine. It waits 15 seconds first, so the TVs and everyone on Nova get a warning. Everything goes offline until it's back, then the services start automatically.</li>
  <li><b>Stop everything</b> is destructive: Nova and every bot stop within seconds, and only a physical restart brings them back. You'll be asked to type STOP.</li>
</ul>
<h3>What everyone sees during a restart</h3>
<ul>
  <li><b>Open Nova pages</b> count down, then show <b>Be right back</b> with <b>DO NOT REFRESH THE PAGE</b>. When Nova is back (about 3 to 4 minutes) the
      page returns by itself with anything half typed still there. Refreshing early only loads an error page.</li>
  <li><b>The arena TVs</b> show the logo and <b>Be right back</b>, then carry on with their slides.</li>
  <li>After a crash or power cut there's no countdown: the screens come up within about 30 seconds.</li>
</ul>
{tip("Need to restart just one bot? Use the Master Terminal: <code>restart shift</code>, <code>restart music</code>, <code>restart bot</code>, or the restart button next to the service. "
     "For a reboot with a countdown you can cancel, use <code>reboot</code>.", "fa-terminal")}
{warn("Restarting Nova during open hours briefly disconnects every staff page, kiosk and TV. Do it when the arena is quiet or closed, and only once.", "fa-clock")}
{warn("GGLeap API keys are managed in <b>Settings → Nova → GGLeap &amp; Integrations</b>. Never put keys or passwords in source files; they live in the server's <code>.env</code> file.", "fa-key")}
"""),

    page("rosters-behind-scenes", "Rosters & Varsity — Behind the Scenes", "fa-sitemap", f"""
<h2>Rosters &amp; Varsity: Behind the Scenes</h2>
<h3>The multi-team model</h3>
<p>A player isn't locked to one team. Each player has a list of teams, so a coach or a multi-game player can belong to several. Coaches stay
coaches everywhere; everyone else's Varsity or JV type is set per team.</p>
<h3>How role mapping works</h3>
<ul>
  <li>Everyone on any roster gets the general <b>Esports team</b> role.</li>
  <li>Varsity players also get that game's <b>Varsity</b> role; JV players that game's <b>JV</b> role.</li>
  <li>Captains also get the <b>Captain</b> role. Coaches get the <b>Coach</b> role (never a game-specific one).</li>
</ul>
<p>The mapping is set in <b>Settings → LionByteGG → Games &amp; Team Roles</b>. See {link("setup/setup-role-mapping", "Setting Up Role Mapping")}.</p>
{warn("<b>Never stop or restart the LionByteGG bot while a role sync is running.</b> It leaves players half-updated and the job stuck. Run <code>jobs</code> "
      "in the Master Terminal first; it tells you when it's safe.", "fa-ban")}
<h3>Registration gotchas</h3>
<ul>
  <li><b>Discord form:</b> after the forms, recruits must DM the bot a photo of their class schedule <b>within 3 minutes</b>, or the registration never completes
      (with no error). If someone says they finished but nothing's pending, send them the web form instead.</li>
  <li><b>Web form:</b> one link per person. Sending a new one cancels the old one, and links expire after 7 days.</li>
</ul>
<p class="ng-small">The registration questions are built into the bot's code; changing them needs a code change and a bot restart.</p>
"""),

    page("kiosk-architecture-deep-dive", "Kiosk System Architecture (Deep Dive)", "fa-diagram-project", f"""
<h2>Kiosk System Architecture</h2>
{lead("For admins and developers who need to understand <i>why</i> the arena systems behave the way they do.")}
<h3>One shared GGLeap cache: never add a second polling loop</h3>
<p>Two independent polling loops once blew through GGLeap's ~10,000-call daily limit. Now there's <b>one shared cache</b> that everything reads
(kiosks, PC locks, signage, PC Manager). It refreshes about every 15 seconds while open and every 2 minutes while closed, and serves the last good
result if GGLeap is slow. The <b>GGLeap API usage</b> meter and the <code>ggleap_paused</code> switch exist to catch runaway use.</p>
<h3>What else calls GGLeap</h3>
{table(("Caller", "How often"),
       ("The shared PC cache", "Every 15 seconds open, 2 minutes closed"),
       ("Kiosk check-ins and staff actions", "Once per unlock, lock or restart, paced"),
       ("GGLeap Group Sync", "Only when someone runs it; 20 per minute"),
       ("Most Popular Games board", "Once a day (from 7 AM, at most 3 tries). The TVs read Nova's saved copy and pictures."))}
<p>The TV leaderboards for visits and sessions come from Nova's own check-in records, not GGLeap.</p>
<h3>Kiosk PC picks are holds, not GGLeap bookings</h3>
<p>Picking a PC at the kiosk sets a short <b>hold</b> (10 minutes by default) so nobody else takes it. Nothing is booked in GGLeap. Online
<b>bookings</b> are Nova's own system ({link("arena-staff/bookings", "Bookings")}) and protect the station near its start time.</p>
<h3>Screen-lock rules</h3>
<p>A PC a person unlocked is <b>never re-locked automatically</b> until it reboots, so the automation never fights a worker. A PC unlocked by a
kiosk check-in is re-locked only as a genuine no-show after its hold expires. Locking a full room takes 1.5 to 2 minutes because every call
respects the shared rate limit.</p>
<h3>Sign-in guard: tested-safe defaults</h3>
<p>Stricter limits once blocked real repeat visitors. Safe defaults: cooldown <b>0</b>, max per day <b>0</b>, max stations <b>1</b>, name check
<b>on</b>. Tighten deliberately and test a real repeat check-in right after.</p>
<h3>Kiosk behavior</h3>
<ul>
  <li>Kiosk pages only open through their launcher's secret (otherwise "This Kiosk Isn't Started").</li>
  <li>A 30-second inactivity reset runs on every screen except the start screen, paused while a disclaimer is open.</li>
  <li>The "Book a visit" QR code points at the fixed public booking address, so it never expires.</li>
  <li>Kiosk PCs follow their power schedule (8:00 PM now) and come back as kiosks when turned on, because the launcher is in Windows startup.</li>
  <li>Help requests are one per kiosk and expire after 30 minutes unanswered.</li>
</ul>
<h3>Wellness timing</h3>
<p>The wellness clock is based on when a player logged in, and Nova keeps it across restarts. Never edit it by hand: doing so resets players'
timers or triggers false checks.</p>
"""),

    page("ops-start-stop-recovery", "Starting, Stopping & Recovery", "fa-plug-circle-bolt", f"""
<h2>Starting, Stopping &amp; Recovery</h2>
{lead("<code>LionByteGG\\Start LionServices.bat</code> starts every bot, Lavalink and Nova in the right order with one double-click. "
      "It refuses to start a second copy if Nova is already running.")}
<p>Each service runs under an <b>auto-restart supervisor</b>: if a bot crashes, it comes back by itself. Stopping a service on purpose (from its
stop script) doesn't trigger a restart.</p>
<h3>The easy way: the Master Terminal</h3>
<ul>
  <li><code>status</code> shows what's running; <code>fix</code> restarts anything crashed and repairs common problems.</li>
  <li><code>restart &lt;service&gt;</code>: <code>bot</code>, <code>shift</code>, <code>minecraft</code>, <code>music</code>, <code>lavalink</code>, <code>nova</code> or <code>all</code>.</li>
  <li><code>reboot</code> / <code>shutdown</code> with a countdown you can cancel.</li>
</ul>
<h3>Individual scripts</h3>
{table(("Service", "Start / stop"),
       ("LionByteGG", "<code>LionByteGG\\start_bot.bat</code> / <code>stop_bot.bat</code>"),
       ("LionShiftGG", "<code>LionShiftGG\\start_bot.bat</code> / <code>stop_bot.bat</code>"),
       ("BoilerCraftGG", "<code>BoilerCraftGG\\start.bat</code> / <code>stop_bot.bat</code>"),
       ("LionBeatsGG + Lavalink", "<code>LionBeatsGG\\start-all.bat</code> / <code>stop-all.bat</code>"),
       ("Nova", "<code>cd LionByteGG\\web</code> then <code>python run.py --production</code> / <code>stop_website.bat</code>"))}
<h3>The recovery ladder, in order</h3>
<ol>
  <li>Master Terminal → <code>status</code>, then <code>fix</code> or restart just the broken service.</li>
  <li>Re-run <code>Start LionServices.bat</code> (safe even if things are running).</li>
  <li>Restart the server machine. Make sure it reconnects on <b>wired Ethernet</b>, not Wi-Fi (the fixed IP only applies to Ethernet).</li>
  <li>Still broken: a full cold shutdown and boot, re-run <code>set_static_ip.bat</code> as Administrator, check for port conflicts and cabling. As a last resort, power-cycle the router or switch.</li>
</ol>
{warn("Nova doesn't pick up code changes while running. After an update, restart it (when the arena is quiet), then hard-refresh your browser "
      "(<kbd>Ctrl</kbd> <kbd>F5</kbd>) and press <b>Reload All</b> for the TVs. Bots need a restart too after their code changes. Updates from GitHub install themselves at every suite start: " + link("admins/suite-updates-lionguard", "Updates &amp; LionGuardGG") + ".", "fa-rotate")}
"""),

    page("suite-updates-lionguard", "Updates from GitHub & LionGuardGG (Student Data Protection)", "fa-shield-heart", f"""
<h2>Updates from GitHub &amp; LionGuardGG</h2>
{lead("Every time the whole suite starts, the <b>LionByteGG Suite Update Manager</b> checks GitHub for a new version and installs it. "
      "<b>LionGuardGG</b> stands guard the whole time: student data is never part of an update, is never sent to GitHub, and is "
      "backed up before anything changes.")}

<h3>When it runs</h3>
<ul>
  <li>Whenever <code>Start LionServices.bat</code> runs: when the server boots, after <b>Restart Server</b> in Nova, or when someone starts it by hand.</li>
  <li>It does <b>not</b> run when one bot crashes and its supervisor brings it back. Only a full suite start checks for updates.</li>
  <li>It shows in its own window, <b>LionByteGG Suite Update Manager</b>, after the intro. Every time, even when nothing's new, it runs its
      final checks, then counts down 5 seconds and starts the suite. Press any key in the window to skip the countdown.
      After a reboot it keeps trying GitHub for up to about 2 minutes while the network comes up.</li>
</ul>

<h3>What it does, step by step</h3>
{steps("<b>LionGuardGG data check.</b> Checks the student data is all there (file sizes and record counts only, never the contents) "
       "and turns on the commit / push guard.",
       "<b>Connecting to GitHub.</b> Downloads the latest <b>main</b>. It only ever reads from GitHub: it never uploads anything.",
       "<b>What's new.</b> Lists each change, the version (for example <b>v27.3.1 â†’ v27.3.2</b>), the parts updated "
       "(Nova, Kiosks, a bot, the launcher) and the new CHANGELOG lines.",
       "<b>LionGuardGG approval.</b> The update is refused if it would add, change or delete any private file (student data, "
       "databases, <code>.env</code> keys) or weaken the privacy rules in <code>.gitignore</code>.",
       "<b>Backing up student data.</b> A fresh backup, made before anything changes. If the backup fails, the update waits.",
       "<b>Downloading the update.</b> Applied only if it fits cleanly on top of this server's version.",
       "<b>Installing new requirements</b> (only if they changed) and <b>Checking the new code</b>: every changed Python and JSON file "
       "is tested. If anything is wrong the update is <b>undone by itself</b>.",
       "<b>Final checks.</b> Every Python and settings file in the suite, the newest backup (it must open), the student data again, "
       "the git copy and the free disk space.",
       "<b>Starting the suite</b> as normal. In the background it then watches Nova start. If Nova doesn't come up healthy "
       "within 5 minutes, the update is undone and Nova restarts on the old version.")}
{tip("Directors get a bell notification for every update that's applied, blocked or undone. It names the new version, or, if the "
     "version number didn't change, the update itself, like <b>LionByteGG updated to v27.3.1 (b51537f): Fix kiosk</b>.", "fa-bell")}

<h3>When it doesn't update (and that's fine)</h3>
{table(("It says", "Why", "What to do"),
       ("<b>Up to date</b>", "Nothing new on GitHub.", "Nothing."),
       ("<b>Couldn't reach GitHub</b>", "No internet yet, or GitHub is down.", "Nothing: the suite starts on the version it has. It checks again next start."),
       ("<b>Blocked: this update would touch private data</b>", "Someone's change tried to put data or keys in git, or remove a privacy rule.",
        "Fix the change on GitHub (remove the file or rule change), then restart the suite."),
       ("<b>Updates come from 'main': skipped</b>", "The server is on a test branch.", "Switch the server back to <b>main</b>."))}

<h3>GitHub always wins (and nothing is lost)</h3>
<p>GitHub's <b>main</b> is the real copy of the suite. If something was changed directly on the server, the update still goes in, and the
server's own change is saved first, never thrown away:</p>
<ul>
  <li><b>An edited file the update also changes</b>: copied to <code>C:\\LionByteGG\\backups\\update_manager\\saved_server_changes</code>, then replaced with GitHub's version.</li>
  <li><b>A commit made only on the server</b>: kept on a git branch named <code>server-saved/&lt;date&gt;</code>.</li>
  <li>If the update is then undone (broken code, or Nova doesn't start), the server's edits are put back.</li>
</ul>
{tip("Directors get a bell notification saying exactly what was saved and where. To keep a server change for good, copy it into the "
     "laptop's copy and push it to GitHub.", "fa-floppy-disk")}

<h3>LionGuardGG: what it protects</h3>
<ul>
  <li><b>Student and staff data</b>: check-ins, profiles, notes, incident reports, rosters, Pride Card links, shift records, staff cards.</li>
  <li><b>Keys and passwords</b>: every <code>.env</code> file, the student-ID pepper and the encryption keys.</li>
</ul>
<p>These live only on this server. Git is told never to include them, and LionGuardGG checks every update, commit and push as well.</p>
{table(("Guard", "What it does"),
       ("<b>Update guard</b>", "Refuses any update that would touch private files or weaken the privacy rules."),
       ("<b>Commit &amp; push guard</b>", "Stops a commit or push that holds a data file, a key or token, a staff card number, or a real-looking "
        "school email or student ID. Made-up examples like <code>you@purdue.edu</code> are fine."),
       ("<b>Data watcher</b>", "Every 15 minutes, checks no protected file has vanished, been emptied, or lost a big share of its records. "
        "Deletes done through Nova (deleting a student, the automatic clean-ups, Clear all) are expected and never raise an alert. "
        "Anything else alerts Directors in the bell."),
       ("<b>Backups</b>", "Before every update, and once a day around 4 AM. Kept on this server only, in <code>C:\\LionByteGG\\backups</code>, "
        "never uploaded. Each one is checked after it's made. Only the newest 8 are kept (3 GB at most), and a backup is skipped if the disk is low, "
        "so they can't fill the drive. TV media isn't included."))}
{warn("LionGuardGG can't stop a mistake in new code that damages data while it runs. That's what the backups are for: the newest "
      "one is never more than a day old, and there's always one from just before each update.", "fa-life-ring")}

<h3>Putting a backup back</h3>
{steps("In Nova, use <b>Stop Server</b> (or close every LionByteGG window). LionGuardGG won't restore while Nova is running.",
       "On the server, open a terminal in <code>C:\\LionByteGG\\LionByteGG\\suite</code>.",
       "Run <code>python lionguard.py --status</code> to see the backups, newest first.",
       "Run <code>python lionguard.py --restore NAME.zip</code> and type <b>RESTORE</b> to confirm.",
       "Start the suite again with <code>Start LionServices.bat</code>.")}
{tip("A restore first backs up the data as it is now, so a restore can be undone too. It never overwrites an existing "
     "<code>.env</code> or key file; it only puts one back if it's missing.", "fa-rotate-left")}

<h3>Sending an update from another computer</h3>
{steps("Clone the repository and make the change there. Student data isn't in the repository, so the copy has none.",
       "Once, in the copy, run <code>python LionByteGG/suite/lionguard.py --install-hooks</code> to turn on the commit / push guard there too.",
       "Commit and push to <b>main</b>.",
       "Restart the suite on the server (when the arena is quiet). The Update Manager picks it up.")}

<h3>Switches</h3>
<ul>
  <li><code>LionByteGG\\suite\\suite_config.json</code>: <code>"enabled": false</code> under <code>updates</code> stops automatic updates.
      The <code>lionguard</code> part sets how many backups to keep and the size limit.</li>
  <li><code>python update_manager.py --check-only</code> shows if there's an update without changing anything.</li>
  <li>The logs are in <code>C:\\LionByteGG\\backups\\update_manager</code> and <code>C:\\LionByteGG\\backups\\lionguard</code>. They hold file names and counts only.</li>
</ul>

{related(("admins/ops-start-stop-recovery", "Starting, Stopping &amp; Recovery"), ("admins/director-notifications", "Director Notifications (the Bell)"),
         ("admins/server-control", "Server Control &amp; Security"))}
"""),
]
