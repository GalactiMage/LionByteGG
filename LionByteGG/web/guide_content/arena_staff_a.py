from ._h import steps, tip, warn, fix, link, legend, good, bad, page

PAGES = [
    page("common-sense", "Common Sense & Expectations", "fa-handshake", f"""
<h2>Common Sense &amp; Expectations</h2>
<p>Most of the job is being present, polite and paying attention. These ground rules keep everyone,
including you, covered.</p>
<ul>
  <li><b>Greet people</b> when they check in. It's small, but it sets the tone.</li>
  <li><b>Clock in only for your own scheduled shift</b>, and don't forget to clock out. See
      {link("arena-staff/clock-in-out", "Clocking In &amp; Out")}.</li>
  <li><b>Do your shift tasks</b> and check them off on {link("arena-staff/my-shift", "My Shift")} as you go. You can't clock out until they're all done.</li>
  <li><b>Never share</b> the staff passcode or your Nova login with anyone, including other students who aren't on staff.</li>
  <li><b>Don't leave the desk unattended</b> during open hours. Coordinate coverage with your shift.</li>
  <li><b>Complete wellness checks</b> for students when they come up, and document them properly.</li>
  <li><b>Make sure every machine works.</b> Found a broken PC, mouse or monitor? Flag it and tell the next shift; don't just avoid that station.</li>
  <li><b>Double-check names and emails</b> at manual check-in. That data becomes part of a real student record.</li>
  <li><b>Not sure about a rule?</b> Ask a teammate or note it in an incident report instead of guessing. When a policy call is genuinely unclear, escalate to full-time staff.</li>
</ul>
{warn("<b>Everything you do in Nova is logged</b> and traced to your account: PC actions, wellness checks, reports and settings changes. Use the tools for their purpose only.", "fa-user-shield")}
<p style="font-size:15px;margin-top:16px"><b>We're in this as a team.</b> Let's work together to make the
arena an amazing experience for everyone. 💛</p>
"""),

    page("my-shift", "My Shift: Your Shift, Tasks & Hours", "fa-user-clock", f"""
<h2>My Shift</h2>
<p><b>Arena Staff → My Shift</b> (the first link in the sidebar) is your home base while you work. It shows your shift,
lets you clock in and out, and holds the <b>tasks</b> you need to finish before you leave.</p>
{warn("My Shift only works once an admin has <b>linked your Nova account</b> to your LionShift (Discord) worker profile. If it says your account isn't linked, ask your director.", "fa-link")}

<h3>What's on the page</h3>
<ul>
  <li><b>The header</b> greets you and shows today's shift (role, time and room), an <b>On shift</b> badge with a live timer, and the big <b>Clock in</b> / <b>Clock out</b> button.</li>
  <li><b>The time cards</b> show when you clocked in, your last clock-out, how far through the shift you are, and how many tasks are done.</li>
  <li><b>My tasks</b> is your checklist for this shift (more below).</li>
  <li><b>Your stats</b>: hours and shifts this week, hours in the last 30 days, and how many of your tasks you've completed.</li>
  <li><b>Wellness checks</b>: how many wellness checks you handled today and this week.</li>
  <li><b>Recent shifts</b>: each shift with your clock-in and clock-out times, how long it was, and how many tasks you finished.</li>
</ul>

<h3>Your tasks</h3>
<p>Tasks come in three groups:</p>
{legend(("<b>Assigned to you</b>", "One-off tasks your director gave you, e.g. \"Restock the water fridge\". Always at the top."),
        ("<b>Start of shift</b>", "Your role's opening tasks (Opener, Mid-Shift or Closer)."),
        ("<b>Before you clock out</b>", "Your role's end-of-shift tasks."), cols=1)}
{steps("<b>Clock in.</b> Before that, you can see your tasks but can't check them off yet.",
       "Do each task, then <b>click it</b> to check it off. It turns green and saves straight away with the time you did it. Click again to undo a mistake.",
       "Watch the progress ring. When it hits <b>100%</b> you'll see <b>\"You're all set\"</b>.",
       "<b>Clock out</b> when your shift ends.")}
{warn("<b>You can't clock out until every task is checked off.</b> Until then the Clock out button is locked and says how many tasks are left. The clock button in the top bar is locked the same way. Only check a task off once you've actually done it; your director can see every task and when it was checked.", "fa-lock")}
{tip("Your director can add a task while you're on shift. It appears at the top of your list within a minute, and it has to be done before you clock out too.", "fa-user-tag")}

<h3>Common questions</h3>
{fix("The Clock out button is locked", "You still have tasks left. Scroll to <b>My tasks</b>, finish them and check them off. The button unlocks as soon as the last one is done.", "fa-lock")}
{fix("I can't check off a task", "You need to be clocked in. If you are and it still won't save, refresh the page. If you clocked in on Discord, give it a few seconds; Nova picks it up and adds your tasks.", "fa-square-check")}
{fix("A task doesn't apply today", "Do what you can, then talk to your director. They can remove an assigned task. Don't check off something you didn't do.", "fa-comments")}
{fix("I'm still clocked in from yesterday", "Clocking out isn't locked for a shift from an earlier day. Clock out, then clock in for today's shift and tell your director about the missed clock-out.", "fa-clock-rotate-left")}
"""),

    page("clock-in-out", "Clocking In & Out for Shifts", "fa-clock", f"""
<h2>Clocking In &amp; Out for Shifts</h2>
<p>Clock in from <b>{link("arena-staff/my-shift", "My Shift")}</b> (Arena Staff sidebar) or with the <b><i class="fas fa-clock"></i> clock button</b>
in Nova's top bar. Both walk you through Purdue WebClock (the official timekeeping system) and log your shift in
LionShift at the same time, so Nova and Discord always agree.</p>
{warn("<b>Before your first shift:</b> you must be officially <b>hired by Purdue HR</b>, and an admin must <b>link your Nova account</b> to your LionShift (Discord) worker profile. If the clock panel says your account isn't linked, ask an admin. It takes a second.", "fa-id-badge")}

<h3>When you have a shift today</h3>
<p>Click the clock button and Nova finds your shift for you. You'll see:</p>
<ul>
  <li><b>"You have this shift today"</b> with your <b>role</b> (Opener, Mid-Shift or Closer), the
      <b>time</b> (e.g. 2:00 PM – 6:00 PM) and your <b>room</b>.</li>
  <li>A <b>timing badge</b>: "Starts in 25m", "Started 4m ago", or a red <b>"Late by 12m"</b> once you're past the late-alert time.</li>
  <li>Your role's greeting and a <b>preview of your tasks</b> for the shift (required ones are marked).</li>
  <li><b>Who else is working today</b>, with a green dot on anyone already clocked in.</li>
</ul>
{steps("Click <b>Clock in for my [role] shift</b>. Purdue WebClock opens in a small pop-up window.",
       "Sign in with your <b>Purdue career login</b> and press WebClock's big <b>Clock In</b> button.",
       "Come back to Nova and press <b>Done, I've clocked in</b>. You're logged in LionShift and posted in the Discord shift log.",
       "Open <b>" + link("arena-staff/my-shift", "My Shift") + "</b> and check off your tasks as you do them.")}

<h3>Clocking out</h3>
<p>First make sure <b>every task on My Shift is checked off</b>. Then press <b>Clock out</b> on My Shift (or the clock button).
It shows <b>"You're on shift"</b> with when you clocked in, how long you've worked and when your shift ends. Press
<b>Clock out of my [role] shift</b>, clock out in WebClock, then press <b>Done</b>.</p>
{warn("If you still have tasks left, Nova shows <b>\"Finish your tasks to clock out\"</b> instead of the clock-out button, with a link to My Shift. It won't open WebClock until your tasks are done, so you never end up clocked out in WebClock but not in Nova.", "fa-list-check")}
{tip("Stay clocked in until the next student worker arrives for their shift or the arena closes. <b>Don't clock in early and don't forget to clock out.</b>", "fa-business-time")}

<h3>When you can't clock in</h3>
<p>The clock follows the <b>same rules as the LionShift bot in Discord</b>. You can clock in on a day you:</p>
<ul><li>are on the <b>published schedule</b>, or</li><li>picked up an <b>offered shift</b> from the shift board, or</li><li>are covering an <b>approved trade</b>.</li></ul>
<p>If none of those apply, you'll see <b>"Not eligible to clock in"</b> with the reason and your next shift. You'll also be blocked if you <b>gave your shift away</b> (someone picked up your offer, or your trade was approved).</p>
{fix("It says my account isn't linked yet", "Ask an admin to link your Nova account to your LionShift profile (Settings → LionShift → Worker Accounts). You can still clock in with the <b>Start Shift</b> button in Discord meanwhile.", "fa-link-slash")}
{fix("It says I'm not scheduled, but I am", "Check the schedule in LionShift. If your shift was just changed, close and reopen the clock panel; it updates live. Still wrong? Contact your director.", "fa-calendar-xmark")}
{fix("It says I'm still clocked in from yesterday", "You forgot to clock out last time. Clock out first (tasks don't block an old shift), then you can clock in for today's shift right away. Let your director know about the missed clock-out.", "fa-clock-rotate-left")}
{fix("It says \"Finish your tasks to clock out\"", "You have unchecked tasks. Open " + link("arena-staff/my-shift", "My Shift") + ", finish them and check them off, then clock out.", "fa-list-check")}
{fix("My shift changed while I was clocking in", "No problem. Nova accepts the shift you were shown (within 20 minutes) and flags the change for your director.", "fa-code-merge")}
{fix("WebClock won't open", "Your browser may have blocked the pop-up. Allow pop-ups for Nova, or press <b>Reopen WebClock</b>. If Purdue WebClock itself is down, contact the director.", "fa-window-restore")}
<p style="font-size:12.5px;color:var(--text-muted)">Purdue WebClock remains the official record of your hours. Nova and LionShift keep a matching log for scheduling and late alerts.</p>
"""),

    page("how-kiosk-works", "How the Kiosk System Works", "fa-tablet-screen-button", f"""
<h2>How the Kiosk System Works</h2>
<p>Each kiosk is a locked-down screen showing its own Nova sign-in page. Nothing runs on the kiosk itself; it's a window into Nova.</p>

<h3>What a visitor sees</h3>
{steps("They click the start screen. The kiosk asks <b>\"What brings you in today?\"</b>",
       "They pick an option:<ul style='margin:6px 0 0'><li><b>Visiting</b>: just checking in.</li><li><b>Play on a PC</b> (PC rooms): pick an open station from a live map.</li><li><b>Play on a Station</b> (console room).</li><li><b>I have a booking</b>: enter their 6-digit booking code.</li><li><b>Book a visit</b>: scan a QR code to reserve a station on their phone.</li></ul>",
       "They enter their <b>name</b> and <b>school email</b> and accept the arena rules. <b>← Back</b> and <b>Start over</b> are always available.",
       "Any <b>sign-in disclaimers</b> appear, then a welcome screen. Picked a PC? It unlocks for them. They appear on the <b>Live Feed</b> instantly.")}

<h3>Built-in protections</h3>
<ul>
  <li><b>Name check:</b> a returning email must use the name already on file. A mismatch sends them to you.
      See {link("arena-staff/name-check", "When a Visitor's Name Doesn't Match")}.</li>
  <li><b>Inactivity reset:</b> after <b>30 seconds</b> with no clicks or typing, the kiosk returns to its start screen
      and clears anything typed. For the last 10 seconds it shows <b>"Still there?"</b> with an
      <b>I'm still here</b> button. The timer is paused while a disclaimer is being read.</li>
  <li><b>Lockout:</b> too many failed attempts in a row locks the kiosk until staff unlock it.</li>
  <li><b>Sign-in limits</b> and the <b>ban/watch list</b> (set by admins).</li>
</ul>

<h3>How it talks to everything</h3>
<p>The kiosk only talks to Nova. Nova talks to GGLeap's cloud to check PC status and lock or unlock stations.
GGLeap limits how many requests we can make, so during a rush a PC unlock can take a few extra seconds.
That's expected, not broken.</p>
{warn("<b>If GGLeap is down or very slow</b>, Nova can't unlock PCs. Switch to using GGLeap directly and have students and staff check in under <b>Visiting</b> on the kiosk so we still log who enters the arena.", "fa-cloud-bolt")}
"""),

    page("starting-a-kiosk", "Starting Up a Kiosk (Step-by-Step)", "fa-power-off", """
<h2>Starting Up a Kiosk: Complete Walkthrough</h2>
<p>This page covers everything about getting a kiosk running, from a brand-new device to a tested, working
kiosk, plus the quick daily power-on routine. Read it once; after that you'll mostly need Part 2.</p>

<h3>Part 1: Setting up a brand-new kiosk device (one time)</h3>
<p>You'll need a Windows PC or laptop with <b>Google Chrome or Microsoft Edge</b> installed, connected to the
same network as the Nova server, and the kiosk already created in Nova by an admin
(<b>Settings → Arena → Kiosks → Add kiosk</b>).</p>

<div class="ng-mock ng-mock-loading">
    <div class="ng-mock-spinner"></div>
    <div class="ng-mock-title" style="font-size:14px;">Booting the device…</div>
    <div class="ng-mock-sub">Connecting to Wi-Fi / network</div>
    <div class="ng-mock-steps">
        <span class="on"><i class="fas fa-check"></i> Power on</span>
        <span class="on"><i class="fas fa-check"></i> Network connected</span>
        <span><i class="fas fa-circle-notch"></i> Waiting for browser…</span>
    </div>
</div>
<p class="ng-mock-caption">↑ The device powering on and joining the network: the first thing that has to work.</p>

<div class="ng-steps">
    <div class="ng-step"><div class="ng-step-n">1</div><div><b>Power on the device</b> and confirm it's on the arena network (Wi-Fi or Ethernet).</div></div>
    <div class="ng-step"><div class="ng-step-n">2</div><div><b>Log into Nova on that device</b> with an Arena Staff account, then click <b>Launch Kiosk</b> near the bottom of the sidebar (under <b>Launch</b>).</div></div>
</div>
<div class="ng-callout ng-callout-info"><i class="fas fa-circle-info"></i><div><b>Make sure you're logged into Nova on the device you want to turn into a kiosk</b> before continuing.</div></div>

<div class="ng-mock-warn">
    <div class="ng-mock-warn-head"><i class="fas fa-triangle-exclamation"></i><span>Turn This Device Into a Kiosk?</span></div>
    <div class="ng-mock-warn-body">This button is meant only for a device you actually want to turn into a Kiosk. It downloads a launcher that locks the screen into full-time kiosk mode.<br><br><b>Do not use this on your own laptop or a staff computer.</b></div>
    <div class="ng-mock-warn-foot"><span class="ngw-btn ngw-cancel">No, Cancel</span><span class="ngw-btn ngw-go">Yes, Set Up This Kiosk</span></div>
</div>
<p class="ng-mock-caption">↑ The warning Nova shows at this step. Read it every time.</p>
<div class="ng-callout ng-callout-warn"><i class="fas fa-triangle-exclamation"></i><div><b>Kiosk devices only.</b> Never do these steps on your own laptop or any computer you still need. It locks the browser into a full-screen mode that's designed to be hard to exit.</div></div>

<div class="ng-steps">
    <div class="ng-step"><div class="ng-step-n">3</div><div>Click <b>Yes, Set Up This Kiosk</b>. A <b>Select a Kiosk</b> tab opens with a card for every kiosk.</div></div>
</div>
<div class="ng-mock-picker">
    <div class="ng-mock-picker-head"><div class="ng-mock-picker-eyebrow">PNW Esports Arena</div><div class="ng-mock-picker-title">Select a Kiosk</div></div>
    <div class="ng-mock-picker-card">
        <div class="ng-mock-picker-top"><div class="ng-mock-picker-ico"><i class="fas fa-desktop"></i></div><div class="ng-mock-picker-status">Enabled</div></div>
        <div class="ng-mock-picker-name">Main Floor</div><div class="ng-mock-picker-room">Island Room A</div>
        <div class="ng-mock-picker-btn"><i class="fas fa-shield-halved"></i> Start Watchdog</div>
    </div>
</div>
<p class="ng-mock-caption">↑ Find the card matching your kiosk's label and room, then click <b>Start Watchdog</b>.</p>

<div class="ng-steps">
    <div class="ng-step"><div class="ng-step-n">4</div><div>This downloads <code>Launch-&lt;Label&gt;.bat</code>, with the server's address already built in. Nothing to configure.</div></div>
    <div class="ng-step"><div class="ng-step-n">5</div><div><b>Open the downloaded file on the kiosk PC and click "Yes, set up this kiosk".</b> Save any open work first. It adds itself to Windows startup, then restarts the PC after 10 seconds. Clicking <b>No</b> closes it and changes nothing.</div></div>
    <div class="ng-step"><div class="ng-step-n"><i class="fas fa-check"></i></div><div><b>The PC comes back on as the kiosk</b>, and does the same every time it turns on (sign in to Windows first if it asks). The kiosk is fully locked: no desktop, taskbar, address bar or exit button.</div></div>
</div>
<div class="ng-mock">
    <div class="ng-mock-bar"><span></span><span></span><span></span></div>
    <div class="ng-mock-body"><i class="fas fa-shield-halved ng-mock-ico"></i><div class="ng-mock-title">PNW Esports Arena</div><div class="ng-mock-sub">Click anywhere to check in</div><div class="ng-mock-btn">Check In</div></div>
</div>
<p class="ng-mock-caption">↑ A healthy, locked-down kiosk. This is what success looks like.</p>
<div class="ng-callout ng-callout-info"><i class="fas fa-key"></i><div><b>Always use the downloaded launcher.</b> Each kiosk's real sign-in page is protected by a secret that only exists in its own launcher file. Typing the kiosk's address by hand shows <b>"This Kiosk Isn't Started"</b> on purpose, so nobody can start a kiosk without its launcher.</div></div>

<div class="ng-steps">
    <div class="ng-step"><div class="ng-step-n">6</div><div><b>Confirm it's online.</b> On another device, check the <b>Kiosks</b> card on the right side of the <b>Live Feed</b> (admins: <b>Settings → Arena → Kiosks</b>). The kiosk should show <b>Online</b>.</div></div>
    <div class="ng-step"><div class="ng-step-n">7</div><div><b>Do a real test check-in</b> on the kiosk, then check the <b>Live Feed</b>. It should appear within a few seconds.</div></div>
    <div class="ng-step"><div class="ng-step-n">8</div><div><b>PC rooms only:</b> confirm the station picker lists the right machines. An empty or wrong list is a GGLeap grouping issue, not Nova.</div></div>
</div>

<h4>Exiting or releasing the kiosk (for maintenance)</h4>
<p>There's no exit button by design. <b>Alt+F4</b> closes the browser, or use the kiosk's passcode-protected
admin/release option first. Restart the PC to bring the kiosk back.</p>
<div class="ng-callout ng-callout-info"><i class="fas fa-lightbulb"></i><div><b>Starts by itself:</b> set-up puts the launcher in the PC's Windows <b>Startup</b> folder, so the kiosk comes back after a power cut or reboot. To turn the PC back into a normal one, delete <code>Launch-&lt;Label&gt;.bat</code> from that folder (type <code>shell:startup</code> in the Run box) and restart.</div></div>

<h3>Part 2: Daily power-on</h3>
<div class="ng-steps">
    <div class="ng-step"><div class="ng-step-n">1</div><div><b>Power on</b> and make sure it's on the arena network.</div></div>
    <div class="ng-step"><div class="ng-step-n">2</div><div>If it doesn't start kiosk mode by itself, download its launcher again and click <b>Yes</b>. Never open a normal browser and navigate there by hand.</div></div>
    <div class="ng-step"><div class="ng-step-n">3</div><div><b>Wait for the welcome screen</b> to load (a few seconds on first boot).</div></div>
    <div class="ng-step"><div class="ng-step-n">4</div><div><b>Check it shows Online</b> in the Live Feed's <b>Kiosks</b> card.</div></div>
    <div class="ng-step"><div class="ng-step-n">5</div><div>Stuck? See <a data-ng-link="arena-staff/kiosk-troubleshooting">Troubleshooting the Kiosk</a>.</div></div>
</div>

<h3>First-time setup problems</h3>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-triangle-exclamation"></i> The launcher says it couldn't find Chrome or Edge</div><div class="ng-fix-answer">Install Google Chrome (preferred) or Microsoft Edge, then run the launcher again.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-link-slash"></i> The kiosk page won't load</div><div class="ng-fix-answer">The device can't reach the Nova server. Make sure it's on the arena network (not guest Wi-Fi) and the server is running.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-circle-question"></i> It loads but still shows Offline</div><div class="ng-fix-answer">Give it a minute. Still offline? Restart the PC and check the network.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-rotate-left"></i> Downloaded the wrong kiosk's launcher</div><div class="ng-fix-answer">No harm done. Delete it and download the right card's launcher from Launch Kiosk → Select a Kiosk.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-lock"></i> "This Kiosk Isn't Started"</div><div class="ng-fix-answer">The page was opened without its launcher (typed or bookmarked by hand, or an old shortcut). Download a fresh launcher and run that.</div></div>
<div class="ng-fix"><div class="ng-fix-problem"><i class="fas fa-mobile-screen"></i> "Please Rotate to Portrait"</div><div class="ng-fix-answer">Kiosks run in portrait. Rotate the screen, or change the Windows display orientation to portrait.</div></div>
"""),

    page("kiosk-troubleshooting", "Troubleshooting the Kiosk", "fa-screwdriver-wrench", f"""
<h2>Troubleshooting the Kiosk</h2>
{fix("Kiosk shows <b>Locked</b>", "Too many failed attempts in a row. Unlock it from the lock alert in Nova, or enter the staff passcode on the kiosk. Admins can also unlock it in <b>Settings → Arena → Kiosks</b>.", "fa-lock")}
{fix("Kiosk shows <b>Offline</b>", "Check its network connection and that the device hasn't gone to sleep. Then an admin can press <b>Reload</b> for it in <b>Settings → Arena → Kiosks</b>.", "fa-wifi")}
{fix("Stuck on a loading spinner", "Reload that kiosk (Settings → Arena → Kiosks). Still stuck? Restart the device and run its launcher.", "fa-spinner")}
{fix("A visitor says their name \"doesn't match our records\"", "That's the name check. Follow " + link("arena-staff/name-check", "When a Visitor's Name Doesn't Match") + ".", "fa-id-card")}
{fix("The kiosk keeps going back to the start screen", "That's the 30-second inactivity reset, so a half-finished sign-in never sits on screen. Any touch restarts the timer, and <b>I'm still here</b> keeps them on the page.", "fa-hourglass-half")}
{fix("A student's PC won't unlock after check-in", "Check the station in PC Manager. It may be in Admin Mode or offline, or GGLeap may be briefly rate-limited. Try again in a minute, or unlock it from PC Manager.", "fa-desktop")}
{fix("\"Book a visit\" shows no QR code", "The kiosk couldn't load the code. Close the screen and open it again (it retries). Meanwhile, give the visitor the booking address shown under the code.", "fa-qrcode")}
{fix("Team Check-In button is missing or greyed out", "The feature is switched off. An admin can turn it on (Settings → Overview → Team check-in).", "fa-medal")}
{fix("Announcement banner isn't showing or updating", "Make sure it's switched on (Settings → Arena → Kiosk Announcement), then <b>Reload</b> the kiosk.", "fa-bullhorn")}
{fix("\"This Kiosk Isn't Started\"", "The page was opened without its own launcher. That's a security feature, not a bug. Run the kiosk's <code>Launch-&lt;Label&gt;.bat</code> file.", "fa-key")}
"""),

    page("name-check", "When a Visitor's Name Doesn't Match", "fa-id-card", f"""
<h2>When a Visitor's Name Doesn't Match</h2>
<p>To stop people checking in as someone else (or mistyping their name), a <b>returning email must use the same
name that's already on file</b>. Capital letters, spacing and accents don't matter, so "jay  MOON" and
"Jay Moon" match, but "May Moon" doesn't.</p>
<p>When it doesn't match, the kiosk shows <b>"We couldn't verify your name"</b> and asks them to <b>see a student
worker at the front desk</b>. For privacy, it never shows the name on file.</p>
<h3>What you do</h3>
{steps("Ask the visitor for their name and their school email, and check their ID if you need to.",
       "Open <b>Arena Staff → Students</b> and search their email to see the name on file.",
       "<b>If they just mistyped</b>, have them try the kiosk again with the correct name.",
       "<b>If the name on file is wrong</b> (for example a typo on their very first visit), open their profile and fix the name. That updates every past visit too, so the right name works from now on.",
       "In a hurry? Check them in yourself with " + link("arena-staff/manual-checkin", "Manual Check-In") + ".")}
{tip("Every mismatch appears in <b>Settings → Arena → Sign-in Protection → Recent flags</b> (admins) as <b>Name mismatch</b>, e.g. <i>Entered \"May Moon\" but this email is on file as \"Jay Moon\"</i>.", "fa-flag")}
{warn("<b>Five wrong names in 15 minutes</b> for the same email pauses that email at the kiosk for 15 minutes and sends staff a high-priority alert. This stops someone guessing a classmate's name. You can still check them in manually.", "fa-shield-halved")}
<p style="font-size:12.5px;color:var(--text-muted)">Admins can turn this check on or off: Settings → Arena → Sign-in Protection → <b>Name must match records</b>.</p>
"""),

    page("bookings", "Bookings & the Booking Site", "fa-calendar-check", f"""
<h2>Bookings &amp; the Booking Site</h2>
<p>Students can reserve a gaming station ahead of time on the public booking site. When they arrive, they check in
at the kiosk with their <b>6-digit booking code</b>.</p>
<h3>How students book</h3>
<ul>
  <li>On any kiosk, <b>Book a visit</b> shows a QR code that opens the booking site on their phone.
      The code never expires, and the address is shown underneath too.</li>
  <li>They pick a day, start time and station, and get a confirmation with their code.</li>
</ul>
<h3>Arriving with a booking</h3>
{steps("At the kiosk they click <b>I have a booking</b> and enter their 6-digit code.",
       "Their station unlocks for them. Check-in opens a little before the start time.",
       "If they're more than a few minutes late, the booking becomes a <b>no-show</b> and the station is released.")}
<h3>What you'll notice on the floor</h3>
<ul>
  <li><b>"Booked" stations:</b> shortly before a booking starts, the kiosk shows that station as booked so walk-ins can't take it.</li>
  <li><b>Walk-in warning:</b> if a walk-in picks a PC that has a booking later today, the kiosk tells them the time and offers
      <b>I want a different machine</b> or <b>I understand</b>.</li>
  <li><b>Automatic restart:</b> about 10 minutes before a booking starts, the station restarts and logs out anyone on it, so it's ready on time.</li>
  <li><b>In use today means no booking:</b> a station someone is playing on can't be booked for the rest of that day.</li>
  <li><b>Walk-in only stations</b> appear greyed out on the booking site.</li>
</ul>
<h3>The Bookings tab</h3>
<p><b>Arena Staff → Bookings</b> lists upcoming bookings, check-ins and no-shows. Club and group event requests
also land here for staff to approve or decline.</p>
{tip("Admins set the booking rules (how far ahead, check-in window, no-show limits, bookable stations and blackout dates) in <b>Settings → Booking</b>. See " + link("setup/setup-booking", "Setting Up Online Booking") + ".", "fa-sliders")}
"""),
]
