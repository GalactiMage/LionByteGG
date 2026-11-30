from ._h import steps, tip, warn, fix, link, legend, good, bad, page

PAGES = [
    page("admin-mode", "What Is Admin Mode & How to Activate It", "fa-user-gear", f"""
<h2>Admin Mode</h2>
<p><b>Admin Mode</b> ends any student session on a PC and turns it into a <b>staff-only workstation</b> until it's
restarted or powered off. Use it for maintenance, updates, setting up a device as a kiosk, or approved student
worker office tasks.</p>
<h3>How to turn it on</h3>
<p><b>Option 1: from PC Manager</b></p>
{steps("Open <b>Arena Staff → PC Manager</b>.",
       "Right-click (or long-press) the station on the seat map.",
       "Choose <b>Admin Mode</b> and follow the prompts to log in.")}
<p><b>Option 2: on the PC itself</b></p>
{steps("Go to the GGLeap machine you want to use.",
       "Press <code>Ctrl</code> + <code>Alt</code> + <code>Shift</code> + <code>U</code> together.",
       "Log in with your authorized staff credentials when the Admin Mode prompt appears.")}
<p>A station in Admin Mode shows the <b>purple Maintenance</b> color in PC Manager and isn't available to students
until it's restarted or switched back.</p>
<h3>Where to use it</h3>
<ul>
  <li><b>Use the Student Worker machine</b> for routine office work whenever possible.</li>
  <li><b>Stage PCs:</b> OK when needed for authorized admin tasks.</li>
  <li><b>Island PCs: don't</b> use Admin Mode on them.</li>
  <li>Other student stations: only when specifically authorized.</li>
</ul>
{warn("When you're done, return the machine to its normal student-facing state (restart it) so it's ready for students.", "fa-rotate")}
"""),

    page("symbols-buttons", "Nova Symbols & Buttons Explained", "fa-shapes", f"""
<h2>Nova Symbols &amp; Buttons Explained</h2>
<h3>PC Manager seat colors</h3>
{legend(("<span class='ng-dot' style='background:#22c55e'></span>", "Logged in / active session"),
        ("<span class='ng-dot' style='background:#f59e0b'></span>", "Reserved (picked at kiosk, not logged in yet)"),
        ("<span class='ng-dot' style='background:#CFB991'></span>", "Varsity / JV after-hours player"),
        ("<span class='ng-dot' style='background:#3b82f6'></span>", "Secured &amp; ready (locked, waiting for check-in)"),
        ("<span class='ng-dot' style='background:#94a3b8'></span>", "Open / unlocked"),
        ("<span class='ng-dot' style='background:#a78bfa'></span>", "Admin Mode / maintenance"),
        ("<span class='ng-dot' style='background:#ef4444'></span>", "Disabled (out of service)"),
        ("<span class='ng-dot' style='background:#334155'></span>", "Offline"))}
<h3>Live Feed tags</h3>
<ul>
  <li><b>Varsity</b> (gold medal) / <b>JV</b> (blue shield): after-hours Team Check-In.</li>
  <li><b>Returning</b> (green arrow): they've checked in before.</li>
  <li><b>Bypass Admin</b> (purple shield): staff manually unlocked the system for this session.</li>
  <li><b>Staff shield</b>: checked in manually by staff.</li>
</ul>
<h3>Kiosks</h3>
<ul>
  <li><b>Online / Offline</b>: whether the kiosk is connected right now.</li>
  <li><b>Locked</b> (red): locked out after failed attempts. Press <b>Unlock</b>.</li>
  <li><b>Reload</b>: refresh that kiosk's page remotely.</li>
</ul>
<h3>Clock panel badges</h3>
<ul>
  <li><b>Starts in 25m / Started 4m ago</b>: timing for your shift.</li>
  <li><b>Late by 12m</b> (red): past the late-alert time.</li>
  <li><b>Ends in 2h 50m</b> (green): while you're on shift.</li>
</ul>
<h3>Settings (admins)</h3>
<ul>
  <li><b>(i)</b>: explains what a setting does, its default, allowed values and when it takes effect.</li>
  <li><b>CUSTOM</b>: changed from the default. The <i class="fas fa-rotate-left"></i> button resets it.</li>
  <li><b>UNSAVED</b>: you've changed it but haven't saved yet.</li>
  <li><b>Green / red dots</b> next to bot names: running / offline.</li>
</ul>
"""),

    page("pc-manager", "Using the PC Manager", "fa-desktop", f"""
<h2>Using the PC Manager</h2>
<p><b>PC Manager</b> is your central hub for running the arena: a live, top-down map of every computer in the space,
grouped like the real room (Islands 1–5, the Stage and the Office PCs). A summary row shows quick counts
(active, reserved, available, offline). It refreshes by itself: faster while open, slower while closed.</p>
<h3>Seeing who's on</h3>
<ul>
  <li><b>Hover</b> a computer for a quick look at who's logged in.</li>
  <li><b>Click</b> a machine (or a whole island) for a detailed view: who's on it, how long their session has run, and how it started.</li>
</ul>
<h3>Machine controls</h3>
<p>Click or right-click a machine to:</p>
<ul>
  <li><b>Restart</b> or <b>power off</b> the machine</li>
  <li><b>Cancel</b> a session (cancel &amp; restart)</li>
  <li><b>View</b> the student's profile</li>
  <li><b>Lock / unlock</b> the screen</li>
  <li>Put it in <b>Admin Mode</b> (see {link("arena-staff/admin-mode", "Admin Mode")})</li>
  <li><b>Disable</b> a broken seat so nobody gets sent there</li>
  <li>Copy the machine's system info</li>
</ul>
<h3>Wellness checks</h3>
<p>The map highlights machines with a <b>wellness check due</b>. Walk over, check on the student, and mark it complete
right from the PC Manager menu. See {link("arena-staff/wellness-checks", "Wellness Checks")}.</p>
{warn("<b>Use this tool responsibly.</b> Every click in PC Manager is logged and traced to your account. Messing with student sessions is strictly forbidden; abusing it means losing access and further disciplinary action. Everything in Nova is logged, so be smart.", "fa-user-shield")}
"""),

    page("team-checkin", "Team Check-In (Varsity & JV After-Hours)", "fa-medal", f"""
<h2>Team Check-In (Varsity &amp; JV After-Hours)</h2>
<p>Approved Varsity and JV players can check in for after-hours practice with the <b>Team Check-In</b> button on any
kiosk. It stays visible even when the arena is closed.</p>
<ul>
  <li><b>Varsity</b> players can pick any Island <b>or Stage</b> station.</li>
  <li><b>JV</b> players can pick any Island station, but <b>not the Stage</b>.</li>
</ul>
<p>Access comes from the <b>team rosters</b>. If someone is removed from a roster, they lose Team Check-In access the next time roles are synced.</p>
{tip("<b>A player can't log in?</b> Their details probably don't match the roster, or they aren't on it. Ask them to contact the <b>director</b> to fix their roster info, or to complete a new LionByteGG Varsity/JV registration.", "fa-user-check")}
"""),

    page("incident-reports", "Filing an Incident Report — Do's & Don'ts", "fa-file-shield", f"""
<h2>Filing an Incident Report</h2>
<p>Accurate documentation keeps everyone safe and informed. A small, undocumented issue can grow into a big
problem later, and reports make sure the next shift is ready if it happens again. <b>Don't just quietly handle
something and move on. Write it down.</b></p>
<h3>You must file a report for</h3>
<ol>
  <li>Rule violations or disruptive behavior (e.g. someone being too loud and asked to leave)</li>
  <li>Altercations, arguments or fights</li>
  <li>Equipment damage or hardware issues</li>
  <li>Failed or refused wellness checks</li>
</ol>
<h3>How to file one</h3>
{steps("Go to <b>Arena Staff → Incident Reports → New Report</b>.",
       "Add a clear <b>title</b>, the <b>type</b> and <b>severity</b>, and <b>who was involved</b> (this links the report to their profile).",
       "Write a <b>factual description</b>: what happened, when, and what you did.")}
{good("", "<b>Title:</b> Verbal altercation at Island 3<br><b>Description:</b> \"At 4:15 PM, [Name] raised their voice at another student over a game dispute. I asked both to calm down. [Name] apologized and the other student stepped away for about 10 minutes. No further incident. Recommend a friendly reminder about arena conduct if [Name] visits again.\"", "Specific, factual, says what staff did, no opinions.")}
{bad("", "<b>Title:</b> some kid was being annoying<br><b>Description:</b> \"this guy was being really rude and a jerk lol\"", "Vague, no name or time, no action taken, unprofessional.")}
<h3>Severity guide</h3>
<ul>
  <li><b>Low:</b> a minor policy reminder; nothing more needed.</li>
  <li><b>Medium:</b> disruptive behavior that needs follow-up.</li>
  <li><b>High:</b> safety concern, damage or a repeat offense. <b>Tell a full-time staff member immediately</b>, as well as filing.</li>
</ul>
<h3>Working with reports</h3>
<ul>
  <li>Click any report to open it <b>full screen</b>, with the details, timeline, attachments and related reports for the same person.</li>
  <li><b>Comments:</b> add follow-ups and updates in the comment thread instead of editing the original. You can edit or delete your own comments.</li>
  <li>Changes like severity or status are recorded in the report's <b>timeline</b>, so the history is always clear.</li>
  <li><b>Resolve</b> a report with a short closing note once it's handled.</li>
</ul>
{tip("Some reports are created for you automatically, for example after a <b>refused wellness check</b> (a button fills the report in for you). If Nova doesn't create one, you must file it yourself.", "fa-robot")}
{warn("<b>Accountability:</b> every report is logged with your name and the date, kept permanently, and sent to the Director. Filing reports is a required part of your role.", "fa-scale-balanced")}
"""),

    page("wellness-checks", "Wellness Checks — How They Work", "fa-heart-pulse", f"""
<h2>Wellness Checks: How They Work</h2>
<p>Every player's session is timed. When someone has been gaming continuously for their tier's limit, Nova creates a
<b>wellness check</b> and alerts staff. It's your job to go and check on them in person.</p>
{tip("This is about <b>well-being, not punishment</b>: a quick, friendly check-in to make sure gaming stays a healthy part of someone's day.", "fa-heart")}
<h3>Time limits (defaults)</h3>
<ul>
  <li>🏆 <b>Varsity:</b> after 4 hours in a row</li>
  <li>🎮 <b>JV:</b> after 3 hours in a row</li>
  <li>👤 <b>Everyone else:</b> after 2 hours in a row</li>
</ul>
<p style="font-size:12.5px;color:var(--text-muted)">Admins can change these in Settings → Arena → Wellness Checks.</p>
<h3>When a check comes due</h3>
{steps("An alert appears on every Arena Staff page and in <b>Arena Staff → Wellness Checks</b>, with the station and the student's name.",
       "<b>Go to the station in person.</b> Are they taking real breaks, drinking water, keeping up with classes? Just a normal, friendly chat.",
       "Back in Nova, resolve the check with one of the buttons on its card. You have a <b>grace period</b> (15 minutes by default) before the station locks.",
       "If nobody resolves it in time, the station <b>locks itself</b> and tells the student to see the student worker on duty.")}
<h3>Alerts and the timer</h3>
<ul>
  <li>With <b>5 minutes left</b> (3 minutes on a hold), the alert and the check's card <b>flash red</b>. In the last minute they flash faster. A locked station or a required report stays solid red.</li>
  <li>Alerts <b>stay on screen as you move between Arena Staff pages</b>. Only a brand-new check plays the sound.</li>
  <li>The <b>Wellness Checks</b> page updates by itself every few seconds, so you never need to refresh. Text you're typing on a card is kept while it updates.
      The <b>Live</b> pill at the top turns amber if updates pause and red if you've been signed out (click it to reload).</li>
  <li>On the Wellness Checks page the pop-up alerts step aside, because every check is already shown there as a card (most urgent first).</li>
</ul>
<h3>The four ways to resolve a check</h3>
<ul>
  <li>✅ <b>Completed:</b> you talked and everything's fine. Write a short description (required). Their timer starts fresh and the station unlocks if it had locked.</li>
  <li>⏰ <b>Push back</b> (once, up to <b>30 minutes</b>): they're mid-match and you don't want to interrupt. Enter the minutes and a reason. Pushing back isn't a refusal.</li>
  <li>🚫 <b>Student refused:</b> they left, ignored you or wouldn't engage. Describe what happened (required). Their session is cancelled and restarted, and the refusal is permanently recorded. <b>You must then file an incident report</b>; a button fills it in for you.</li>
  <li>❓ <b>Unable to complete:</b> the student isn't at the machine or can't be found. The check goes <b>on hold for 10 minutes</b> while you look. If it's still unresolved after that, it's marked <b>refused</b> and an incident report is required.</li>
</ul>
{good("", "<b>Resolution:</b> Completed<br><b>Description:</b> \"Checked on [Name] at Island 6. They'd been playing just over 2 hours, said they were doing fine, grabbed some water while we talked, and plan to take a real break after this match. No concerns.\"")}
{bad("", "<b>Resolution:</b> Completed<br><b>Description:</b> \"ok\"", "Too vague to help anyone later. Always describe what was actually said.")}
<h3>Repeated refusals</h3>
<p>After a student's <b>3rd refusal</b> (configurable), Nova automatically <b>suspends</b> their arena access. You don't need to do anything extra. Nova:</p>
<ul>
  <li>ends their session and locks the station, and cancels their upcoming bookings;</li>
  <li>blocks kiosk check-in, PC sign-in and booking until the suspension is lifted;</li>
  <li>emails the student that they need to meet with one of the directors of the PNW Esports Program (currently <b>Shaun Doyle</b> or <b>Jinai Gordon</b>);</li>
  <li>emails the directors a summary of the refusals, and rings the directors' and admins' bell in Nova.</li>
</ul>
<p><b>Lifting it</b> (once they've met with a director): an admin opens their profile → <b>Lift Suspension</b>. That also resets
their wellness strikes, so they start fresh.</p>
<h3>Good to know</h3>
<ul>
  <li>A <b>new check-in always starts a fresh timer</b>. It never resumes an old countdown.</li>
  <li>Every check is saved to the student's profile permanently. The Wellness tab's history list clears daily to stay tidy.</li>
</ul>
{warn("<b>Note to workers:</b> Nova records all wellness check activity. These reports involve students' mental health and well-being, so complete every one <b>correctly, accurately and descriptively</b>. Missing reports automatically notify higher-ups, including who was on shift. Failure to comply may lead to disciplinary action, up to and including termination.", "fa-user-shield")}
"""),

    page("student-profiles", "Student Profiles, Time Tracking & Unbanning", "fa-address-card", f"""
<h2>Student Profiles, Time Tracking &amp; Unbanning</h2>
<p>Everyone who checks in gets a profile. Open <b>Arena Staff → Students</b> and click anyone to see their full record.</p>
<h3>Finding students fast</h3>
<ul>
  <li>Search by name or email (also from the header search on any Arena page).</li>
  <li>Filter with the dropdown or the summary cards: <b>All</b>, <b>Banned</b> (red edge) or <b>Watch List</b> (amber edge).</li>
</ul>
<h3>What's on a profile</h3>
<p>A stat strip (visits, total play time, sessions, average session, top station, first/last seen, flags) and tabs:</p>
<ul>
  <li><b>Overview:</b> most-used station, latest note and recent sessions.</li>
  <li><b>Systems:</b> time per machine and the full login → logout history.</li>
  <li><b>Visits</b>, <b>Notes</b>, <b>Incidents</b>, <b>Wellness</b> and <b>Equipment</b> (each tab shows a count).</li>
</ul>
<p>Use the full-screen button for a bigger view and the print button for a clean one-page report (or save it as a PDF).</p>
<h3>Editing a name or email</h3>
<p>Fixing a student's name updates <b>every past visit</b> too. This is how you fix a wrong name for the
{link("arena-staff/name-check", "name check")}.</p>
<h3>Banning &amp; unbanning</h3>
<p>Use <b>Ban / Unban</b> on a profile to block or restore kiosk access. To also clear wellness refusal strikes, use
<b>Reset Wellness Strikes / Ban</b>.</p>
<h3>Suspending a student (admins only)</h3>
<p>Admins see a red <b>Suspend</b> button on every profile. Write the reason (the student sees it), then choose whether to
email them, cancel their upcoming bookings and end the session they're in. A suspension is stronger than a ban:</p>
<ul>
  <li>They can't check in at a kiosk, sign in on a PC, use a booking code or book online.</li>
  <li>Staff can't check them in or book for them, and changing their email is blocked while they're suspended.</li>
  <li>They get an email with the reason, asking them to meet with staff to get it sorted out.</li>
  <li>The profile shows a red <b>Account suspended</b> banner, and the Students list has a <b>Suspended</b> filter.</li>
</ul>
<p>Once they've met with staff, an admin presses <b>Lift Suspension</b>, adds an optional note and, if they want, emails the student
that their access is back. Every suspension stays in the profile's <b>Suspension History</b>.</p>
{tip("If a suspended student tries to check in, the Live Feed shows <b>SUSPENDED student tried to check in</b>. The kiosk only tells them to see the front desk. It never shows the reason.", "fa-user-lock")}
{warn("<b>Avoid deleting and remaking a student's account</b> to fix a problem. It wipes their history and throws off the arena's check-in numbers. Fix their details on the existing profile instead.", "fa-chart-line")}
"""),

    page("live-feed", "Understanding the Live Feed", "fa-signal", f"""
<h2>Understanding the Live Feed</h2>
<p>The <b>Live Feed</b> is the "who's here today" view. Every card is someone who checked in today, and it updates by
itself every few seconds.</p>
<h3>The summary cards (top)</h3>
{legend(("<b>Checked in today</b>", "Everyone so far, split into first visits and returning visitors"),
        ("<b>PCs in use</b>", "How many PCs are in use out of the total, with a meter"),
        ("<b>Console room</b>", "Console-room visitors, playing vs. just visiting"),
        ("<b>Varsity &amp; JV</b>", "Team check-ins today"),
        ("<b>vs. a usual day</b>", "Busier or quieter than a typical day of the week at this time, e.g. <b>+20%</b>"))}
<h3>Finding someone fast</h3>
<ul>
  <li><b>Search</b> (press <code>/</code>): type a name, email, room or PC.</li>
  <li><b>Filter chips</b> with live counts: All, PC Room, Console, On a PC now, Varsity &amp; JV, First visit and Staff check-ins.</li>
  <li><b>Sort</b> by newest, oldest, name or room, and switch between <b>cards</b> and a <b>compact list</b>. Nova remembers your choice on that computer.</li>
</ul>
<h3>The side panels (right)</h3>
<ul>
  <li><b>Arrivals today</b>: a chart of check-ins by hour today, compared with a usual day.</li>
  <li><b>Bookings soon</b>: upcoming online bookings (if you can see Bookings).</li>
  <li><b>Kiosks</b>: whether each kiosk is online.</li>
</ul>
<h3>Banners &amp; buttons</h3>
<ul>
  <li><b>Arrival banner:</b> a quick highlight when someone new checks in.</li>
  <li><b>Flag banner:</b> stays up for any banned or watch-listed visitor who tried to sign in. Click <b>view profile</b> to jump to their record, and dismiss it once handled.</li>
  <li><b>Clear:</b> resets the board (e.g. at the start of a shift). Nothing is deleted; the full history is in {link("arena-staff/activity-logs", "Activity &amp; Logs")}.</li>
  <li><b>Check In:</b> opens {link("arena-staff/manual-checkin", "Manual Check-In")} for when a kiosk is down.</li>
</ul>
{tip("A chime plays when a banned or flagged sign-in comes through. Don't mute your device during a shift.", "fa-bell")}
"""),

    page("activity-logs", "Activity & Sign-in Logs", "fa-chart-line", f"""
<h2>Activity &amp; Sign-in Logs</h2>
<p><b>Arena Staff → Activity &amp; Logs</b> has two views. Use the date range at the top (7 / 30 / 90 days or custom)
and the kiosk filter for both.</p>
<h3>Overview: the big picture</h3>
<ul>
  <li><b>Stat strip:</b> total sign-ins (with the change from the previous period), unique people, per open day, visits per person, busiest day and peak hour.</li>
  <li><b>Sign-ins chart:</b> bars split into Guests, Varsity and Staff, with a 7-day average line and a Daily/Weekly switch.</li>
  <li><b>Who's coming:</b> the mix of visit types, new vs. returning, repeat rate and rules accepted.</li>
  <li><b>When it's busy:</b> a day-by-hour heatmap with peak-time callouts.</li>
  <li><b>Arena floor:</b> a map of the islands and Stage colored by use. Click a seat for its history.</li>
  <li><b>Highlights</b>, <b>Top visitors</b>, the <b>Student Activity</b> table and <b>Replay a Day</b>.</li>
</ul>
<h3>All entries: every single sign-in</h3>
<ul>
  <li>Search by name or email, and filter by <b>type</b> (Guest, Varsity, JV, Staff) and <b>station</b>. Active filters show as chips you can clear.</li>
  <li>Sort by newest, oldest or name, with entries grouped by day. Page through them or press <b>Show all</b>.</li>
  <li>Click a name for their profile, or a station to filter by it.</li>
  <li><b>Export:</b> CSV, or a formatted <b>Excel</b> workbook with summary, check-ins, students and machines sheets.</li>
</ul>
"""),

    page("manual-checkin", "Manual Check-In (When a Kiosk Is Down)", "fa-user-plus", f"""
<h2>Manual Check-In</h2>
<p>If a kiosk is offline, locked or unusable (or a visitor is stuck on the name check), check them in yourself so nobody waits.</p>
{steps("Go to <b>Arena Staff → Live Feed</b> and click <b>Check In</b>.",
       "Enter their <b>full name</b> (required). Email is optional but strongly recommended; it's how repeat visits and Varsity/JV status are matched.",
       "Pick the kiosk/room they're at and, if you like, a reason (practice, meeting, tour, tournament…).",
       "Click <b>Check In</b>. They appear on the Live Feed straight away with a small staff-shield icon.")}
{warn("Manual check-in only <b>logs</b> the visit. It can't unlock a PC. If they need a station, unlock or assign one in PC Manager.", "fa-desktop")}
"""),

    page("equipment", "Equipment Check-Out & Returns", "fa-headset", f"""
<h2>Equipment Check-Out &amp; Returns</h2>
<p><b>Arena Staff → Equipment</b> tracks every controller, headset, cable and console, and updates live for every worker.</p>
<h3>At a glance</h3>
<p>The cards at the top show what's <b>available</b>, what's <b>checked out</b>, how many <b>IDs are at the desk</b>,
what's in <b>arena use</b> and anything <b>missing</b>. Click a card to jump to that list.</p>
<ul>
  <li><b>Equipment:</b> a card per item with its stock, and <b>Who has it</b> right now.</li>
  <li><b>Checked Out:</b> who has what and for how long. The timer turns amber after 4 hours, and red after 24 hours or overnight.</li>
  <li><b>Arena Use:</b> items pulled for the arena itself (events, stage setup). Just give a reason; no ID needed.</li>
  <li><b>Reports</b> and <b>Activity Log:</b> missing/stolen reports and the full history, including every note.</li>
</ul>
<h3>Checking something out</h3>
{steps("Find the item and click <b>Check Out</b>.",
       "<b>Who's borrowing it?</b> Pick their student profile. Whoever is on a PC right now is listed first, or search by name or email.",
       "<b>Take their ID.</b> Choose the ID type, type the number, then <b>physically take the ID</b> and tick <b>I have their ID in hand</b>. Nova won't check anything out without it.",
       "<b>What's it for?</b> Pick the purpose and add a note if anything's worth knowing (a loose cushion, when they'll bring it back).",
       "Keep the ID at the desk. The card under Checked Out shows <b>ID at desk</b> until everything is returned.")}
{warn("No ID, no equipment. Every checkout needs a physical ID held at the desk. That's how we make sure things come back.", "fa-id-card")}
<h3>Returns</h3>
{steps("Click <b>Check In</b> on their card under Checked Out (it always closes the right record).",
       "Check the condition (Good, Minor wear or Damaged) and add a note if needed.",
       "<b>Hand their ID back</b>, then tick <b>I handed back their ID</b>. Nova won't finish the return until you do.")}
<p><b>Partial returns</b> are fine (e.g. 1 of 2 controllers). Keep the ID at the desk until the rest comes back; Nova reminds you.</p>
<h3>Notes for the next worker</h3>
<p>Every checkout and arena-use card has a <b>notes thread</b>. Type in <b>Add a note</b> and press Enter. Every worker sees it,
with your name and the time ("Promised to bring it back after the tournament", "Scratch on the case"). Notes also appear
in the Activity Log, and the search box searches them too.</p>
<h3>At closing time</h3>
<p>Ten minutes after the arena closes, if anything is still checked out or in arena use, Nova puts a notification in the
<i class="fas fa-bell"></i> bell listing what's out, who has it and how many IDs are still at the desk. Click it to go straight to Checked Out.</p>
{tip("An item can't be removed from inventory while any of it is still checked out.", "fa-box")}
"""),
]
