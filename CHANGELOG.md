# Changelog

All notable changes to the LionByte systems are documented here.  
Each system has its own section — update only what you need.

---

## LionByteGG Suite (Update Manager & LionGuardGG)

### [Unreleased]
**Added**
- LionByteGG Suite Update Manager: every full suite start (boot, Restart Server, Start LionServices.bat) checks GitHub's main for a new version, shows what changed (commits, version, parts updated, changelog lines), backs up student data, applies it fast-forward only, installs changed requirements, checks every changed Python / JSON file, and undoes the update by itself if anything fails. After the suite starts it watches Nova for 5 minutes and rolls back if Nova doesn't come up healthy. It only ever reads from GitHub and never stops the suite starting. Can be switched off in LionByteGG/suite/suite_config.json. Every run ends with final checks, then a 5-second countdown (countdown_seconds) before the suite starts: every tracked Python and JSON file, the newest backup opens, a second LionGuardGG data check, git fsck and free disk space; any key starts the suite straight away. The bell names the new version, or the commit when the version number didn't change. GitHub always wins: an update is never skipped because of changes made directly on the server. Server-only commits are kept on a server-saved/<time> branch and the server's own edits to files the update replaces are copied to backups/update_manager/saved_server_changes/<time> first (put back if the update is undone).
- LionGuardGG (LionByteGG/suite/lionguard.py): refuses any update that adds, changes or deletes student data, databases or keys, or weakens .gitignore; a commit / push guard (git hooks) that stops data files, keys, tokens, staff card numbers and real-looking school emails or student IDs; a data watcher that alerts Directors if a protected file vanishes, is emptied or loses a big share of its records outside Nova; capped, verified local backups (before each update and daily; newest 8, 3 GB max, skipped if disk space is low); and a restore that only runs while Nova is stopped and never overwrites an existing .env or key file. The watcher ignores short-lived hidden flag files (like .restart_notice.json; the key files are still watched) and only reports a file as deleted or emptied once it had been there at least an hour, so restarts don't raise false alarms.
- Test update sent from the laptop copy, to check that the Update Manager picks up a new version from GitHub. No code changes.

---

## LionByteGG (Discord Bot)

### [Unreleased]
**Added**
- /say can also be used by Mage's account (listed in SAY_ALLOWED_USER_IDS in cogs/admin_commands.py), not only by members with Administrator.
- Varsity Discord form: the PUID must be the 8 to 10 digit student ID number (spaces and dashes are dropped). Anything else gets a "Fix my PUID" button that re-opens the page with the other answers filled in. Team Check-In matches Pride Card scans against it.
- Varsity: a registration's "Expected Graduation" shows in the review message and is copied to the player's roster record (encrypted like the other personal details).

### [1.1.0] - 2026-12-06
**Added**
- Every generated voice channel gets a control panel: lock, unlock, user limit, rename, and transfer ownership. Staff can use it on any channel.
- New voice channels copy their category's permissions.
- Locking a channel adds "(LOCKED)" to its name; unlocking removes it.
- Channel owners and panels survive a bot restart.

### [1.0.1] - 2026-04-09
**Fixed**
- Removed unnecessary `sync_permissions=True` call in `_create_normal_vc` that was wiping custom owner permissions immediately after channel creation, causing an extra API call and stripping the owner's `manage_channels` permission.

---

## BoilerCraftGG (Discord Bot)

### [1.0.1] - 2026-04-09
**Fixed**
- Fixed critical bug: `cog_load()` ran channel cleanup before the Discord cache was ready, causing the bot to wipe valid temp VC entries from the database on every restart. Cleanup now runs in `on_ready` after the cache is fully populated.
- Fixed silent failure in `on_voice_state_update`: a stale database connection would crash the event handler with no error output, making the bot unable to create VCs until restarted. All voice events are now wrapped with error handling and traceback logging.
- Added `ensure_connection()` to the database with automatic reconnection — if the SQLite connection goes stale (e.g. after PC sleep/wake), it self-heals instead of silently breaking.
- Enabled SQLite WAL mode and busy timeout for better resilience and concurrent access.
- Added `on_ready`, `on_resumed`, `on_disconnect` lifecycle handlers to maintain DB health across gateway reconnections.
- Added periodic cleanup task (every 3 minutes) to catch orphaned/empty temp VCs missed during gateway disconnects.
- Added `move_to` failure cleanup: if the bot creates a VC but can't move the user into it, the ghost channel is now deleted and untracked.
- Empty channel detection now ignores bots (only human members count).

---

## LionShiftGG (Discord Bot)

### [1.1.0] - 2026-12-04
**Added**
- Schedule several people for the same time slot (rooms shown side by side).
- My Shift page in Nova: the team's schedule for the next 7 days (covers, open offers, who's on shift) and handoff notes between shifts.
- Student workers land on My Shift after signing in.

---

## LionBeatsGG (Music Bot)

*No changes yet.*

---

## Nova (Website / Dashboard)

### [Unreleased]
**Added**
- Kiosks: Maintenance Mode. The Admin Panel's Release kiosk is now Pause watchdog. It closes the kiosk screen, opens the Windows desktop with Ctrl+Alt+Del and Task Manager unlocked, and shows a MAINTENANCE MODE window with a countdown (1 hour, +30 min up to 4 hours; the watchdog starts again by itself) and Start watchdog, Restart kiosk, Shut down kiosk and Uninstall kiosk. Uninstall warns first, then takes the kiosk out of Windows startup, puts every setting it changed back, removes Reset scanner and the kiosk files, and restarts the PC as a normal computer. A Restart or Shut down from Settings still works during Maintenance Mode. Written to the admin log. Needs the new kiosk program (launcher v5).
- Kiosk setup: a keyboard and mouse test (press a key, click the dot 3 times, optional card scan; keys are never saved), then the screen is turned to portrait (flipped), the mouse speed is set to the middle with acceleration off, and Windows extras the kiosk doesn't need are turned off (tips and pop-ups, Game Bar, Sticky Keys prompts, telemetry, search, Xbox and other unused services, sleep and screen off). Every original setting is written down first so Uninstall can put it back.
- Kiosk lockdown: Ctrl+Alt+Del only offers Cancel (Task Manager, Lock, Sign out, Switch user and Change password are hidden), and Alt+Tab, Alt+F4, Alt+Esc and Ctrl+Esc are blocked. If the kiosk can't reach Nova for 10 minutes it opens Ctrl+Alt+Del again so staff are never locked out, and locks it once Nova is back.

**Changed**
- Kiosk start-up screen: "Starting the card scanner" (was "Starting scanner reset"), and Ctrl+Alt+Del and Alt+Tab lines.

**Fixed**
- Kiosks: Ctrl+Alt+Del still showed Task Manager, Lock, Sign out and the rest. Windows lets an account only read its own policy keys, so the kiosk could never lock them. The Windows "Yes" in kiosk setup now gives the kiosk's account permission to change just those two keys (Uninstall kiosk takes it back), and the Windows key policy works for the same reason. Run kiosk setup again on each kiosk and click Yes.
- Kiosks: Alt+Tab (and Alt+F4, Alt+Esc, Ctrl+Esc, the Windows key) could get through. Windows quietly drops a key blocker that is ever slow to answer, for example on a busy PC at start-up. The blocker now re-attaches every 5 seconds and runs at high priority, and the kiosk status screen shows "Alt+Tab: Blocked".

### [27.3.1] - 2027-03-01 (changes from 2026-12-08 on)
**Added**
- Be right back on Nova: when the server is about to restart, open Nova pages count down, then show "Be right back", "DO NOT REFRESH THE PAGE" and about how long it takes. Refresh keys and shortcuts are held back while it's up, and the page returns by itself with anything half typed still there. It also comes up after a crash (3 missed checks), says so when only this computer lost its internet, and offers a Refresh button if Nova was updated. Stop Server and a shutdown say Nova is turned off instead.
- Be right back on the arena TVs (all three designs): the logo and "Be right back" replace a frozen video while the server is down, and the slides carry on by themselves afterwards. A video that stops moving is skipped. A TV only refreshes itself after checking that the page loads, so it can't end up on Cloudflare's error page.
- Restart Server waits 15 seconds (was 5), and Stop Server and a Nova-only restart wait 6, so every screen hears about it first (suite/restart_notice.py, /pulse). The Master Terminal's Restart and Shut down do the same.
- Notifications show the whole title and message in the bell list and the pop-up, never cut off. Update notices list every change in the update.
- Student profiles: a gold card with a green check next to the name shows that Nova has the student's Pride Card on file. Hover over it (or tap it) for what it means, and when the card was saved and last scanned. It goes away when the saved card is reset.
- Kiosks: "Is this you?" email autofill from the full name, auto-tidied student names, visit milestones, "All PCs are full" on the start screen, kiosk PCs that turn themselves off at a set time, a start-up screen, and a redesigned Admin Panel (restart, shut down, admin log, auto-lock).
- LionShift: a drag-and-drop schedule builder (people by days), required shift types, an "Add a worker" walkthrough, a publish preview that checks for clashes and gaps, a Requests inbox and Timesheets.
- Team Manager: new look for players, profiles and teams, and a printable player profile. Server Members: new look and one member window across Nova with a Send Message box. Analytics: redesigned with much more detail. Reaction Roles: managed from Nova.
- LionBeatsGG: music dashboard with a health check; YouTube works without a Google account and fixes itself.
- What's new banner and version for Nova 27.3.1 (March 2027).
- What's new banner: a short "Just added" section (Pride Card badge, usual spot, holds caught at the scan, card scanner check) and one line each for the TVs, kiosks and guide. The full list is on the guide's What's New page. The banner comes back once for everyone, even if they already dismissed 27.3.1.
- Kiosk ranks start over each semester (Spring from Jan 1, Summer from Jun 1, Fall from Aug 1), the same dates as the TV leaderboard. A returning student's first visit of a new semester shows "New semester / Welcome back … Earn your rank again!" (English and Spanish), and the progress strip names the semester. Past visits are kept; only the count for the rank changes.
- Signage: an animated student leaderboard (Most Visits and Longest Sessions) takes turns with Upcoming Events. Settings and a "Hide a student" list are in Signage Editor > Leaderboard. Short names only; suspended and banned students never appear.
- Signage: QR codes to book a PC and join the Discord take turns with the Weather card (Signage Editor > Weather & Events > QR Codes).
- Signage: the Arena Hours card takes turns with a closing countdown and a 3-step "How to check in" guide. Only one card changes at a time.
- Signage: a "Most Popular Games" board (top 5, with cover art) joins the leaderboard rotation. Nova asks GGLeap once a day from 7 AM (up to 3 tries if GGLeap is down) and keeps a copy, so the TVs add no GGLeap requests. Toggle in Signage Editor > Leaderboard.
- Signage: burn-in protection moves the picture 1 pixel every 45 seconds (Signage Editor > Layout > Screen care).
- Nova Guide: new pages for student workers: Your First Shift, A Shift Start to Finish, Handoff Notes, The Kiosk Admin Panel, When a Kiosk Asks for Help, Emailing a Student, The Arena TVs, and a glossary (Words You'll Hear Around the Arena).
- Nova Guide: new admin pages: The Signage Editor, Server Analytics, Server Members & Moderation, The Ticket System, Team Manager & Varsity Sign-ups, Emails & the Weekly Report, and The Demo Kiosk. New setup pages: Kiosk PCs: Power Schedule, Setting Up a New Signage TV, and Setting Up Email. New troubleshooting pages: Troubleshooting the TVs and When Emails Don't Arrive.
- Nova Guide: a New window button opens the guide in its own window (at /guide) on the page you're reading, so a new worker can keep it beside Nova and follow along. The window keeps its page on refresh, re-uses itself if pressed again, and opens Nova links in the main window.
- Nova Guide: pictures and short videos on guide pages. Admins add them from the page itself (Add picture or video): PNG, JPG, WebP or GIF up to 10 MB, MP4 or WebM up to 60 MB, up to 12 per page, each with a caption and a "Recorded on" date, at the top of the page or under one of its headings. Videos only download when someone presses play; pictures open full size when clicked. Files are kept on the Nova PC (data/guide_media, not in git) and only shown to accounts that can open that page. The file type is checked from the file itself, so a renamed file or an iPhone HEIC photo is refused with a clear message. New admin page: Pictures, Videos & Show Me in the Guide (what to record first, the rules, and how to record with Snipping Tool).
- Nova Guide: "Show me" buttons on Clocking In & Out, Using the PC Manager, Wellness Checks and Manual Check-In. They point at the real button in Nova (opening the right page first if needed), from the guide panel or from the guide's own window.
- Equipment still out at closing goes on the closer's task list. From 30 minutes before closing, each open checkout (or item pulled for arena use) is a required task under "Before you clock out" on every clocked-in closer's My Shift, tagged Equipment. Checking the item in ticks the task off by itself; if the closer checks it off instead (the student already left), Nova adds a "Still out at closing" note to the checkout for a director. Students are never emailed about it; staff follow up by hand. The bell reminder 10 minutes after closing stays as a backup.
- Activity & Logs: check-ins counted before Nova. Day totals that the kiosk never recorded can be added to a day; they show as a gray "Counted before Nova" part of the sign-ins bar and count in the totals, busiest day and trend. They aren't tied to a person, so entries, profiles, leaderboards and exports are unchanged, and they're left out when a search or kiosk, type or station filter is on. Added 2026-12-21: 550 for the start of the fall semester (Aug 23: 141, Aug 25: 118, Aug 26: 104, Aug 27: 101, Aug 28: 86), so 2026 shows 6,323 check-ins.
- Activity & Logs: the line under the title shows the all-time total next to the selected range.
- Varsity registration form: a short Common Sense Agreement on the last step (take care of the arena's PCs, consoles and gear; report anything broken; put things back the way you found them; follow the arena rules; fair play: no cheating, use your own account, follow league rules, be a good sport). The form and the server both refuse to submit until it's ticked, and the registration records "Agreed <time> (Common Sense Agreement, Dec 2026)". Also fixed an empty red bar that always showed above the buttons on the last step.
- Varsity registration form: a required "When do you expect to graduate?" question (semester and year, e.g. Spring 2029) on the School & jersey step. It's saved as "Expected Graduation" and shows on Varsity Registrations, the player's roster profile and print-out, and the roster CSV and Excel exports. The older Discord pop-up form can't take another question (Discord allows 5 per pop-up), so sign-ups made there show "Not provided".
- Kiosks: Pride Card check-in on all 3 kiosks. The start screen waits for a scan (the Pride Card barcode in the PNW Life app, read by a USB scanner); "Sign in manually" works as before, and "Get the PNW Life app" shows App Store and Google Play QR codes. A saved card greets the student ("Welcome back, NAME!" or "Welcome, NAME!") and goes straight to Visiting / Play on a PC / Play on a Station / Booking, with "Not you? Start over". A card Nova hasn't seen asks once for name and school email (with the usual autofill), then says "Thank you … We won't ask you to do that again." A card scanned again within 10 minutes says "You're already checked in" (with "I need something else"); a non-Pride-Card barcode says so. When the Arena is closed, team members can still scan in; students see the hours. Card check-ins show a card icon in the Live Feed and Activity log, and Activity & Logs has a Card Scans count. Turn the scanner off per kiosk in Settings > Kiosks ("Pride Card scanner").
- Kiosks: Team Check-In starts with a Pride Card scan. The card is matched to the PUID from the player's Varsity registration (on their roster entry; 8 to 10 digits, leading zeros optional, compared in constant time) or to the email their card is saved to. The kiosk says "Welcome back, NAME!" with their roster details (Varsity/JV, game, team, Captain) and "Not you? Start over", then goes to the station picker (PC kiosk) or checks them in (console kiosk). "Sign in manually" opens the old form; "Scan my Pride Card instead" goes back. After hours, a roster player's card also works from the start screen even if it was never saved. English and Spanish.
- Signage: slides now fit the TV's centre box. Each slide has "On the TV": Auto, Fill, Whole or Wide. Whole shows the entire picture or video on a soft, blurred copy of itself instead of cropping it. Wide shrinks the side panels to 66% and slides them aside (nothing is removed; only scaled, so the TVs stay smooth), giving a nearly 16:9 box, then slides them back for the next slide. While they're shrunk, every side card re-fits itself to its new size and uses bigger text, so the leaderboard, booking QR, countdown, check-in steps and events never get cut off or left half empty, and they fit back to normal afterwards. Auto (the default) gives videos the Wide box and shows a picture whole when Fill would crop more than 12% of it. Works on all three designs. Fixed: a video slide with no headline can now be published; the editor wrongly said every slide needed one.
- Signage weather card: sunrise and sunset now sit beside the temperature, and a "Next hours" strip along the bottom shows the next 5 hours with the chance of rain. It all comes from the same weather call Nova already made, so there are no extra calls. If the card is ever too short, the strip is left out and the card looks as it did before. A tall card can no longer stretch the screen past the bottom bar.
- Signage videos on TV browsers (Samsung and others): fixed black video slides and the page freezing now and then. Only the video on screen is loaded now (before, every video slide loaded at once, which is more than a TV's video decoder can handle), and it's let go once its slide is over. On TVs, video slides also skip the blurred backdrop (copying video frames stalls TV browsers) and switch to Wide without the slide-aside animation. Video slides are dimmed with a dark layer instead of a brightness filter.
- Signage burn-in protection no longer moves the picture while you're watching. It steps one pixel only as one slide changes to the next, where the crossfade hides it, and never during a video. A single still picture still steps once a minute.
- Kiosks: staff cards open the Admin Panel. Each card is ID-card size (fits a badge sleeve) with a 39-digit Code 128 barcode; scanning it at any kiosk opens the Admin Panel, and the admin log names the card. While any card is active, the shield button is hidden; holding the kiosk clock for 3 seconds opens the passcode keypad instead. A card opens the panel only on a launcher-authorized kiosk, for that one visit, and repeated unknown cards lock scanning like wrong passcodes. Admins make, rename and switch off cards in Settings > Arena > Kiosks > Staff cards. Nova stores only a fingerprint of each card number, so a card's print page can be opened only once.
- Kiosks: card scanner check and Reset scanner. The kiosk program lists the USB keyboards on the PC every 20 seconds (names and USB IDs only, never keys) and Nova works out which one is the card scanner; if it can't tell, staff tap "This is the scanner" once. When the scanner is unplugged, the scan screens say "The card scanner isn't connected right now" so students sign in manually. The kiosk Admin Panel has a Card scanner section (Connected / Not found / Which one is the scanner?), Test scanner (scan any barcode; only the timing is checked, nothing is saved) and Reset scanner (turns the scanner off and on again, about 10 seconds; written to the admin log). Settings > Kiosks shows the same status and a Reset scanner button for each kiosk PC. Reset works through a Windows task the kiosk program creates once at install, with one Windows admin "Yes"; it can only restart USB keyboards. Saying No still installs the kiosk, without Reset scanner. Needs the new kiosk program on each kiosk.
- Kiosks: team players see their PCs. When the Arena is closed, a Varsity or JV player's scan plays a short welcome card (gold for Varsity, purple for JV) with their name, game and "PCs you can use", then opens the station picker. When open, a team player's scan shows their team and PCs on the options screen with a Team Check-In button. Varsity can use Stage and Island PCs, JV Island only (Stage shows "Varsity only"); the station picker and Team Check-In screen say the same. English and Spanish.
- Kiosks: a suspended or banned student is stopped the moment their Pride Card is scanned, on the PC and console kiosks, open or closed, in Team Check-In, and on a first-time card. The kiosk goes back to the start and shows the "Your arena access is on hold" notice (or "Please see the front desk" for a ban) with Get a staff member, and the attempt is flagged on the Live Feed. Before, the scan went through and they were only stopped at the PC or check-in step.
- Kiosk staff cards: Print again and Delete. Print again gives a card a new barcode and opens its print page (Nova never keeps the number, so the old printed copy stops working right away); use it when the print tab was closed before printing. Delete removes a card from Nova completely (fingerprint, name and use history; the admin log keeps a line). Switching off, deleting or printing again also locks any kiosk staff menu that card has open. Confirm boxes explain each step. New Nova Guide page, Kiosk Staff Cards: Make, Print, Replace & Delete, with the rule for a lost or misplaced card: switch it off, delete it, make a new one.
- LionGuardGG in Nova: every 15 minutes it checks the protected student data (sizes and record counts only) and alerts Directors in the bell if something vanished or lost many records outside Nova; Nova's own deletes (deleting a student, retention clean-ups, Clear all) tell LionGuardGG first so they never alert. A daily backup around 4 AM. Update Manager results (applied, blocked, rolled back) also reach the bell. GET /api/lionguard/status (Settings permission). New Nova Guide page: Updates from GitHub & LionGuardGG.
- PC kiosk: "Your usual spot is free". When a scanned student has a clear favourite station (picked at least 3 times in the last 6 months, at least 30% of their picks, more than any other) and it's free, Play on a PC shows a gold "Your usual spot is free" tag and the station picker opens with a card ("Island 2 · Seat 3 is free! Want it again, Alex?") with Grab it (reserves it right away) and Pick another, and a gold star on that seat. Works in Team Check-In too, only for PCs the player may use (JV is never offered Stage). English and Spanish. Nova sends the kiosk only the station and pick count.
- Pride Card numbers are never stored. Nova keeps only a one-way scrypt fingerprint (keyed with a secret on the Nova PC), so the number can't be read back even with the database file. One card per email; the kiosk never gets the student's email or number back, only a one-time token. The old card store converts itself on the next Nova start and wipes the old encrypted numbers from the file.
- Nova Guide: My Shift now explains offering, picking up and trading shifts (/offer_shift, /pickup_shift, /trade_shift) and time-off requests, since student workers no longer see What Each Bot Does.

**Changed**
- Activity & Logs opens on This year (was Last 30 days). This year starts over on January 1; earlier years stay under All time.
- Signage: the weather card shows "Feels Like" (wind chill or heat index) instead of humidity.
- Nova Guide: new look. A home page lists every page, long pages get an "On this page" list, every page has Previous/Next links, and tables and step lists are easier to read. On phones a Contents button opens the page list.
- Nova Guide: search needs every word you type and puts title matches first. Press / to search, use the arrow keys and Enter in the results, and Esc to clear. A link to a page your account can't open now explains why instead of showing an error.
- Nova Guide: every built-in page was checked against how Nova works today and corrected where it was out of date (wellness push-back and hold rules, permission groups, kiosk start-up and power, Team Manager, LionBeatsGG's YouTube auto-fix, bot command lists).
- Nova Guide: who sees which folder. Student workers see Getting Started, Student Workers & Arena Staff, and Troubleshooting only. Admins and Setup need page.settings or settings.manage (before, full arena access was enough, which student workers have to control PCs). What Each Bot Does is for the Discord teams and admins. Troubleshooting shows a note that some fixes need an admin. Links to pages a reader can't open drop out quietly ("See ..." pointers and Related pages entries go; other mentions stay as plain text).
- Student Workers group: removed Arena Settings (arena.settings), Signage (arena.signage) and Booking Settings (arena.booking_settings) on 2026-12-19. Student workers can no longer edit the signage, reload the TVs, add or remove kiosks, or change booking rules; supervisors and admins still can. Everything else they had is unchanged.

**Fixed**
- Team Check-In didn't check suspensions or kiosk bans (the guide said it did). A suspended or banned player is now told their access is on hold, scanned or typed, and the attempt is flagged for staff.
- Student profile pop-up (Arena Staff): the stat strip and tabs no longer get squashed or cut off unless the profile is full screen. The pop-up is a bit wider so every tab fits, the More menu always fits inside it, and on short windows and phones the whole profile scrolls with the buttons pinned to the bottom.
- Nova Guide: signing in from a saved /guide link now opens the guide (on the same page) instead of the normal start page.
- Nova Guide: the Wellness Checks page said "Coming up" looks 15 minutes ahead; it's 30 by default.
- Signage: Arena Radio no longer mutes itself after a slow start or a YouTube hiccup, so nobody has to press OK to bring it back. It restarts with sound within seconds, and the 6-hour page reload no longer interrupts music that is playing.

### [26.12.9] - 2026-11-13 to 2026-12-07
**Added**
- Student workers (plus supervisors and directors) can email a student from their profile with the new `arena.email_students` permission. Emails sign off "Best regards," + the staff member's name. Email button next to File report, plus a mail icon next to the student's email.
- Signage: video slides, a rotating sponsors bar (up to 40 sponsors), National Weather Service weather with animated icons, and a Christmas theme with a holiday countdown (no random jingles).
- Wellness: "Coming up" list of checks due soon; a 3rd refused check suspends the student, with emails and a director alert; "Student is not at the machine" starts a 30-minute hold, then completes (Leaving the Arena policy).
- Kiosks: "Need help?" button, friendly blocked-sign-in notices, and a modern Team Check-In screen.
- Student profiles: standing badge, grouped More menu, and clearing of incident reports, past suspensions and wellness checks (admins + directors).
- Director notification bell for incidents, wellness problems and suspensions.
- Emails: redesigned incident, booking and suspension emails; a delivery log; Settings > Email & Notifications; an optional weekly arena report (off by default).
- Suspend students (admins).
- New login page, a new startup intro, a release banner and an About Nova window.

**Changed**
- `app.py` (20,601 lines) split into the `nova/` package, with no change in behaviour.
- One schedule now drives both the kiosk hours and the Discord hours.
- Emails use plain subjects and no outside links so Purdue's Outlook delivers them; replies go to pnwesports@purdue.edu.
- Live Feed: dismissed check-in warnings stay dismissed; repeated attempts are grouped into one banner.
- Lighter Christmas signage for the Samsung TVs.

**Fixed**
- Gmail app passwords pasted with spaces are now accepted.
- Kiosks: restored the previous PC floor map, because the new one ran off-screen at 150% zoom.
