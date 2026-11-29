from ._h import steps, tip, warn, link, legend, page

PAGES = [
    page("welcome", "Welcome to Nova", "fa-house", f"""
<h2>Welcome to Nova 👋</h2>
<p><b>Nova</b> is the one dashboard behind everything LionByteGG runs: the PNW Esports Arena
(kiosks, PCs, bookings, signage), the Discord bots (LionByteGG, LionShiftGG, LionBeatsGG and
BoilerCraftGG), team rosters and Varsity, and staff shifts. Whatever your role, Nova is where
you'll spend most of your time on shift.</p>
{tip("This guide only shows the sections your account can use. If something here doesn't match what you see on screen, you may not have that permission yet. Ask an admin.", "fa-eye")}
<h3>Using this guide</h3>
<ul>
  <li><b>Search</b> everything from the box at the top of this drawer.</li>
  <li><b>Browse</b> the folders on the left like a file explorer.</li>
  <li><b>Leave notes</b> on any page for other staff: tips, gotchas and reminders.</li>
  <li>New here? Start with {link("arena-staff/common-sense", "Common Sense &amp; Expectations")} and
      {link("arena-staff/clock-in-out", "Clocking In &amp; Out")}.</li>
  <li>Want to know what changed recently? See {link("getting-started/whats-new", "What's New in Nova")}.</li>
</ul>
<p style="font-size:12.5px;color:var(--text-muted);margin-top:18px">Nova and LionByteGG were designed and built by
<b>Jay Moon</b>. Read the story in {link("getting-started/how-lionbytegg-nova-started", "How LionByteGG/Nova Started")}.</p>
"""),

    page("whats-new", "What's New in Nova", "fa-wand-magic-sparkles", f"""
<h2>What's New in Nova</h2>
<p>A quick tour of the biggest recent changes. Each one links to its full guide page.</p>
<h3>Nova 26.12.9: the new and improved Nova engine</h3>
<ul>
  <li><b>My Shift.</b> Your shift, a clock in/out button, your tasks and your hours now have their own tab in Arena Staff,
      separate from everything else. {link("arena-staff/my-shift", "My Shift")}</li>
  <li><b>Faster and more reliable.</b> Nova keeps working through updates and restarts, PC session timers survive a
      restart, and problems get found and fixed faster.</li>
  <li><b>Redesigned from the inside.</b> Nova's engine went from one 20,000-line file to 24 focused parts, one per area,
      so every update is safer and each part can be tested on its own.</li>
  <li><b>About Nova.</b> Click the Nova logo in the bottom-left corner to see the version, that Nova/LionByteGG is
      licensed and owned by Purdue University, and that it was created by Jay Moon.</li>
</ul>
<h3>For everyone on shift</h3>
<ul>
  <li><b>My Shift.</b> A new page at the top of the Arena Staff sidebar with your shift, a big clock in/out button,
      your tasks to check off, your hours and recent shifts. You can't clock out until your tasks are done.
      {link("arena-staff/my-shift", "My Shift")}</li>
  <li><b>A more powerful Live Feed</b> with summary cards, search, filter chips, sorting, a compact list view, and side
      panels for today's arrivals, upcoming bookings and kiosk status. {link("arena-staff/live-feed", "Understanding the Live Feed")}</li>
  <li><b>Smarter clock in/out.</b> Once an admin links your Nova account to your LionShift profile,
      the clock button finds your shift for you, shows your role, room, tasks and who you're
      working with, and only lets you clock in on days you're scheduled, exactly like Discord.
      {link("arena-staff/clock-in-out", "Clocking In &amp; Out")}</li>
  <li><b>Name check at the kiosk.</b> A returning visitor has to use the name already on file.
      If the name doesn't match, the kiosk sends them to you. {link("arena-staff/name-check", "When a Visitor's Name Doesn't Match")}</li>
  <li><b>"Book a visit" on the kiosks.</b> Visitors can scan a QR code to reserve a station on
      their phone. {link("arena-staff/bookings", "Bookings &amp; the Booking Site")}</li>
  <li><b>Kiosks reset themselves.</b> After 30 seconds without a click or keypress, a kiosk goes back to its
      start screen, except while a disclaimer is being read. {link("arena-staff/how-kiosk-works", "How the Kiosk System Works")}</li>
  <li><b>Activity &amp; Logs</b> merged into one page, with a new visual overview and a full,
      searchable list of every sign-in. {link("arena-staff/activity-logs", "Activity &amp; Sign-in Logs")}</li>
  <li><b>Incident reports</b> open full-screen and now support comments.
      {link("arena-staff/incident-reports", "Filing an Incident Report")}</li>
</ul>
<h3>For admins</h3>
<ul>
  <li><b>A redesigned LionShift page</b> with an Overview of today, and one place each for the schedule, your workers
      (setup, shifts, task history, wellness checks) and tasks (role checklists and one-off tasks you assign).
      {link("admins/student-workers-admin", "The LionShift Page")}</li>
  <li><b>Settings, reorganized:</b> pick a service (Arena, Booking, each bot…) from the list on the left to see only its
      pages, and the sidebar no longer jumps to LionByteGG when you open Settings. {link("admins/settings-hub", "The Settings Page")}</li>
  <li><b>Arena Manager retired</b> from the sidebar; its tools now live in Settings. {link("admins/kiosk-settings-admin", "Where Did Arena Manager Go?")}</li>
  <li><b>One Settings page</b> for Nova, the arena, booking and every bot, with search, info (i)
      buttons, an Overview of quick switches, live tools, reset-to-default and a full change
      history. Settings is admins-only. {link("admins/settings-hub", "The Settings Page")}</li>
  <li><b>Master Terminal</b> now lives inside Settings and has 60+ commands, aliases, watch mode,
      pinned commands and more. {link("admins/master-console", "The Master Terminal")}</li>
  <li><b>Worker accounts.</b> Link student workers' Nova accounts to their Discord/LionShift
      profile in one click. {link("setup/setup-clock-in", "Setting Up Nova Clock-In")}</li>
  <li><b>Security hardening.</b> Settings saves are admin-only and checked on the server, and other
      websites can't act on your behalf. {link("admins/login-security", "Login Security &amp; Protection")}</li>
</ul>
"""),

    page("navigation", "Finding Your Way Around", "fa-map", f"""
<h2>Finding Your Way Around</h2>
<ul>
  <li><b>Sidebar:</b> your main navigation, grouped into sections. The page you're on has a glowing
      accent bar, and small badges show things that need attention (open reports, due wellness checks,
      items checked out).</li>
  <li><b>Bot switcher:</b> the arrow at the top of the sidebar switches between the systems you have
      access to (LionByteGG, Arena Staff, LionShift, LionBeats, BoilerCraft…) without logging out.</li>
  <li><b>Search:</b> the bar in the header. On Arena Staff pages it searches <b>student profiles</b>
      first; elsewhere it searches members, moderation records, guests and Varsity registrations.</li>
  <li><b>Command palette (Ctrl+K):</b> type to jump to any page or action.</li>
</ul>
<h3>The top-bar buttons</h3>
<p>Student workers: your home page is <b>Arena Staff → My Shift</b>. See {link("arena-staff/my-shift", "My Shift")}.</p>
{legend(("<i class='fas fa-sync-alt'></i>", "Refresh the page's data"),
        ("<i class='fas fa-book'></i>", "Open this guide"),
        ("<i class='fas fa-clock'></i>", "Clock in / out of your shift"),
        ("<i class='fas fa-stethoscope'></i>", "System diagnostics (non-admins)"),
        ("<i class='fas fa-bell'></i>", "Notifications"),
        ("<b>AB</b>", "Your account menu (your initials)"))}
<h3>Where's Settings?</h3>
<p>Settings is <b>admins-only</b>. Admins find it in the LionByteGG sidebar (<b>Settings</b>), in Arena
Staff (<b>Arena &amp; Booking Settings</b>), any bot's <b>Bot Settings</b> link, under Administration (<b>All Settings</b>), or with Ctrl+K.
See {link("admins/settings-hub", "The Settings Page")}.</p>
{tip("Nova works on phones too. See " + link("getting-started/mobile", "Using Nova on Your Phone") + ".", "fa-mobile-screen")}
"""),

    page("account-menu", "Your Account Menu & Shortcuts", "fa-circle-user", f"""
<h2>Your Account Menu &amp; Shortcuts</h2>
<p>Click your initials in the top-right corner to open the account menu.</p>
<h3>Account</h3>
<ul>
  <li><b>Change Password:</b> update your own Nova password (you'll need your current one).</li>
  <li><b>Users &amp; Groups</b> (admins): manage staff accounts and permission groups.</li>
</ul>
<h3>Preferences</h3>
<p>These are saved per browser, so each computer can be set up differently.</p>
<ul>
  <li><b>Compact view:</b> tighter spacing so more fits on screen (great for PC Manager on a laptop).</li>
  <li><b>Notification sounds:</b> keep these on during a shift so you hear alerts.</li>
  <li><b>Reduce motion:</b> turns off animations.</li>
  <li><b>Collapse sidebar:</b> shrinks the sidebar to icons (desktop only).</li>
</ul>
<h3>Keyboard shortcuts</h3>
<p>Press <code>?</code> anywhere (when you're not typing) to see the full list.</p>
{legend(("<code>Ctrl K</code>", "Command palette"), ("<code>?</code>", "Show shortcuts"),
        ("<code>G</code> <code>L</code>", "Live Feed"), ("<code>G</code> <code>P</code>", "PC Manager"),
        ("<code>G</code> <code>S</code>", "Students"), ("<code>G</code> <code>I</code>", "Equipment"),
        ("<code>G</code> <code>R</code>", "Incident Reports"), ("<code>G</code> <code>W</code>", "Wellness Checks"),
        ("<code>Ctrl `</code>", "Master Terminal (admins)"), ("<code>/</code>", "Search Settings (on the Settings page)"))}
<p style="font-size:12.5px;color:var(--text-muted);">"Go to" shortcuts only work for pages your account can open.</p>
"""),

    page("mobile", "Using Nova on Your Phone", "fa-mobile-screen", f"""
<h2>Using Nova on Your Phone</h2>
<p>Nova adapts to phones and tablets automatically. Just open the same address in your phone's browser and sign in.</p>
<ul>
  <li>Tap <b>☰</b> (top-left) to slide the sidebar out.</li>
  <li>Tap the <b>search icon</b> in the header for a full-width search bar.</li>
  <li>Arena alerts (like wellness checks) appear at the <b>bottom</b> of the screen so they never cover the header.</li>
  <li>Wide tables scroll sideways inside their card.</li>
  <li>My Shift, the clock in/out panel, Settings and the Master Terminal all work on phones too, so you can check off tasks from your phone.</li>
</ul>
{warn("Never stay signed in on a shared device or one you don't control. Use <b>Log Out</b> in the account menu when you're done.", "fa-lock")}
"""),
]
