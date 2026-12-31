from ._h import steps, lead, tip, warn, fix, link, legend, good, bad, table, related, showme, page

_DOT = "<span class='ng-dot' style='background:{}'></span>"

PAGES = [
    page("live-feed", "Understanding the Live Feed", "fa-signal", f"""
<h2>The Live Feed</h2>
{lead("The <b>Live Feed</b> is the \"who's here today\" view. Every card is someone who checked in today, and it updates by itself "
      "every few seconds. Keep it open all shift.")}

<h3>The summary cards</h3>
{legend(("<b>Checked in today</b>", "Everyone so far, split into first visits and returning visitors"),
        ("<b>PCs in use</b>", "How many PCs are in use out of the total"),
        ("<b>Console room</b>", "Console-room visitors, playing or just visiting"),
        ("<b>Varsity &amp; JV</b>", "Team check-ins today"),
        ("<b>vs. a usual day</b>", "Busier or quieter than a normal day of the week at this time, for example <b>+20%</b>"))}

<h3>Reading a card</h3>
<ul>
  <li><b>Type tag:</b> <b>Varsity</b>, <b>JV</b>, <b>Staff</b>, <b>First visit</b> (we've never seen this email before) or <b>Guest</b>.</li>
  <li><b>Standing:</b> a <b>Warned</b> or <b>On hold</b> pill when the student isn't in good standing. Hover it to see why.</li>
  <li><b>Room</b> and <b>station</b>: <b>Island 2-3 · 1h 12m</b> while they're playing, <b>· held</b> while a PC is saved for them,
      <b>· left</b> once they've logged off.</li>
  <li><b>Checked in by [name]</b> and a shield icon: a staff member checked them in by hand.</li>
  <li><b>New</b> for the first 5 minutes after they arrive.</li>
  <li>Buttons on the card: copy the email, show their PC in PC Manager, open their profile.</li>
</ul>
<p>A purple <b>Station unlocked: Bypass admin from a kiosk</b> card means a staff member unlocked a PC from a kiosk's Admin Panel.</p>

<h3>Finding someone fast</h3>
<ul>
  <li><b>Search</b> (press <kbd>/</kbd>): a name, email, room or PC.</li>
  <li><b>Filter chips</b> with live counts: All, PC Room, Console, On a PC now, Varsity &amp; JV, First visit, Staff check-ins.</li>
  <li><b>Sort</b> by newest, oldest, name or room, and switch between <b>cards</b> and a <b>compact list</b>. Nova remembers your choice on that computer.</li>
</ul>

<h3>Banners that need you</h3>
{table(("Banner", "What to do"),
       ("<b>SUSPENDED student tried to check in: deny entry</b>", "Don't let them in. Politely explain they need to speak with a director. Don't discuss the reason in front of others."),
       ("<b>BANNED email tried to check in: deny entry</b>", "Don't let them in. Get a director if there's any trouble."),
       ("<b>Watch-listed guest checked in: keep an eye out</b>", "They're allowed in. Keep an eye on things, and file a report if something happens."),
       ("<b>Sign-in flagged</b>", "Something unusual, like repeated wrong names. Open the profile and check."),
       ("<b>Someone at [kiosk] needs help</b>", "Walk over and press <b>Dismiss</b>. See " + link("arena-staff/help-requests", "When a Kiosk Asks for Help") + "."))}
<p>Repeat attempts are grouped into one banner (<b>3 tries</b>). Once you dismiss a warning it stays dismissed on that computer for
2 days. Click <b>view profile</b> on a banner to open the student's record.</p>
{tip("A chime plays for banned or flagged sign-ins, and five beeps for a help request. Don't mute the desk computer during a shift.", "fa-bell")}

<h3>The side panels</h3>
<ul>
  <li><b>Arrivals today:</b> check-ins by hour, compared with a usual day.</li>
  <li><b>Bookings soon:</b> upcoming online bookings (if you can see Bookings).</li>
  <li><b>Kiosks:</b> whether each kiosk is online, with an <b>Unlock</b> button if one is locked.</li>
</ul>

<h3>Buttons</h3>
<ul>
  <li><b>Check In:</b> opens {link("arena-staff/manual-checkin", "Manual Check-In")} for when a kiosk can't be used.</li>
  <li><b>Clear:</b> resets the board, for example at the start of a shift. Nothing is deleted; the full history is in
      {link("arena-staff/activity-logs", "Activity &amp; Logs")}.</li>
</ul>
"""),

    page("pc-manager", "Using the PC Manager", "fa-desktop", f"""
<h2>PC Manager</h2>
{lead("A live map of every station in the arena, laid out like the real room (Islands 1–5, the Stage and the Office PCs). "
      "Click any station for full control.")}

<h3>The page</h3>
<ul>
  <li><b>Floor / List:</b> switch between the room map and a sortable list.</li>
  <li><b>Summary and chips:</b> counts of stations in use, available, reserved and offline.</li>
  <li><b>Search</b> a station or a student, and <b>filters</b>: All, In use, Available, Reserved, Offline, <b>Needs attention</b>.</li>
  <li>The <b>Live</b> label says when the map last updated. It updates faster while the arena is open. A yellow warning appears
      if the data is out of date (usually GGLeap being slow).</li>
</ul>
{tip("<b>Needs attention</b> lists stations left unlocked, disabled, in Admin Mode, being played without a kiosk check-in, or with a "
     "wellness check due. Check it at the start of your shift and before you leave. " + showme("attention"), "fa-triangle-exclamation")}

<h3>Station colors</h3>
{legend((_DOT.format("#34d399"), "Playing"),
        (_DOT.format("#e6d3a3"), "Varsity player"),
        (_DOT.format("#f97316"), "Reserved (picked at the kiosk, not logged in yet)"),
        (_DOT.format("#2dd4bf"), "Secured &amp; ready (locked, waiting for a check-in)"),
        (_DOT.format("#38bdf8"), "Open / unlocked"),
        (_DOT.format("#c084fc"), "Admin Mode or restarting"),
        (_DOT.format("#94a3b8"), "Disabled (out of service)"),
        (_DOT.format("#f87171"), "Offline"),
        (_DOT.format("#a5b4fc"), "Office PC"),
        ("<i class='fas fa-heart-pulse' style='color:#2dd4bf'></i>", "Wellness check due (ring around the station)"))}

<h3>What you can do with a station</h3>
<p>Click a station for its details, or right-click (long-press on a phone) for the menu. What's offered depends on the station's state:</p>
{table(("Action", "What it does"),
       ("<b>Open details</b>", "Who's on it, how long, how the session started, and the station's info"),
       ("<b>Student profile</b>", "Opens the player's profile"),
       ("<b>Check in student</b>", "Checks someone in to this station from your screen"),
       ("<b>End session</b>", "Logs the player off"),
       ("<b>Cancel hold</b>", "Releases a station someone picked at the kiosk but hasn't logged in to"),
       ("<b>Unlock</b> / <b>Lock</b>", "Opens the station without a check-in, or locks it behind the kiosk again"),
       ("<b>Restart</b> / <b>Power off</b>", "Restarts or turns off the PC"),
       ("<b>Admin mode</b>", "Turns it into a staff-only workstation. See " + link("arena-staff/admin-mode", "Admin Mode") + "."),
       ("<b>Disable (maintenance)</b> / <b>Re-enable</b>", "Takes a broken station out of service so nobody gets sent to it"))}
<p>Workers with full arena access also get <b>Select</b> (pick several stations, then Unlock, Lock, Restart or Shut down them together)
and <b>Lock idle</b> (locks every idle, unlocked station behind the kiosk).</p>

<h3>Wellness checks</h3>
<p>Stations with a wellness check due have a ring around them. Walk over, check on the student, and resolve it from the station's menu or the
Wellness Checks page. See {link("arena-staff/wellness-checks", "Wellness Checks")}.</p>
{warn("<b>Use this tool responsibly.</b> Every action in PC Manager is logged with your name. Ending or interfering with someone's session "
      "without a reason is not allowed, and abusing it means losing access and further disciplinary action.", "fa-user-shield")}
"""),

    page("symbols-buttons", "Nova Symbols & Buttons Explained", "fa-shapes", f"""
<h2>Symbols &amp; Buttons</h2>
{lead("A quick reference for the colors, badges and pills you'll see around Nova.")}
<h3>PC Manager station colors</h3>
{legend((_DOT.format("#34d399"), "Playing"), (_DOT.format("#e6d3a3"), "Varsity player"),
        (_DOT.format("#f97316"), "Reserved"), (_DOT.format("#2dd4bf"), "Secured &amp; ready"),
        (_DOT.format("#38bdf8"), "Open / unlocked"), (_DOT.format("#c084fc"), "Admin Mode / restarting"),
        (_DOT.format("#94a3b8"), "Disabled"), (_DOT.format("#f87171"), "Offline"),
        (_DOT.format("#a5b4fc"), "Office PC"))}
<h3>Student standing</h3>
{legend(("<i class='fas fa-circle-check' style='color:var(--success)'></i> <b>Good standing</b>", "No recent incidents, refusals, suspensions or bans"),
        ("<i class='fas fa-triangle-exclamation' style='color:var(--warning)'></i> <b>Warned</b>", "An incident report in the last 60 days, a wellness refusal since their last reset, or on the watch list"),
        ("<i class='fas fa-lock' style='color:var(--danger)'></i> <b>On hold</b>", "Suspended or banned. They can't check in."), cols=1)}
<h3>Live Feed tags</h3>
<ul>
  <li><b>Varsity</b> / <b>JV</b>: a team player (gold / blue card).</li>
  <li><b>First visit</b>: the first time Nova has seen this email. <b>Guest</b>: a returning visitor.</li>
  <li><b>Staff</b>: a staff check-in. A small <i class="fas fa-user-shield"></i> means a staff member checked them in by hand.</li>
  <li><b>System</b>: a station unlocked from a kiosk's Admin Panel.</li>
</ul>
<h3>Wellness check cards</h3>
{legend(("<b>Due</b>", "Go and check on them now"),
        ("<b>Flashing red</b>", "Under 5 minutes left (3 on a hold). Faster in the last minute."),
        ("<b>Solid red</b>", "The station locked itself, or a report is required"),
        ("<b>On hold</b>", "You started a hold while you look for the student"))}
<h3>Kiosks</h3>
<ul>
  <li><b>Online / Offline</b>: whether the kiosk is connected right now.</li>
  <li><b>Locked</b> (red): locked after failed attempts. Press <b>Unlock</b>.</li>
  <li><b>Reload</b>: reloads that kiosk's screen remotely.</li>
</ul>
<h3>Clock panel badges</h3>
<ul>
  <li><b>Starts in 25m</b> / <b>Started 4m ago</b>: timing for your shift.</li>
  <li><b>Late by 12m</b> (red): past the late-alert time.</li>
  <li><b>Ends in 2h 50m</b> (green): while you're on shift.</li>
</ul>
<h3>Settings (admins)</h3>
<ul>
  <li><b>(i)</b>: what a setting does, its default, allowed values and when it takes effect.</li>
  <li><b>CUSTOM</b>: changed from the default. <i class="fas fa-rotate-left"></i> resets it.</li>
  <li><b>UNSAVED</b>: changed but not saved yet.</li>
  <li><b>Green / red dots</b> next to bot names: running / offline.</li>
</ul>
"""),

    page("admin-mode", "What Is Admin Mode & How to Activate It", "fa-user-gear", f"""
<h2>Admin Mode</h2>
{lead("<b>Admin Mode</b> ends any player session on a PC and turns it into a staff-only workstation until it's restarted. "
      "Use it for maintenance, updates, or approved office tasks.")}
<h3>How to turn it on</h3>
<p><b>From PC Manager</b></p>
{steps("Open <b>Arena Staff → PC Manager</b>.",
       "Right-click (or long-press) the station.",
       "Choose <b>Admin mode</b> and follow the prompts to log in.")}
<p><b>On the PC itself</b></p>
{steps("Go to the GGLeap machine you want to use.",
       "Press <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>Shift</kbd> <kbd>U</kbd> together.",
       "Log in with your staff GGLeap credentials when the Admin Mode prompt appears.")}
<p>A station in Admin Mode is purple in PC Manager and isn't available to players until it's restarted.</p>
<h3>Where to use it</h3>
<ul>
  <li><b>Use the student worker machine</b> for routine office work whenever you can.</li>
  <li><b>Stage PCs:</b> fine when needed for an authorized task.</li>
  <li><b>Island PCs: don't</b> use Admin Mode on them.</li>
  <li>Any other station: only when specifically authorized.</li>
</ul>
{warn("When you're done, restart the machine so it goes back to the normal player screen.", "fa-rotate")}
"""),

    page("wellness-checks", "Wellness Checks — How They Work", "fa-heart-pulse", f"""
<h2>Wellness Checks</h2>
{lead("When someone has been playing for a long stretch, Nova asks a staff member to check on them in person. "
      "It's about well-being, not punishment: a quick, friendly conversation.")}

<h3>When a check comes due</h3>
{table(("Player", "Check after"),
       ("<b>Varsity</b>", "4 hours of continuous play"),
       ("<b>JV</b>", "3 hours"),
       ("<b>Everyone else</b>", "2 hours"))}
<p>Checks only happen while the arena is open. A new check-in always starts a fresh timer.</p>

<h3>The Wellness Checks page</h3>
<ul>
  <li><b>Needs action:</b> checks due now, most urgent first. {showme("wellness")}</li>
  <li><b>Coming up:</b> who will be due in the next 30 minutes, so you can plan your walk around. (Admins can change how far ahead it looks.)</li>
  <li><b>History:</b> today's resolved checks. Every check is also saved permanently on the student's profile.</li>
  <li>The page updates itself every few seconds. Text you're typing is kept. The <b>Live</b> pill turns amber if updates pause and
      red if you've been signed out (click it to reload).</li>
  <li><b>How wellness checks work</b> at the top opens a short explanation.</li>
</ul>
<p>Alerts also appear on every Arena Staff page and stay as you move between pages. Only a brand-new check plays the sound.</p>

<h3>Doing the check</h3>
{steps("<b>Go to the station in person.</b> Are they taking breaks, drinking water, keeping up with classes? Keep it a normal chat.",
       "Back in Nova, press one of the buttons on the check's card. You have a <b>15-minute grace period</b> from when it's due.",
       "If nobody resolves it in time, the station <b>locks itself</b> and tells the student to see the student worker on duty. "
       "The card turns solid red: <b>The time ran out, so the station locked itself. Do the check now to unlock it.</b>")}

<h3>The four buttons</h3>
{table(("Button", "Use it when", "What happens"),
       ("<b>Completed</b>", "You talked and everything's fine", "Write what you talked about (required). Their timer starts fresh, and the station unlocks if it had locked."),
       ("<b>Push back</b>", "They're mid-match and you don't want to interrupt", "Choose when to check again (5 to 480 minutes; 15 is the default) and give a reason. "
        "Allowed <b>once per check</b>; after that only an admin can push it back again. Unlocks the station if it had locked. Not a refusal."),
       ("<b>Unable to complete</b>", "The student isn't there", "Pick a reason and press <b>Start hold</b> (below)."),
       ("<b>Refused</b>", "They wouldn't engage, ignored you or walked away", "Describe what happened (required). Their session ends and the refusal is recorded. Then file an incident report."))}

<h3>Unable to complete: the hold reasons</h3>
{table(("Reason", "Hold", "If they come back", "If they don't"),
       ("<b>Student is not at Machine</b>", "30 minutes. The station locks with a \"station has been inactive\" message.",
        "Press <b>Student is back: complete</b> and log the check", "Their session ends and the check is marked <b>completed</b> under the "
        "Leaving the Arena policy. <b>Not a refusal.</b>"),
       ("<b>Student is at bathroom</b>", "10 minutes. The station locks.", "Press <b>Student is back: complete</b>",
        "It <b>becomes a refusal</b> and needs a report (below)"),
       ("<b>Student is in class</b>", "10 minutes. The station locks.", "Press <b>Student is back: complete</b>",
        "It <b>becomes a refusal</b> and needs a report (below)"))}
<p>While a check is on hold you can still press <b>Student is back: complete</b> or <b>Refused</b>. A hold can't be pushed back.</p>
<p>When a bathroom or class hold runs out, the card says <b>Became a refusal</b> and shows a <b>Required refusal report</b> with two boxes,
<b>What happened?</b> and <b>What steps did you take?</b> Fill them in and press <b>Submit report &amp; end session</b>. Directors are notified.</p>

<h3>Writing it up</h3>
{good("", "<b>Completed</b><br>\"Checked on [Name] at Island 3. They'd been playing just over 2 hours, said they were doing fine, grabbed some water "
          "while we talked, and plan to take a real break after this match. No concerns.\"")}
{bad("", "<b>Completed</b><br>\"ok\"", "Too vague to help anyone later. Write what was actually said.")}
{tip("After a refusal or an auto-locked station, the card in History has a <b>File incident report</b> button that fills the report in for you. "
     "Check it, add what happened, and submit.", "fa-file-shield")}

<h3>Three refusals means a suspension</h3>
<p>On a student's <b>3rd refusal</b>, Nova <b>suspends</b> their arena access automatically. You don't need to do anything extra. Nova:</p>
<ul>
  <li>ends their session, locks the station, and cancels their upcoming bookings;</li>
  <li>blocks kiosk check-in, PC sign-in and booking until the suspension is lifted;</li>
  <li>emails the student that they need to meet with a director of the PNW Esports Program (<b>Shaun Doyle</b> or <b>Jinai Gordon</b>);</li>
  <li>emails the directors a summary, and rings the directors' and admins' bell in Nova.</li>
</ul>
<p>Once they've met with a director, an admin opens the profile and presses <b>Lift Suspension</b>, which also resets their wellness strikes.</p>

<h3>At closing time</h3>
<p>When the arena closes, any check still waiting is cancelled. The exception is a hold that already became a refusal: that one
stays until its report is filed.</p>
{warn("<b>Wellness checks are about students' well-being</b>, and every one is logged permanently and reviewed by Director Shaun Doyle and "
      "Jinai Gordon. Do every check in person and write an accurate, descriptive note. Missed checks notify the directors, including who "
      "was on shift. Not doing them properly can lead to disciplinary action, up to and including termination.", "fa-user-shield")}
"""),

    page("incident-reports", "Filing an Incident Report — Do's & Don'ts", "fa-file-shield", f"""
<h2>Filing an Incident Report</h2>
{lead("Reports keep everyone safe and informed. A small, unwritten problem can turn into a big one, and a report means the next "
      "shift is ready if it happens again. <b>Don't quietly handle something and move on: write it down.</b>")}
<h3>You must file a report for</h3>
<ol>
  <li>Rule breaks or disruptive behavior (for example, someone too loud who was asked to leave)</li>
  <li>Arguments, altercations or fights</li>
  <li>Damaged equipment or hardware problems</li>
  <li>Refused wellness checks, and stations that locked because a check wasn't done</li>
</ol>
<h3>How to file one</h3>
{steps("Go to <b>Arena Staff → Incident Reports → New Report</b>, or press <b>File report</b> on the student's profile.",
       "Add a clear <b>title</b>, the <b>type</b> and <b>severity</b>, and <b>who was involved</b> (this links the report to their profile).",
       "Write a <b>factual description</b>: what happened, when, where, and what you did.",
       "Attach a photo if it helps (damage, for example), then submit.")}
{good("", "<b>Title:</b> Verbal altercation at Island 3<br><b>Description:</b> \"At 4:15 PM, [Name] raised their voice at another student over a game. "
          "I asked both to calm down. [Name] apologized and the other student stepped away for about 10 minutes. No further problems. "
          "Recommend a reminder about arena conduct if [Name] visits again.\"", "Specific, factual, says what staff did, no opinions.")}
{bad("", "<b>Title:</b> some kid was being annoying<br><b>Description:</b> \"this guy was being really rude lol\"", "Vague, no name or time, no action taken, unprofessional.")}
<h3>Severity</h3>
{table(("Severity", "Use for"),
       ("<b>Low</b>", "A minor reminder about the rules. Nothing more needed."),
       ("<b>Medium</b>", "Disruptive behavior that needs follow-up."),
       ("<b>High</b>", "A safety concern, damage, or a repeat offense. <b>Tell a full-time staff member right away</b>, as well as filing."))}
<h3>Working with reports</h3>
<ul>
  <li>Click a report to open it full screen: details, timeline, attachments, and other reports about the same person.</li>
  <li><b>Comments:</b> add follow-ups in the comment thread instead of editing the original. You can edit or delete your own comments.</li>
  <li>Changes to severity or status are recorded in the report's <b>timeline</b>.</li>
  <li><b>Resolve</b> a report with a short closing note once it's handled.</li>
  <li>Print a report, or save it as a PDF, from its menu.</li>
</ul>
{tip("New reports notify the directors (in the Nova bell, and by email if they've set that up). Questions about an incident go to "
     "Director <b>Shaun Doyle</b>.", "fa-bell")}
{warn("<b>Every report is logged with your name and the date, kept permanently, and seen by the directors.</b> Filing reports is a "
      "required part of the job.", "fa-scale-balanced")}
"""),

    page("student-profiles", "Student Profiles, Time Tracking & Unbanning", "fa-address-card", f"""
<h2>Student Profiles</h2>
{lead("Everyone who checks in gets a profile. Open <b>Arena Staff → Students</b>, or search from the top bar, and click a name to see their full record.")}

<h3>Finding students</h3>
<ul>
  <li>Search by name or email (the top-bar search works from any Arena page).</li>
  <li>Filter with the dropdown or the summary cards: <b>All</b>, <b>Banned</b>, <b>Watch List</b>, <b>Suspended</b>.</li>
</ul>

<h3>What's on a profile</h3>
<p>The header shows their name, email and <b>standing</b> (Good standing, Warned or On hold; hover to see why).
A gold card with a green check next to the name means Nova has their Pride Card saved, so they can scan it to check in. Hover over it (or tap it) to see when it was saved and last scanned. Below it, a stat strip
(visits, total play time, sessions, average session, top station, first and last seen) and tabs:</p>
<ul>
  <li><b>Overview:</b> most-used station, latest note and recent sessions.</li>
  <li><b>Systems:</b> time on each machine and the full login and logout history.</li>
  <li><b>Visits</b>, <b>Notes</b>, <b>Incidents</b>, <b>Wellness</b> and <b>Equipment</b>, each with a count.</li>
</ul>
<p>Use the full-screen button for a bigger view, or print a one-page report (or save it as a PDF).</p>

<h3>Buttons on the profile</h3>
{table(("Button", "What it does", "Who has it"),
       ("<b>File report</b>", "Starts an incident report about this student", "Staff who file reports"),
       ("<b>Email</b>", "Sends the student an email from Nova. See " + link("arena-staff/emailing-students", "Emailing a Student") + ".", "Student workers, supervisors, directors"),
       ("<b>Ban</b> / <b>Unban</b>", "Blocks or restores kiosk check-in", "Staff with ban access"),
       ("<b>Reset Wellness Strikes / Ban</b>", "Clears refusal strikes and any ban", "Full arena access"),
       ("<b>Suspend</b> / <b>Lift Suspension</b>", "Suspends or restores all arena access", "Admins"))}
<p>The <b>More</b> menu has:</p>
<ul>
  <li><b>Copy email address</b> and <b>Email student</b>.</li>
  <li><b>Edit name or email:</b> fixes their details on every record at once. This is how you fix a wrong name for the
      {link("arena-staff/name-check", "name check")}.</li>
  <li><b>Reset saved card:</b> makes the kiosks forget the student's Pride Card. Use it when a card was saved to the wrong person
      or a student got a new card. On their next scan they enter their name and email once. See {link("arena-staff/pride-card", "Pride Card Check-In")}.</li>
  <li><b>Clear incident reports</b>, <b>Clear suspension history</b>, <b>Clear wellness checks</b> (admins and directors only).</li>
  <li><b>Delete record</b> (staff who manage students).</li>
</ul>

<h3>Suspensions (admins)</h3>
<p>Write the reason (the student sees it), then choose whether to email them, cancel their upcoming bookings and end their current session.
A suspension is stronger than a ban:</p>
<ul>
  <li>They can't check in at a kiosk, sign in on a PC, use a booking code or book online.</li>
  <li>Staff can't check them in or book for them, and their email can't be changed while they're suspended.</li>
  <li>The profile shows a red <b>Account suspended</b> banner.</li>
</ul>
<p>Once they've met with staff, an admin presses <b>Lift Suspension</b>, adds an optional note, and can email the student that their access is
back. Every suspension stays in the profile's <b>Suspension History</b>.</p>
{tip("When a suspended student tries to check in, the Live Feed shows <b>SUSPENDED student tried to check in</b>. The kiosk only tells them "
     "to see the front desk; it never shows the reason.", "fa-user-lock")}
{warn("<b>Don't delete and remake a student's record</b> to fix a problem. It wipes their history and throws off the arena's numbers. "
      "Use <b>Edit name or email</b> instead.", "fa-chart-line")}
"""),

    page("emailing-students", "Emailing a Student", "fa-envelope", f"""
<h2>Emailing a Student</h2>
{lead("You can email a student straight from their profile, for example about a lost item, a booking, or a follow-up a director asked for.")}
{steps("Open the student's profile and press <b>Email</b> (or the mail icon next to their address, or <b>More → Email student</b>).",
       "Under <b>Start from</b>, pick a template or write your own.",
       "Fill in the <b>Subject</b> (up to 150 characters) and <b>Message</b> (up to 4,000).",
       "Check the <b>Preview</b> tab. Nova adds <b>Hi [first name],</b> at the top and signs it <b>Best regards, [your name]</b>.",
       "Send it.")}
<ul>
  <li>The email asks the student not to reply and points them to the arena's address, <b>pnwesports@purdue.edu</b>.</li>
  <li>Every email is recorded in the delivery log with your name.</li>
</ul>
{warn("Keep emails short, polite and about arena business only. Don't email a student about an incident or a suspension unless a director "
      "asked you to; those come from the directors.", "fa-envelope-open-text")}
{tip("Keep the subject plain. Purdue's email filter is strict, and an \"Urgent\"-style subject can stop the email arriving.", "fa-filter")}
"""),

    page("team-checkin", "Team Check-In (Varsity & JV After-Hours)", "fa-medal", f"""
<h2>Team Check-In</h2>
{lead("Approved Varsity and JV players can check in for after-hours practice with the <b>Team Check-In</b> button on any kiosk. "
      "It stays available even when the arena is closed.")}
<ul>
  <li><b>Varsity</b> players can pick any Island <b>or Stage</b> station.</li>
  <li><b>JV</b> players can pick any Island station, but <b>not the Stage</b>.</li>
</ul>
<h3>Scan first, or sign in manually</h3>
{steps("The player taps <b>Team Check-In</b>. The kiosk asks them to <b>Scan your Pride Card</b> (the barcode in the PNW Life app).",
       "Nova matches the card to the <b>PUID on their Varsity registration</b> (it's copied onto their roster entry). If they've "
       "saved their card at a normal check-in before, that works too.",
       "The kiosk says <b>Welcome back, NAME!</b> with their roster details: Varsity or JV, their game, their team and a Captain tag, "
       "and <b>PCs you can use</b> (Varsity: Stage and Island; JV: Island, with Stage shown as Varsity only). "
       "<b>Not you? Start over</b> is right there.",
       "<b>Continue</b> (or wait a few seconds): on a PC kiosk they pick a station; on the console kiosk they're checked in.")}
<p><b>Arena closed?</b> Players can also just scan at the closed screen: a short welcome plays (name, team and PCs they can use),
then the station picker opens. <b>Arena open?</b> A team player's normal scan shows the same PCs line on the options screen,
with a <b>Team Check-In</b> button for a Stage PC.</p>
<p><b>Sign in manually</b> under the scanner opens the old form (first name, last name, Purdue email), and <b>Scan my Pride Card
instead</b> goes back. Check-ins made with a card show the gold card icon on the Live Feed.</p>
<p>Access comes from the team rosters in Team Manager: a player removed from a roster, or marked inactive, loses access.</p>
{tip("<b>A player can't check in?</b> Their details probably don't match the roster, or they aren't on it. Ask them to contact the "
     "director to fix their roster info, or to complete a new Varsity registration.", "fa-user-check")}
{fix("The scan says \"We couldn't find this Pride Card on a team roster\".",
     "The PUID on their roster is missing or different (the PUID question on the Varsity form is optional). They can sign in manually "
     "now; a director can add or fix the PUID on their roster profile in Team Manager.")}
{fix("The scan says \"Your spot on the team roster isn't active\".", "Their roster entry is set to inactive. A director can change it in Team Manager.")}
{warn("A suspended or kiosk-banned player can't use Team Check-In either, scanned or typed, even if they're on a roster. "
      "The kiosk says their access is on hold, and the attempt shows on the Live Feed.", "fa-user-lock")}
"""),

    page("manual-checkin", "Manual Check-In (When a Kiosk Is Down)", "fa-user-plus", f"""
<h2>Manual Check-In</h2>
{lead("If a kiosk is offline, locked or unusable, or a visitor is stuck on the name check, check them in yourself so nobody waits.")}
{steps("Go to <b>Arena Staff → Live Feed</b> and press <b>Check In</b>. " + showme("checkin"),
       "Enter their <b>full name</b> (required). Email is optional but strongly recommended: it's how repeat visits and Varsity/JV status are matched.",
       "Pick the kiosk or room they're at and, if you like, a reason (practice, meeting, tour, tournament…).",
       "Press <b>Check In</b>. They appear on the Live Feed straight away with <b>Checked in by [your name]</b>.")}
{warn("Manual check-in only <b>records</b> the visit. It doesn't unlock a PC. To give them a station, use <b>Check in student</b> or "
      "<b>Unlock</b> on that station in PC Manager.", "fa-desktop")}
{tip("Suspended students can't be checked in, even manually.", "fa-user-lock")}
"""),

    page("equipment", "Equipment Check-Out & Returns", "fa-headset", f"""
<h2>Equipment Check-Out &amp; Returns</h2>
{lead("<b>Arena Staff → Equipment</b> tracks every controller, headset, cable and console, and updates live for every worker.")}
<h3>At a glance</h3>
<p>The cards at the top show what's <b>available</b>, <b>checked out</b>, how many <b>IDs are at the desk</b>, what's in <b>arena use</b> and
anything <b>missing</b>. Click a card to jump to that list.</p>
<ul>
  <li><b>Equipment:</b> a card per item with its stock and <b>Who has it</b> right now.</li>
  <li><b>Checked Out:</b> who has what and for how long. The timer turns amber after 4 hours, and red after 24 hours or overnight.</li>
  <li><b>Arena Use:</b> items pulled for the arena itself (events, stage setup). Just give a reason; no ID needed.</li>
  <li><b>Reports</b> and <b>Activity Log:</b> missing or stolen reports, and the full history including every note.</li>
</ul>
<h3>Checking something out</h3>
{steps("Find the item and press <b>Check Out</b>.",
       "<b>Who's borrowing it?</b> Pick their student profile. Whoever is on a PC right now is listed first, or search by name or email.",
       "<b>Take their ID.</b> Choose the ID type, type the number, then <b>physically take the ID</b> and tick <b>I have their ID in hand</b>. Nova won't check anything out without it.",
       "<b>What's it for?</b> Pick the purpose and add a note if anything's worth knowing (a loose cushion, when they'll bring it back).",
       "Keep the ID at the desk. The card under Checked Out shows <b>ID at desk</b> until everything is returned.")}
{warn("No ID, no equipment. Every checkout needs a physical ID held at the desk.", "fa-id-card")}
<h3>Returns</h3>
{steps("Press <b>Check In</b> on their card under Checked Out (it always closes the right record).",
       "Check the condition (<b>Good</b>, <b>Minor wear</b> or <b>Damaged</b>) and add a note if needed. Damaged? File an incident report too.",
       "<b>Hand their ID back</b>, then tick <b>I handed back their ID</b>. Nova won't finish the return until you do.")}
<p><b>Partial returns</b> are fine (1 of 2 controllers, for example). Keep the ID until the rest comes back; Nova reminds you.</p>
<h3>Notes for the next worker</h3>
<p>Every checkout and arena-use card has a <b>notes thread</b>. Type in <b>Add a note</b> and press Enter. Every worker sees it with your
name and the time. Notes also appear in the Activity Log, and the search box searches them.</p>
<h3>At closing time</h3>
<p>From <b>30 minutes before closing</b>, every item still checked out or pulled for arena use goes on the closer's <b>My Shift</b> list
under <b>Before you clock out</b>, one task each, tagged <b>Equipment</b>. The closer can't clock out in Nova until each one is dealt with:</p>
<ul>
  <li><b>It comes back:</b> check it in here as usual. The closer's task ticks itself off.</li>
  <li><b>It isn't coming back tonight</b> (the student already left): keep their ID at the desk if you have it, and check the task off. Nova adds a note
      to the checkout, <i>Still out at closing</i>, with the closer's name, so a director can follow up.</li>
</ul>
<p>Nova never emails the student about it. Following up is done by hand. If two closers are on, checking it off for one checks it off for both.</p>
<p>Ten minutes after the arena closes, if anything is still out, Nova also puts a notification in the <i class="fas fa-bell"></i> bell listing
what's out, who has it, and how many IDs are still at the desk. Click it to go straight to Checked Out.</p>
{tip("An item can't be removed from inventory while any of it is checked out.", "fa-box")}
"""),

    page("activity-logs", "Activity & Sign-in Logs", "fa-chart-line", f"""
<h2>Activity &amp; Sign-in Logs</h2>
{lead("<b>Arena Staff → Activity &amp; Logs</b> has two views. Use the date range at the top (today, 7, 30 or 90 days, this year, all time, or custom) and the kiosk filter for both. It opens on <b>This year</b>.")}
<h3>Overview</h3>
<ul>
  <li><b>Stat strip:</b> total sign-ins (with the change from the previous period), unique people, sign-ins per open day, visits per person, busiest day and peak hour.
    The line under the page title also shows the <b>all-time</b> total.</li>
  <li><b>Sign-ins chart:</b> Guests, Varsity and Staff, with a 7-day average line and a Daily/Weekly switch.</li>
  <li><b>Counted before Nova:</b> some days at the start of the fall 2026 semester (Aug 23 and Aug 25–28) had more check-ins than the kiosk recorded.
    Those extra check-ins were added as day totals and show as a gray part of the bar. They count in the totals and the busiest day, but they aren't tied
    to anyone, so they don't appear in All entries, profiles, leaderboards or exports, and they drop out when you search or filter by kiosk, type or station.</li>
  <li><b>New year:</b> <b>This year</b> starts over on January 1. Nothing is deleted: pick <b>All time</b>, or a custom range, to see earlier years.</li>
  <li><b>Who's coming:</b> visit types, new vs. returning, repeat rate and rules accepted.</li>
  <li><b>When it's busy:</b> a day-by-hour heatmap with the peak times.</li>
  <li><b>Arena floor:</b> a map of the islands and Stage colored by use. Click a seat for its history.</li>
  <li><b>Highlights</b>, <b>Top visitors</b>, the <b>Student Activity</b> table and <b>Replay a Day</b>.</li>
</ul>
<h3>All entries</h3>
<ul>
  <li>Search by name or email, and filter by <b>type</b> (Guest, Varsity, JV, Staff) and <b>station</b>. Active filters show as chips you can clear.</li>
  <li>Sort by newest, oldest or name, grouped by day. Page through or press <b>Show all</b>.</li>
  <li>Click a name for their profile, or a station to filter by it.</li>
  <li><b>Export:</b> CSV, or an <b>Excel</b> workbook with summary, check-ins, students and machines sheets.</li>
</ul>
"""),

    page("arena-tvs", "The Arena TVs: What Staff Should Know", "fa-tv", f"""
<h2>The Arena TVs</h2>
{lead("The TVs show the arena's signage: live PC counts, hours, weather, events, leaderboards and music. They run themselves. "
      "This page covers what's on them and what to do when one misbehaves.")}

<h3>What's on the screen</h3>
{table(("Part", "What it shows"),
       ("<b>Header</b>", "The arena name, the time and date, and live counters: Available, In Use, Reserved, Offline, Consoles and Total PCs"),
       ("<b>Slides</b>", "Announcements, pictures and videos chosen in the Signage Editor"),
       ("<b>Arena Hours</b>", "Today's hours. It takes turns with a <b>closing countdown</b> ring (\"Closes in 2h 14m\", yellow in the last hour, red "
        "in the last 15 minutes) and <b>How to check in</b> in three steps. When closed: \"Opens tomorrow at 10 AM\"."),
       ("<b>Weather</b>", "Current weather with <b>Feels Like</b>. It takes turns with QR codes to <b>book a PC</b> and <b>join the Discord</b>."),
       ("<b>Events</b>", "Upcoming Discord events and announcements. Takes turns with the <b>leaderboards</b>: Most Visits, Longest Sessions and "
        "<b>Most Popular Games</b>."),
       ("<b>Ticker and sponsors</b>", "Scrolling news and sponsor logos along the bottom"),
       ("<b>Arena Radio</b>", "Background music from a YouTube playlist"))}

<h3>Opening and closing</h3>
<ul>
  <li>The TVs are programmed to turn on at opening time and off at closing time.</li>
  <li>The TVs show a warning 30 minutes and 15 minutes before closing, then a <b>Closed</b> screen at closing time. <b>How to check in</b>
      disappears once the kiosks stop taking new PC sign-ins.</li>
  <li>The closer's task list includes checking that the TVs are off. Turn off any that stayed on with the remote.</li>
</ul>

<h3>Music</h3>
<p>Arena Radio starts by itself, loops all day, and comes back within seconds if YouTube hiccups. If a TV is silent after it turns on,
press any button on its remote once (OK works); some TVs won't play sound until someone presses a key. The volume is set in the
Signage Editor, so leave the TV's own volume where it is.</p>

<h3>The leaderboards</h3>
<ul>
  <li><b>Most Visits</b> and <b>Longest Sessions</b> come from kiosk check-ins. Names are shortened (for example \"Alex R.\").</li>
  <li>Banned and suspended students never appear. Several check-ins on the same day count as one visit.</li>
  <li>The boards <b>start over each semester</b>: Spring from Jan 1, Summer from Jun 1 and Fall from Aug 1 (the same dates as the
      kiosk ranks). Until 3 students have checked in, the visit and session boards stay hidden and Most Popular Games still shows.</li>
  <li><b>Most Popular Games</b> is the top 5 from GGLeap, refreshed once a day.</li>
</ul>
{tip("<b>A student doesn't want to be on the TV?</b> Tell a supervisor or admin. They can hide that student in the Signage Editor "
     "(Leaderboard → Hide a Student), and it takes effect within a minute.", "fa-user-slash")}

<h3>When a TV misbehaves</h3>
{fix("A TV says Be right back", "The server is restarting. Leave the TV alone: it carries on by itself when the server is back, usually in 3 to 4 minutes. "
     "Refreshing it or turning it off and on early only shows an error page.", "fa-hourglass-half")}
{fix("A TV is frozen or showing an old version", "Ask a supervisor or admin to reload it from the <b>Screens</b> list in the Signage Editor "
     "(or <b>Reload All</b>). You can also turn the TV off and on again.", "fa-rotate")}
{fix("No music", "Press any button on the remote once. Still silent? Check the TV isn't muted, then tell a supervisor.", "fa-volume-xmark")}
{fix("A TV is black during open hours", "Turn it on with the remote. If it turns itself off again, tell a director; its on/off timer may need changing.", "fa-power-off")}
{fix("Something on screen is wrong (hours, an event, a typo)", "Tell a supervisor or admin. Content is changed in the Signage Editor. "
     "See " + link("admins/signage-editor", "The Signage Editor") + ".", "fa-pen")}
{related(("admins/signage-editor", "The Signage Editor (supervisors &amp; admins)"),
         ("troubleshooting/signage-troubleshooting", "Troubleshooting the TVs"),
         ("admins/signage-tv-displays", "Signage TV Displays (team notes)"))}
"""),
]
