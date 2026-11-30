from ._h import steps, tip, warn, fix, link, legend, page

PAGES = [
    page("admin-overview", "Nova Overview for Admins", "fa-crown", f"""
<h2>Nova Overview for Admins</h2>
<p>Nova is the shared control panel for every LionByte system: the Discord bots, rosters and Varsity, staff shifts,
and the arena's kiosks, PCs, bookings and signage.</p>
<h3>What only admins can do</h3>
<ul>
  <li><b>Settings</b>: every setting for Nova, the arena, booking and all the bots, in one place. {link("admins/settings-hub", "The Settings Page")}</li>
  <li><b>Master Terminal</b>: the live server console with 60+ commands. {link("admins/master-console", "The Master Terminal")}</li>
  <li><b>Users &amp; Groups</b>: accounts, permission groups and linking student workers. {link("setup/add-staff-account", "Adding a New Staff Account")}</li>
  <li><b>LionShift</b>: schedules, the student worker team (setup, shifts, tasks, wellness checks) and requests. {link("admins/student-workers-admin", "The LionShift Page")}</li>
  <li>The <b>Staff Log</b> audit trail and the <b>Change History</b> of every setting.</li>
</ul>
{tip("This Admins folder only appears for accounts with settings- or arena-management permissions. Student workers don't see it.", "fa-eye-slash")}
<h3>Admin accounts</h3>
<p>An <b>admin</b> account (the Admin box in Users &amp; Groups, or the legacy security-code login) has full access to
everything. Everyone else gets exactly what their permission group allows. Keep admin accounts to the few people
who truly need them.</p>
"""),

    page("settings-hub", "The Settings Page", "fa-sliders", f"""
<h2>The Settings Page</h2>
<p><b>Settings</b> holds every setting for Nova, the arena, booking and every bot on one page, so you never have to
hunt across tabs. It's <b>admins-only</b>; other accounts can't open it or save settings, and that's enforced on the server.</p>
<p><b>Open it from:</b> the LionByteGG sidebar (<b>Settings</b>), Arena Staff (<b>Arena &amp; Booking Settings</b>),
any bot's <b>Bot Settings</b> link, Administration (<b>All Settings</b>), or Ctrl+K. The sidebar stays on whichever
system you came from (Arena Staff, LionShift…), so you don't get bounced to LionByteGG.</p>
<h3>Finding your way: the service list</h3>
<p>The left side lists every service: <b>Overview, Nova, Arena, Booking, LionByteGG, LionBeats, LionShift, BoilerCraft</b> and
<b>History</b>. Each has its own color, a page count and, for the bots, a green or red dot showing if it's online.
Click a service and it opens to show only its pages; the others fold away. Each service remembers the last page you
used in it. An <b>orange dot</b> on a service means it has unsaved changes. On phones, the services become a row of
swipeable pills with a page picker underneath.</p>
<h3>What's inside</h3>
{legend(("<b>Start</b>", "Overview: quick switches &amp; live status"),
        ("<b>Nova</b>", "Master Terminal, GGLeap &amp; integrations, users"),
        ("<b>Arena</b>", "General, hours, kiosks, announcement, disclaimers, PCs, wellness, sign-in protection, signage"),
        ("<b>Booking</b>", "Booking site, times &amp; limits, stations &amp; blackout dates"),
        ("<b>LionByteGG</b>", "Bot status, Discord hours, games &amp; team roles, alerts, server control"),
        ("<b>LionBeats · LionShift · BoilerCraft</b>", "Each bot's settings (+ Worker Accounts under LionShift)"),
        ("<b>History</b>", "Change History of every setting (also the button at the top)"))}
<h3>The Overview</h3>
<p>Settings opens on <b>Overview</b>: on/off switches for the things you change most (arena open, online booking,
kiosk announcement, PC locks, sign-in guards, name check, team check-in, wellness timers), plus live status of every bot,
the kiosks and today's GGLeap API use, shortcuts, and recent changes. <b>Overview switches save instantly</b>, and closing
the arena asks first.</p>
<h3>Working with settings</h3>
<ul>
  <li><b>Search</b>: press <code>/</code> and type, e.g. "cooldown" or "DJ role". It jumps straight to the setting and highlights it.</li>
  <li><b>(i) info buttons</b>: every setting and card explains what it does, its default, allowed values and <b>when it takes effect</b>.</li>
  <li><b>Unsaved changes</b>: changed settings get an <b>UNSAVED</b> tag, the page and its service get a dot, and a bar at the bottom shows <b>Discard</b> and <b>Save changes</b> (or press Ctrl+S). Each page saves on its own. You'll be warned before leaving with unsaved changes.</li>
  <li><b>CUSTOM + reset</b>: settings changed from their default show <b>CUSTOM</b> and a <i class="fas fa-rotate-left"></i> button to reset them.</li>
  <li><b>"Changed by Sam · 2h ago"</b> under a setting shows who last changed it, and each page has a <b>Recent changes</b> list.</li>
</ul>
<h3>Live tools</h3>
<ul>
  <li><b>Kiosks</b>: live Online/Offline/Locked status, Unlock and Reload per kiosk or for all of them, add and remove kiosks.</li>
  <li><b>PCs &amp; Play</b>: live lock counts, Lock idle PCs now, Unlock all, GGLeap API usage.</li>
  <li><b>Sign-in Protection</b>: the full ban/watch list and recent sign-in flags, with one-click Ban or Watch.</li>
  <li><b>Signage</b>: Reload all TVs, plus the visual Signage Editor.</li>
</ul>
<h3>Built to be safe</h3>
<ul>
  <li><b>Two people editing at once?</b> If someone saved the same setting while you were editing, you'll see <b>"Someone else changed this too"</b> and choose <b>Use their version</b> or <b>Save mine anyway</b>. Nothing gets silently overwritten.</li>
  <li><b>Adjusted values:</b> if the server corrects a value (e.g. one outside the allowed range), you're told what it was set to.</li>
  <li><b>Login expired?</b> You get a clear message, and your unsaved edits stay on screen.</li>
  <li><b>Change History</b> records every settings change from Settings, other pages or the terminal: who, when, and the old and new values. Export it as CSV. Passwords and keys are shown as "(hidden)".</li>
</ul>
"""),

    page("master-console", "The Master Terminal", "fa-terminal", f"""
<h2>The Master Terminal</h2>
<p>A live console for the whole LionByteGG server. Open it from <b>Settings → Nova → Master Terminal</b>, or press
<code>Ctrl</code> + <code>`</code> anywhere in Nova to open it full screen (admins only).</p>
<h3>What you see</h3>
<ul>
  <li><b>Live output</b> from the LionByteGG bot and Nova (switch tabs, view <b>Combined</b>, or just your <b>Commands</b>). Errors are red, warnings amber.</li>
  <li><b>Services</b>: every bot, Lavalink and Nova with CPU graph, memory and uptime, plus restart/start buttons. You get a pop-up when a service goes down or comes back.</li>
  <li><b>Server</b>: CPU, memory and disk, plus <b>Signals</b> (bot heartbeat, Discord latency, GGLeap budget, kiosks, sessions).</li>
  <li><b>Quick actions</b>: Quick Fix, health check, errors, today's stats, network test, kiosks, who's on, backup, reload TVs.</li>
</ul>
<h3>Commands</h3>
<p>Type <b>help</b> for the full clickable list. Highlights:</p>
{legend(("<code>status</code> · <code>health</code>", "Services &amp; full health check"),
        ("<code>stats</code>", "Today's check-ins, sessions, bookings, incidents"),
        ("<code>errors</code> · <code>grep &lt;text&gt;</code>", "Find problems in the logs"),
        ("<code>who &lt;name|email&gt;</code>", "Look up an arena visitor"),
        ("<code>pc &lt;name&gt;</code> · <code>sessions</code>", "Who's on which PC"),
        ("<code>kiosks</code> · <code>bookings</code> · <code>flags</code>", "Arena status"),
        ("<code>incidents</code> · <code>wellness</code>", "Open reports / checks"),
        ("<code>activity</code> · <code>changes</code>", "Who did what / settings history"),
        ("<code>arena open|close</code>", "Flip the master switch (asks first)"),
        ("<code>announce &lt;text&gt;|off</code>", "Set the kiosk banner"),
        ("<code>kiosk reload|unlock &lt;id|all&gt;</code>", "Control kiosks"),
        ("<code>signage reload</code>", "Reload every TV"),
        ("<code>fix</code>", "Quick Fix: restart crashed services, repair"),
        ("<code>restart &lt;service&gt;</code>", "Restart one bot (asks first)"),
        ("<code>backup</code> · <code>backups</code>", "Back up / list databases"),
        ("<code>reboot</code> · <code>shutdown</code> · <code>cancel</code>", "Server power (countdown, cancellable)"))}
<h3>Power features</h3>
<ul>
  <li><b>Chain</b> commands: <code>status &amp;&amp; kiosks</code> (stops on error) or <code>a ; b</code> (always continues).</li>
  <li><b>Aliases</b>: <code>alias morning=status &amp;&amp; kiosks &amp;&amp; stats</code>, then just type <code>morning</code>.</li>
  <li><b>Watch</b>: <code>watch 5 status</code> re-runs a read-only command every 5 seconds. Esc or <code>unwatch</code> stops it.</li>
  <li><b>History</b>: ↑/↓, <code>!!</code> repeats the last command, <code>!3</code> runs #3, <code>history clear</code> wipes it.</li>
  <li><b>Pins</b>: the 📌 on any result turns that command into a one-click button.</li>
  <li><b>Tools</b>: filter by all/warn/err, pause the stream, toggle timestamps or wrapping, text size (Ctrl +/−), export to a .txt file.</li>
</ul>
{warn("Restarts, reboots and shutdowns always ask for confirmation, and a reboot or shutdown can be cancelled during its countdown with <code>cancel</code>. Every command is recorded in the activity log, and commands that change settings appear in Change History.", "fa-shield-halved")}
{tip("For privacy, look-ups like <code>who</code> and <code>grep</code> are never saved in the browser's command history.", "fa-user-secret")}
"""),

    page("student-workers-admin", "The LionShift Page (Directors)", "fa-calendar-check", f"""
<h2>The LionShift Page</h2>
<p><b>LionShift</b> in the sidebar is where directors run the student worker team. Everything is one page with six sections,
in the sidebar and as tabs across the top:</p>
{legend(("<b>Overview</b>", "Today at a glance: who's on shift, today's shifts, what needs attention"),
        ("<b>Schedule</b>", "The calendar and all schedules (build, publish, announce)"),
        ("<b>Workers</b>", "Your team: setup, shifts, tasks, wellness checks, hours, availability"),
        ("<b>Tasks</b>", "Role checklists and tasks assigned to one worker"),
        ("<b>Requests</b>", "Shift offers, trades and time off waiting on you"),
        ("<b>Logs</b>", "Every clock-in and clock-out"), cols=1)}
<p>The header shows <b>On shift now</b>, <b>Workers</b>, <b>Schedules</b> and <b>Open requests</b>; click any of them to jump there.
Bot settings (reminders, late alerts, trading, clock-in rules) are in <b>Settings → LionShift</b>.</p>

<h3>Overview</h3>
<ul>
  <li><b>On shift now:</b> everyone clocked in, how long they've been on and their task progress. Click someone to open their details.</li>
  <li><b>Today's shifts:</b> each shift on a published schedule with a live status: <b>On shift</b>, <b>Starts in…</b>, <b>Late</b>, <b>Up for grabs</b>, <b>Covered</b>, <b>Done</b> or <b>No clock-in</b>.</li>
  <li><b>Next 7 days:</b> how many shifts each day and who's working. Click a day to open it on the calendar.</li>
  <li><b>Needs attention:</b> late workers, trade and time-off requests, shifts up for grabs, workers who still need a Nova account, and unpublished drafts. Click any item to go straight to it. "All caught up" means nothing is waiting.</li>
  <li><b>Recent activity:</b> clock-ins, clock-outs and finished tasks as they happen.</li>
</ul>

<h3>Schedule</h3>
<p>Switch between <b>Calendar</b> (month view, click a day to see or add shifts) and <b>All schedules</b> (build a schedule
by dragging on the week grid, then <b>Save as Draft</b> or <b>Publish &amp; Announce</b>). Only published schedules count for clock-in.</p>

<h3>Workers</h3>
<p>Three views: <b>Team</b>, <b>Hours</b> and <b>Availability</b>. <b>Team</b> is the main one:</p>
<ul>
  <li>Summary cards (workers, ready, on shift, tasks done today, wellness checks today), plus <b>Refresh</b>, <b>DM workers</b> and <b>Add a worker</b>.</li>
  <li>The <b>Adding a student worker</b> guide, which opens by itself whenever someone still needs setting up.</li>
  <li>The worker list (filter All / On shift / Needs setup, or search) with each worker's status and last 30 days: hours, shifts, task completion % and wellness checks.</li>
  <li><b>Tasks being done</b>: a live feed of tasks as workers check them off.</li>
</ul>
<h4>Adding a new student worker</h4>
{steps("<b>Give them the Student Worker role in Discord.</b> Right-click their name → <b>Roles</b> → tick <b>Student Worker</b>. Wait about a minute, then press <b>Refresh</b>. They appear under <b>Needs setup</b>.",
       "<b>Link a Nova account.</b> Press <b>Set up</b> on their row and pick their existing Nova account (a <b>★ suggested</b> match is chosen when Nova finds one), or press <b>Create new account</b>. Nova makes a Student Workers account, links it, and shows the username and a <b>temporary password once</b>. Give it to them in person.",
       "<b>They're good to go.</b> They log in, open <b>Arena Staff → " + link("arena-staff/my-shift", "My Shift") + "</b>, clock in and check off their tasks.")}
<h4>A worker's details</h4>
<p>Click any worker to open their panel:</p>
<ul>
  <li><b>Shifts</b>: every shift with clock-in and clock-out times and length. Open one to see each task, when it was done, and any that were <b>missed</b> (red). "via Discord" means they clocked in with the Discord bot.</li>
  <li><b>Assigned tasks</b>: give this worker a one-off task, or remove an open one with ✕.</li>
  <li><b>Wellness checks</b>: completed, put on hold, pushed back and refused for the last 90 days, plus their recent checks.</li>
  <li><b>Account</b>: their Discord profile and linked Nova account, with <b>Change</b> and <b>Unlink</b> (admins).</li>
  <li><b>Activity</b>: their recent Staff Log actions (only for people who can see the Staff Log).</li>
</ul>

<h3>Tasks</h3>
<p>All tasks live in one place, with two views:</p>
<ul>
  <li><b>Role checklists</b>: the tasks every Opener, Mid-Shift and Closer gets each shift, per room. Choose whether a task shows at the <b>start</b> of the shift or <b>before clock-out</b>, mark critical ones as required, then <b>Save All Changes</b>. Workers see them on My Shift (and in Discord).</li>
  <li><b>Assigned to workers</b>: one-off jobs for one person, e.g. "Restock the water fridge". Pick the worker, type the task, optionally choose a date, and press <b>Assign task</b>. It shows at the top of their My Shift list (right away if they're on shift). You'll see every open task grouped by worker, and what was recently completed. Unfinished ones carry over to their next shift.</li>
</ul>
<p>When a worker clocks in, Nova saves a copy of their tasks for that shift, so editing a role checklist later never changes an old shift's record.</p>
{warn("Nova blocks clock-out until every task is done, but <b>clocking out with the Discord bot can't be blocked</b> because it's a separate system. Those shifts are still tracked, and any unfinished tasks show as missed.", "fa-triangle-exclamation")}

<h3>Requests and Logs</h3>
<ul>
  <li><b>Requests</b> has <b>Offers</b> (shifts up for grabs), <b>Trades</b> (approve or decline) and <b>Time Off</b> (approve or decline). The Requests tab shows how many are waiting.</li>
  <li><b>Logs</b> lists every clock-in and clock-out from Discord and Nova. Search by worker and filter by action or shift type.</li>
</ul>
{tip("Old links still work: <code>/lionshift/student-workers</code> opens Workers, and <code>/lionshift/tasks#assigned</code> opens Assigned to workers.", "fa-link")}
"""),

    page("worker-accounts", "Worker Accounts & Clock-In (Admin)", "fa-id-badge", f"""
<h2>Worker Accounts &amp; Clock-In</h2>
<p>Linking a student worker's <b>Nova account</b> to their <b>LionShift worker profile</b> (their Discord account with
the Student Worker role) is what makes Nova's clock button know who they are and follow their real schedule.</p>
<p>Full setup steps: {link("setup/setup-clock-in", "Setting Up Nova Clock-In for Student Workers")}. Day-to-day help for workers:
{link("arena-staff/clock-in-out", "Clocking In &amp; Out")}.</p>
<h3>Where to manage links</h3>
<ul>
  <li><b>LionShift → Workers</b> (easiest): a step-by-step setup guide, <b>Set up</b> on anyone who needs it, and <b>Change</b> / <b>Unlink</b> in each worker's Account tab. {link("admins/student-workers-admin", "The LionShift Page")}</li>
  <li><b>Settings → LionShift → Worker Accounts</b>: every LionShift worker with their link status, today's shift and whether they're clocked in.
      <b>Suggested</b> matches are found by name (<b>Link all suggested</b>), and you can <b>Link</b>, <b>Change</b> or <b>Unlink</b> any worker.
      <b>Create account</b> makes a Student Workers Nova account for a worker and shows a temporary password once.</li>
  <li><b>Admin → Users &amp; Groups → Create/Edit User</b>: the <b>LionShift worker (Discord)</b> picker suggests the worker as you type their name.</li>
</ul>
<h3>The rules Nova enforces</h3>
<ul>
  <li>Linked workers can clock in only with a shift today: scheduled, picked up from the board, or covering an approved trade. Shifts they gave away don't count.</li>
  <li>Draft schedules never count, and schedule changes apply immediately.</li>
  <li>Every clock in/out writes the same LionShift log the Discord bot uses and posts in the Discord shift-log channel.</li>
  <li><b>No clock-out until every task is done.</b> Nova refuses the clock-out (on My Shift, the clock button and the server) while any task on the worker's My Shift list is unchecked. A forgotten clock-in from an earlier day is never blocked.</li>
</ul>
<h3>Admin switches</h3>
<p><b>Settings → LionShift → Nova clock-in rules</b>:</p>
<ul>
  <li><b>Only allow clock-in with a shift today</b> (on by default). Turn it off only in an emergency, e.g. the schedule wasn't posted.</li>
  <li><b>Student workers must be linked to clock in</b> (on by default). Admins and other staff aren't affected.</li>
</ul>
"""),

    page("login-security", "Login Security & Protection", "fa-shield-halved", f"""
<h2>Login Security &amp; Protection</h2>
<h3>Login lockouts</h3>
<ul>
  <li>After <b>7 wrong passwords</b> from the same device, sign-in pauses for <b>1 minute</b> (with a countdown).</li>
  <li>Each repeat lockout doubles the wait (2, 4, 8 minutes…) up to <b>15 minutes</b>. An hour without failures resets it.</li>
  <li>It's per device (the real visitor IP, even through Cloudflare), so one person mistyping can't lock everyone out.</li>
</ul>
<p>Someone locked out? Have them wait out the countdown. Restarting Nova also clears all lockouts.</p>
<h3>Other protections</h3>
<ul>
  <li><b>Settings are admins-only</b>, checked on the server, so a missing button isn't the only thing stopping a change.</li>
  <li><b>Other websites can't act as you.</b> Nova only accepts changes from its own pages and its public address. If you ever reach Nova through a new web address and saves fail with <b>"Cross-site request blocked"</b>, add that address to <code>NOVA_CORS_ORIGINS</code> in the server's <code>.env</code> file.</li>
  <li><b>Settings and terminal pages aren't cached</b> by the browser and can't be embedded in other sites.</li>
  <li><b>Kiosk name check</b> pauses an email after 5 wrong names in 15 minutes.</li>
  <li>Every failed login, lockout, setting change and terminal command is logged.</li>
</ul>
"""),

    page("staff-log", "The Staff Log (Admin Audit Trail)", "fa-clipboard-list", f"""
<h2>The Staff Log</h2>
<p>An admin-only record of everything staff do in Arena Staff: <b>who</b> did <b>what</b>, and <b>when</b>. Find it under
<b>People → Staff Log</b> (marked ADMIN).</p>
<p>It covers wellness checks, PC locks and unlocks, cancel &amp; restarts, incident reports, student edits, ban/watch
changes, clock-ins and more. Each row is color-coded by category. Filter by action type, check the summary cards, or go
<b>Full Screen</b> for long reviews.</p>
{tip("The log is encrypted and append-only: no edits, no deletes. That's what makes it trustworthy.", "fa-lock")}
<p style="font-size:12.5px;color:var(--text-muted)">Settings changes have their own record: Settings → Activity → Change History.</p>
"""),

    page("director-notifications", "Director Notifications (the Bell)", "fa-bell", f"""
<h2>Director Notifications</h2>
<p>Admins and everyone in the <b>Directors</b> group get a notification in the <i class="fas fa-bell"></i> bell (top right)
whenever something needs a director's attention. A card pops up under the bell with an <b>Open</b> button that goes straight to it.</p>
<h3>What you're notified about</h3>
<ul>
  <li><b>Every new incident report</b>, saying who filed it and who it's about. Urgent or high-severity reports say <b>Urgent</b>. Open goes straight to the report.</li>
  <li><b>Wellness problems:</b> a refused check, a check nobody did in time (the station locked itself), and a hold that ran out and became a refusal.</li>
  <li><b>Automatic suspensions</b> after too many wellness refusals (the student and the director list are emailed too).</li>
  <li><b>Suspensions</b> and lifted suspensions made by another admin.</li>
</ul>
<p>You never get a notification for something you did yourself, and student workers never see these.</p>
<h3>Your bell is yours</h3>
<ul>
  <li><b>Mark all as read</b> and <b>Clear all</b> only affect your own bell, not anyone else's.</li>
  <li>Clicking a notification marks only that one as read.</li>
  <li><b>Test</b> sends a test notification that only you can see.</li>
</ul>
{tip("Incident reports are also emailed to the directors on the list in Settings → Nova → Email &amp; Notifications. The bell is the in-Nova copy.", "fa-envelope")}
"""),

    page("permissions", "Permissions & Roles", "fa-key", f"""
<h2>Permissions &amp; Roles</h2>
<p>Every account belongs to a <b>permission group</b> (Admin → Users &amp; Groups). There are two kinds of permissions:</p>
<ul>
  <li><b>Page permissions</b> (<code>page.*</code>) decide which pages appear in the sidebar.</li>
  <li><b>Action permissions</b> (e.g. <code>arena.manage</code>) decide which buttons and actions work on those pages.</li>
</ul>
<h3>Arena permissions</h3>
{legend(("<code>page.arena_live</code>", "Live Feed"), ("<code>page.arena_sessions</code>", "PC Manager"),
        ("<code>page.arena_logs</code>", "Activity &amp; Logs"), ("<code>page.arena_controls</code>", "Arena Manager page (not in the sidebar)"),
        ("<code>page.arena_students</code>", "Student profiles"), ("<code>page.arena_reports</code>", "Own incident reports"),
        ("<code>arena.reports_all</code>", "Everyone's incident reports"), ("<code>arena.reports</code>", "File/resolve reports"),
        ("<code>page.arena_bookings</code>", "Bookings tab"), ("<code>arena.manage</code>", "Lock/unlock/cancel PCs"),
        ("<code>arena.unlock</code>", "Unlock kiosks"), ("<code>arena.notes</code>", "Student notes"),
        ("<code>arena.ban</code>", "Ban/watch list"), ("<code>arena.students_manage</code>", "Edit/delete students"),
        ("<code>arena.webclock</code>", "Clock button + My Shift page"), ("<code>arena.signage</code>", "Signage editor (also needs <code>page.arena_controls</code>)"),
        ("<code>arena.staff_log</code>", "Staff Log"), ("<code>page.shift_workers</code>", "LionShift Workers section + assigned tasks"))}
<h3>About Settings</h3>
<p>The Settings page itself is <b>admins-only</b>, whatever a group's permissions are. Keys like <code>arena.settings</code>,
<code>arena.booking_settings</code>, <code>music.settings</code> or <code>settings.manage</code> don't let a non-admin change
settings any more.</p>
{tip("<b>Start narrow.</b> It's easy to add a missing permission later and much harder to walk back access that was too broad.", "fa-seedling")}
"""),

    page("kiosk-settings-admin", "Where Did Arena Manager Go?", "fa-table-columns", f"""
<h2>Where Did Arena Manager Go?</h2>
<p><b>Arena Manager</b> is no longer in the Arena Staff sidebar or tab bar. Everything it did now lives somewhere
more natural, mostly in the {link("admins/settings-hub", "Settings page")}:</p>
{legend(("<b>Kiosk status, Unlock, Reload, add/remove kiosks</b>", "Settings → Arena → Kiosks (and the Kiosks card on the Live Feed)"),
        ("<b>Lock idle PCs, Unlock all, lock counts</b>", "Settings → Arena → PCs &amp; Play"),
        ("<b>Ban / watch list, recent sign-in flags</b>", "Settings → Arena → Sign-in Protection"),
        ("<b>Signage: reload TVs, editor</b>", "Settings → Arena → Signage, Arena Staff → Signage Editor, Launch Signage"),
        ("<b>GGLeap API usage</b>", "Settings → Overview"),
        ("<b>Hours, kiosk text, disclaimers, wellness, booking…</b>", "Settings → Arena / Booking"), cols=1)}
{tip("The old page still opens at <code>/arena/controls</code> for admins if you need it, but you shouldn't have to.", "fa-link")}
<h3>Who sees the Signage Editor</h3>
<p>The <b>Signage Editor</b> link only shows for accounts that can actually open it (they need both <code>arena.signage</code>
and <code>page.arena_controls</code>), so student workers no longer see a button that doesn't work.
<b>Launch Signage</b> still works for everyone.</p>
"""),

    page("ggleap-sync", "GGLeap Group Sync", "fa-users-gear", f"""
<h2>GGLeap Group Sync</h2>
<p><b>Rosters → Sync Roles</b> can also move Varsity and JV players into a GGLeap group for after-hours access, using
a switch in that same menu.</p>
<ul>
  <li>Players are matched to their GGLeap account by roster email (both @purdue.edu and @pnw.edu are tried).</li>
  <li>An optional switch moves anyone no longer on the roster back to the Default group.</li>
  <li>It's rate-limited (shared with kiosk locking), so a full sync takes a few minutes. That's expected.</li>
  <li>Problems (not found, failed moves) show up as <b>Issues</b> on the sync screen and in <b>Settings → Nova → GGLeap &amp; Integrations</b>, with Resolve/Dismiss.</li>
</ul>
{warn("A sync runs <b>two separate processes</b> in the background (Discord roles and GGLeap groups). Let both finish before clicking <b>Done</b>.", "fa-hourglass-half")}
"""),

    page("server-control", "Server Control & Security", "fa-server", f"""
<h2>Server Control</h2>
<p><b>Settings → LionByteGG → Server Control</b> can restart or fully stop the server that runs Nova and every bot.</p>
<ul>
  <li><b>Restart the server</b> reboots the machine. Everything goes offline until it powers back on, then the services start automatically.</li>
  <li><b>Stop everything</b> is destructive: Nova and every bot stop immediately, and only a physical restart brings them back. You'll be asked to type STOP to confirm.</li>
</ul>
{tip("Need to restart just one bot? Use the Master Terminal: <code>restart shift</code>, <code>restart music</code>, <code>restart bot</code>… or the restart button next to the service. For a scheduled reboot with a countdown you can cancel, use <code>reboot</code>.", "fa-terminal")}
{warn("GGLeap API keys are managed in <b>Settings → Nova → GGLeap &amp; Integrations</b>. Never put tokens in source files; they live in the server's <code>.env</code> file.", "fa-key")}
"""),

    page("rosters-behind-scenes", "Rosters & Varsity — Behind the Scenes", "fa-people-group", f"""
<h2>Rosters &amp; Varsity: Behind the Scenes</h2>
<h3>The multi-team model</h3>
<p>A player isn't locked to one team. Each player has a list of teams, so a coach or a multi-game player can belong to
several. Coaches stay coaches everywhere; everyone else's Varsity/JV type is set per team.</p>
<h3>How role mapping applies</h3>
<ul>
  <li>Everyone on any roster gets the general <b>Esports team</b> role.</li>
  <li>Varsity players also get that game's <b>Varsity</b> role; JV players that game's <b>JV</b> role.</li>
  <li>Captains also get the <b>Captain</b> role. Coaches get the <b>Coach</b> role (never a game-specific one).</li>
</ul>
<p>The mapping is set in <b>Settings → LionByteGG → Games &amp; Team Roles</b>.</p>
{warn("<b>Never stop or restart the LionByteGG bot while a role sync is in progress.</b> It leaves players half-updated and the job stuck. Run <code>jobs</code> in the Master Terminal first; it tells you when it's safe.", "fa-ban")}
<h3>Two registration gotchas</h3>
<ul>
  <li>After the registration forms, recruits must DM the bot a photo of their class schedule <b>within 3 minutes</b>, or the registration never completes (with no error). If someone says they finished but nothing's pending, send a fresh link.</li>
  <li>Only send <b>one active registration link</b> per person at a time.</li>
</ul>
<p style="font-size:12.5px;color:var(--text-muted)">The 15 default registration questions are built into the bot's code; changing them needs a code change and a bot restart.</p>
"""),

    page("kiosk-architecture-deep-dive", "Kiosk System Architecture (Deep Dive)", "fa-diagram-project", f"""
<h2>Kiosk System Architecture: Deep Dive</h2>
<p>For admins and developers who need to understand <i>why</i> the system behaves the way it does.</p>
<h3>One shared GGLeap cache: never add a second polling loop</h3>
<p>Two independent polling loops once blew through GGLeap's ~10,000-call daily quota. Now there's <b>one shared cache</b>
that everything reads from (kiosks, PC locks, signage, PC Manager). It refreshes about every 15 seconds while open and
every 2 minutes while closed, and serves the last good result if GGLeap is slow. The <b>GGLeap API usage</b> meter and the
<code>ggleap_paused</code> kill-switch exist to catch runaway use.</p>
<h3>Kiosk PC picks are holds, not GGLeap bookings</h3>
<p>Picking a PC at the kiosk sets a short <b>hold</b> (default 10 minutes) so nobody else grabs it. Nothing is booked in
GGLeap. Online <b>bookings</b> are Nova's own system ({link("arena-staff/bookings", "Bookings")}) and protect the
station near its start time.</p>
<h3>Screen-lock rules</h3>
<p>A PC a human unlocked is <b>never re-locked automatically</b> until it reboots, so the automation never fights a
worker. A PC unlocked by a kiosk check-in is re-locked only as a genuine no-show after its hold expires. Locking a full
room takes 1.5–2 minutes because every call respects the shared rate limit.</p>
<h3>Sign-in guard: tested-safe defaults</h3>
<p>Stricter limits once blocked real repeat visitors. Safe defaults: cooldown <b>0</b>, max per day <b>0</b>, max
stations <b>1</b>, name check <b>on</b>. Tighten deliberately and test a real repeat check-in right after.</p>
<h3>Kiosk behavior</h3>
<ul>
  <li>Kiosk pages only open through their launcher's secret (otherwise "This Kiosk Isn't Started").</li>
  <li>A 30-second inactivity reset runs on every screen except the start screen, paused while a disclaimer is open.</li>
  <li>The "Book a visit" QR code points at the fixed public booking address, so it never expires.</li>
</ul>
"""),

    page("ops-start-stop-recovery", "Starting, Stopping & Recovery", "fa-plug-circle-bolt", f"""
<h2>Starting, Stopping &amp; Recovery</h2>
<p><b>The one thing to remember:</b> <code>LionByteGG\\Start LionServices.bat</code> starts every bot, Lavalink and Nova in
the right order with one double-click. It refuses to start a second copy if Nova is already running.</p>
<p>Each service runs under an <b>auto-restart supervisor</b>: if a bot crashes, it comes back by itself. Stopping a
service on purpose (from its stop script) won't trigger a restart.</p>
<h3>The easy way: the Master Terminal</h3>
<ul>
  <li><code>status</code> shows what's running; <code>fix</code> restarts anything crashed and repairs common problems.</li>
  <li><code>restart &lt;service&gt;</code>: <code>bot</code>, <code>shift</code>, <code>minecraft</code>, <code>music</code>, <code>lavalink</code>, <code>nova</code> or <code>all</code>.</li>
  <li><code>reboot</code> / <code>shutdown</code> with a cancellable countdown.</li>
</ul>
<h3>Individual scripts</h3>
<ul>
  <li>LionByteGG: <code>LionByteGG\\start_bot.bat</code> / <code>stop_bot.bat</code></li>
  <li>LionShiftGG: <code>LionShiftGG\\start_bot.bat</code> / <code>stop_bot.bat</code></li>
  <li>BoilerCraftGG: <code>BoilerCraftGG\\start.bat</code> / <code>stop_bot.bat</code></li>
  <li>LionBeatsGG + Lavalink: <code>LionBeatsGG\\start-all.bat</code> / <code>stop-all.bat</code></li>
  <li>Nova: <code>cd LionByteGG\\web</code> then <code>python run.py --production</code> / <code>stop_website.bat</code></li>
</ul>
<h3>The recovery ladder (in order)</h3>
<ol>
  <li>Master Terminal → <code>status</code>, then <code>fix</code> or restart just the broken service.</li>
  <li>Re-run <code>Start LionServices.bat</code> (safe even if things are running).</li>
  <li>Restart the server machine. Make sure it reconnects on <b>wired Ethernet</b>, not Wi-Fi (the fixed IP only applies to Ethernet).</li>
  <li>Still broken: a full cold shutdown and boot, re-run <code>set_static_ip.bat</code> as Administrator, check for port conflicts and cabling. As a last resort, power-cycle the router/switch.</li>
</ol>
{warn("Nova doesn't hot-reload. After changing code or templates, restart it, then hard-refresh your browser (Ctrl+F5) before deciding a fix didn't work. Bots need a restart too after their code changes.", "fa-rotate")}
"""),
]
