# Changelog

All notable changes to the LionByte systems are documented here.  
Each system has its own section — update only what you need.

---

## LionByteGG (Discord Bot)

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

### [Unreleased] - 2026-12-16
**Added**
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
- Nova Guide: My Shift now explains offering, picking up and trading shifts (/offer_shift, /pickup_shift, /trade_shift) and time-off requests, since student workers no longer see What Each Bot Does.

**Changed**
- Signage: the weather card shows "Feels Like" (wind chill or heat index) instead of humidity.
- Nova Guide: new look. A home page lists every page, long pages get an "On this page" list, every page has Previous/Next links, and tables and step lists are easier to read. On phones a Contents button opens the page list.
- Nova Guide: search needs every word you type and puts title matches first. Press / to search, use the arrow keys and Enter in the results, and Esc to clear. A link to a page your account can't open now explains why instead of showing an error.
- Nova Guide: every built-in page was checked against how Nova works today and corrected where it was out of date (wellness push-back and hold rules, permission groups, kiosk start-up and power, Team Manager, LionBeatsGG's YouTube auto-fix, bot command lists).
- Nova Guide: who sees which folder. Student workers see Getting Started, Student Workers & Arena Staff, and Troubleshooting only. Admins and Setup need page.settings or settings.manage (before, full arena access was enough, which student workers have to control PCs). What Each Bot Does is for the Discord teams and admins. Troubleshooting shows a note that some fixes need an admin. Links to pages a reader can't open drop out quietly ("See ..." pointers and Related pages entries go; other mentions stay as plain text).
- Student Workers group: removed Arena Settings (arena.settings), Signage (arena.signage) and Booking Settings (arena.booking_settings) on 2026-12-19. Student workers can no longer edit the signage, reload the TVs, add or remove kiosks, or change booking rules; supervisors and admins still can. Everything else they had is unchanged.

**Fixed**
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
