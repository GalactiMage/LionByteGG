from ._h import steps, lead, tip, warn, fix, link, related, page

PAGES = [
    page("clock-in-troubleshooting", "Troubleshooting Clock-In", "fa-user-clock", f"""
<h2>Troubleshooting Clock-In</h2>
<p>Most clock-in problems come down to the link, the schedule, or the bot. Start with the worker's row in
<b>LionShift → Workers</b> (or Settings → LionShift → Worker Accounts). It shows the link, today's shift, whether they're clocked in and their task progress.</p>
{fix("\"Your account isn't linked yet\"", "The Student Worker's Nova account isn't linked to their LionShift profile. Link it in Settings → LionShift → Worker Accounts. Until then they can still use <b>Start Shift</b> in Discord.", "fa-link-slash")}
{fix("\"Not eligible to clock in: You aren't scheduled to work today…\"", "There's no shift for them today on a <b>published</b> schedule. Check: is the schedule still a <b>draft</b>? Is the shift on the right date and assigned to the right worker? Fix it in LionShift and it applies immediately. Emergency only: turn off <i>Only allow clock-in with a shift today</i> in Settings → LionShift → Nova clock-in rules.", "fa-calendar-xmark")}
{fix("\"…offered and picked up by another worker\" or \"…trade was approved\"", "Working as intended. They gave the shift away, so the worker who claimed it is the one who clocks in.", "fa-right-left")}
{fix("A worker doesn't appear in Worker Accounts", "LionShift only knows workers who have the Student Worker role and have used the bot. Give them the role in Discord, have them open the LionShift panel once, then refresh the page.", "fa-user-slash")}
{fix("The wrong shift is shown", "When there are several shifts in a day, Nova picks by time: the one in progress, or the next one starting within 45 minutes. The panel also lists their other shifts today.", "fa-shuffle")}
{fix("A worker can't clock out: \"Finish your tasks to clock out\"", "Working as intended. They have unchecked tasks on My Shift. Open their row on <b>LionShift → Workers</b> to see which. If an assigned task doesn't apply any more, remove it in <b>Tasks → Assigned to workers</b>. Role tasks come from <b>Tasks → Role checklists</b>.", "fa-list-check")}
{fix("A worker's tasks didn't show up", "Tasks appear after they clock in. If they clocked in on Discord, Nova picks it up the next time My Shift or LionShift loads. Check that their role has tasks in LionShift → Tasks → Role checklists for the right room.", "fa-clipboard-question")}
{fix("\"You're still clocked in from…\"", "A clock-in was never closed. Have them clock out first (in WebClock too), then clock in for today. Check shift logs if hours need fixing.", "fa-clock-rotate-left")}
{fix("Nova clock-ins don't show up in Discord", "The LionShift bot posts them from its queue. Make sure it's running (Master Terminal → <code>status</code>), and restart it after any LionShift update: <code>restart shift</code>.", "fab fa-discord")}
{fix("The clock button doesn't appear at all", "The account's group is missing <code>arena.webclock</code>, or the WebClock link is empty in Settings → Nova → Users &amp; Access → WebClock.", "fa-eye-slash")}
<p>Setup steps: {link("setup/setup-clock-in", "Setting Up Nova Clock-In for Student Workers")}.</p>
"""),

    page("login-permissions", "Troubleshooting Login & Permissions", "fa-right-to-bracket", f"""
<h2>Troubleshooting Login &amp; Permissions</h2>
{fix("Can't log in at all", "Check for typos and Caps Lock. Still failing? The account may be disabled. Check Admin → Users &amp; Groups. After 7 wrong tries the login pauses with a countdown; see " + link("admins/login-security", "Login Security") + ".", "fa-lock")}
{fix("A page is missing from the sidebar", "The account's group lacks that <code>page.*</code> permission. Add it in Admin → Users &amp; Groups → Permission Groups.", "fa-eye-slash")}
{fix("A button is grayed out or missing", "That's an action permission (e.g. <code>arena.manage</code>), separate from page access.", "fa-ban")}
{fix("Settings isn't in my menu", "Settings is admins-only. Only admin accounts see it, whatever their group's permissions.", "fa-crown")}
{fix("The bot switcher goes to the wrong place, or nowhere", "Each system needs its own main-dashboard permission (e.g. <code>page.dashboard</code> for LionByteGG). Having every other page permission isn't enough.", "fa-diagram-project")}
{fix("Lost the legacy security-code login", "It's stored in the server's <code>.env</code> file, not the database, so it has to be reset on the server itself.", "fa-key")}
"""),

    page("discord-bot", "Troubleshooting the Discord Bots", "fa-robot", f"""
<h2>Troubleshooting the Discord Bots</h2>
<p>Start with the <b>Master Terminal</b>: <code>status</code> shows every bot, and <code>fix</code> restarts anything that crashed.</p>
{fix("A bot shows offline", "Master Terminal → <code>restart bot</code> (or <code>shift</code>, <code>music</code>, <code>minecraft</code>). Services auto-restart after a crash, so a bot that stays down usually has an error. Run <code>errors</code> to see it.", "fa-circle-xmark")}
{fix("Slash commands don't show up", "New commands can take up to an hour to appear after an update. Restarting doesn't speed it up.", "fa-terminal")}
{fix("Online but not responding", "Check Discord latency (Overview or <code>health</code>). High latency is a Discord or network issue; normal latency means a restart should fix it.", "fa-hourglass")}
{fix("Music doesn't play", "Open the <b>Music Dashboard</b>: its health line says what's wrong. <b>LionBeatsGG is offline</b> or <b>Music server down</b>: <code>restart music</code> or <code>restart lavalink</code>. "
     "<b>YouTube songs may not play</b>: the YouTube auto-fix is already working on it; give it a few minutes. If it says YouTube has <b>blocked</b> this server's internet address, YouTube won't work from this PC for a while, "
     "but Spotify and SoundCloud links still do. No Google account is needed. See " + link("other-bots/lionbeatsgg", "LionBeatsGG") + ".", "fa-music")}
{fix("The bot did something nobody asked for", "Check <b>Activity Logs → Bot Events</b> on the LionByteGG side, and <code>activity</code> in the Master Terminal.", "fa-magnifying-glass")}
{fix("Need to stop everything", "Settings → LionByteGG → Server Control. It's destructive; read " + link("admins/server-control", "Server Control") + " first.", "fa-power-off")}
"""),

    page("signage-troubleshooting", "Troubleshooting the TVs", "fa-tv", f"""
<h2>Troubleshooting the TVs</h2>
{lead("Most TV problems are fixed by reloading the screen from the Signage Editor's <b>Screens</b> list, or by turning the TV off and on.")}
{tip("<b>Student workers:</b> you can turn a TV off and on, press a button on the remote, and check the volume. Anything in the "
     "Signage Editor (reloading, publishing, QR codes, leaderboards, effects) is for a supervisor or admin, so tell one what you see.", "fa-user-group")}
{fix("A TV is frozen, blank or showing old content", "Signage Editor → <b>Screens</b> → reload that TV, or <b>Reload All</b>. If it isn't listed as online, the TV's browser isn't on the signage page: open it again from " + link("setup/setup-signage-tv", "Setting Up a New Signage TV") + ".", "fa-rotate")}
{fix("A change in the editor isn't on the TVs", "It isn't published yet. Look for <b>UNPUBLISHED CHANGES</b> above the preview and press <b>Publish to TVs</b>.", "fa-upload")}
{fix("A new feature isn't on the TVs after a Nova update", "Nova has to be restarted to load the update, then the TVs reloaded (<b>Reload All</b>).", "fa-code-branch")}
{fix("No music", "Some TVs won't play sound until someone presses a key: press any button on the remote once. Check the TV isn't muted and the Radio tab has a YouTube link. The radio recovers by itself within seconds after a YouTube hiccup.", "fa-volume-xmark")}
{fix("The animations stutter", "Set <b>Effects quality</b> to <b>Lite</b> (Brand &amp; Theme tab), or add <code>?fx=lite</code> (or <code>?fx=off</code>) to just that TV's address.", "fa-gauge")}
{fix("The Discord QR code is missing", "There's no invite link in Weather &amp; Events → QR Codes. Paste one made with <b>Expire after: Never</b> and <b>Max uses: No limit</b>.", "fa-qrcode")}
{fix("The Discord QR code stopped working", "The invite expired or hit its use limit. Make a new one with no expiry and no limit, paste it in, and publish.", "fab fa-discord")}
{fix("The Book a PC QR code is missing", "Online booking is off. It comes back when booking is turned on again.", "fa-calendar-xmark")}
{fix("A leaderboard isn't showing", "A board only appears with at least 3 students in the chosen period. Check its switch in the Leaderboard tab, and the period (this month starts empty on the 1st).", "fa-trophy")}
{fix("Most Popular Games is old or missing", "Nova asks GGLeap once a day from 7 AM, with up to 3 tries. If GGLeap was down or paused, the board keeps the last list. It catches up the next day. Don't try to force it: every try uses GGLeap requests.", "fa-gamepad")}
{fix("A student wants to be taken off the TV", "Leaderboard tab → <b>Hide a Student</b>. It applies within a minute, with no need to publish.", "fa-user-slash")}
{fix("Events are missing or wrong", "Events come from the PNW Esports Discord's Events. Fix them in Discord; the TVs update within seconds (full re-sync every 2 minutes).", "fa-calendar")}
{fix("The closing screens came on at the wrong time", "They follow today's hours in Settings → Arena → Hours, and the arena's Open/Closed switch. Closing early with the switch shows the Closed screen right away.", "fa-door-closed")}
{fix("A ghost image is burning into a TV", "Make sure <b>Screen care</b> is on (Layout tab). It shifts the picture a pixel at a time as the slides change.", "fa-display")}
{fix("A video slide is black or stutters on a TV", "Press <b>Refresh all TVs</b> in the Signage Editor so the TV loads the latest page. TV browsers only load the video on screen and skip the blurred backdrop and slide-aside animation. If it's still black, re-export the video as a normal 1080p MP4 (H.264) and upload it again.", "fa-film")}
"""),
    page("email-troubleshooting", "When Emails Don't Arrive", "fa-envelope-circle-check", f"""
<h2>When Emails Don't Arrive</h2>
{lead("Start with the <b>Delivery log</b> in Settings → Nova → Email &amp; Notifications. It shows every email Nova sent, and any that failed.")}
{fix("The delivery log says <b>sent</b>, but it never arrived", "Nova handed it over; the receiving side dropped it. Ask them to check junk or quarantine. Purdue Outlook quietly drops some messages, usually ones with alarming subjects (\"Urgent…\") together with a link to Nova. Keep subjects plain.", "fa-filter")}
{fix("The delivery log says <b>failed</b>", "The sending account was refused. The Gmail app password in the server's <code>.env</code> may have been revoked. The person who runs the server needs to make a new app password; then use the test box on the Email account card.", "fa-circle-xmark")}
{fix("Nothing is in the delivery log at all", "That email type is switched off. Check the switches on Incident reports, Weekly report and Bookings.", "fa-toggle-off")}
{fix("Directors aren't getting incident reports", "Check <b>Email the directors</b> is on and their address is in <b>Director emails</b>. They also get the report in the Nova bell.", "fa-user-tie")}
{fix("The weekly report didn't come on Monday", "It's off by default. Turn on <b>Email the weekly arena report</b>. It goes out Mondays at 8 AM to the director emails, so the server has to be running then.", "fa-chart-column")}
{fix("A student replied to an email", "Replies aren't monitored. Every email tells students to write to pnwesports@purdue.edu instead.", "fa-reply")}
"""),
    page("ggleap-sync-troubleshooting", "Troubleshooting GGLeap Sync & Rate Limits", "fa-arrows-rotate", f"""
<h2>Troubleshooting GGLeap Sync &amp; Rate Limits</h2>
{fix("\"Could not find GGLeap group\"", "The group name in Settings → Nova → GGLeap &amp; Integrations → GGLeap Group Sync doesn't exactly match GGLeap. Check for typos, extra spaces, or a renamed group.", "fa-circle-question")}
{fix("Lots of players \"not found\"", "Their roster email doesn't match their GGLeap account. Nova already tries both @purdue.edu and @pnw.edu, so they may use a different email in GGLeap.", "fa-user-slash")}
{fix("The sync seems stuck or slow", "That's the rate limiter pacing requests, and the limit is shared with kiosk locking. If the progress line says \"Rate limited\", it's still working.", "fa-hourglass-half")}
{fix("Sync issues keep piling up", "Review them in Settings → Nova → GGLeap &amp; Integrations → GGLeap Sync Issues and Resolve or Dismiss each one. Old ones clear after 30 days.", "fa-triangle-exclamation")}
{fix("PCs show wrong or stale status", "Check today's GGLeap API usage (Overview). If the budget is spent or the API is paused, status freezes until it resets. Never add a second polling loop.", "fa-gauge")}
"""),

    page("common-errors", "Common Error Messages, Explained", "fa-triangle-exclamation", f"""
<h2>Common Error Messages, Explained</h2>
<h3>Settings &amp; security</h3>
{fix("\"Only admins can change settings.\"", "Settings saves are admins-only, checked on the server. Log in with an admin account.", "fa-crown")}
{fix("\"Someone else changed this too\"", "Another admin saved the same setting while you were editing. Choose <b>Use their version</b> or <b>Save mine anyway</b>. Nothing is overwritten without asking.", "fa-people-arrows")}
{fix("\"Your login expired.\"", "Your session ended. Refresh and log in again; your unsaved edits stay on screen until you do.", "fa-hourglass-end")}
{fix("\"Cross-site request blocked.\"", "Nova only accepts changes from its own pages. If you're using a new web address for Nova, add it to <code>NOVA_CORS_ORIGINS</code> in the server's <code>.env</code> and restart Nova.", "fa-shield-halved")}
{fix("\"Permission denied\"", "The account is missing the action permission for that button. See " + link("troubleshooting/login-permissions", "Login &amp; Permissions") + ".", "fa-ban")}
<h3>Clock-in</h3>
{fix("\"Not eligible to clock in\" / \"Your account isn't linked yet\"", "See " + link("troubleshooting/clock-in-troubleshooting", "Troubleshooting Clock-In") + ".", "fa-user-clock")}
{fix("\"You're already clocked in.\" / \"…nothing to clock out of.\"", "The panel was out of date, usually because they clocked in or out elsewhere (e.g. Discord). Close it and open it again.", "fa-clock")}
<h3>GGLeap</h3>
{fix("\"GGLeap 401\"", "The API key is invalid or was deleted. See " + link("setup/setup-ggleap-keys", "Setting Up GGLeap API Keys") + ".", "fa-key")}
{fix("\"GGLeap 429\"", "Too many requests. Nova retries on its own; if it keeps happening, something else may be using the same GGLeap account.", "fa-gauge-high")}
{fix("\"No GGLeap account with that email\"", "GGLeap was reached, but no account uses that email. Fix the roster or check with the student.", "fa-at")}
<h3>Kiosk</h3>
{fix("\"Please see a student worker\" (name mismatch)", "The visitor used a different name than the one on file. See " + link("arena-staff/name-check", "When a Visitor's Name Doesn't Match") + ".", "fa-id-card")}
{fix("\"This Kiosk Isn't Started\"", "The kiosk page was opened without its launcher. Start it properly: " + link("arena-staff/starting-a-kiosk", "Starting Up a Kiosk") + ".", "fa-display")}
"""),

    page("known-gotchas", "Known Gotchas & Fixes", "fa-list-check", f"""
<h2>Known Gotchas &amp; Fixes</h2>
<p>Real issues we've hit before, so they're recognized right away next time.</p>
{fix("Login keeps bouncing back to the login page", "Two copies of Nova are fighting over port 5000. Nova now refuses to start a duplicate; if it happens, check <code>status</code> in the Master Terminal and keep only one running.", "fa-arrows-rotate")}
{fix("A fix \"didn't work\" after a code change", "Nova doesn't pick up changes while running. Restart it (when the arena is quiet), hard-refresh the browser (Ctrl+F5), and press <b>Reload All</b> for the TVs. Bots need a restart after their code changes too.", "fa-rotate")}
{fix("Nova clock-ins stopped posting to Discord after an update", "The LionShift bot is running old code. <code>restart shift</code>.", "fab fa-discord")}
{fix("A worker's clock-in follows an old schedule", "Drafts don't count. Make sure the new schedule was <b>published</b>.", "fa-calendar")}
{fix("A multi-team coach is missing roles for one team", "A sync read only the old single-team field. Make sure their teams are all listed on the roster, then re-sync.", "fa-users")}
{fix("PC screen locks won't engage with the switch on", "Flip the switch off and on again in Settings → Arena → PCs &amp; Play and save.", "fa-lock")}
{fix("A CSV export looks garbled in Excel", "That's an encoding issue in Excel. Use Excel's Data → From Text/CSV and choose UTF-8 instead of double-clicking the file.", "fa-file-csv")}
{fix("A kiosk won't restart or shut down from Settings", "Nova shows why next to the button: the PC is off or its launcher isn't running, or it still has the older launcher (run the new one from Launch Kiosk on that PC). See " + link("setup/setup-kiosk-power", "Kiosk PCs: Power Schedule") + ".", "fa-power-off")}
{fix("A kiosk turned off during an evening event", "Its power schedule (8:00 PM). Next time, press <b>Keep it on tonight</b> in its Admin Panel before 8:00. For now, press the PC's power button.", "fa-moon")}
{fix("Nova or the kiosks aren't reachable after a restart", "The server probably came back on Wi-Fi. The fixed IP only applies to wired Ethernet, so plug the cable back in.", "fa-ethernet")}
{fix("Settings closed the arena by surprise", "Check Settings → History → Change History. It shows who changed what and from where (Settings, the terminal, or another page).", "fa-clock-rotate-left")}
"""),
]
