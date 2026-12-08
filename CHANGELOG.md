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
