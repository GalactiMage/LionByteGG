from ._h import steps, lead, tip, warn, fix, link, legend, good, bad, table, related, showme, page

PAGES = [
    page("first-shift", "Your First Shift: Start Here", "fa-flag-checkered", f"""
<h2>Your First Shift: Start Here</h2>
{lead("New to the arena team? Read this page before your first shift. It covers what has to be set up for you, "
      "what you'll do, and which pages to read next.")}

<h3>Before your first shift</h3>
<p>A few things have to be in place before Nova will let you clock in. Your director sets them up; you just need to check.</p>
{table(("What", "Who sets it up", "How you can tell"),
       ("Hired by Purdue HR", "Purdue HR, through your director", "You can sign in to Purdue WebClock"),
       ("A Nova account", "An admin (Users &amp; Groups)", "You can log in to Nova and see <b>Arena Staff</b>"),
       ("Your Nova account linked to LionShift", "An admin (Settings → LionShift → Worker Accounts)",
        "<b>My Shift</b> shows your shifts instead of \"Your account isn't linked yet\""),
       ("The student worker role in Discord", "A director", "You can use the LionShift buttons in the shift channel"),
       ("Your shifts on a published schedule", "Your director, in LionShift", "Your shifts appear in <b>Team schedule</b> on My Shift"))}
{tip("You'll also be given the <b>staff passcode</b> for the kiosks. Keep it to yourself. Never tell it to a student, "
     "even a friend, and never type it where someone can watch.", "fa-key")}

<h3>What the job is</h3>
<ul>
  <li><b>Be at the desk.</b> The arena is never left unattended during open hours.</li>
  <li><b>Help people check in</b> at the kiosks, and check them in yourself when a kiosk can't
      ({link("arena-staff/manual-checkin", "Manual Check-In")}).</li>
  <li><b>Keep the PCs working</b> with {link("arena-staff/pc-manager", "PC Manager")}: unlock stations, restart a stuck PC,
      take a broken one out of service.</li>
  <li><b>Do wellness checks</b> when Nova asks ({link("arena-staff/wellness-checks", "Wellness Checks")}).</li>
  <li><b>Lend out equipment</b> against a student ID ({link("arena-staff/equipment", "Equipment")}).</li>
  <li><b>Write things down:</b> incident reports for anything that goes wrong, handoff notes for the next shift.</li>
</ul>

<h3>Read these next, in this order</h3>
{steps(link("arena-staff/shift-routine", "A Shift, Start to Finish") + ": the routine, from clocking in to locking up.",
       link("arena-staff/common-sense", "Common Sense &amp; Expectations") + ": the ground rules.",
       link("arena-staff/my-shift", "My Shift") + " and " + link("arena-staff/clock-in-out", "Clocking In &amp; Out") + ".",
       link("arena-staff/live-feed", "The Live Feed") + " and " + link("arena-staff/pc-manager", "PC Manager") + ": the two pages you'll have open all shift.",
       link("arena-staff/wellness-checks", "Wellness Checks") + " and " + link("arena-staff/incident-reports", "Incident Reports") +
       ": both are required, and both are checked by the directors.",
       link("arena-staff/help-requests", "When a Kiosk Asks for Help") + " and " + link("arena-staff/kiosk-admin-panel", "The Kiosk Admin Panel") + ".")}
{tip("Press <b>New window</b> at the top of this guide to open it in its own window. Put it beside Nova and follow "
     "the steps while you do the real thing. It stays on whatever page you were reading.", "fa-up-right-from-square")}

<h3>Who to ask</h3>
{table(("For", "Ask"),
       ("Your schedule, shifts, trades, policy questions", "Your director"),
       ("An incident, a suspension, anything serious", "Director <b>Shaun Doyle</b> (or <b>Jinai Gordon</b>)"),
       ("Nova, the kiosks, the TVs or a bot not working", "<b>Jay (Mage)</b>"),
       ("A quick \"how do I…\"", "A teammate on shift, or search this guide"))}
"""),

    page("shift-routine", "A Shift, Start to Finish", "fa-route", f"""
<h2>A Shift, Start to Finish</h2>
{lead("What a normal shift looks like, in order. Your task list on My Shift is the official checklist; this page "
      "explains the routine around it.")}
{tip("Shift roles are <b>Opener</b>, <b>Mid-Shift</b> and <b>Closer</b>. Directors edit each role's tasks, so if this page and "
     "your task list ever disagree, follow the task list.", "fa-list-check")}

<h3>1. Clocking in</h3>
{steps("Arrive a few minutes early, but clock in at your shift time, not before.",
       "Open " + link("arena-staff/my-shift", "My Shift") + " and press <b>Clock in</b>. Purdue WebClock opens; clock in there, then press <b>Done, I've clocked in</b>.",
       "Read the <b>handoff notes</b> on My Shift. Press <b>Got it</b> on each one so the last shift knows you saw it.",
       "Open the <b>Live Feed</b> and <b>PC Manager</b> in two tabs. You'll use them all shift.")}

<h3>2. Opening the arena (Opener)</h3>
<ul>
  <li>Turn on the monitors and PC stations.</li>
  <li>Log in to Nova and check in <b>PC Manager</b> that every station is online and working. A station that won't come
      online, or a broken mouse or headset: take it out of service and leave a handoff note.</li>
  <li>Make sure every headset is at its assigned station.</li>
  <li>Check both kiosks show their start screen. They turn on by themselves when their PC starts. See
      {link("arena-staff/starting-a-kiosk", "Starting Up a Kiosk")}.</li>
  <li>The TVs turn themselves on at opening time. If one is dark or frozen, see {link("arena-staff/arena-tvs", "The Arena TVs")}.</li>
  <li>Unlock and open the arena door.</li>
</ul>

<h3>3. During the shift (everyone)</h3>
<ul>
  <li><b>Watch the Live Feed.</b> Greet people as they arrive. A red banner means a banned or suspended person tried to
      check in: don't let them in, and get a director involved if needed.</li>
  <li><b>Answer kiosk help requests</b> right away. They beep on your screen. See {link("arena-staff/help-requests", "When a Kiosk Asks for Help")}.</li>
  <li><b>Do wellness checks</b> as they come due, in person, and write a real description.</li>
  <li><b>Lend equipment</b> only against a physical ID held at the desk.</li>
  <li><b>File an incident report</b> for rule breaks, arguments, damage and refused wellness checks.</li>
  <li><b>Never leave the arena unattended.</b> If you need to step out, wait until another worker is there.</li>
  <li>Report anything broken in Nova, the kiosks or the TVs to <b>Jay (Mage)</b>, and broken or missing equipment to the director.</li>
</ul>

<h3>4. Handing over to the next shift</h3>
<ul>
  <li>Don't leave until the next student worker is on site and clocked in. (It's a required task for openers.)</li>
  <li>Leave a <b>handoff note</b> for anything the next shift should know: a PC acting up, an item still checked out,
      a student who needs a follow-up. See {link("arena-staff/handoff-notes", "Handoff Notes")}.</li>
  <li>Check off your end-of-shift tasks, then <b>Clock out</b> on My Shift and in WebClock.</li>
</ul>

<h3>5. Closing the arena (Closer)</h3>
{steps("Near closing time the TVs show a closing warning. Remind players to wrap up their games.",
       "Make sure every non-Varsity student has left. Approved Varsity and JV players may stay for after-hours practice through " +
       link("arena-staff/team-checkin", "Team Check-In") + ".",
       "Log every student off their machine from <b>PC Manager</b>.",
       "Deal with equipment still out. From 30 minutes before closing, each item still checked out is on your <b>My Shift</b> list. "
       "Collect it and check it in (the task ticks itself off), or, if the student has gone, keep their ID at the desk if you have it, and check the "
       "task off: Nova notes it on the checkout for a director. Nova never emails the student about it.",
       "Close the blinds, then close and lock the arena door.",
       "Power off the machines. The kiosk PCs turn themselves off at 8:00 PM, or you can shut one down from its "
       + link("arena-staff/kiosk-admin-panel", "Admin Panel") + ".",
       "Make sure the arena TVs are off. They're set to turn off at closing time; turn off any that stayed on.",
       "Check off your tasks and clock out.")}
{warn("Open wellness checks are cancelled automatically when the arena closes, <b>except</b> ones that still need an incident "
      "report. Those stay on the Wellness Checks page until you file the report.", "fa-heart-pulse")}
{related(("arena-staff/my-shift", "My Shift"), ("arena-staff/clock-in-out", "Clocking In &amp; Out"),
         ("arena-staff/handoff-notes", "Handoff Notes"), ("arena-staff/equipment", "Equipment Check-Out &amp; Returns"))}
"""),

    page("common-sense", "Common Sense & Expectations", "fa-handshake", f"""
<h2>Common Sense &amp; Expectations</h2>
{lead("Most of the job is being present, polite and paying attention. These ground rules protect everyone, including you.")}
<ul>
  <li><b>Greet people</b> when they check in. It's small, but it sets the tone.</li>
  <li><b>Clock in only for your own scheduled shift</b>, and don't forget to clock out. See
      {link("arena-staff/clock-in-out", "Clocking In &amp; Out")}.</li>
  <li><b>Do your shift tasks</b> and check them off on {link("arena-staff/my-shift", "My Shift")} as you go. You can't clock out until they're done.</li>
  <li><b>Never share</b> the staff passcode or your Nova login with anyone, including students who aren't on staff.</li>
  <li><b>Don't leave the desk unattended</b> during open hours. Arrange cover with your shift.</li>
  <li><b>Do wellness checks</b> when they come up, in person, and write down what was actually said.</li>
  <li><b>Make sure every machine works.</b> Found a broken PC, mouse or monitor? Take it out of service, report it and leave a
      handoff note. Don't just avoid that station.</li>
  <li><b>Double-check names and emails</b> at manual check-in. They become part of a real student record.</li>
  <li><b>Keep student information private.</b> Don't read out someone's email, history or reports in front of others,
      and don't look people up out of curiosity.</li>
  <li><b>Not sure about a rule?</b> Ask a teammate or your director instead of guessing. When a policy call is genuinely
      unclear, write it in an incident report and escalate to full-time staff.</li>
</ul>
{warn("<b>Everything you do in Nova is logged</b> and traced to your account: PC actions, wellness checks, reports, emails "
      "and settings changes. Use the tools only for their purpose.", "fa-user-shield")}
<p><b>We're in this as a team.</b> Work together to make the arena a great place for everyone who comes in.</p>
"""),

    page("my-shift", "My Shift: Your Shift, Tasks & Hours", "fa-user-clock", f"""
<h2>My Shift</h2>
{lead("<b>Arena Staff → My Shift</b> is your home page while you work. Student workers land here when they sign in. "
      "It shows your shift, lets you clock in and out, and holds your tasks, the handoff notes and the team schedule.")}
{warn("My Shift needs an admin to <b>link your Nova account</b> to your LionShift (Discord) worker profile. Until then it says "
      "<b>Your account isn't linked yet</b>, but the handoff notes and team schedule still work.", "fa-link")}

<h3>What's on the page</h3>
<ul>
  <li><b>The header</b> greets you and shows today's shift (role, time and room), an <b>On shift</b> badge with a live timer,
      and the big <b>Clock in</b> / <b>Clock out</b> button.</li>
  <li><b>Time cards:</b> when you clocked in, your last clock-out, how far through the shift you are, and how many tasks are done.</li>
  <li><b>My tasks:</b> your checklist for this shift (below).</li>
  <li><b>From one shift to the next:</b> handoff notes from other workers. See {link("arena-staff/handoff-notes", "Handoff Notes")}.</li>
  <li><b>Team schedule:</b> who's working over the next 7 days (below).</li>
  <li><b>Your stats:</b> hours and shifts this week, hours in the last 30 days, and tasks completed.</li>
  <li><b>Wellness checks:</b> how many you handled today and this week.</li>
  <li><b>Recent shifts:</b> each shift with your clock-in and clock-out times, how long it was, and how many tasks you finished.</li>
</ul>

<h3>Your tasks</h3>
{legend(("<b>Assigned to you</b>", "One-off tasks from your director, for example \"Restock the water fridge\". Always at the top."),
        ("<b>Start of shift</b>", "Your role's opening tasks (Opener, Mid-Shift or Closer)."),
        ("<b>Before you clock out</b>", "Your role's end-of-shift tasks. Closers also get one task per item still checked out, "
                                        "tagged <b>Equipment</b> (below)."), cols=1)}
{steps("<b>Clock in.</b> Before that, you can see your tasks but can't check them off.",
       "Do each task, then <b>click it</b> to check it off. It turns green and saves straight away with the time. Click again to undo a mistake.",
       "Watch the progress ring. At <b>100%</b> you'll see <b>You're all set</b>.",
       "<b>Clock out</b> when your shift ends.")}
{warn("<b>You can't clock out until every task is checked off.</b> The Clock out button stays locked and says how many are left, "
      "and the clock button in the top bar is locked the same way. Only check off a task once you've done it: your director can see "
      "every task and when it was checked.", "fa-lock")}
{tip("<b>Closers: equipment still out.</b> From 30 minutes before closing, everything still checked out (or pulled for arena use) "
     "shows up under <b>Before you clock out</b>, one task each, tagged <b>Equipment</b>. Get it back and check it in on the Equipment "
     "page, and the task ticks itself off. If you can't (the student already left), check it off yourself: Nova adds a note to the "
     "checkout saying it was still out at closing, so a director can follow up. Students are never emailed about it automatically.",
     "fa-headset")}
{tip("Your director can add a task while you're on shift. It appears at the top of your list within a minute, and it has to be "
     "done before you clock out too.", "fa-user-tag")}

<h3>The team schedule</h3>
<p>The <b>Team schedule</b> card shows the published LionShift schedule for the next 7 days. Pick a day with the tabs at the top
(days you work are highlighted, and a line says which days you're on this week). Each row shows the time, the role
(<b>Opener</b>, <b>Mid</b> or <b>Closer</b>), who's working, who's covering, the room and any notes.</p>
{legend(("<b>On shift</b>", "They're clocked in now"),
        ("<b>Not clocked in</b>", "Their shift has started and they haven't clocked in"),
        ("<b>Up for grabs</b>", "The shift was offered and nobody has picked it up"),
        ("<b>Done</b>", "The shift is over"))}
<p>If you gave a shift away, it shows <b>You gave this shift away</b>.</p>

<h3>Can't make a shift? Offer, pick up or trade it in Discord</h3>
<p>Shift swaps happen in Discord with the LionShift bot, not in Nova. Only shifts on a <b>published</b> schedule can be offered or traded.</p>
{table(("Command", "What it does"),
       ("<code>/offer_shift</code>", "Put one of your upcoming shifts on the shift board for someone else to pick up. "
                                     "It stays yours until somebody takes it, so you still work it if nobody does."),
       ("<code>/pickup_shift</code>", "Take a shift someone else offered. From then on it's your shift: you clock in for it on the day, and the person who offered it can't."),
       ("<code>/trade_shift</code>", "Swap one of your shifts with a named worker. The other worker <b>and</b> the director both have to approve it."),
       ("<b>Request Time Off</b> panel", "Click <b>Make Request</b> in the time-off channel. The director approves or declines it."))}
{tip("Offered shifts show as <b>Up for grabs</b> in the team schedule above, so you can check whether someone has picked yours up.", "fa-right-left")}

<h3>Common questions</h3>
{fix("The Clock out button is locked", "You still have tasks left. Scroll to <b>My tasks</b>, finish them and check them off. The button unlocks as soon as the last one is done.", "fa-lock")}
{fix("I can't check off a task", "You need to be clocked in. If you are and it still won't save, refresh the page. If you clocked in on Discord, give it a few seconds; Nova picks it up and adds your tasks.", "fa-square-check")}
{fix("A task doesn't apply today", "Do what you can, then talk to your director. They can remove an assigned task. Don't check off something you didn't do.", "fa-comments")}
{fix("I'm still clocked in from yesterday", "Clocking out isn't locked for a shift from an earlier day. Clock out, clock in for today's shift, and tell your director about the missed clock-out.", "fa-clock-rotate-left")}
{fix("The team schedule is empty", "Nothing is published for the next 7 days yet. Drafts don't show here. Ask your director.", "fa-calendar")}
"""),

    page("clock-in-out", "Clocking In & Out for Shifts", "fa-clock", f"""
<h2>Clocking In &amp; Out for Shifts</h2>
{lead("Clock in from " + link("arena-staff/my-shift", "My Shift") + " or the <b><i class='fas fa-clock'></i> clock button</b> in the top bar. "
      "Both walk you through Purdue WebClock and log the shift in LionShift at the same time, so Nova and Discord always agree.")}
{warn("<b>Before your first shift:</b> you must be <b>hired by Purdue HR</b>, and an admin must <b>link your Nova account</b> to your "
      "LionShift (Discord) worker profile. If the clock panel says your account isn't linked, ask an admin.", "fa-id-badge")}

<h3>When you have a shift today</h3>
<p>Click the clock button and Nova finds your shift. {showme("clock", "Show me the clock")} You'll see:</p>
<ul>
  <li><b>You have this shift today</b>, with your <b>role</b>, the <b>time</b> (for example 2:00 PM – 6:00 PM) and your <b>room</b>.</li>
  <li>A <b>timing badge</b>: <b>Starts in 25m</b>, <b>Started 4m ago</b>, or a red <b>Late by 12m</b> once you're past the late-alert time.</li>
  <li>Your role's greeting and a <b>preview of your tasks</b> (required ones are marked).</li>
  <li><b>Who else is working today</b>, with a green dot on anyone already clocked in.</li>
</ul>
{steps("Click <b>Clock in for my [role] shift</b>. Purdue WebClock opens in a small pop-up window.",
       "Sign in with your <b>Purdue career login</b> and press WebClock's <b>Clock In</b> button.",
       "Come back to Nova and press <b>Done, I've clocked in</b>. You're logged in LionShift and posted in the Discord shift log.",
       "Open " + link("arena-staff/my-shift", "My Shift") + " and check off your tasks as you do them.")}

<h3>Clocking out</h3>
<p>First make sure <b>every task on My Shift is checked off</b>. Then press <b>Clock out</b> on My Shift (or the clock button).
It shows <b>You're on shift</b> with when you clocked in, how long you've worked and when your shift ends. Press
<b>Clock out of my [role] shift</b>, clock out in WebClock, then press <b>Done</b>.</p>
{warn("With tasks left, Nova shows <b>Finish your tasks to clock out</b> instead of the clock-out button, with a link to My Shift. "
      "It won't open WebClock until your tasks are done, so you never end up clocked out in WebClock but not in Nova.", "fa-list-check")}
{tip("Stay clocked in until the next student worker arrives or the arena closes. <b>Don't clock in early and don't forget to clock out.</b>", "fa-business-time")}

<h3>When you can't clock in</h3>
<p>The clock follows the <b>same rules as the LionShift bot in Discord</b>. You can clock in on a day you:</p>
<ul><li>are on the <b>published schedule</b>,</li><li>picked up an <b>offered shift</b> from the shift board, or</li><li>are covering an <b>approved trade</b>.</li></ul>
<p>Otherwise you'll see <b>Not eligible to clock in</b> with the reason and your next shift. You're also blocked if you
<b>gave your shift away</b> (someone picked up your offer, or your trade was approved).</p>
{fix("It says my account isn't linked yet", "Ask an admin to link your Nova account to your LionShift profile (Settings → LionShift → Worker Accounts). Meanwhile you can clock in with the <b>Start Shift</b> button in Discord.", "fa-link-slash")}
{fix("It says I'm not scheduled, but I am", "Check the schedule on My Shift. If your shift was just changed, close and reopen the clock panel; it updates live. Still wrong? Contact your director.", "fa-calendar-xmark")}
{fix("It says I'm still clocked in from yesterday", "You forgot to clock out last time. Clock out first (tasks don't block an old shift), then clock in for today. Tell your director about the missed clock-out.", "fa-clock-rotate-left")}
{fix("It says \"Finish your tasks to clock out\"", "You have unchecked tasks. Open " + link("arena-staff/my-shift", "My Shift") + ", finish them and check them off, then clock out.", "fa-list-check")}
{fix("My shift changed while I was clocking in", "No problem. Nova accepts the shift you were shown (within 20 minutes) and flags the change for your director.", "fa-code-merge")}
{fix("WebClock won't open", "Your browser blocked the pop-up. Allow pop-ups for Nova, or press <b>Reopen WebClock</b>. If WebClock itself is down, tell your director.", "fa-window-restore")}
<p class="ng-small">Purdue WebClock is the official record of your hours. Nova and LionShift keep a matching log for scheduling,
timesheets and late alerts.</p>
"""),

    page("handoff-notes", "Handoff Notes: Leaving a Note for the Next Shift", "fa-note-sticky", f"""
<h2>Handoff Notes</h2>
{lead("The <b>From one shift to the next</b> card on My Shift is a shared notice board for student workers. Use it for "
      "anything the next person on shift needs to know.")}

<h3>What makes a good note</h3>
<ul>
  <li>A PC, headset or controller acting up, and what you already tried.</li>
  <li>Equipment still checked out, and who has it.</li>
  <li>A student who needs a follow-up, or an incident the next shift should watch for (keep it factual).</li>
  <li>An event or room booking coming up, or a heads-up from a director.</li>
</ul>
{good("", "<b>PC / hardware · Important</b><br>\"Island 3, PC 4: left mouse button double-clicks. Swapped the mouse with the spare "
          "from the office, still happens. Station is set to Disabled in PC Manager. Told Jay.\"",
      "Says which station, what's wrong, what was done and who knows.")}
{bad("", "\"pc broken\"", "Which PC? Broken how? The next shift can't do anything with this.")}

<h3>Leaving a note</h3>
{steps("On <b>My Shift</b>, find <b>From one shift to the next</b> and press <b>Leave a note</b>.",
       "Pick a category: <b>General</b>, <b>PC / hardware</b>, <b>Equipment</b>, <b>Event</b> or <b>Heads-up</b>.",
       "Write the note (up to 500 characters). Tick <b>Mark as important</b> if it can't wait.",
       "Choose how long it stays: <b>Keep it until someone resolves it</b>, or <b>for 24 hours</b>.",
       "Post it. <kbd>Ctrl</kbd> <kbd>Enter</kbd> posts too.")}
<p>If you're on shift and haven't posted for 8 hours, My Shift asks <b>Anything the next shift should know?</b> as a reminder.</p>

<h3>Reading and answering notes</h3>
{legend(("<b>New</b>", "You haven't seen this note yet. The card counts them (\"3 new\")."),
        ("<b>Got it</b>", "Marks it as seen. Everyone can see who has seen it (<b>Seen by</b>)."),
        ("<b>Resolved</b>", "The problem is dealt with. Add an optional note about what was done."),
        ("<b>Reopen</b>", "Brings a note back from <b>Recently resolved</b> if the problem returns."), cols=1)}
<p>You can delete your own notes. Directors can delete any note.</p>
{tip("Press <b>Got it</b> on every note when you start your shift. It tells the person who wrote it that the message landed.", "fa-check-double")}
{related(("arena-staff/my-shift", "My Shift"), ("arena-staff/shift-routine", "A Shift, Start to Finish"))}
"""),

    page("how-kiosk-works", "How the Kiosk System Works", "fa-tablet-screen-button", f"""
<h2>How the Kiosk System Works</h2>
{lead("Each kiosk is a locked-down touch screen showing its own Nova sign-in page. Nothing runs on the kiosk itself: it's a window into Nova.")}
{table(("Kiosk", "Where", "What it does"),
       ("<b>PC Room Kiosk 1</b>", "Main PC room", "Check-in with a live station picker. Shows how many PCs are free, or <b>All PCs are full</b>."),
       ("<b>Console Room Kiosk</b>", "Console room", "Check-in for visiting or playing on a station. No station picker."),
       ("<b>Demo Kiosk</b>", "Not on the floor", "For admins to test new kiosk features."))}

<h3>What a visitor sees</h3>
{steps("The start screen shows whether the arena is <b>Open now</b> or <b>Closing soon</b> and asks them to <b>Scan your Pride Card</b>. "
       "Scanning skips the typing (see " + link("arena-staff/pride-card", "Pride Card Check-In") + "). Anyone without the app taps "
       "<b>Sign in manually</b>.",
       "The kiosk asks <b>What brings you in today?</b><ul><li><b>Visiting</b>: just checking in.</li><li><b>Play on a PC</b> (PC room): pick an open station from a live map.</li><li><b>Play on a Station</b> (console room).</li><li><b>I have a booking</b>: enter their 6-digit booking code.</li><li><b>Book a visit</b>: scan a QR code to reserve a station on their phone.</li></ul>",
       "Signing in manually, they enter their <b>full name</b> and <b>school email</b> and accept the arena rules. <b>Back</b> and <b>Start over</b> are always there.",
       "Any <b>sign-in disclaimers</b> appear, then a welcome screen with their visit number. Picked a PC? It unlocks for them. They appear on the <b>Live Feed</b> straight away.")}
<p>The kiosk has an <b>English / Español</b> switch at the top.</p>

<h3>Helpful touches for visitors</h3>
<ul>
  <li><b>Is this you?</b> When a returning student types their full name exactly as it's on file, the kiosk shows their email partly
      hidden (for example <code>ri•••4@purdue.edu</code>). Tapping it fills the email in. The real email never reaches the kiosk, and
      suspended or banned students never get the hint. Admins can turn it off with <b>Fill in the email from the name</b>.</li>
  <li><b>Names are tidied</b> automatically: "alex rivera" is saved as "Alex Rivera".</li>
  <li><b>Visit milestones:</b> the welcome screen shows their visit number, rank and progress, with a celebration at visits
      1, 5, 10, 25, 50, 75, 100 and every 50 after that. Several check-ins on the same day count as one visit.
      Visits and ranks <b>start over each semester</b> (Spring from Jan 1, Summer from Jun 1, Fall from Aug 1), so everyone can earn their
      rank again. A returning student's first visit of the semester says <b>Welcome back</b>.</li>
  <li><b>Need help?</b> in the top bar calls a staff member. See {link("arena-staff/help-requests", "When a Kiosk Asks for Help")}.</li>
  <li><b>Friendly notices:</b> a blocked visitor sees <b>Your arena access is on hold</b> and <b>Please see the staff member at the front desk</b>.
      The kiosk never shows the reason; you'll see it on the Live Feed.</li>
</ul>

<h3>Built-in protections</h3>
<ul>
  <li><b>Name check:</b> a returning email must use the name already on file. A mismatch sends them to you. See
      {link("arena-staff/name-check", "When a Visitor's Name Doesn't Match")}.</li>
  <li><b>Inactivity reset:</b> after <b>30 seconds</b> without a touch, the kiosk goes back to its start screen and clears what was typed.
      For the last 10 seconds it shows <b>Still there?</b> with an <b>I'm still here</b> button. The timer pauses while a disclaimer is open.</li>
  <li><b>Lockout:</b> too many failed attempts in a row locks the kiosk until staff unlock it.</li>
  <li><b>Sign-in limits</b> (set by admins): a short wait between check-ins, a daily limit, and one held PC per person.</li>
  <li><b>Ban, suspension and watch list</b> checks on every sign-in.</li>
</ul>

<h3>Power</h3>
<p>Both floor kiosks turn their PCs off at <b>8:00 PM</b> every day. The note at the bottom of the screen says <b>Turns off at 8:00 PM</b>
(amber in the last 15 minutes), and the last 60 seconds show a full-screen countdown. Need it on later? Use
<b>Staff: keep it on tonight</b> on the countdown or in the {link("arena-staff/kiosk-admin-panel", "Admin Panel")}. When the PC is turned on
again, the kiosk starts by itself.</p>

<h3>How it talks to everything</h3>
<p>The kiosk only talks to Nova. Nova talks to GGLeap's cloud to check PC status and lock or unlock stations. GGLeap limits how many
requests we can make, so during a rush a PC unlock can take a few extra seconds. That's expected.</p>
{warn("<b>If GGLeap is down or very slow</b>, Nova can't unlock PCs. Use GGLeap directly, and have everyone check in under <b>Visiting</b> "
      "on the kiosk so we still record who came in.", "fa-cloud-bolt")}
{related(("arena-staff/starting-a-kiosk", "Starting Up a Kiosk"), ("arena-staff/kiosk-admin-panel", "The Kiosk Admin Panel"),
         ("arena-staff/kiosk-troubleshooting", "Troubleshooting the Kiosk"), ("arena-staff/pride-card", "Pride Card Check-In"),
         ("admins/kiosk-architecture-deep-dive", "Kiosk Architecture (admins)"))}
"""),

    page("starting-a-kiosk", "Starting Up a Kiosk (Step-by-Step)", "fa-power-off", """
<h2>Starting Up a Kiosk</h2>
<p class="ng-lead">Kiosks set up once and then start by themselves: turn the PC on and the kiosk opens. Part 1 is the daily
routine every worker needs. Part 2 is the one-time setup for a new device.</p>

<h3>Part 1: Daily power-on</h3>
<div class="ng-steps">
    <div class="ng-step"><div class="ng-step-n">1</div><div><b>Turn the kiosk PC on</b> and make sure it's on the arena network.</div></div>
    <div class="ng-step"><div class="ng-step-n">2</div><div><b>Wait for the start screen.</b> The kiosk opens by itself after Windows starts (sign in to Windows first if it asks). It can take a minute on the first boot of the day.</div></div>
    <div class="ng-step"><div class="ng-step-n">3</div><div><b>Check it shows Online</b> in the <b>Kiosks</b> card on the right of the Live Feed.</div></div>
    <div class="ng-step"><div class="ng-step-n">4</div><div><b>Frozen or not loading?</b> Restart the PC. That fixes almost everything. More in <a data-ng-link="arena-staff/kiosk-troubleshooting">Troubleshooting the Kiosk</a>.</div></div>
</div>
<div class="ng-mock">
    <div class="ng-mock-bar"><span></span><span></span><span></span></div>
    <div class="ng-mock-body"><i class="fas fa-shield-halved ng-mock-ico"></i><div class="ng-mock-title">PNW Esports Arena</div><div class="ng-mock-sub">Click anywhere to check in</div><div class="ng-mock-btn">Check In</div></div>
</div>
<p class="ng-mock-caption">A healthy kiosk: the start screen, full screen, no desktop or taskbar.</p>
<div class="ng-callout ng-callout-warn"><i class="fas fa-triangle-exclamation"></i><div><b>Never open a normal browser and type the kiosk's address.</b> It shows <b>This Kiosk Isn't Started</b> on purpose. Each kiosk's real page is protected by a secret that only its own launcher has.</div></div>

<h3>Part 2: Setting up a new kiosk device (one time)</h3>
<p>You'll need a Windows PC with <b>Google Chrome or Microsoft Edge</b>, connected to the arena network, and the kiosk already
created in Nova by an admin (<b>Settings → Arena → Kiosks → Add kiosk</b>).</p>
<div class="ng-mock ng-mock-loading">
    <div class="ng-mock-spinner"></div>
    <div class="ng-mock-title" style="font-size:14px;">Booting the device…</div>
    <div class="ng-mock-sub">Connecting to the network</div>
    <div class="ng-mock-steps">
        <span class="on"><i class="fas fa-check"></i> Power on</span>
        <span class="on"><i class="fas fa-check"></i> Network connected</span>
        <span><i class="fas fa-circle-notch"></i> Waiting for browser…</span>
    </div>
</div>
<p class="ng-mock-caption">The device has to be powered on and on the arena network first.</p>

<div class="ng-steps">
    <div class="ng-step"><div class="ng-step-n">1</div><div><b>Power on the device</b> and confirm it's on the arena network (not guest Wi-Fi).</div></div>
    <div class="ng-step"><div class="ng-step-n">2</div><div><b>Log in to Nova on that device</b> with an Arena Staff account, then click <b>Launch Kiosk</b> near the bottom of the sidebar (under <b>Launch</b>).</div></div>
</div>
<div class="ng-mock-warn">
    <div class="ng-mock-warn-head"><i class="fas fa-triangle-exclamation"></i><span>Turn This Device Into a Kiosk?</span></div>
    <div class="ng-mock-warn-body">This button is meant only for a device you actually want to turn into a Kiosk. It downloads a launcher that locks the screen into full-time kiosk mode.<br><br><b>Do not use this on your own laptop or a staff computer.</b></div>
    <div class="ng-mock-warn-foot"><span class="ngw-btn ngw-cancel">No, Cancel</span><span class="ngw-btn ngw-go">Yes, Set Up This Kiosk</span></div>
</div>
<p class="ng-mock-caption">The warning Nova shows at this step. Read it every time.</p>
<div class="ng-callout ng-callout-warn"><i class="fas fa-triangle-exclamation"></i><div><b>Kiosk devices only.</b> Never do this on your own laptop or any computer you still need. It locks the browser into a full-screen mode that's designed to be hard to leave.</div></div>

<div class="ng-steps">
    <div class="ng-step"><div class="ng-step-n">3</div><div>Click <b>Yes, Set Up This Kiosk</b>. A <b>Select a Kiosk</b> tab opens with a card for every kiosk.</div></div>
</div>
<div class="ng-mock-picker">
    <div class="ng-mock-picker-head"><div class="ng-mock-picker-eyebrow">PNW Esports Arena</div><div class="ng-mock-picker-title">Select a Kiosk</div></div>
    <div class="ng-mock-picker-card">
        <div class="ng-mock-picker-top"><div class="ng-mock-picker-ico"><i class="fas fa-desktop"></i></div><div class="ng-mock-picker-status">Enabled</div></div>
        <div class="ng-mock-picker-name">PC Room Kiosk 1</div><div class="ng-mock-picker-room">Main Room PCs</div>
        <div class="ng-mock-picker-btn"><i class="fas fa-shield-halved"></i> Start Watchdog</div>
    </div>
</div>
<p class="ng-mock-caption">Find the card for your kiosk and click <b>Start Watchdog</b>.</p>

<div class="ng-steps">
    <div class="ng-step"><div class="ng-step-n">4</div><div>This downloads <code>Launch-&lt;Label&gt;.bat</code> with the server's address built in. Nothing to configure.</div></div>
    <div class="ng-step"><div class="ng-step-n">5</div><div><b>Open the downloaded file on the kiosk PC and click "Yes, set up this kiosk".</b> Save any open work first. <b>No</b> closes it and changes nothing.</div></div>
    <div class="ng-step"><div class="ng-step-n">5b</div><div><b>Test the keyboard and mouse.</b> Press any key, then click the gold dot 3 times. A card scan is optional (nothing typed is saved). <b>Continue</b> lights up once the keyboard and mouse both work; <b>Skip</b> is there if you need it.</div></div>
    <div class="ng-step"><div class="ng-step-n">5c</div><div><b>Setup runs by itself.</b> It adds the kiosk to Windows startup, turns the screen to portrait (flipped), sets a medium mouse speed with acceleration off, turns off Windows extras the kiosk doesn't need (tips, pop-ups, Xbox and search services, sleep and screen off), sets up the card scanner and locks Ctrl+Alt+Del. Then it restarts the PC after 10 seconds.</div></div>
    <div class="ng-step"><div class="ng-step-n">5d</div><div><b>Windows asks "Do you want to allow this app to make changes?"</b> Click <b>Yes</b> (an admin may need to type their password). It's asked once, for locking <b>Ctrl+Alt+Del</b>, the Windows services, sleep settings and <b>Reset scanner</b>. Saying <b>No</b> still sets up the kiosk, but those parts are skipped and Ctrl+Alt+Del stays open, so always click Yes.</div></div>
    <div class="ng-step"><div class="ng-step-n">6</div><div><b>The PC comes back on as the kiosk</b>, and does the same every time it turns on. No desktop, taskbar, address bar or exit button.</div></div>
    <div class="ng-step"><div class="ng-step-n">7</div><div><b>Confirm it's online</b> in the Live Feed's <b>Kiosks</b> card (admins: <b>Settings → Arena → Kiosks</b>).</div></div>
    <div class="ng-step"><div class="ng-step-n">8</div><div><b>Do a real test check-in</b>, then check the Live Feed. It should appear within a few seconds.</div></div>
    <div class="ng-step"><div class="ng-step-n">9</div><div><b>PC room only:</b> check the station picker lists the right machines. An empty or wrong list is a GGLeap grouping problem, not Nova.</div></div>
</div>

<h3>Maintenance Mode (Pause watchdog)</h3>
<p>Open the <a data-ng-link="arena-staff/kiosk-admin-panel">Admin Panel</a>, press <b>Pause watchdog</b> and confirm. The kiosk
screen closes, the Windows desktop opens with Ctrl+Alt+Del and Task Manager unlocked, and a <b>MAINTENANCE MODE</b> window shows
how long until the watchdog starts again by itself (1 hour; <b>+30 min</b> adds time, up to 4 hours). Its buttons:</p>
<div class="ng-table-wrap"><table class="ng-table"><thead><tr><th>Button</th><th>What it does</th></tr></thead><tbody><tr><td><b>Start watchdog</b></td><td>Locks everything again and brings the kiosk back. Use it when you're done.</td></tr><tr><td><b>Restart kiosk</b></td><td>Restarts the PC (asks first). It comes back as the kiosk.</td></tr><tr><td><b>Shut down kiosk</b></td><td>Turns the PC off (asks first).</td></tr><tr><td><b>Uninstall kiosk</b></td><td>Turns the PC back into a normal computer: takes the kiosk out of Windows startup, unlocks Ctrl+Alt+Del and the Windows key, puts the screen, mouse and Windows settings back the way they were, removes Reset scanner and the kiosk files, then restarts. It warns you first, and the red button waits 3 seconds.</td></tr></tbody></table></div>
<div class="ng-callout ng-callout-info"><i class="fas fa-lightbulb"></i><div><b>Uninstall needs the Windows admin "Yes"</b> to put the Windows services and sleep settings back. To use the kiosk again later, download its launcher from Nova and run setup again.</div></div>

<h3>Setup problems</h3>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-triangle-exclamation"></i> The launcher says it couldn't find Chrome or Edge</div><div class="ng-fix-answer">Install Google Chrome (preferred) or Microsoft Edge, then run the launcher again.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-link-slash"></i> The kiosk page won't load</div><div class="ng-fix-answer">The device can't reach the Nova server. Make sure it's on the arena network (not guest Wi-Fi) and the server is running.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-circle-question"></i> It loads but still shows Offline</div><div class="ng-fix-answer">Give it a minute. Still offline? Restart the PC and check the network.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-plug-circle-xmark"></i> Setup says "Skipped" next to the card scanner</div><div class="ng-fix-answer">Windows didn't get the admin OK (No was clicked, or the prompt timed out). The kiosk works. To add Reset scanner, run the same file again and click <b>Yes</b> on the Windows prompt.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-rotate-left"></i> Downloaded the wrong kiosk's launcher</div><div class="ng-fix-answer">No harm done. Delete it and download the right one from Launch Kiosk → Select a Kiosk.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-lock"></i> "This Kiosk Isn't Started"</div><div class="ng-fix-answer">The page was opened without its launcher (typed by hand, a bookmark or an old shortcut). Restart the PC so the launcher runs, or download a fresh launcher.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-mobile-screen"></i> "Please Rotate to Portrait"</div><div class="ng-fix-answer">Kiosks run in portrait. Setup turns the screen to portrait (flipped) by itself; if it was changed later, set the Windows display orientation to <b>Portrait (flipped)</b>.</div></div>
"""),

    page("kiosk-admin-panel", "The Kiosk Admin Panel", "fa-shield-halved", f"""
<h2>The Kiosk Admin Panel</h2>
{lead("Every kiosk has a staff-only Admin Panel for fixing things right at the kiosk: unlocking a station, clearing a lockout, "
      "reloading a stuck screen, or restarting the kiosk PC.")}

<h3>Opening it with your staff card</h3>
{steps("Hold your <b>Kiosk Staff Key</b> card under the kiosk's barcode scanner, the same scanner students use for their Pride Card.",
       "The kiosk beeps and the Admin Panel opens. The admin log shows which card opened it (for example <b>Staff Key 1</b>).",
       "The panel <b>locks itself after 2 minutes</b> without a touch (the timer in the corner says <b>Locks in 2:00</b>). Press <b>Done</b> when you're finished. To open it again, scan the card again.")}
{tip("Once staff cards are set up, the kiosks no longer show the shield button. Students have nothing to tap.", "fa-id-card")}

<h3>Opening it with the passcode (no card)</h3>
{steps("<b>Press and hold the clock</b> in the top-left corner of the kiosk for 3 seconds. A gold line fills in under it. (If no staff cards are set up yet, tap the <b>shield button</b> instead.)",
       "<b>Staff Access</b> opens. Enter the 4-digit staff passcode. Shield the keypad with your hand.",
       "The Admin Panel opens, just like with a card.")}
{warn("Treat your staff card like a key. Keep it in its sleeve, don't let anyone photograph or copy it, and never leave it on the desk. "
      "<b>Lost or misplaced your card?</b> Tell a director straight away, even if you think it'll turn up. They switch it off and delete it, "
      "so it can never open a kiosk again, and make you a new one.", "fa-key")}
{warn("Never open the Admin Panel with a student watching, and never leave it open and walk away. Everything you do in it is "
      "written to the kiosk's admin log.", "fa-eye-slash")}

<h3>What's in it</h3>
<p>The top shows status chips, the time and the arena status. Below that:</p>
{table(("Control", "What it does", "When to use it"),
       ("<b>Bypass arena hours</b>", "Keeps this kiosk open even when the arena is closed", "A staff-approved event or practice outside the normal hours. Turn it off afterwards."),
       ("<b>Clear failed attempts</b>", "Resets the sign-in lockout counter", "The kiosk locked itself after too many failed tries"),
       ("<b>Unlock a station</b> (PC room)", "Opens the floor map so you can unlock any PC", "A student's PC didn't unlock after check-in"),
       ("<b>Reload screen</b>", "Reloads the kiosk page", "The screen looks frozen or odd"),
       ("<b>Restart PC</b>", "Turns the kiosk PC off and on again", "Reload didn't help"),
       ("<b>Shut down PC</b>", "Turns the kiosk PC off (asks <b>Are you sure?</b> first)", "Closing time, or taking the kiosk out of use"),
       ("<b>Card scanner</b>", "Shows if the scanner is plugged in: <b>Connected</b>, <b>Not found</b> or <b>Which one is the scanner?</b>", "Scans aren't working"),
       ("<b>Test scanner</b>", "Scan any barcode: it says <b>The scanner works</b> or <b>Nothing came through</b>. Nothing is saved.", "Checking the scanner after plugging it back in"),
       ("<b>Reset scanner</b>", "Turns the scanner off and on again, like unplugging it (about 10 seconds)", "The scanner is plugged in but scans do nothing"),
       ("<b>Keep it on tonight</b>", "Stops the 8:00 PM automatic shutdown for tonight only", "An evening event that needs the kiosk"),
       ("<b>Admin log</b>", "Recent admin actions on this kiosk (<b>Show more</b> for older ones)", "Checking what was changed and when"),
       ("<b>Pause watchdog</b>", "Maintenance Mode: closes the kiosk screen and opens the Windows desktop for up to an hour", "Maintenance, or to uninstall the kiosk. See " + link("arena-staff/starting-a-kiosk", "Starting Up a Kiosk") + "."))}
{tip("Station unlocks done from a kiosk show up on the Live Feed as <b>Station unlocked: Bypass admin from a kiosk</b>, so other staff know why a PC opened.", "fa-signal")}

<h3>The card scanner</h3>
<p>The scanner is a plain USB device (Windows sees it as a keyboard, no driver). The kiosk checks every 20 seconds that it's still
plugged in. If it isn't, the scan screens say <b>The card scanner isn't connected right now</b> so students use <b>Sign in manually</b>.</p>
{table(("The panel says", "What to do"),
       ("<b>Connected</b>", "All good. If scans still do nothing, press <b>Test scanner</b>, then <b>Reset scanner</b>."),
       ("<b>Not found</b>", "Check the scanner's USB cable at both ends and that its light comes on. Then <b>Reset scanner</b>, or plug it into another USB port."),
       ("<b>Which one is the scanner?</b>", "The kiosk can see more than one USB keyboard and can't tell which is the scanner. Press "
        "<b>This is the scanner</b> next to it (the one that isn't the keyboard). You only do this once per kiosk."),
       ("<b>Needs the new kiosk program</b>", "That PC has the old launcher. Install the new one (see " + link("arena-staff/starting-a-kiosk", "Starting Up a Kiosk") + ")."))}
{tip("<b>Reset scanner</b> needs the one-time Windows admin <b>Yes</b> from when the kiosk program was installed. If it says it isn't set up "
     "on this PC, run the kiosk program again and click <b>Yes</b> when Windows asks.", "fa-plug-circle-bolt")}
<p class="ng-small">Admins can also reload, unlock, restart or shut down any kiosk remotely from <b>Settings → Arena → Kiosks</b>.
See {link("setup/setup-kiosk-power", "Kiosk PCs: Power Schedule, Restart &amp; Shut Down")}.</p>
"""),

    page("help-requests", "When a Kiosk Asks for Help", "fa-hand", f"""
<h2>When a Kiosk Asks for Help</h2>
{lead("Every kiosk has a <b>Need help?</b> button. When a visitor presses <b>Call a staff member</b>, every Arena Staff screen "
      "gets an alert. Answer it as quickly as you can.")}

<h3>What you'll see</h3>
<ul>
  <li>An alert card: <b>Someone at PC Room Kiosk 1 needs help</b>, with the room and how long ago they asked.</li>
  <li><b>Five beeps</b> the first time the alert appears on your computer. Keep your sound on during a shift.</li>
  <li>Sometimes a reason, when the kiosk already knows why they're stuck:</li>
</ul>
{table(("Reason shown", "What it means", "What to do"),
       ("<b>Their name didn't match our records</b>", "The name check stopped them", "Follow " + link("arena-staff/name-check", "When a Visitor's Name Doesn't Match")),
       ("<b>A suspended student needs to talk with staff</b>", "Their arena access is suspended", "Don't check them in. Explain politely that a director needs to talk with them."),
       ("<b>Suspended after wellness refusals. They need to meet with a director</b>", "Suspended automatically after 3 refused wellness checks", "Don't check them in. They need to meet Shaun Doyle or Jinai Gordon."),
       ("<b>A banned student is at the kiosk</b>", "They're banned from checking in", "Don't check them in. Involve a director if there's a problem."),
       ("(no reason)", "They just want a person", "Go and help"))}

<h3>Answering it</h3>
{steps("Walk over to the kiosk.",
       "Press <b>Dismiss</b> on the alert. It disappears from every staff screen, and the kiosk tells the visitor <b>A staff member is on the way</b>.",
       "Sort out the problem. If they're blocked, be kind and discreet: the kiosk never tells them why, so don't announce it in front of others.")}
{tip("There's only one open request per kiosk at a time. An alert nobody answers drops off the screens after 30 minutes. "
     "Every request, and who answered it, is kept in the Staff Log and counted in the weekly report.", "fa-clock")}
"""),

    page("kiosk-troubleshooting", "Troubleshooting the Kiosk", "fa-screwdriver-wrench", f"""
<h2>Troubleshooting the Kiosk</h2>
{lead("Most kiosk problems are fixed by <b>Reload screen</b> in the Admin Panel, or by restarting the kiosk PC.")}
{fix("The kiosk is frozen", "Open the " + link("arena-staff/kiosk-admin-panel", "Admin Panel") + " and press <b>Reload screen</b>. If you can't open the panel, restart the PC; the kiosk starts by itself.", "fa-snowflake")}
{fix("Kiosk shows <b>Locked</b>", "Too many failed attempts in a row. Unlock it from the lock alert in Nova, or open the Admin Panel and press <b>Clear failed attempts</b>. Admins can also unlock it in <b>Settings → Arena → Kiosks</b>.", "fa-lock")}
{fix("Kiosk shows <b>Offline</b>", "Check it's on the network and hasn't gone to sleep. An admin can press <b>Reload</b> for it in <b>Settings → Arena → Kiosks</b>, or restart the PC.", "fa-wifi")}
{fix("My staff card doesn't open the Admin Panel", "<b>That staff card isn't active</b> means the card was switched off, deleted, or printed again "
     "(only the newest print works); ask a director for a new one. "
     "If nothing happens at all, check the scanner is plugged in and that no text box on the kiosk is selected, then scan again. "
     "You can always hold the clock for 3 seconds and use the passcode instead.", "fa-id-card")}
{fix("Stuck on a loading spinner", "Reload the screen. Still stuck? Restart the PC.", "fa-spinner")}
{fix("The kiosk turned itself off", "It's past its shutdown time (8:00 PM). Press the PC's power button to turn it back on. For an evening event, use <b>Keep it on tonight</b> in the Admin Panel before 8:00.", "fa-power-off")}
{fix("A visitor says their name \"doesn't match our records\"", "That's the name check. Follow " + link("arena-staff/name-check", "When a Visitor's Name Doesn't Match") + ".", "fa-id-card")}
{fix("A visitor is told their access is on hold", "They're suspended or banned. Check the Live Feed banner or their profile. Don't check them in yourself.", "fa-user-lock")}
{fix("The kiosk keeps going back to the start screen", "That's the 30-second inactivity reset, so a half-finished sign-in never sits on screen. Any touch restarts the timer, and <b>I'm still here</b> keeps them on the page.", "fa-hourglass-half")}
{fix("\"You just checked in a moment ago\"", "The sign-in limit stops repeat check-ins within a few minutes. They're already checked in; check the Live Feed.", "fa-repeat")}
{fix("\"You already have a station reserved\"", "They picked a PC a moment ago and the hold is still active. Send them to that station, or release it in PC Manager.", "fa-desktop")}
{fix("A student's PC won't unlock after check-in", "Check the station in PC Manager. It may be in Admin Mode, offline, or GGLeap may be briefly busy. Try again in a minute, or use <b>Unlock a station</b> in the kiosk's Admin Panel.", "fa-unlock")}
{fix("\"Book a visit\" shows no QR code", "Close the screen and open it again (it retries). Meanwhile, give the visitor the booking address shown under the code.", "fa-qrcode")}
{fix("Team Check-In button is missing or greyed out", "The feature is switched off. An admin can turn it on (Settings → Overview → Team check-in).", "fa-medal")}
{fix("Announcement banner isn't showing or updating", "Make sure it's switched on (Settings → Arena → Kiosk Announcement), then reload the kiosk.", "fa-bullhorn")}
{fix("\"This Kiosk Isn't Started\"", "The page was opened without its own launcher. That's a security feature. Restart the PC so the launcher runs.", "fa-key")}
"""),

    page("pride-card", "Pride Card Check-In (Scanning)", "fa-barcode", f"""
<h2>Pride Card Check-In (Scanning)</h2>
{lead("Students can check in by scanning the <b>Pride Card barcode in the PNW Life app</b> at any kiosk. "
      "There's a USB scanner on each kiosk. Typing a name and email still works for anyone without the app.")}

<h3>What a student sees</h3>
{steps("The start screen says <b>Scan your Pride Card</b>. Under it are <b>Sign in manually</b> (the normal form) and "
       "<b>Get the PNW Life app</b>, which shows QR codes for the App Store (iPhone) and Google Play (Android).",
       "<b>First scan of a card:</b> the kiosk says <b>We don't have your card on file yet</b> and asks for their name and school email "
       "one time (the <b>Is this you?</b> email hint works here too). Then it says <b>Thank you … We won't ask you to do that again.</b>",
       "<b>Every scan after that:</b> <b>Welcome back, Alex!</b> (or <b>Welcome, Alex!</b> on their first visit) and straight to "
       "<b>What brings you in today?</b>: Visiting, Play on a PC or Play on a Station, a booking, and so on. No typing.",
       "The rest is the same as a typed check-in: disclaimers, the welcome screen with their visit number, a PC unlock if they picked one.")}
<ul>
  <li><b>Not you? Start over</b> is on the options screen, in case someone scanned the wrong phone. <b>Back</b> also starts over.</li>
  <li><b>Scanned again within 10 minutes?</b> The kiosk says <b>You're already checked in</b>. <b>I need something else</b> takes
      them to the options (for example, to grab a PC after checking in at the console room).</li>
  <li><b>Wrong barcode</b> (a drink, a library book, a QR code): <b>That isn't a Pride Card barcode</b>. Nothing is recorded.</li>
  <li><b>Arena closed:</b> team members can still scan in for team practice (when Team Check-In is on), matched by the PUID on their
      roster. They get a short welcome (their name, Varsity or JV, game, and <b>PCs you can use</b>), then the station picker.
      Everyone else sees today's hours. The <b>Team Check-In</b> button also starts with a scan; see
      {link("arena-staff/team-checkin", "Team Check-In")}.</li>
  <li><b>Their usual PC:</b> on the PC kiosk, a student who keeps picking the same station (at least 3 times, and more than any other)
      sees <b>Your usual spot is free</b> on Play on a PC, then a gold card in the station picker: <b>Island 2 &middot; Seat 3 is free! Want it again?</b>
      with <b>Grab it</b> (reserves it straight away) or <b>Pick another</b>. That seat has a gold star on the map. It only shows when the PC is
      free and they're allowed to use it (JV never gets a Stage PC offered).</li>
  <li><b>Arena open, and the card is a Varsity or JV player's:</b> the options screen also shows their team and the
      <b>PCs you can use</b> (Varsity: Stage and Island; JV: Island only), with a <b>Team Check-In</b> button for a Stage PC.</li>
  <li>A suspended or banned student is stopped right at the scan (open or closed, and in Team Check-In): the kiosk shows
      <b>Your arena access is on hold</b> with a <b>Get a staff member</b> button, and it shows up on the Live Feed.
      The watch list and the sign-in limits work exactly as they do for a typed check-in.</li>
</ul>

<h3>What you'll see in Nova</h3>
<p>A check-in made with a card has a small gold <i class="fas fa-id-card"></i> card icon next to the name on the
{link("arena-staff/live-feed", "Live Feed")} and in the Activity log. {link("arena-staff/activity-logs", "Activity &amp; Logs")} has a
<b>Card Scans</b> count beside the other totals.</p>

<h3>Fixing a saved card</h3>
{table(("Problem", "What to do"),
       ("A card was saved to the wrong person, or a student has a new card",
        "Open their profile → <b>More</b> → <b>Reset saved card</b>. On their next scan they enter their name and email once."),
       ("Their name or email is wrong", "<b>More</b> → <b>Edit name or email</b>. Their card stays linked to them."),
       ("They scan and the kiosk says <b>We couldn't verify your name</b>",
        "This only happens on the first scan, when they type a name that doesn't match the one on file. See "
        + link("arena-staff/name-check", "When a Visitor's Name Doesn't Match") + "."))}
<p>Each email can have only one saved card. Saving a new card to an email replaces the old one. Deleting a student's record also
removes their saved card.</p>

<h3>When the scanner doesn't work</h3>
{fix("I scan and nothing happens.",
     "Open the kiosk's " + link("arena-staff/kiosk-admin-panel", "Admin Panel") + " and look at <b>Card scanner</b>. <b>Not found</b>: check the "
     "USB cable and that the scanner lights up. <b>Connected</b>: press <b>Test scanner</b>, and if nothing comes through press <b>Reset scanner</b>. "
     "Scans only count on the start, closed, options and welcome screens, not while someone is typing in a box. "
     "If it still does nothing, use <b>Sign in manually</b> and tell Jay (Mage).")}
{fix("It keeps saying “That didn’t scan right”.",
     "Have them turn up their phone's brightness, hold it flat about 4 to 6 inches under the scanner, and close any pop-ups in the app.")}
{fix("The kiosk says “That took a little too long”.",
     "The first-scan form has 5 minutes. They just scan again.")}
{fix("The student doesn't have the app or their phone is dead.", "Tap <b>Sign in manually</b>. It works exactly like before.")}

{tip("<b>Privacy:</b> Nova never stores a Pride Card number. It keeps a one-way fingerprint of it that can't be turned back into "
     "the number, even by someone with the database file. The kiosk never gets the student's email or card number back. "
     "Never write a student's card number or ID down anywhere.", "fa-lock")}
<p class="ng-small">Admins turn the scanner on or off for each kiosk in Settings → Kiosks → <b>Pride Card scanner</b>.
With it off, the kiosk shows the normal tap-to-start screen.</p>
{related(("arena-staff/how-kiosk-works", "How the Kiosk System Works"), ("arena-staff/name-check", "When a Visitor's Name Doesn't Match"),
         ("arena-staff/kiosk-troubleshooting", "Troubleshooting the Kiosk"))}
"""),

    page("name-check", "When a Visitor's Name Doesn't Match", "fa-id-card", f"""
<h2>When a Visitor's Name Doesn't Match</h2>
{lead("To stop people checking in as someone else, a <b>returning email must use the same name that's already on file</b>.")}
<p>Capital letters, spacing and accents don't matter, so "alex  RIVERA" and "Alex Rivera" match, but "Alexa Rivera" doesn't.
When it doesn't match, the kiosk shows <b>We couldn't verify your name</b> and asks them to see a student worker at the front desk.
For privacy, it never shows the name on file. If they press <b>Need help?</b>, your alert says
<b>Their name didn't match our records</b>.</p>
<h3>What you do</h3>
{steps("Ask the visitor for their name and school email. Check their ID if you need to.",
       "Open <b>Arena Staff → Students</b> and search their email to see the name on file.",
       "<b>If they mistyped</b>, have them try the kiosk again with the right name.",
       "<b>If the name on file is wrong</b> (a typo on their first visit, for example), open their profile → <b>More</b> → <b>Edit name or email</b> and fix it. That updates every past visit too.",
       "In a hurry? Check them in yourself with " + link("arena-staff/manual-checkin", "Manual Check-In") + ".")}
{tip("Admins can see every mismatch in <b>Settings → Arena → Sign-in Protection → Recent flags</b>, for example "
     "<i>Entered \"Alexa Rivera\" but this email is on file as \"Alex Rivera\"</i>.", "fa-flag")}
{warn("<b>Five wrong names in 15 minutes</b> for the same email pauses that email at the kiosk for 15 minutes and sends staff a "
      "high-priority alert. This stops someone guessing a classmate's name. You can still check them in manually.", "fa-shield-halved")}
<p class="ng-small">Admins turn this check on or off in Settings → Arena → Sign-in Protection → <b>Name must match records</b>.</p>
"""),

    page("bookings", "Bookings & the Booking Site", "fa-calendar-check", f"""
<h2>Bookings &amp; the Booking Site</h2>
{lead("Students can reserve a gaming station on the public booking site. When they arrive, they check in at the kiosk with their <b>6-digit booking code</b>.")}
<h3>How students book</h3>
<ul>
  <li>On any kiosk, <b>Book a visit</b> shows a QR code that opens the booking site on their phone. The address is shown underneath too.</li>
  <li>The arena TVs show a <b>Book a PC</b> QR code as well (hidden while online booking is off).</li>
  <li>They pick a day, start time and station, and get a confirmation email with their code.</li>
</ul>
<h3>Arriving with a booking</h3>
{steps("At the kiosk they tap <b>I have a booking</b> and enter their 6-digit code.",
       "Their station unlocks for them. Check-in opens a little before the start time.",
       "If they're more than a few minutes late, the booking becomes a <b>no-show</b> and the station is released.")}
<h3>What you'll notice on the floor</h3>
<ul>
  <li><b>Booked stations:</b> shortly before a booking starts, the kiosk shows that station as booked so walk-ins can't take it.</li>
  <li><b>Walk-in warning:</b> if a walk-in picks a PC with a booking later today, the kiosk tells them the time and offers
      <b>I want a different machine</b> or <b>I understand</b>.</li>
  <li><b>Automatic restart:</b> about 10 minutes before a booking starts, the station restarts and logs out anyone on it.</li>
  <li><b>In use today means no booking:</b> a station someone is playing on can't be booked for the rest of that day.</li>
  <li><b>Walk-in only stations</b> appear greyed out on the booking site.</li>
  <li><b>Suspended students</b> can't book, and their upcoming bookings are cancelled.</li>
</ul>
<h3>The Bookings page</h3>
<p><b>Arena Staff → Bookings</b> lists upcoming bookings, check-ins and no-shows. Club and group event requests also land here for
staff to approve or decline. The Live Feed's <b>Bookings soon</b> panel shows the next few.</p>
{tip("Admins set the booking rules (how far ahead, check-in window, no-show limits, bookable stations and blackout dates) in "
     "<b>Settings → Booking</b>. See " + link("setup/setup-booking", "Setting Up Online Booking") + ".", "fa-sliders")}
"""),
]
