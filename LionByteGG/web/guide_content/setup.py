from ._h import steps, lead, tip, warn, fix, link, legend, table, related, page
import os

# Kept in LionByteGG/.env (never committed to git), so the password isn't stored in source.
_BIOS_PW = os.environ.get("NOVA_BIOS_SUPERVISOR_PASSWORD") or "(ask the director for the supervisor password)"

PAGES = [
    page("setup-clock-in", "Setting Up Nova Clock-In for Student Workers", "fa-user-clock", f"""
<h2>Setting Up Nova Clock-In for Student Workers</h2>
<p>Once this is set up, a student worker opens <b>Arena Staff → My Shift</b> (or the <i class="fas fa-clock"></i> clock button)
and sees <b>"You have this shift today"</b> with their role, room, tasks and coworkers. They can only clock in on days LionShift
says they work, exactly like the Discord panel, and can't clock out until their tasks are done. Plan on about 2 minutes per worker.</p>
{tip("The easiest way to do all of this is <b>LionShift → Workers</b>. Its <b>Adding a student worker</b> guide walks you through each step with live progress. " + link("admins/student-workers-admin", "The LionShift Page"), "fa-id-card-clip")}

<h3>What you need first</h3>
<ul>
  <li>The <b>LionShiftGG bot is running</b> and the worker has used it at least once, so they appear as a LionShift worker. Anyone with the Student Worker role in Discord shows up.</li>
  <li>The worker is on a <b>published</b> LionShift schedule. Draft schedules are ignored on purpose.</li>
  <li>The <b>WebClock link</b> is set: Settings → Nova → Users &amp; Access → <b>WebClock</b>. It's the Purdue WebClock page the clock button opens.</li>
</ul>

<h3>Step 1: Give the worker a Nova account</h3>
<p>Pick whichever is easier:</p>
{steps("<b>Fastest:</b> LionShift → <b>Workers</b> → <b>Set up</b> on the worker → <b>Create new account</b> (or Settings → LionShift → Worker Accounts → <b>Create account</b>). Nova makes a Student Workers account, links it, and shows a <b>temporary password once</b>. Copy it and give it to them in person or by DM.",
       "<b>Or by hand:</b> Admin → Users &amp; Groups → <b>Create User</b>, put them in the <b>Student Workers</b> group, and pick them in the <b>LionShift worker (Discord)</b> box. Typing their name suggests a match.")}

<h3>Step 2: Link existing accounts</h3>
<p>Already have Nova accounts? On <b>LionShift → Workers</b>, press <b>Set up</b> and pick their account. To link many at once, use <b>Settings → LionShift → Worker Accounts</b>:</p>
<ul>
  <li><b>Suggested</b> rows are matched by name. Check them, then click <b>Link all suggested</b>.</li>
  <li>For anyone else, click <b>Link</b> and choose their Nova account. <b>Change</b> and <b>Unlink</b> are on the same row.</li>
  <li>Each Discord account can be linked to only one Nova account, and the reverse. Re-linking moves the link safely.</li>
</ul>

<h3>Step 3: Check the rules</h3>
<p>Settings → LionShift → <b>Nova clock-in rules</b>:</p>
{legend(("<b>Only allow clock-in with a shift today</b>", "On (recommended). Off = anyone linked can clock in any day."),
        ("<b>Student workers must be linked</b>", "On (recommended). Unlinked Student Workers can't use the button."), cols=1)}

<h3>Step 4: Set up their tasks</h3>
<p>Each role's checklist comes from <b>LionShift → Tasks → Role checklists</b> (per room and role). Workers see them on My Shift and must
check every one off before clocking out, so keep the list to things that really need doing. For one-off jobs, assign a task
to a specific worker with <b>LionShift → Tasks → Assigned to workers</b> instead.</p>

<h3>Step 5: Test it with the worker</h3>
{steps("Have the worker sign in to Nova and open <b>Arena Staff → My Shift</b>.",
       "They should see their shift card: <b>\"You have this shift today\"</b> (or \"Your next shift\" if it's later in the week).",
       "Click <b>Clock In</b>. Nova opens WebClock, then asks them to confirm. A <b>Shift Started … via Nova WebClock</b> message appears in the Discord shift-log channel.",
       "Their tasks appear on My Shift. Check one off, then try <b>Clock out</b>: it stays locked until every task is done.",
       "On <b>LionShift → Workers</b> (and the Overview), they now show <b>On shift</b> with their task progress.")}

<h3>How Nova decides who can clock in</h3>
<ul>
  <li><b>Allowed:</b> a shift on today's published schedule, a shift they <b>picked up</b> from the board, or one they're covering through an <b>approved trade</b>.</li>
  <li><b>Not allowed:</b> a shift they offered that someone claimed, or one they traded away.</li>
  <li>The shift is picked by time: clock-in opens 45 minutes before a shift starts. Late arrivals still clock in, and the card says how late they are.</li>
  <li><b>Live:</b> if a director edits or publishes the schedule, Nova uses the new version within seconds. An open clock panel refreshes on its own.</li>
  <li>Clocking out is allowed once <b>every task on My Shift is checked off</b>. A clock-in left open for 20+ hours is flagged as stale, and stale clock-ins are never blocked by tasks.</li>
  <li>Admins and other staff without a link can still use the regular WebClock button.</li>
</ul>
{warn("After LionShift code updates, restart the LionShift bot (Master Terminal → <code>restart shift</code>) so Nova clock-ins post to Discord.", "fa-rotate")}
<p>Something not working? See {link("troubleshooting/clock-in-troubleshooting", "Troubleshooting Clock-In")}.</p>
"""),

    page("setup-booking", "Setting Up Online Booking", "fa-calendar-plus", f"""
<h2>Setting Up Online Booking</h2>
<p>Visitors can reserve a station ahead of time on the public booking site. Kiosks show a <b>Book a visit</b> card with a
QR code that opens it on their phone.</p>
<h3>Turn it on</h3>
{steps("Settings → Booking → <b>Booking Site</b>: turn on <b>Online booking</b>. The <b>Public link</b> card shows the address and a copy button.",
       "Optionally set the <b>Headline</b>, <b>Subtitle</b> and a <b>Notice banner</b>, and choose whether a phone number is required or event/group requests are allowed.",
       "Settings → Booking → <b>Times &amp; Limits</b>: how far ahead people can book, the start-time spacing, the minimum lead time and the check-in window.",
       "Settings → Booking → <b>Stations &amp; Blackouts</b>: pick which stations can be booked, and add <b>Blackout dates</b> (holidays, tournaments).")}
<h3>How a booked station is protected</h3>
{legend(("<b>Show \"Booked\" on the kiosk</b>", "How many minutes before the start time the station is held"),
        ("<b>Restart the station</b>", "Clears whoever is on it so it's ready in time"),
        ("<b>Check-in opens early by</b>", "When the visitor can check in at the kiosk"),
        ("<b>Release if late by</b>", "A no-show gives the station back after this many minutes"),
        ("<b>Pause online booking after…</b>", "Repeat no-shows lose online booking for a while"), cols=1)}
<h3>The kiosk QR code</h3>
<p>The <b>Book a visit</b> QR code always points at the same public booking address, so it <b>never expires</b>. There's
nothing to regenerate. It only needs the public address (<code>SIGNAGE_PUBLIC_URL</code> in the server's <code>.env</code>)
to be correct. Scan it once with a phone after any address change.</p>
{tip("Staff see and manage bookings in Arena Staff → <b>Bookings</b>. See " + link("arena-staff/bookings", "Bookings &amp; the Booking Site") + ".", "fa-calendar-check")}
"""),

    page("add-staff-account", "Adding a New Staff Account", "fa-user-plus", f"""
<h2>Adding a New Staff Account</h2>
<p>Every login belongs to a <b>permission group</b> that controls exactly which pages, buttons and guide folders that person sees.</p>
{steps("Open <b>Admin → Users &amp; Groups</b> (account menu → Users &amp; Groups).",
       "Need a new mix of access? Create a <b>group</b> first (see " + link("setup/setup-permission-groups", "Creating Permission Groups") + "). Otherwise reuse one, such as Student Workers.",
       "Click <b>Create User</b>, set a username and a temporary password, and choose the group.",
       "<b>Student worker?</b> Pick them in <b>LionShift worker (Discord)</b> so the clock button follows their schedule. See " + link("setup/setup-clock-in", "Setting Up Nova Clock-In") + ".",
       "Give them their login in person or by DM, never in a public channel, and ask them to change the password (account menu → Change Password).")}
{tip("For student workers, <b>Settings → LionShift → Worker Accounts → Create account</b> does all of this in one click.", "fa-bolt")}
"""),

    page("setup-ggleap-keys", "Setting Up GGLeap API Keys", "fa-key", f"""
<h2>Setting Up GGLeap API Keys</h2>
<p>Nova needs <b>two separate GGLeap API keys</b>: one for PC status, screen locks and group sync, and one for
game-library calls. Both are created on GGLeap's site.</p>
{steps("Go to <b>https://admin.ggleap.com/settings/api/public-api</b> and create <b>2 API keys</b>.",
       "In Nova, open <b>Settings → Nova → GGLeap &amp; Integrations → GGLeap API Keys</b>.",
       "Paste one key into each box. <b>It doesn't matter which key goes where, as long as they're two different keys.</b>",
       "Click <b>Test</b> for each key first. Only when both succeed, click <b>Save</b>.",
       "Saving applies the keys right away. If anything still looks stuck, restart the LionByteGG bot (Master Terminal → <code>restart bot</code>), since the bot uses the keys too.")}
{tip("Keys are stored only in the server's private <code>.env</code> file. Nova shows just the last 4 characters and never puts them in code.", "fa-lock")}
{warn("If screen locks, PC status or group sync suddenly fail, the key was most likely deleted or rotated in GGLeap. Create a new one and repeat these steps.", "fa-triangle-exclamation")}
"""),

    page("setup-new-kiosk", "Setting Up a New Kiosk (Start to Finish)", "fa-desktop", f"""
<h2>Setting Up a New Kiosk</h2>
<p>There are two halves: <b>create the kiosk in Settings</b> (admins), then <b>start it on the device</b> (any staff member).</p>
<h3>1. Create it in Settings</h3>
{steps("Open <b>Settings → Arena → Kiosks</b> and click <b>Add kiosk</b>.",
       "Enter the <b>Room</b>, an optional <b>Label</b> (defaults to \"Kiosk N\"), and the <b>Room type</b>: <i>PC Room</i> shows a live station picker; <i>Standard / console room</i> offers Visiting and Play.",
       "Save. The kiosk gets its own ID and appears with live Online/Offline status, plus <b>Unlock</b> and <b>Reload</b> buttons.")}
<h3>2. Start it on the device</h3>
<p>Follow {link("arena-staff/starting-a-kiosk", "Starting Up a Kiosk (Step-by-Step)")}: <b>Launch Kiosk → Select a Kiosk →
Start Watchdog</b>, then open the downloaded file on the kiosk PC and click <b>Yes</b>. It sets itself up and restarts.</p>
<h3>3. Set its power schedule</h3>
<p>In the kiosk's row, under <b>This kiosk's PC</b>, turn on <b>Turn this PC off by itself</b> and pick the time and days. See
{link("setup/setup-kiosk-power", "Kiosk PCs: Power Schedule, Restart &amp; Shut Down")}.</p>
{tip("To retire a kiosk, remove it in Settings → Arena → Kiosks. Its sign-in history is kept.", "fa-trash-can")}
"""),

    page("setup-kiosk-power", "Kiosk PCs: Power Schedule, Restart & Shut Down", "fa-power-off", f"""
<h2>Kiosk PCs: Power Schedule, Restart &amp; Shut Down</h2>
{lead("Each kiosk PC can turn itself off at a set time, and admins can restart or shut it down from Nova. "
      "The kiosk's launcher on that PC does the work; Nova holds the settings.")}

<h3>The power schedule</h3>
{steps("Open <b>Settings → Arena → Kiosks</b> and find the kiosk.",
       "Under <b>This kiosk's PC</b>, turn on <b>Turn this PC off by itself</b>.",
       "Pick the time and the days. Both floor kiosks are set to <b>8:00 PM every day</b> right now.",
       "Save. The launcher picks it up within seconds and keeps its own copy, so it still turns off on time if Nova is down.")}
<p>What happens at that time:</p>
<ul>
  <li>The kiosk shows <b>Turns off at 8:00 PM</b> at the bottom of the screen (amber in the last 15 minutes).</li>
  <li>For the last 60 seconds it shows a full-screen countdown, then <b>Good night</b>, and Windows shuts down.</li>
  <li>If a student is in the middle of checking in, it waits for them to finish, then turns off.</li>
  <li>If the PC was asleep and missed the time by more than 30 minutes, it waits until the next day instead of shutting down when it wakes.</li>
  <li>Staff can stop it for one night with <b>Staff: keep it on tonight</b>, on the countdown or in the kiosk's Admin Panel. The kiosk then says <b>Staying on tonight</b>.</li>
</ul>
<p>To turn a kiosk back on, press the PC's power button. The kiosk opens by itself.</p>

<h3>Restart and Shut down from Nova</h3>
<ul>
  <li>Each kiosk row has <b>Restart</b> and <b>Shut down</b>. The page also has <b>Restart all PCs</b> and <b>Shut down all PCs</b> (they skip the Demo Kiosk).</li>
  <li>The kiosk shows <b>This kiosk is restarting</b> (or shutting down) and <b>Be right back</b> with a short countdown, then does it.</li>
  <li>An order the PC doesn't pick up within a minute is dropped, so a PC that was off doesn't restart when someone turns it on later.</li>
  <li>Staff at the kiosk can do the same from its Admin Panel: <b>Restart PC</b> and <b>Shut down PC</b>.</li>
</ul>
{table(("Nova says the kiosk…", "Meaning"),
       ("<b>can't be reached</b>", "The PC is off, or its launcher isn't running. Turn it on."),
       ("<b>still has the older launcher</b>", "On that PC, open Nova, click <b>Launch Kiosk</b>, and run the new launcher file."),
       ("<b>is running on the Nova server</b>", "That kiosk page is open on the server itself, which Nova will never restart or shut down."))}
{warn("Restart and Shut down act on the whole PC. Use them on kiosk PCs only. Nova refuses to send them to the server.", "fa-triangle-exclamation")}

<h3>Card scanner</h3>
<p>Each kiosk row also has <b>Card scanner</b>: whether the scanner is plugged into that PC, and <b>Reset scanner</b>, which turns it
off and on again (like unplugging it). The kiosk's launcher lists the USB keyboards on the PC (the scanner is one) and Nova works
out which is the scanner from its name. If it can't tell, pick it with <b>This is the scanner</b> (or <b>Change</b> to pick a different one).</p>
{table(("It says", "Meaning"),
       ("<b>Connected</b>", "The scanner is plugged in."),
       ("<b>Not found</b>", "The scanner this kiosk uses isn't plugged in. The kiosk tells students to sign in manually until it's back."),
       ("<b>Can't tell which USB keyboard is the scanner</b>", "Pick it from the list. Nova remembers it."),
       ("<b>Reset scanner isn't set up on that PC yet</b>", "Install the new kiosk program on it and click <b>Yes</b> when Windows asks for permission."),
       ("<b>Needs the new kiosk program</b>", "That PC's launcher is older than the scanner check. Install the new one."))}
<p class="ng-small">Reset scanner works through a Windows task the kiosk program makes once, with the admin <b>Yes</b> at install. It can
only turn USB keyboards off and on; staff at the kiosk have the same button in its Admin Panel.</p>
"""),
    page("setup-ggleap-bios", "GGLeap PC BIOS Requirements", "fa-microchip", f"""
<h2>GGLeap PC BIOS Requirements</h2>
<p>Every arena PC must have its BIOS set up exactly like this so it network-boots into GGLeap and stays controllable
(lock/unlock, status, remote power on). A wrong setting can look fine for weeks, then the PC goes "missing" in GGLeap
or won't boot after an update.</p>
{warn("<b>Do this before students rely on the machine.</b> Expect to restart the PC several times while you work through these settings.", "fa-triangle-exclamation")}
{tip("<b>Glitchy white or bright screen when entering BIOS?</b> Connect the PC to the monitor with <b>HDMI</b>, restart it, and try again.<br><b>BIOS key for ASRock motherboards:</b> <code>DEL</code>", "fa-display")}
<h3>The required settings at a glance</h3>
{legend(("<b>Secure Boot</b>", "Enabled, mode <b>STANDARD</b>"),
        ("<b>CSM</b>", "Off"),
        ("<b>TPM</b> (fTPM / PTT)", "Enabled"),
        ("<b>IOMMU</b> + DMA Protection", "Enabled (ASRock)"),
        ("<b>Boot from Onboard LAN</b>", "Enabled (needed to network-boot)"),
        ("<b>Wake-on-LAN</b> (Power On By PCI-E)", "Enabled (usually default)"),
        ("<b>Boot priority #1</b>", "UEFI: PXE IPv4 Realtek PCIe 2.5GBE Family Controller"),
        ("<b>All other boot options</b>", "Disabled"), cols=1)}
{warn("<b>Clear all Secure Boot keys</b>, then install the standard/default keys and set Secure Boot mode to <b>STANDARD</b>. Leftover keys are a common cause of boot failures.", "fa-key")}

<h3>Step by step</h3>
<h4>1. IOMMU</h4>
<p><b>Advanced → AMD CBS → NBIO Common Options</b>: enable <b>IOMMU</b> and <b>DMA Protection</b>. Leave everything else as it is.</p>
<h4>2. Secure Boot</h4>
<p><b>Security → Secure Boot</b>: enable <b>Secure Boot</b>.</p>
{fix("\"Secure boot can be enabled when System is in User Mode…\"", "Set <b>Secure Boot Mode</b> to <b>STANDARD</b> first. Without the standard keys installed, the BIOS has no keys to work with and won't enable Secure Boot.")}
<h4>3. CSM</h4>
<p><b>Boot → CSM (Compatibility Support Module)</b>: <b>disable</b> it. Leaving CSM on makes the PC fail to boot or misbehave.</p>
<h4>4. Lock the BIOS with a supervisor password</h4>
<p><b>Security → Supervisor Password</b>, then enter <code>{_BIOS_PW}</code> twice.</p>
{warn("Type it very carefully. A typo locks you out of the BIOS, and the board will need a complete reset.", "fa-lock")}
<h4>5. PXE network boot</h4>
{steps("<b>Boot</b>: enable <b>Boot from Onboard LAN</b>.",
       "Under <b>Boot Option Priorities</b>, set <b>UEFI: PXE IPv4 Realtek PCIe 2.5GBE Family Controller</b> as <b>Boot Priority #1</b>.",
       "Disable every other boot option.")}
{tip("Don't see the Realtek PXE entry after enabling Boot from Onboard LAN? Press F10 to save, restart, and go back into BIOS. It usually appears after a reboot.", "fa-rotate")}
<h4>6. Boot the machine</h4>
<p>Press <b>F10</b> to save and boot. If you reach the <b>GGLeap login screen</b> with no errors, the BIOS is set up correctly.
Then confirm the PC appears in PC Manager and responds to lock/unlock.</p>
"""),

    page("setup-hours-access", "Configuring Arena Hours & Access", "fa-clock", f"""
<h2>Configuring Arena Hours &amp; Access</h2>
<p>Everything here is in <b>Settings → Arena</b>. Changes save when you click <b>Save changes</b> (or press Ctrl+S), and kiosks pick them up within seconds.</p>
<h3>Opening and closing</h3>
<ul>
  <li><b>Arena open</b> (General &amp; Sign-in → Master switch, also on the Overview): turns every kiosk on or off at once, whatever the schedule says. Use it for unplanned closures.</li>
  <li><b>Weekly hours</b> (Hours): open/closed and start/end times for each day.</li>
  <li><b>One schedule for everything:</b> the kiosk hours and the LionByteGG bot's Discord status hours are the same schedule.
      Change them in <b>Settings → Arena → Hours</b> <i>or</i> in <b>Settings → LionByteGG → Discord Status Hours</b> and both update.
      The kiosks follow within seconds and the bot's status within a minute, with no restart.</li>
  <li><b>"Closing soon" warning</b> (Hours): minutes before close when kiosks warn that the arena is closing and stop new PC check-ins.</li>
</ul>
<h3>Who can sign in</h3>
<p>General &amp; Sign-in → <b>Who can sign in</b>: the allowed email domains. Only visitors with those domains can check in.</p>
<h3>Staff passcode &amp; lockouts</h3>
<p>Kiosks → <b>Staff unlock</b>:</p>
<ul>
  <li><b>Staff passcode</b> (4–12 digits): staff type it on a kiosk to force-unlock a machine, bypass hours, clear failed attempts, or unlock a disabled kiosk for maintenance.</li>
  <li><b>Failed attempts before lockout</b>: wrong entries in a row before a kiosk locks and needs staff.</li>
</ul>
{tip("Everything the passcode does can also be done remotely: Settings → Arena → Kiosks (Unlock / Reload) or the Master Terminal (<code>kiosk unlock all</code>). "
     "What staff see after entering it: " + link("arena-staff/kiosk-admin-panel", "The Kiosk Admin Panel") + ".", "fa-wifi")}
<h3>Staff cards</h3>
<p>Staff cards are ID-card-size barcode cards that open a kiosk's Admin Panel when scanned. Once any card is active, the kiosks hide the shield button;
staff without a card hold the clock for 3 seconds and use the passcode. Making, printing (and printing again), switching off and deleting them,
and what to do when one is lost: {link('setup/setup-staff-cards', 'Kiosk Staff Cards')}.</p>
{warn("<b>Lost or misplaced card:</b> switch it off, delete it, and make a new one, straight away. " + link("setup/setup-staff-cards", "How to"), "fa-key")}
<p>The arena hours also drive the TVs' closing countdown and closing screens, and the end of wellness checks for the day.</p>
"""),

    page("setup-staff-cards", "Kiosk Staff Cards: Make, Print, Replace & Delete", "fa-id-badge", f"""
<h2>Kiosk Staff Cards</h2>
{lead("Staff cards are ID-card-size barcode cards that open a kiosk's Admin Panel when they're scanned. They work like keys, "
      "so they're handled like keys: if one goes missing, it's switched off, deleted and replaced with a new one.")}

<h3>How they keep the arena safe</h3>
<ul>
  <li>Each card holds a random 39-digit number. <b>Nova never stores the number</b>, only a one-way fingerprint of it, so nobody can
      read a card back out of Nova or its files.</li>
  <li>Because of that, the barcode can only be printed when it's made. <b>Print again</b> doesn't copy the old card: it gives the card a
      <b>new</b> barcode, and the old printed copy stops working.</li>
  <li>A card only opens the panel on a real kiosk (started from its launcher). Scanning unknown cards again and again locks scanning
      for a while, like wrong passcodes.</li>
  <li>Once any card is on, the kiosks hide the shield button. Staff without a card hold the kiosk's clock for 3 seconds and use the passcode.</li>
</ul>

<h3>Make a card</h3>
{steps("Open <b>Settings → Arena → Kiosks</b> and scroll down to <b>Staff cards</b>.",
       "Click <b>Make a card</b> and give it a name, such as <b>Staff Key 3</b> or the staff member's name. Leave it empty for the next "
       "<b>Staff Key</b> number. The name is printed on the card.",
       "A print page opens in a new tab. Print it at <b>100% / Actual size</b> with <b>Background graphics</b> turned on.",
       "Cut the card out on the corner marks and put it in a badge sleeve.",
       "Scan it at a kiosk to check it opens the Admin Panel, then close the print tab.")}
{tip("Closed the print tab before printing, or the printer jammed? No problem: click <b>Print again</b> next to the card (see below).", "fa-print")}

<h3>The buttons next to each card</h3>
{table(("Button", "What it does", "Use it when"),
       ("<i class='fas fa-print'></i> <b>Print again</b>", "Gives the card a <b>new barcode</b> and opens its print page. Any copy printed "
        "before stops working straight away.", "The print tab was closed before printing, the print came out wrong, or the card is worn out"),
       ("<i class='fas fa-pen'></i> <b>Rename</b>", "Changes the card's name in Nova and in the admin log. The printed card keeps its old name.",
        "The card moves to a different staff member"),
       ("<i class='fas fa-ban'></i> <b>Switch off</b>", "The card stops opening the Admin Panel on every kiosk at once, and any panel it has open "
        "right now locks. It stays in the list, greyed out, so you can see its history.", "A card is lost, misplaced or someone left"),
       ("<i class='fas fa-trash'></i> <b>Delete</b>", "Removes the card from Nova completely: its fingerprint, name and use history. "
        "Only a line in the admin log remains saying it was deleted. Can't be undone.", "After switching off a lost card, or to tidy up old cards"))}

<h3>A card is lost or misplaced</h3>
{warn("Treat a missing card as lost, even if it'll \"probably turn up\". Don't wait: anyone who finds it could open a kiosk's Admin Panel.", "fa-key")}
{steps("Open <b>Settings → Arena → Kiosks → Staff cards</b> and find the card by its name.",
       "Click <b>Switch off</b> and confirm. It stops working on every kiosk straight away.",
       "Click <b>Delete</b> (the trash button) and confirm. Nova removes it completely.",
       "Click <b>Make a card</b> to make the staff member a new one, and print it.",
       "If the old card turns up later, cut it up and throw it away. It will never work again.")}
{tip("Every card shows when and where it was last used. If a lost card shows a use after it went missing, tell a director.", "fa-clock-rotate-left")}

<h3>Fixes</h3>
{fix("The print page didn't open", "Your browser blocked the pop-up. Allow pop-ups for Nova (the icon at the right of the address bar), "
     "then click <b>Print again</b> on the card.", "fa-window-restore")}
{fix("The printed barcode won't scan", "Check it was printed at <b>100% / Actual size</b> (not \"Fit to page\") with background graphics on. "
     "Click <b>Print again</b> and reprint it. The bad copy stops working by itself.", "fa-barcode")}
{fix("A card says <b>That staff card isn't active</b> at the kiosk", "It was switched off, deleted or printed again (an older copy). "
     "Use the newest print of the card, or make a new card.", "fa-id-card")}
{fix("<b>Print again</b> isn't there", "The card is switched off. A switched-off card can't come back. Delete it and make a new one.", "fa-ban")}

{related(("arena-staff/kiosk-admin-panel", "The Kiosk Admin Panel"), ("setup/setup-hours-access", "Configuring Arena Hours &amp; Access"),
         ("setup/setup-new-kiosk", "Setting Up a New Kiosk (Start to Finish)"))}
"""),

    page("setup-announcement", "Setting Up the Kiosk Announcement Banner", "fa-bullhorn", f"""
<h2>Setting Up the Kiosk Announcement Banner</h2>
<p>Put one message across the top of every kiosk at once, for example "Tryouts today, check in at the front desk".</p>
{steps("Open <b>Settings → Arena → Kiosk Announcement</b>.",
       "Turn on <b>Show announcement</b> and type the message.",
       "Pick a color style (Solid, Gradient Wave or Rainbow Cycle) and colors, then scrolling or static text, size, speed, glow and uppercase.",
       "Check the <b>Live preview</b>. It's exactly what kiosks will show. Then save.")}
{tip("In a hurry? Toggle it from the <b>Overview</b>, or type <code>announce Your message</code> (and <code>announce off</code>) in the Master Terminal.", "fa-bolt")}
"""),

    page("setup-signage-tv", "Setting Up a New Signage TV", "fa-tv", f"""
<h2>Setting Up a New Signage TV</h2>
{lead("Any screen with a web browser can show the arena signage: a Smart TV's built-in browser, a PC or a stick PC. "
      "The page updates itself, so once it's open you don't need to touch it again.")}
{steps("In Nova, click <b>Launch Signage</b> (Arena Staff sidebar, under Launch). It shows the signage address and a <b>Copy URL</b> button. The address works from any network.",
       "On the TV, open its built-in web browser and enter that address.",
       "Optional: add <code>?name=North%20TV</code> to the end so it has a clear name in the Signage Editor's <b>Screens</b> list. "
       "If it stutters, add <code>&amp;fx=lite</code> (or <code>?fx=lite</code> if it's the only option).",
       "Make the browser full screen, and turn off the TV's own screen saver or eco dimming if it has one.",
       "Press any button on the remote once so the TV allows sound for Arena Radio.",
       "Check the TV appears as online under <b>Screens</b> in the Signage Editor.")}
{tip("Set the TV's own on and off timer to the arena's opening and closing time so it isn't on all night. The north and south Samsung TVs are "
     "already set up this way; see " + link("admins/signage-tv-displays", "Signage TV Displays") + ".", "fa-clock")}
{warn("Screen care (burn-in protection) is on by default in the Signage Editor's Layout tab. Leave it on for every TV that shows the signage all day.", "fa-display")}
{related(("admins/signage-editor", "The Signage Editor"), ("troubleshooting/signage-troubleshooting", "Troubleshooting the TVs"))}
"""),
    page("setup-signin-protection", "Setting Up Sign-in Protection", "fa-user-shield", f"""
<h2>Setting Up Sign-in Protection</h2>
<p><b>Settings → Arena → Sign-in Protection</b> stops spam sign-ins, station hoarding and wrong names.</p>
{legend(("<b>Enable sign-in guards</b>", "Turns on the limits below"),
        ("<b>Cooldown between check-ins</b>", "Minutes between sign-ins per person (0 = off)"),
        ("<b>Max check-ins a day</b>", "Per email (0 = unlimited)"),
        ("<b>Max stations reserved at once</b>", "Per person (0 = unlimited)"),
        ("<b>Name must match records</b>", "A returning email must use its name on file"),
        ("<b>Ban message</b>", "What a banned guest sees"), cols=1)}
<h3>Ban / watch list</h3>
<p>Add an email as <b>Ban</b> (blocked, sees your message) or <b>Watch</b> (allowed in, but staff are alerted on the Live
Feed). Always add a reason. Recent sign-in flags appear right under the list, with one-click Ban or Watch.</p>
{tip("The ban list and the name check work <b>even when guards are off</b>.", "fa-shield")}
{warn("Tested-safe defaults: cooldown 0, max per day 0, max stations 1, name check on. Stricter limits have blocked real repeat visitors before, so test a real repeat check-in after tightening.", "fa-flask")}
<p>What staff do when the name check stops someone: {link("arena-staff/name-check", "When a Visitor's Name Doesn't Match")}.</p>
"""),

    page("setup-email", "Setting Up Email", "fa-envelope", f"""
<h2>Setting Up Email</h2>
{lead("Nova sends email through one Gmail account. Once that's working, choose who gets what in Settings.")}
<h3>1. The sending account</h3>
<p>The Gmail address and its app password live in the server's private <code>LionByteGG/.env</code> file (<code>EMAIL_USERNAME</code> and
<code>EMAIL_PASSWORD</code>). They're never typed into Nova. Ask the person who runs the server if they need changing. The <b>Email account</b>
card in Settings shows whether it's working.</p>
<h3>2. Choose who gets what</h3>
{steps("Open <b>Settings → Nova → Email &amp; Notifications</b>.",
       "<b>Email account:</b> use the test box to send yourself an email. Check it arrives (and isn't in junk).",
       "<b>Incident reports:</b> add the directors' addresses to <b>Director emails</b> (up to 25), and choose whether students named in a report are emailed.",
       "<b>Weekly report:</b> turn on <b>Email the weekly arena report</b> if the directors want it (Mondays at 8 AM).",
       "<b>Bookings:</b> turn confirmations and cancellations on or off.",
       "<b>Links &amp; footer:</b> check the contact email (pnwesports@purdue.edu), the Discord invite and the footer note.",
       "<b>Preview the emails</b> to see exactly what people will receive, then save.")}
{warn("Test with a real Purdue address. Purdue's filter quietly drops some messages, so an email that reaches a Gmail inbox may still not reach a Purdue one.", "fa-filter")}
{related(("admins/email-notifications", "Emails, the Delivery Log &amp; the Weekly Report"), ("troubleshooting/email-troubleshooting", "When Emails Don't Arrive"))}
"""),
    page("setup-ggleap-sync", "Setting Up GGLeap Group Sync", "fa-arrows-rotate", f"""
<h2>Setting Up GGLeap Group Sync</h2>
{steps("Set up both API keys first: " + link("setup/setup-ggleap-keys", "Setting Up GGLeap API Keys") + ".",
       "Open <b>Settings → Nova → GGLeap &amp; Integrations → GGLeap Group Sync</b>.",
       "Enter the group names <b>exactly</b> as they appear in GGLeap: the Varsity/JV group (e.g. \"Esports\") and the fallback group (e.g. \"Default\").",
       "Optionally turn it on by default. You can still switch it per run.",
       "Go to <b>Team Manager → Sync Roles</b>, confirm the GGLeap switch (and optionally \"Remove if not on roster\"), and run it.",
       "Watch the progress line, then check <b>GGLeap Sync Issues</b> for anyone who needs a look.")}
{warn("GGLeap allows a limited number of requests per minute, shared with kiosk locking. A full sync takes a few minutes, and Discord roles and GGLeap groups run as two separate processes. Let both finish before clicking <b>Done</b>.", "fa-hourglass-half")}
"""),

    page("setup-role-mapping", "Setting Up Team Role Mapping (Discord Sync)", "fab fa-discord", f"""
<h2>Setting Up Team Role Mapping</h2>
<p>This tells Nova which Discord roles to give roster players.</p>
{steps("In Discord, turn on <b>Developer Mode</b> (User Settings → Advanced), then right-click each role → <b>Copy Role ID</b>.",
       "Open <b>Settings → LionByteGG → Games &amp; Team Roles → Team role mapping</b>.",
       "For each game, paste the <b>Varsity</b> and <b>JV</b> role IDs.",
       "Fill in the general <b>Esports Team</b> role (everyone on a roster), <b>Captain</b> and <b>Coach</b>.",
       "Save, then run <b>Team Manager → Sync Roles</b> to apply it.")}
"""),

    page("setup-varsity-pipeline", "Setting Up the Varsity Registration Pipeline", "fa-trophy", f"""
<h2>The Varsity Registration Pipeline</h2>
{lead("How a recruit goes from \"I want to try out\" to a player on a roster with the right Discord roles and after-hours access.")}
{steps("In <b>Team Manager</b>, press <b>Start Varsity Registration</b> (or use the member window) and choose the <b>web form</b> (recommended) or the Discord form.",
       "<b>Web form:</b> the bot DMs a private link. The recruit fills in a phone-friendly form with their game, contact, school and in-game details, and uploads a picture of their class schedule. "
       "<b>Discord form:</b> the bot DMs a <b>Start Registration</b> button; after the forms they must DM the bot a photo of their schedule <b>within 3 minutes</b>.",
       "Finished registrations land in <b>Varsity Registrations</b>.",
       "<b>Approve</b> adds them to the roster, ready for the next role sync (and GGLeap sync). <b>Deny</b> keeps a record only.",
       "Run <b>Team Manager → Sync Roles</b> so they get their Discord roles and Team Check-In access.")}
{table(("Web form link rules", ""),
       ("One person", "The link only works for the person it was sent to"),
       ("Works once", "After they submit, the link is used up"),
       ("Expires", "After 7 days"),
       ("Newer link wins", "Sending a new link cancels the old one. Nova warns you before re-sending."),
       ("DM blocked", "If the bot can't DM them, Nova gives you the link to share another way"))}
{tip("If someone says they finished the Discord form but nothing is pending, they probably missed the 3-minute photo step. Send them the web form instead.", "fa-link")}
"""),

    page("setup-refresh-rate", "Setting Up PC Manager Refresh Speed", "fa-gauge-high", f"""
<h2>PC Status Refresh Speed</h2>
<p><b>Settings → Arena → PCs &amp; Play → PC status refresh speed</b> has two intervals, in seconds:</p>
<ul>
  <li><b>While open:</b> how often PC Manager refreshes during hours. The default matches the shared GGLeap cache, so it adds no extra load.</li>
  <li><b>While closed:</b> usually slower. Lower it temporarily if you're testing after hours.</li>
</ul>
{warn("Faster isn't free. Check <b>GGLeap API usage</b> (Overview, or Settings → Arena → PCs &amp; Play) before tightening these.", "fa-gauge")}
"""),

    page("setup-permission-groups", "Creating Permission Groups", "fa-users-gear", f"""
<h2>Creating Permission Groups</h2>
<p>A group is a named bundle of permissions you give to many staff at once.</p>
{steps("Open <b>Admin → Users &amp; Groups → Permission Groups</b>.",
       "Click <b>New Group</b> and give it a clear name (e.g. \"Arena Lead\").",
       "Tick the <code>page.*</code> permissions (which pages appear) and the action permissions (which buttons work). See " + link("admins/permissions", "Permissions &amp; Roles") + ".",
       "Save, then assign it to accounts.")}
<h3>Starter groups</h3>
<ul>
  <li><b>Student Workers:</b> the <code>page.arena_*</code> pages, <code>arena.webclock</code>, and <code>arena.notes</code> if they should add notes.</li>
  <li><b>Arena Lead:</b> the above, plus <code>arena.manage</code>, <code>arena.unlock</code>, <code>arena.ban</code>, <code>arena.reports</code> and <code>arena.students_manage</code>.</li>
  <li><b>Rosters Coach:</b> <code>page.rosters</code> and <code>page.varsity</code>.</li>
</ul>
{tip("Settings is admins-only no matter which permissions a group has.", "fa-crown")}
"""),

    page("setup-game-titles", "Setting Up Esports Game Titles", "fa-gamepad", f"""
<h2>Esports Game Titles</h2>
<p>The game list feeds every game dropdown in Rosters, plus the rows in Team Role Mapping.</p>
{steps("Open <b>Settings → LionByteGG → Games &amp; Team Roles → Esports game titles</b>.",
       "Add the game exactly as it should appear (e.g. \"Valorant\") and save.",
       "It's now available for new teams and as a row in Team role mapping.")}
{warn("Renaming or removing a game doesn't update existing teams. Fix affected teams by hand.", "fa-triangle-exclamation")}
"""),

    page("setup-reaction-roles", "Setting Up Reaction Roles", "fa-icons", f"""
<h2>Reaction Roles</h2>
{steps("Open <b>Reaction Roles</b> in the LionByteGG sidebar (needs <code>page.reaction_roles</code>; changing panels needs <code>reaction_roles.manage</code>).",
       "To add a game (or any role) to a panel that already exists, click <b>Add role</b> on its card, pick the role, then pick the emoji, and click <b>Add to panel</b>. LionByteGG reacts with that emoji on the message within a few seconds.",
       "To start a new panel, click <b>New panel</b>. Either let LionByteGG post a new message (pick the channel, title and text), or paste the link of a message that's already in Discord.",
       "To take a role off, hover its tile and click the <b>×</b>. People who already have the role keep it.")}
<p>Panels LionByteGG posted list their roles automatically and stay up to date; use <b>Edit text</b> to change the title or message. Messages someone else posted keep their text, so update the wording in Discord yourself if needed.</p>
<p>If a tile is red with "above LionByteGG's role", Discord won't let the bot hand that role out. In Discord go to Server Settings &gt; Roles and drag LionByteGG's role above it, then click <b>Refresh</b>.</p>
"""),

    page("setup-vc-system", "Setting Up the VC (Voice Channel) System", "fa-microphone", f"""
<h2>The Voice Channel System</h2>
{lead("Joining a \"generator\" voice channel creates a personal voice channel for that member. It deletes itself when everyone leaves.")}
{steps("Open <b>VC Generators</b> in the LionByteGG sidebar (needs <code>page.vc_system</code>; adding or removing generators needs <code>vc.generators</code>).",
       "Add a generator: pick the voice channel people join and the category new channels go in. A <b>tryout</b> generator makes a Tryout VC that the owner can drag players into from a waiting room.",
       "Save and test: join the generator and check that you're moved into a new channel.")}
<h3>The control panel</h3>
<p>Every new channel gets a <b>Voice Channel Controls</b> panel in its chat. Only the channel's owner can use it; admins and staff can always help.</p>
{table(("Button", "What it does"),
       ("<b>Lock</b> / <b>Unlock</b>", "Locked: only admins and staff can join. The name gets <b>(LOCKED)</b> in front (Discord may take a few minutes to rename it)."),
       ("<b>Limit</b>", "Sets the most people who can join (0 = no limit)"),
       ("<b>Rename</b>", "Gives the channel a new name"),
       ("<b>Transfer</b>", "Hands the controls to someone else in the channel"))}
<p>Staff with <code>vc.manage</code> can also move or disconnect people and manage live channels from the VC Generators page.</p>
"""),

    page("setup-bot-presence", "Setting Up Bot Presence & Activity", "fa-robot", f"""
<h2>Bot Presence &amp; Activity</h2>
<p>The status text under the bot's name in Discord.</p>
{steps("Open <b>Settings → LionByteGG → Bot &amp; Status → Activity status</b> (or <b>Set Bot Activity</b> on the Dashboard).",
       "Choose Playing, Watching, Listening or Competing, and type the text.",
       "Save. It updates within a few seconds, with no restart needed.")}
{tip("<b>Discord Status Hours</b> (same section) are the arena hours the bot shows in Discord. They're synced with the kiosk hours: saving either one updates both.", "fa-clock")}
"""),
]
