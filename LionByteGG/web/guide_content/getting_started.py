from ._h import steps, lead, tip, warn, link, legend, table, related, page

PAGES = [
    page("welcome", "Welcome to Nova", "fa-house", f"""
<h2>Welcome to Nova</h2>
{lead("Nova is the website behind the PNW Esports Arena and the LionByte Discord bots. Staff use it to check people in, "
      "look after the PCs, run shifts, and manage the Discord server, the teams and the arena TVs.")}
<p>Everything Nova does is in one place: the arena's kiosks, PCs, bookings and TVs; student profiles, wellness checks and
incident reports; LionShift schedules and clock-ins; and the four Discord bots (LionByteGG, LionShiftGG, LionBeatsGG and
BoilerCraftGG).</p>
{tip("This guide only shows the folders your account can use. If a page describes something you can't see on screen, "
     "your account probably doesn't have that permission. Ask your director.", "fa-eye")}

<h3>Where to start</h3>
{table(("If you are…", "Read these first"),
       ("<b>A new student worker</b>", link("arena-staff/first-shift", "Your First Shift: Start Here") + ", then " +
        link("arena-staff/shift-routine", "A Shift, Start to Finish")),
       ("<b>A returning worker</b>", link("getting-started/whats-new", "What's New in Nova") + " for everything that changed recently"),
       ("<b>A director or admin</b>", link("admins/admin-overview", "Nova Overview for Admins") + " and " +
        link("admins/settings-hub", "The Settings Page")),
       ("<b>Looking for a word you don't know</b>", link("getting-started/glossary", "Words You'll Hear Around the Arena")))}

<h3>Using this guide</h3>
<ul>
  <li><b>Search</b> with the box at the top. It looks through every page you can see.</li>
  <li><b>Browse</b> the folders on the left. On a phone, tap <b>Contents</b> to open them.</li>
  <li><b>Previous / Next</b> links at the bottom of each page walk you through a folder in order.</li>
  <li><b>New window</b> at the top opens the guide in its own window, on the page you're reading, so you can keep it
      beside Nova and follow along. Pressing it again uses the same window. (Not on phones.)</li>
  <li><b>Show me</b> buttons point at the real button in Nova. From the guide's own window, they point in your main Nova window.</li>
  <li><b>Watch</b> clips and pictures show the task being done. Videos only load when you press play; click a picture to see it full size.</li>
  <li><b>Staff notes</b> at the bottom of every page are for tips and reminders. Anyone who can see the page can read
      and add them, so keep them about the job.</li>
</ul>
{related(("getting-started/navigation", "Finding Your Way Around"), ("getting-started/account-menu", "Your Account Menu & Shortcuts"),
         ("getting-started/mobile", "Using Nova on Your Phone"))}
<p class="ng-small">Nova and LionByteGG were designed and built by <b>Jay Moon</b>. Read the story in
{link("getting-started/how-lionbytegg-nova-started", "How LionByteGG/Nova Started")}.</p>
"""),

    page("whats-new", "What's New in Nova", "fa-bullhorn", f"""
<h2>What's New in Nova</h2>
{lead("The biggest changes since November 2026, newest first. Each item links to the page that explains it in full. "
      "Everything down to the November sections is part of <b>Nova 27.3.1</b> (March 2027).")}

<h3>Nova 27.3.1: just added</h3>
<ul>
  <li><b>Pride Card check-in.</b> Students scan the barcode in the PNW Life app at any kiosk. The first scan asks for their name and
      email once; the card number is never stored. {link("arena-staff/pride-card", "Pride Card Check-In")}</li>
  <li><b>Pride Card badge.</b> A gold card with a green check next to a student's name on their profile means Nova has their card
      saved. Hover over it (or tap it) for details. {link("arena-staff/student-profiles", "Student Profiles")}</li>
  <li><b>Their usual spot.</b> When a regular scans in and their favorite PC is free, the PC kiosk offers it to them right away.</li>
  <li><b>Holds caught at the scan.</b> A suspended or banned student is stopped as soon as they scan, and it's flagged on the Live Feed.</li>
  <li><b>Team welcome.</b> Varsity and JV players see their team and the PCs they can use when they scan.
      {link("arena-staff/team-checkin", "Team Check-In")}</li>
  <li><b>Card scanner check.</b> Kiosks say when their scanner is unplugged, and staff can reset it from the Admin Panel.
      {link("arena-staff/kiosk-admin-panel", "The Kiosk Admin Panel")}</li>
  <li><b>Kiosk staff cards.</b> Scan a staff card to open a kiosk's Admin Panel. {link("setup/setup-staff-cards", "Kiosk Staff Cards")}</li>
  <li><b>Be right back.</b> While the server restarts, Nova pages and the arena TVs show a Be right back screen instead of freezing, and come back by
      themselves. Don't refresh. {link("admins/server-control", "Server Control")}</li>
  <li><b>Full notifications.</b> The bell shows the whole message, and update notices list every change.</li>
  <li><b>Safer updates.</b> Nova updates itself when the server restarts, and LionGuardGG backs up and watches over student data.
      {link("admins/suite-updates-lionguard", "Updates &amp; LionGuardGG")}</li>
</ul>

<h3>Nova 27.3.1: closing, activity and sign-ups</h3>
<ul>
  <li><b>Closing equipment on My Shift.</b> From 30 minutes before closing, anything still checked out shows up as a required task
      for the closers. Checking the item in ticks it off. {link("arena-staff/equipment", "Equipment Check-Out &amp; Returns")}</li>
  <li><b>Activity &amp; Logs</b> opens on <b>This year</b> and shows the all-time total. {link("arena-staff/activity-logs", "Activity &amp; Sign-in Logs")}</li>
  <li><b>Student profiles</b> fit on any screen. You no longer need full screen to see the stats, every tab and the buttons.</li>
  <li><b>Varsity sign-up</b> asks when each player expects to graduate (like Spring 2029).</li>
</ul>

<h3>Nova 27.3.1: the arena TVs</h3>
<ul>
  <li><b>Music that stays on.</b> Arena Radio starts with the page and comes back by itself within seconds if YouTube
      hiccups. Nobody should need to press OK on the remote again (a few TVs may still ask once when the page first opens).</li>
  <li><b>Student leaderboard.</b> Most Visits and Longest Sessions take turns with Upcoming Events. Students who don't want
      to appear can be hidden. {link("admins/signage-editor", "The Signage Editor")}</li>
  <li><b>Most Popular Games.</b> A top-5 board with cover art. Nova asks GGLeap once a day, so the TVs don't use up our
      GGLeap requests.</li>
  <li><b>QR codes</b> to book a PC and join the Discord take turns with the Weather card.</li>
  <li><b>Closing countdown and check-in steps</b> take turns with the Arena Hours card: a ring that drains until close
      ("Closes in 2h 14m"), then "Opens tomorrow at 10 AM", and three steps showing how to check in.</li>
  <li><b>Feels Like</b> replaces humidity on the weather card, and <b>burn-in protection</b> moves the picture by one pixel
      every 45 seconds so the TVs don't wear in.</li>
</ul>
{tip("Staff-side details are in " + link("arena-staff/arena-tvs", "The Arena TVs: What Staff Should Know") + ".", "fa-tv")}

<h3>Nova 27.3.1: kiosks</h3>
<ul>
  <li><b>"Is this you?"</b> A returning student types their full name and the kiosk offers their email, partly hidden, to fill in.
      Names are also tidied automatically ("alex rivera" is saved as "Alex Rivera").</li>
  <li><b>Visit milestones.</b> After checking in, students see their visit number and rank, with a celebration at visits
      1, 5, 10, 25, 50, 75, 100 and every 50 after that. Ranks start over each semester, like the TV leaderboard.</li>
  <li><b>"All PCs are full"</b> shows on the PC room kiosk's start screen when every station is taken.</li>
  <li><b>Kiosk PCs turn themselves off</b> at a set time each night (8:00 PM right now) with a countdown, and staff can keep one
      on for the night. {link("setup/setup-kiosk-power", "Kiosk PCs: Power Schedule, Restart & Shut Down")}</li>
  <li><b>A redesigned staff Admin Panel</b> on each kiosk, with Restart PC, Shut down PC, an admin log and auto-lock.
      {link("arena-staff/kiosk-admin-panel", "The Kiosk Admin Panel")}</li>
  <li><b>Need help?</b> button on every kiosk. Pressing it beeps on every Arena Staff screen until someone answers.
      {link("arena-staff/help-requests", "When a Kiosk Asks for Help")}</li>
</ul>

<h3>Nova 27.3.1: LionShift, Discord and music</h3>
<ul>
  <li><b>LionShift</b> has a new schedule builder (people by days, drag and drop, fill open shifts), a publish preview that
      checks for clashes and gaps, a Requests inbox and Timesheets. {link("admins/student-workers-admin", "The LionShift Page")}</li>
  <li><b>Team Manager</b> got a new look, a printable player profile, and clearer suspended players.
      {link("admins/team-manager", "Team Manager & Varsity Sign-ups")}</li>
  <li><b>Varsity sign-up on the website.</b> Recruits can now fill in a private web form instead of the Discord form.</li>
  <li><b>Server Members</b> and one shared member window across Nova, with a Send Message box.
      {link("admins/members-moderation", "Server Members, the Member Window & Moderation")}</li>
  <li><b>Analytics</b> was redesigned with much more detail. {link("admins/server-analytics", "Server Analytics")}</li>
  <li><b>Reaction Roles</b> panels are managed from Nova. {link("setup/setup-reaction-roles", "Setting Up Reaction Roles")}</li>
  <li><b>Voice channels</b> made by the generator get a control panel (lock, limit, rename, transfer).</li>
  <li><b>LionBeatsGG</b> has a new music dashboard with a health check, and fixes YouTube by itself without a Google account.
      {link("other-bots/lionbeatsgg", "LionBeatsGG")}</li>
</ul>

<h3>Nova 27.3.1: this guide</h3>
<ul>
  <li><b>Rewritten and checked.</b> Every page was compared with how Nova works today and corrected where it had drifted.</li>
  <li><b>New pages for student workers:</b> {link("arena-staff/first-shift", "Your First Shift")},
      {link("arena-staff/shift-routine", "A Shift, Start to Finish")}, {link("arena-staff/kiosk-admin-panel", "The Kiosk Admin Panel")},
      {link("arena-staff/help-requests", "When a Kiosk Asks for Help")} and {link("getting-started/glossary", "a glossary")}.</li>
  <li><b>Easier to read.</b> Long pages start with an <b>On this page</b> list, every page ends with Previous and Next, and the
      guide's home page lists everything. Search now needs every word you type and shows title matches first.</li>
  <li><b>New window</b> opens the guide in its own window beside Nova, so you can follow the steps while you work.</li>
  <li><b>Show me</b> buttons on the clock, check-in, PC Manager and wellness pages point at the real thing in Nova.</li>
  <li><b>Pictures and short videos</b> can now sit on any page. Admins add them from the page itself.</li>
  <li><b>Tidier for workers.</b> Student workers see Getting Started, Student Workers &amp; Arena Staff and Troubleshooting, and links
      to pages they can't open show as plain text.</li>
</ul>

<h3>Late November 2026</h3>
<ul>
  <li><b>My Shift</b> gained <b>handoff notes</b> (leave a note for the next shift) and a <b>team schedule</b> for the next 7 days.
      Student workers land on My Shift when they sign in. {link("arena-staff/handoff-notes", "Handoff Notes")}</li>
  <li><b>Wellness checks:</b> a "Coming up" list; "Student is not at the machine" starts a 30-minute hold and is completed
      under the Leaving the Arena policy if they don't come back; a 3rd refusal suspends the student.
      {link("arena-staff/wellness-checks", "Wellness Checks")}</li>
  <li><b>Student profiles</b> show a standing badge (Good standing, Warned, On hold) and student workers can email a student.
      {link("arena-staff/emailing-students", "Emailing a Student")}</li>
  <li><b>Director notifications</b> in the bell for incidents, wellness problems and suspensions.</li>
  <li><b>Emails</b> were redesigned and have a delivery log, plus an optional weekly arena report.
      {link("admins/email-notifications", "Emails, the Delivery Log & the Weekly Report")}</li>
  <li><b>Live Feed:</b> dismissed warnings stay dismissed, and repeat check-in attempts are grouped into one banner.</li>
  <li><b>One schedule</b> now drives both the kiosk hours and the Discord bot's hours.</li>
</ul>

<h3>Nova 26.12.9 (mid November)</h3>
<ul>
  <li>Nova's engine was split from one 20,000-line file into focused parts, so updates are safer. Nothing changed for users.</li>
  <li>A new login page, a release banner, and an <b>About Nova</b> window (click the Nova logo at the bottom of the sidebar).</li>
  <li>Admins can suspend students, and Settings became one admins-only page. {link("admins/settings-hub", "The Settings Page")}</li>
</ul>
"""),

    page("navigation", "Finding Your Way Around", "fa-map", f"""
<h2>Finding Your Way Around</h2>
{lead("Nova is split into systems (Arena Staff, LionShift, LionByteGG and the bots). The sidebar shows the pages for the system you're in.")}

<h3>The sidebar</h3>
<ul>
  <li><b>System switcher:</b> the arrow at the top of the sidebar switches between the systems your account can use, without logging out.</li>
  <li><b>Badges</b> next to a page show things that need attention: open incident reports, wellness checks due, items checked out,
      bookings today.</li>
  <li>The page you're on has an accent bar. Pages marked <b>ADMIN</b> are only shown to admins.</li>
</ul>
{table(("System", "What's in it"),
       ("<b>Arena Staff</b>", "My Shift, Live Feed, PC Manager, Activity &amp; Logs, Bookings, Signage Editor (supervisors and admins), Students, Incident Reports, "
                              "Wellness Checks, Staff Log, Equipment, Launch Kiosk, Launch Signage"),
       ("<b>LionShift</b>", "Overview, Schedule, Workers, Tasks, Requests, Timesheets"),
       ("<b>LionByteGG</b>", "Dashboard, Analytics, Server Members, Guest Management, Varsity Registrations, Team Manager, "
                             "Moderation, Activity Logs, Ticket System, Reaction Roles, VC Generators, Settings"),
       ("<b>LionBeatsGG</b>", "Music Dashboard and All Features (quiz, statistics, play history, player controls)"),
       ("<b>BoilerCraftGG</b>", "Dashboard, FAQ, Server Members, Verified Players, Server Analytics, BoilerWatch"))}
<p>Student workers usually only see <b>Arena Staff</b>, and their home page is <b>My Shift</b>.</p>

<h3>The top bar</h3>
{legend(("<i class='fas fa-sync-alt'></i>", "Refresh the page's data"),
        ("<i class='fas fa-book'></i>", "Open this guide"),
        ("<i class='fas fa-clock'></i>", "Clock in or out of your shift"),
        ("<i class='fas fa-stethoscope'></i>", "System diagnostics"),
        ("<i class='fas fa-bell'></i>", "Notifications"),
        ("<b>AB</b>", "Your account menu (your initials)"))}
<p>The search bar in the top bar searches <b>student profiles</b> on Arena Staff pages, and members, moderation records, guests
and Varsity registrations elsewhere. Press <kbd>Ctrl</kbd> <kbd>K</kbd> for the command palette, which jumps to any page.</p>

<h3>Where's Settings?</h3>
<p>Settings is for admins only. Admins find it under <b>Settings</b> in the LionByteGG sidebar, <b>Arena &amp; Booking Settings</b> in
Arena Staff, any bot's <b>Bot Settings</b> link, or <kbd>Ctrl</kbd> <kbd>K</kbd>. See {link("admins/settings-hub", "The Settings Page")}.</p>
"""),

    page("account-menu", "Your Account Menu & Shortcuts", "fa-circle-user", f"""
<h2>Your Account Menu &amp; Shortcuts</h2>
{lead("Click your initials in the top-right corner for your account, your preferences and the keyboard shortcuts.")}
<h3>Account</h3>
<ul>
  <li><b>Change Password:</b> update your Nova password. You'll need your current one.</li>
  <li><b>Users &amp; Groups</b> (admins only): staff accounts and permission groups.</li>
  <li><b>Log Out:</b> always log out on a computer that isn't yours.</li>
</ul>
<h3>Preferences</h3>
<p>These are saved in the browser, so each computer can be set up differently.</p>
<ul>
  <li><b>Compact view:</b> tighter spacing, handy for PC Manager on a laptop.</li>
  <li><b>Notification sounds:</b> leave these on during a shift so you hear wellness checks and help requests.</li>
  <li><b>Reduce motion:</b> turns animations off.</li>
  <li><b>Collapse sidebar:</b> shrinks the sidebar to icons (desktop only).</li>
</ul>
<h3>Keyboard shortcuts</h3>
<p>Press <kbd>?</kbd> anywhere you're not typing to see the list. "Go to" shortcuts are two keys pressed one after the other.</p>
{table(("Keys", "What it does"),
       ("<kbd>Ctrl</kbd> <kbd>K</kbd>", "Search and command palette"),
       ("<kbd>?</kbd>", "Show the shortcuts"),
       ("<kbd>Esc</kbd>", "Close a dialog, menu or this guide"),
       ("<kbd>G</kbd> then <kbd>D</kbd>", "Dashboard"),
       ("<kbd>G</kbd> then <kbd>L</kbd>", "Live Feed"),
       ("<kbd>G</kbd> then <kbd>P</kbd>", "PC Manager"),
       ("<kbd>G</kbd> then <kbd>A</kbd>", "Activity &amp; Logs"),
       ("<kbd>G</kbd> then <kbd>S</kbd>", "Students"),
       ("<kbd>G</kbd> then <kbd>R</kbd>", "Incident Reports"),
       ("<kbd>G</kbd> then <kbd>W</kbd>", "Wellness Checks"),
       ("<kbd>G</kbd> then <kbd>I</kbd>", "Equipment"),
       ("<kbd>Ctrl</kbd> <kbd>`</kbd>", "Master Terminal (admins)"),
       ("<kbd>/</kbd>", "Search this guide while it's open, or Settings on the Settings page"))}
<p class="ng-small">"Go to" shortcuts only work for pages your account can open.</p>
"""),

    page("mobile", "Using Nova on Your Phone", "fa-mobile-screen", f"""
<h2>Using Nova on Your Phone</h2>
{lead("Nova works on phones and tablets. Open the same address in your phone's browser and sign in.")}
<ul>
  <li>Tap <b><i class="fas fa-bars"></i></b> (top left) to open the sidebar.</li>
  <li>Tap the <b>search icon</b> in the top bar for a full-width search.</li>
  <li>Arena alerts (wellness checks, help requests) appear at the <b>bottom</b> of the screen so they never cover the top bar.</li>
  <li>Wide tables scroll sideways inside their card.</li>
  <li>My Shift, the clock panel, handoff notes, Settings and the Master Terminal all work on phones. In this guide, tap
      <b>Contents</b> to see the folders.</li>
</ul>
{warn("Don't stay signed in on a shared device or one you don't control. Use <b>Log Out</b> in the account menu when you're done.", "fa-lock")}
"""),

    page("glossary", "Words You'll Hear Around the Arena", "fa-spell-check", f"""
<h2>Words You'll Hear Around the Arena</h2>
{lead("Short definitions of the words used in Nova and in this guide.")}
{table(("Word", "What it means"),
       ("<b>GGLeap</b>", "The program that runs the arena PCs: logins, screen locks and play time. Nova talks to GGLeap's cloud, "
                         "which only allows about 10,000 requests a day, so Nova shares one copy of the PC status between every page."),
       ("<b>Station / PC / machine</b>", "One gaming computer. Stations are grouped into Islands 1–5, the Stage and the Office PCs."),
       ("<b>Kiosk</b>", "The tall touch screen where visitors check in. The PC room kiosk has a station picker; the console room kiosk doesn't."),
       ("<b>Hold</b>", "When a visitor picks a PC at the kiosk, Nova saves it for them for a few minutes (10 by default) while they walk over."),
       ("<b>Admin Mode</b>", "A staff-only mode on a PC for maintenance. Purple in PC Manager."),
       ("<b>Tier</b>", "Varsity, JV or everyone else. A player's tier decides their wellness-check time limit and after-hours access."),
       ("<b>Wellness check</b>", "A friendly in-person check on someone who has been playing for a long stretch. See " +
        link("arena-staff/wellness-checks", "Wellness Checks") + "."),
       ("<b>Standing</b>", "The badge on a student's profile: Good standing, Warned or On hold."),
       ("<b>Watch list</b>", "The person can still check in, but staff get an alert when they do."),
       ("<b>Ban</b>", "The person can't check in at a kiosk. Set from Sign-in Protection or a profile."),
       ("<b>Suspension</b>", "Stronger than a ban: no kiosk, PC sign-in or bookings until an admin lifts it. Given by an admin, or "
                             "automatically after 3 refused wellness checks."),
       ("<b>Handoff note</b>", "A note one shift leaves for the next. See " + link("arena-staff/handoff-notes", "Handoff Notes") + "."),
       ("<b>Published schedule</b>", "A LionShift schedule a director has published. Drafts don't count for clock-in."),
       ("<b>WebClock</b>", "Purdue's official timekeeping site. Clocking in through Nova opens it for you."),
       ("<b>LionShift</b>", "The shift system: the Discord bot (LionShiftGG) and the LionShift pages in Nova."),
       ("<b>Signage</b>", "The arena TVs, and the page they show. Edited in the Signage Editor."),
       ("<b>Lavalink</b>", "The audio program LionBeatsGG needs to play music. If it's down, songs fail."),
       ("<b>Master Terminal</b>", "The admins' live console for the whole server."))}
"""),
]
