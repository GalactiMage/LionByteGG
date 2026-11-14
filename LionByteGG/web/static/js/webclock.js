/* Nova WebClock panel (top-bar clock button).
 *
 * Purdue's WebClock refuses to be shown inside other sites (X-Frame-Options: DENY),
 * so it opens in a small pop-up window on top of Nova. Nova walks the worker through
 * it like LionShiftGG does in Discord.
 *
 * Linked student workers (Nova account linked to their LionShift / Discord worker):
 *   - follow the exact same rules as the Discord bot: they can only clock in if they
 *     have a shift today (scheduled, picked up an offer, or covering an approved trade),
 *   - their shift, role and room are filled in for them,
 *   - clock-ins write the same LionShift shift log the bot uses (so Discord and Nova agree).
 * The server re-checks every rule, so nothing here can be bypassed.
 */
(function () {
  'use strict';
  const URL_WEBCLOCK = window.NOVA_WEBCLOCK_URL || 'https://webclockd5beba80c.us2.hana.ondemand.com/webclock/saml/login';
  const ROLES = [['opener', 'Opener', 'fa-sun'], ['mid', 'Mid', 'fa-cloud-sun'], ['closer', 'Closer', 'fa-moon']];
  const S = { action: 'in', role: guessRole(), room: null, rooms: [], duties: {}, popup: null, poll: null, step: 1, me: null, loading: false, error: '', result: null };

  function guessRole() { const h = new Date().getHours(); return h < 12 ? 'opener' : h < 16 ? 'mid' : 'closer'; }
  const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const $ = id => document.getElementById(id);
  const fmtClock = iso => { try { return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z').toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }); } catch (e) { return ''; } };
  const fmtDay = d => { try { return new Date(d + 'T12:00').toLocaleDateString([], { weekday: 'long', month: 'short', day: 'numeric' }); } catch (e) { return d; } };

  const CSS = `
  #wc-ov { position:fixed; inset:0; z-index:10060; background:rgba(5,8,14,.72); backdrop-filter:blur(4px); display:none; align-items:flex-start; justify-content:center; padding:7vh 16px 16px; overflow:auto; }
  #wc-ov.show { display:flex; animation:wcIn .2s ease; }
  @keyframes wcIn { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:none; } }
  #wc-box { width:100%; max-width:520px; background:var(--surface, #15171d); border:1px solid var(--border, #2a2d36); border-radius:20px; box-shadow:0 30px 80px -20px rgba(0,0,0,.8); overflow:hidden; color:var(--text-primary, #f1f1f1); font-family:inherit; }
  .wc-head { display:flex; align-items:center; gap:14px; padding:20px 22px; border-bottom:1px solid var(--border, #2a2d36); background:linear-gradient(120deg, rgba(34,211,238,.10), transparent 60%); }
  .wc-ico { width:44px; height:44px; border-radius:13px; display:grid; place-items:center; font-size:19px; color:#fff; background:linear-gradient(140deg,#22d3ee,#0891b2); box-shadow:0 10px 24px -10px rgba(8,145,178,.9); flex-shrink:0; overflow:hidden; }
  .wc-ico img { width:100%; height:100%; object-fit:cover; }
  .wc-head h3 { margin:0; font-size:17px; font-weight:700; }
  .wc-head p { margin:2px 0 0; font-size:12.5px; color:var(--text-muted, #8b90a0); }
  .wc-x { margin-left:auto; width:34px; height:34px; border-radius:9px; border:1px solid var(--border, #2a2d36); background:transparent; color:var(--text-secondary, #b6bac6); cursor:pointer; flex-shrink:0; }
  .wc-x:hover { background:var(--surface-hover, #222531); }
  .wc-body { padding:20px 22px 22px; }
  .wc-lbl { font-size:11.5px; font-weight:700; letter-spacing:.1em; text-transform:uppercase; color:var(--text-muted, #8b90a0); margin:0 0 8px; }
  .wc-seg { display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:16px; }
  .wc-seg button, .wc-roles button { border:1.5px solid var(--border, #2a2d36); background:var(--surface-light, #1b1e26); color:var(--text-secondary, #b6bac6); border-radius:12px; padding:12px; font-size:14px; font-weight:600; cursor:pointer; display:flex; align-items:center; justify-content:center; gap:8px; transition:all .15s; font-family:inherit; }
  .wc-seg button.on { border-color:#22d3ee; color:var(--text-primary, #fff); background:rgba(34,211,238,.12); }
  .wc-seg button.on.out { border-color:#f59e0b; background:rgba(245,158,11,.12); }
  .wc-roles { display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-bottom:16px; }
  .wc-roles button { padding:10px 6px; font-size:13px; }
  .wc-roles button.on { border-color:#a78bfa; color:var(--text-primary, #fff); background:rgba(167,139,250,.13); }
  .wc-room { width:100%; margin-bottom:16px; background:var(--surface-light, #1b1e26); border:1px solid var(--border, #2a2d36); border-radius:10px; padding:10px 12px; color:var(--text-primary, #fff); font-family:inherit; font-size:14px; }
  .wc-open { width:100%; border:0; border-radius:14px; padding:15px; font-size:15.5px; font-weight:700; cursor:pointer; display:flex; align-items:center; justify-content:center; gap:10px; color:#04222a; background:linear-gradient(135deg,#67e8f9,#22d3ee); box-shadow:0 14px 30px -14px rgba(34,211,238,.9); font-family:inherit; }
  .wc-open.out { color:#2a1803; background:linear-gradient(135deg,#fcd34d,#f59e0b); box-shadow:0 14px 30px -14px rgba(245,158,11,.9); }
  .wc-open:hover { filter:brightness(1.06); }
  .wc-open:disabled { opacity:.6; cursor:wait; }
  .wc-note { font-size:12.5px; color:var(--text-muted, #8b90a0); line-height:1.5; margin-top:12px; text-align:center; }
  .wc-status { display:flex; align-items:center; gap:12px; padding:14px; border-radius:14px; border:1px solid var(--border, #2a2d36); background:var(--surface-light, #1b1e26); margin-bottom:14px; font-size:13.5px; line-height:1.45; }
  .wc-status i { font-size:18px; color:#22d3ee; }
  .wc-status.waiting i { animation:wcPulse 1.4s ease-in-out infinite; }
  @keyframes wcPulse { 50% { opacity:.35; } }
  .wc-shift { border-radius:16px; padding:16px; margin-bottom:16px; border:1px solid rgba(34,211,238,.35); background:linear-gradient(135deg, rgba(34,211,238,.10), rgba(34,211,238,.02)); }
  .wc-shift.on { border-color:rgba(16,185,129,.45); background:linear-gradient(135deg, rgba(16,185,129,.12), rgba(16,185,129,.02)); }
  .wc-shift .k { font-size:11.5px; font-weight:800; letter-spacing:.1em; text-transform:uppercase; color:#67e8f9; display:flex; align-items:center; gap:7px; }
  .wc-shift.on .k { color:#6ee7b7; }
  .wc-shift .t { font-size:19px; font-weight:750; margin:6px 0 4px; letter-spacing:-.01em; }
  .wc-shift .m { font-size:13px; color:var(--text-secondary, #b6bac6); display:flex; flex-wrap:wrap; gap:6px 14px; }
  .wc-shift .m i { color:var(--text-muted, #8b90a0); margin-right:5px; }
  .wc-block { text-align:center; padding:6px 4px 2px; }
  .wc-block .bi { width:58px; height:58px; margin:0 auto 12px; border-radius:50%; display:grid; place-items:center; font-size:24px; color:#f87171; background:rgba(239,68,68,.12); border:1px solid rgba(239,68,68,.35); }
  .wc-block.link .bi { color:#fbbf24; background:rgba(245,158,11,.12); border-color:rgba(245,158,11,.35); }
  .wc-block h4 { margin:0 0 8px; font-size:18px; }
  .wc-block p { margin:0 auto 10px; max-width:380px; font-size:13.5px; line-height:1.55; color:var(--text-secondary, #b6bac6); }
  .wc-rules { text-align:left; margin:12px 0; padding:12px 14px; border-radius:12px; background:var(--surface-light, #1b1e26); border:1px solid var(--border, #2a2d36); font-size:13px; line-height:1.7; color:var(--text-secondary, #b6bac6); }
  .wc-next { margin-top:12px; padding:11px 14px; border-radius:12px; border:1px solid var(--border, #2a2d36); font-size:13px; display:flex; align-items:center; gap:10px; text-align:left; }
  .wc-next i { color:#22d3ee; }
  .wc-warn { padding:10px 12px; border-radius:11px; margin-bottom:12px; font-size:12.5px; line-height:1.5; color:#fcd34d; background:rgba(245,158,11,.08); border:1px solid rgba(245,158,11,.3); }
  .wc-err { padding:10px 12px; border-radius:11px; margin-bottom:12px; font-size:13px; line-height:1.5; color:#fca5a5; background:rgba(239,68,68,.08); border:1px solid rgba(239,68,68,.3); }
  .wc-done { width:100%; border:0; border-radius:14px; padding:14px; font-size:15px; font-weight:700; cursor:pointer; color:#04150d; background:linear-gradient(135deg,#6ee7b7,#10b981); display:flex; align-items:center; justify-content:center; gap:9px; font-family:inherit; }
  .wc-done:disabled { opacity:.6; cursor:wait; }
  .wc-ghost { width:100%; margin-top:8px; border:1px solid var(--border, #2a2d36); background:transparent; color:var(--text-secondary, #b6bac6); border-radius:12px; padding:11px; font-size:13.5px; font-weight:600; cursor:pointer; font-family:inherit; }
  .wc-ghost:hover { background:var(--surface-hover, #222531); }
  .wc-greet { font-size:14px; line-height:1.5; margin-bottom:12px; }
  .wc-tasks { display:flex; flex-direction:column; gap:6px; max-height:46vh; overflow:auto; margin-bottom:14px; }
  .wc-task { display:flex; gap:11px; align-items:flex-start; padding:10px 12px; border-radius:11px; border:1px solid var(--border, #2a2d36); background:var(--surface-light, #1b1e26); font-size:13.5px; line-height:1.45; cursor:pointer; }
  .wc-task input { width:18px; height:18px; margin-top:1px; accent-color:#10b981; flex-shrink:0; }
  .wc-task.req { border-color:rgba(248,113,113,.45); }
  .wc-task.req b { color:#fca5a5; font-size:10.5px; letter-spacing:.08em; text-transform:uppercase; margin-left:6px; }
  .wc-task.done span { color:var(--text-muted, #8b90a0); text-decoration:line-through; }
  .wc-empty { font-size:13.5px; color:var(--text-muted, #8b90a0); padding:12px 0; }
  .wc-ok { text-align:center; padding:8px 0 4px; }
  .wc-ok i { font-size:42px; color:#10b981; }
  .wc-ok h4 { margin:12px 0 4px; font-size:18px; }
  .wc-ok p { margin:0; font-size:13.5px; color:var(--text-muted, #8b90a0); }
  .wc-hero { position:relative; border-radius:18px; padding:16px 16px 14px; margin-bottom:14px; overflow:hidden; border:1px solid color-mix(in srgb, var(--rc) 40%, transparent);
    background:radial-gradient(120% 90% at 0% 0%, color-mix(in srgb, var(--rc) 20%, transparent), transparent 60%), var(--surface-light, #1b1e26); }
  .wc-hero.on { border-color:rgba(16,185,129,.5); background:radial-gradient(120% 90% at 0% 0%, rgba(16,185,129,.2), transparent 60%), var(--surface-light, #1b1e26); }
  .wc-hero-top { display:flex; align-items:center; justify-content:space-between; gap:10px; margin-bottom:12px; }
  .wc-eyebrow { font-size:11px; font-weight:800; letter-spacing:.11em; text-transform:uppercase; color:color-mix(in srgb, var(--rc) 75%, #fff); display:flex; align-items:center; gap:7px; }
  .wc-hero.on .wc-eyebrow { color:#6ee7b7; }
  .wc-badge { font-size:11.5px; font-weight:700; padding:4px 10px; border-radius:999px; background:rgba(255,255,255,.07); color:var(--text-secondary, #b6bac6); white-space:nowrap; }
  .wc-badge.soon { background:rgba(34,211,238,.14); color:#67e8f9; }
  .wc-badge.ok { background:rgba(16,185,129,.15); color:#6ee7b7; }
  .wc-badge.late { background:rgba(239,68,68,.16); color:#fca5a5; }
  .wc-badge.warn { background:rgba(245,158,11,.15); color:#fcd34d; }
  .wc-hero-main { display:flex; align-items:center; gap:14px; }
  .wc-role { width:52px; height:52px; border-radius:15px; display:grid; place-items:center; font-size:22px; flex-shrink:0; color:#fff;
    background:linear-gradient(140deg, var(--rc), color-mix(in srgb, var(--rc) 55%, #000)); box-shadow:0 10px 24px -10px var(--rc); }
  .wc-role-name { font-size:21px; font-weight:800; letter-spacing:-.02em; line-height:1.15; }
  .wc-time { font-size:15px; font-weight:600; color:var(--text-primary, #fff); margin-top:3px; }
  .wc-time span { color:var(--text-muted, #8b90a0); font-weight:500; margin-left:6px; font-size:13px; }
  .wc-facts { display:flex; flex-wrap:wrap; gap:6px 14px; margin-top:12px; font-size:12.5px; color:var(--text-secondary, #b6bac6); }
  .wc-facts i { color:var(--text-muted, #8b90a0); margin-right:6px; width:12px; text-align:center; }
  .wc-prog { height:6px; border-radius:99px; background:rgba(255,255,255,.08); margin-top:13px; overflow:hidden; }
  .wc-prog i { display:block; height:100%; border-radius:inherit; background:linear-gradient(90deg, var(--rc), color-mix(in srgb, var(--rc) 60%, #fff)); transition:width .6s; }
  .wc-hero.on .wc-prog i { background:linear-gradient(90deg,#10b981,#6ee7b7); }
  .wc-greeting { display:flex; gap:10px; font-size:13.5px; line-height:1.5; color:var(--text-secondary, #b6bac6); padding:0 4px 12px; }
  .wc-greeting i { color:var(--text-muted, #8b90a0); font-size:11px; margin-top:4px; }
  .wc-sec { margin-bottom:14px; }
  .wc-sec-h { display:flex; align-items:center; justify-content:space-between; font-size:11px; font-weight:800; letter-spacing:.1em; text-transform:uppercase; color:var(--text-muted, #8b90a0); margin-bottom:8px; }
  .wc-sec-h span { letter-spacing:0; font-weight:600; text-transform:none; font-size:11.5px; }
  .wc-tl { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:5px; }
  .wc-tl li { display:flex; align-items:flex-start; gap:10px; font-size:13px; line-height:1.45; padding:8px 11px; border-radius:10px; background:var(--surface-light, #1b1e26); border:1px solid var(--border, #2a2d36); }
  .wc-tl li i { color:#10b981; font-size:11px; margin-top:3px; }
  .wc-tl li.req { border-color:rgba(248,113,113,.35); }
  .wc-tl li.req i { color:#f87171; }
  .wc-tl li b { margin-left:auto; font-size:10px; letter-spacing:.07em; text-transform:uppercase; color:#fca5a5; padding-left:8px; white-space:nowrap; }
  .wc-tl li.more { background:none; border:none; padding:2px 11px; color:var(--text-muted, #8b90a0); font-size:12.5px; }
  .wc-mates { display:flex; flex-wrap:wrap; gap:6px; }
  .wc-mate { position:relative; display:flex; align-items:center; gap:8px; padding:5px 11px 5px 5px; border-radius:999px; background:var(--surface-light, #1b1e26); border:1px solid var(--border, #2a2d36); font-size:12.5px; font-weight:600; }
  .wc-mate img, .wc-mate > b { width:26px; height:26px; border-radius:50%; object-fit:cover; display:grid; place-items:center; background:rgba(34,211,238,.18); color:#67e8f9; font-size:12px; }
  .wc-mate span { display:flex; flex-direction:column; line-height:1.2; }
  .wc-mate small { font-weight:500; font-size:11px; color:var(--text-muted, #8b90a0); }
  .wc-mate .dot { position:absolute; left:23px; top:4px; width:8px; height:8px; border-radius:50%; background:#10b981; box-shadow:0 0 0 2px var(--surface, #15171d); }
  .wc-also { font-size:12.5px; color:var(--text-secondary, #b6bac6); margin:-4px 0 14px; display:flex; gap:8px; }
  .wc-also i { color:#22d3ee; margin-top:3px; }
  .wc-load { text-align:center; padding:26px 0; color:var(--text-muted, #8b90a0); font-size:13.5px; }
  .wc-tb { display:flex; gap:13px; align-items:center; padding:14px 15px; border-radius:14px; margin-bottom:14px; border:1px solid rgba(245,158,11,.4); background:linear-gradient(135deg, rgba(245,158,11,.13), rgba(245,158,11,.03)); }
  .wc-tb > i { width:40px; height:40px; border-radius:11px; display:grid; place-items:center; font-size:17px; color:#fbbf24; background:rgba(245,158,11,.16); flex-shrink:0; }
  .wc-tb b { display:block; font-size:14.5px; }
  .wc-tb span { display:block; font-size:12.5px; color:var(--text-secondary, #b6bac6); margin-top:2px; line-height:1.45; }
  a.wc-open { text-decoration:none; }
  .wc-myshift { display:flex; align-items:center; gap:10px; padding:12px 14px; border-radius:12px; margin-top:14px; border:1px solid rgba(124,108,242,.35); background:rgba(124,108,242,.08); font-size:13px; color:var(--text-secondary, #b6bac6); text-decoration:none; }
  .wc-myshift i { color:#a99ff7; }
  .wc-myshift b { color:var(--text-primary, #fff); }
  @media (max-width:520px) { #wc-ov { padding:12px; } .wc-body { padding:16px; } }`;

  function build() {
    if ($('wc-ov')) return;
    const st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st);
    const ov = document.createElement('div'); ov.id = 'wc-ov';
    ov.innerHTML = `<div id="wc-box" role="dialog" aria-modal="true" aria-labelledby="wc-title">
      <div class="wc-head"><span class="wc-ico" id="wc-ico"><i class="fas fa-clock"></i></span>
        <div style="min-width:0"><h3 id="wc-title">Clock In / Out</h3><p id="wc-sub">Purdue WebClock, without leaving Nova</p></div>
        <button class="wc-x" type="button" aria-label="Close" data-wc="close"><i class="fas fa-xmark"></i></button></div>
      <div class="wc-body" id="wc-body"></div></div>`;
    document.body.appendChild(ov);
    ov.addEventListener('click', e => { if (e.target === ov) close(); });
    ov.querySelector('[data-wc="close"]').addEventListener('click', close);
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && ov.classList.contains('show')) close(); });
  }

  function verb() { return S.action === 'in' ? 'in' : 'out'; }
  function roleName() { return (ROLES.find(r => r[0] === S.role) || ROLES[0])[1]; }
  const linked = () => !!(S.me && S.me.linked);
  const status = () => (S.me && S.me.status) || {};

  function header() {
    const w = S.me && S.me.worker;
    $('wc-title').textContent = w ? `Hi, ${w.name}` : 'Clock In / Out';
    $('wc-sub').textContent = w ? 'Your LionShift shift and Purdue WebClock' : 'Purdue WebClock, without leaving Nova';
    $('wc-ico').innerHTML = w && w.avatar_url ? `<img src="${esc(w.avatar_url)}" alt="">` : '<i class="fas fa-clock"></i>';
  }

  const ROLE_META = { opener: ['fa-sun', '#f59e0b', 'Opener'], mid: ['fa-cloud-sun', '#22d3ee', 'Mid-Shift'], closer: ['fa-moon', '#a78bfa', 'Closer'] };
  const dur = mins => { mins = Math.max(0, Math.round(mins)); const h = Math.floor(mins / 60), m = mins % 60; return h ? `${h}h${m ? ' ' + m + 'm' : ''}` : `${m}m`; };
  const parseT = iso => { const d = iso ? new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z') : null; return d && !isNaN(d) ? d : null; };

  // Live timing for a shift: badge text/tone and progress through the shift.
  function timing(sh, clockedIn, since) {
    const now = new Date(), st = parseT(sh.start_iso), en = parseT(sh.end_iso);
    if (!st || !en) return { badge: '', tone: '', pct: null };
    const toStart = (st - now) / 60000, toEnd = (en - now) / 60000, pct = Math.min(100, Math.max(0, (now - st) / (en - st) * 100));
    if (clockedIn) {
      const worked = since ? (now - since) / 60000 : null;
      return { badge: toEnd > 0 ? `Ends in ${dur(toEnd)}` : `Shift ended ${dur(-toEnd)} ago`, tone: toEnd > 0 ? 'ok' : 'warn', pct, worked };
    }
    if (toStart > 60) return { badge: `Starts at ${sh.start_label}`, tone: '', pct: null };
    if (toStart > 0) return { badge: `Starts in ${dur(toStart)}`, tone: 'soon', pct: null };
    if (toEnd <= 0) return { badge: 'Shift time has passed', tone: 'warn', pct: 100 };
    const late = -toStart > (sh.late_after_minutes ?? 10);
    return { badge: late ? `Late by ${dur(-toStart)}` : (-toStart < 1 ? 'Starting now' : `Started ${dur(-toStart)} ago`), tone: late ? 'late' : 'ok', pct };
  }

  function shiftCard(sh, on) {
    const st = status(), since = on ? parseT(st.clock_in_time) : null;
    const [icon, color, defLabel] = ROLE_META[sh.type] || ['fa-briefcase', '#22d3ee', 'Shift'];
    const tm = timing(sh, on, since);
    const src = sh.source === 'offer' ? 'Picked up from the shift board' : sh.source === 'trade' ? 'Covering an approved trade' : '';
    const tasks = on ? [] : (sh.tasks_start || []);   // while on shift, tasks live on My Shift
    const mates = sh.coworkers || [];
    const today = new Date().toLocaleDateString([], { weekday: 'long', month: 'short', day: 'numeric' });
    return `<div class="wc-hero ${on ? 'on' : ''}" style="--rc:${color}">
        <div class="wc-hero-top"><span class="wc-eyebrow"><i class="fas ${on ? 'fa-circle-check' : 'fa-calendar-check'}"></i> ${on ? 'You\'re on shift' : 'You have this shift today'}</span>
          ${tm.badge ? `<span class="wc-badge ${tm.tone}">${esc(tm.badge)}</span>` : ''}</div>
        <div class="wc-hero-main"><span class="wc-role"><i class="fas ${icon}"></i></span>
          <div style="min-width:0"><div class="wc-role-name">${esc(sh.type_label || defLabel)}</div>
          <div class="wc-time">${esc(sh.start_label)} – ${esc(sh.end_label)}${sh.hours_label ? `<span>· ${esc(sh.hours_label)}</span>` : ''}</div></div></div>
        <div class="wc-facts"><span><i class="far fa-calendar"></i>${esc(today)}</span>${sh.room_label ? `<span><i class="fas fa-location-dot"></i>${esc(sh.room_label)}</span>` : ''}${src ? `<span><i class="fas fa-right-left"></i>${esc(src)}</span>` : ''}
          ${on && since ? `<span><i class="fas fa-stopwatch"></i>Clocked in ${esc(fmtClock(st.clock_in_time))} · ${esc(dur(tm.worked || 0))} so far</span>` : ''}</div>
        ${tm.pct != null ? `<div class="wc-prog"><i style="width:${tm.pct.toFixed(1)}%"></i></div>` : ''}
      </div>
      ${sh.greeting && !on ? `<div class="wc-greeting"><i class="fas fa-quote-left"></i>${esc(sh.greeting)}</div>` : ''}
      ${tasks.length ? `<div class="wc-sec"><div class="wc-sec-h">${on ? 'Before you clock out' : 'Your tasks this shift'}<span>${tasks.length} task${tasks.length === 1 ? '' : 's'}</span></div>
        <ul class="wc-tl">${tasks.slice(0, 4).map(t => `<li class="${t.required ? 'req' : ''}"><i class="fas ${t.required ? 'fa-circle-exclamation' : 'fa-check'}"></i>${esc(t.text)}${t.required ? '<b>Required</b>' : ''}</li>`).join('')}
        ${tasks.length > 4 ? `<li class="more">+ ${tasks.length - 4} more on My Shift</li>` : ''}</ul></div>` : ''}
      ${mates.length ? `<div class="wc-sec"><div class="wc-sec-h">Working today<span>${mates.length}</span></div><div class="wc-mates">${mates.slice(0, 6).map(m => `<span class="wc-mate" title="${esc(m.type_label)} ${esc(m.start_label)}–${esc(m.end_label)}${m.room_label ? ' · ' + esc(m.room_label) : ''}">
        ${m.avatar_url ? `<img src="${esc(m.avatar_url)}" alt="">` : `<b>${esc((m.name || '?')[0])}</b>`}<span>${esc(m.name)}<small>${esc(m.type_label)} · ${esc(m.start_label)}</small></span>${m.on_shift ? '<i class="dot" title="On shift now"></i>' : ''}</span>`).join('')}</div></div>` : ''}
      ${(st.other_shifts || []).length && !on ? `<div class="wc-also"><i class="fas fa-circle-info"></i> You also have ${st.other_shifts.map(o => `<b>${esc(o.type_label)} ${esc(o.start_label)}–${esc(o.end_label)}</b>`).join(', ')} today.</div>` : ''}`;
  }

  function render() {
    const b = $('wc-body');
    header();
    if (S.loading) { b.innerHTML = '<div class="wc-load"><i class="fas fa-circle-notch fa-spin"></i> Checking your shift…</div>'; return; }
    const err = S.error ? `<div class="wc-err"><i class="fas fa-triangle-exclamation"></i> ${esc(S.error)}</div>` : '';
    if (S.step === 1) {
      // 1) Student worker account that isn't linked yet.
      if (S.me && S.me.blocked_unlinked) {
        b.innerHTML = `<div class="wc-block link"><div class="bi"><i class="fas fa-link-slash"></i></div><h4>Your account isn't linked yet</h4>
          <p>Your Nova account needs to be linked to your LionShift worker profile before you can clock in here. Ask an admin to link it. It only takes a second.</p>
          <p style="font-size:12.5px;color:var(--text-muted,#8b90a0)">You can still clock in with the LionShift <b>Start Shift</b> button in Discord.</p></div>
          <button type="button" class="wc-ghost" data-wc="close2">Close</button>`;
        b.querySelector('[data-wc="close2"]').addEventListener('click', close);
        return;
      }
      // 2) Linked worker: follow their real LionShift shift.
      if (linked()) {
        const st = status();
        if (st.clocked_in) {
          S.action = 'out';
          const sh = st.shift || { type: st.clocked_shift_type || 'mid', type_label: (ROLES.find(r => r[0] === st.clocked_shift_type) || ['', 'Shift'])[1], start_label: '', end_label: '' };
          S.role = sh.type || S.role; S.room = sh.room || S.room;
          const staleNote = st.stale_clock_in ? `<div class="wc-warn"><i class="fas fa-triangle-exclamation"></i> You're still clocked in from <b>${esc(fmtDay((st.clock_in_time || '').slice(0, 10)))}</b>. Clock out first; you can clock in for today's shift right after.</div>` : '';
          if (S.me.tasks_block) {
            const n = S.me.tasks_left, here = location.pathname === '/arena/my-shift';
            b.innerHTML = err + shiftCard(sh, true) + `<div class="wc-tb"><i class="fas fa-list-check"></i><div><b>Finish your tasks to clock out</b>
              <span>You still have <b style="display:inline">${n} task${n === 1 ? '' : 's'}</b> left. Check them off on My Shift, then come back to clock out.</span></div></div>
              <a class="wc-open" href="/arena/my-shift" data-wc="myshift"><i class="fas fa-list-check"></i> ${here ? 'Back to my tasks' : 'Go to My Shift'}</a>`;
            b.querySelector('[data-wc="myshift"]').addEventListener('click', e => { if (here) { e.preventDefault(); close(); } });
            return;
          }
          b.innerHTML = err + staleNote + shiftCard(sh, true) + `
            <button type="button" class="wc-open out" data-wc="open"><i class="fas fa-right-from-bracket"></i> Clock out of my ${esc(sh.type_label || 'shift')} shift</button>
            <div class="wc-note">Purdue WebClock opens in a small window. Clock out there, then come back and press Done.</div>`;
          b.querySelector('[data-wc="open"]').addEventListener('click', openWebClock);
          return;
        }
        if (st.eligible) {
          S.action = 'in'; S.role = st.shift.type || S.role; S.room = st.shift.room || S.room;
          b.innerHTML = err + shiftCard(st.shift, false) + `
            <button type="button" class="wc-open" data-wc="open"><i class="fas fa-right-to-bracket"></i> Clock in for my ${esc(st.shift.type_label || 'shift')} shift</button>
            <div class="wc-note">Purdue WebClock opens in a small window. Clock in there, then come back and press Done to see your checklist.</div>`;
          b.querySelector('[data-wc="open"]').addEventListener('click', openWebClock);
          return;
        }
        if (S.me.enforce) {
          const nx = st.next_shift;
          b.innerHTML = `<div class="wc-block"><div class="bi"><i class="fas fa-ban"></i></div><h4>Not eligible to clock in</h4>
            <p>${esc(st.reason_text || "You aren't scheduled to work today.")}</p>
            ${st.reason === 'not_scheduled' ? `<div class="wc-rules">To clock in you must:<br>• Be on the posted schedule, <b>or</b><br>• Have picked up an <b>offered shift</b>, <b>or</b><br>• Have an <b>approved shift trade</b></div>` : ''}
            ${nx ? `<div class="wc-next"><i class="fas fa-calendar-day"></i><div>Your next shift: <b>${esc(fmtDay(nx.date))}</b> · ${esc(nx.type_label)} ${esc(nx.start_label)} – ${esc(nx.end_label)}${nx.room_label ? ' · ' + esc(nx.room_label) : ''}</div></div>` : ''}
            <p style="font-size:12.5px;color:var(--text-muted,#8b90a0);margin-top:12px">Contact your director if you think this is a mistake.</p></div>
            <button type="button" class="wc-ghost" data-wc="close2">Close</button>`;
          b.querySelector('[data-wc="close2"]').addEventListener('click', close);
          return;
        }
        // Rules switched off by an admin: let them through, with a heads-up.
        b.innerHTML = err + `<div class="wc-warn"><i class="fas fa-circle-info"></i> You're not on the schedule today, but schedule checks are turned off, so you can still clock in.</div>` + pickerHtml();
        wirePicker(b); return;
      }
      // 3) Everyone else (admins / staff without a worker profile): pick a shift like before.
      b.innerHTML = err + pickerHtml(true);
      wirePicker(b);
    } else if (S.step === 2) {
      const open = S.popup && !S.popup.closed;
      b.innerHTML = err + `
        <div class="wc-status ${open ? 'waiting' : ''}"><i class="fas ${open ? 'fa-window-restore' : 'fa-circle-check'}"></i>
          <div>${open ? `WebClock is open in a pop-up window. Clock <b>${verb()}</b> there, then close it or press Done.`
                      : `Finished in WebClock? Confirm below.`}</div></div>
        <button type="button" class="wc-done" data-wc="done" ${S.saving ? 'disabled' : ''}><i class="fas ${S.saving ? 'fa-circle-notch fa-spin' : 'fa-check'}"></i> Done, I've clocked ${verb()}</button>
        <button type="button" class="wc-ghost" data-wc="reopen"><i class="fas fa-arrow-up-right-from-square"></i> Reopen WebClock</button>
        <button type="button" class="wc-ghost" data-wc="back">Back</button>`;
      b.querySelector('[data-wc="done"]').addEventListener('click', confirmDone);
      b.querySelector('[data-wc="reopen"]').addEventListener('click', openWebClock);
      b.querySelector('[data-wc="back"]').addEventListener('click', () => { S.step = 1; S.error = ''; stopPoll(); render(); });
    } else if (S.step === 3) {
      const rd = ((S.duties[S.room] || {})[S.role]) || {};
      const want = S.action === 'in' ? ['start', 'both'] : ['end', 'both'];
      const tasks = (rd.tasks || []).map(t => typeof t === 'string' ? { text: t } : t).filter(t => t && t.text && want.includes(t.show_on || 'both'));
      b.innerHTML = `
        <div class="wc-greet">${S.action === 'in' ? esc(rd.greeting || `You're the ${roleName()} today!`) : `<b>Before you head out, ${roleName()}:</b>`}</div>
        ${tasks.length ? `<div class="wc-tasks">${tasks.map((t, i) => `<label class="wc-task ${t.required ? 'req' : ''}"><input type="checkbox" data-i="${i}"><span>${esc(t.text)}${t.required ? '<b>Required</b>' : ''}</span></label>`).join('')}</div>`
                       : `<div class="wc-empty">No ${S.action === 'in' ? 'start-of-shift' : 'end-of-shift'} tasks are set for this shift.</div>`}
        <button type="button" class="wc-done" data-wc="finish"><i class="fas fa-flag-checkered"></i> ${S.action === 'in' ? 'Start my shift' : 'Finish my shift'}</button>`;
      b.querySelectorAll('.wc-task input').forEach(c => c.addEventListener('change', () => c.closest('.wc-task').classList.toggle('done', c.checked)));
      b.querySelector('[data-wc="finish"]').addEventListener('click', () => {
        const missing = [...b.querySelectorAll('.wc-task.req input')].filter(c => !c.checked).length;
        if (missing && !confirm(`${missing} required task${missing === 1 ? ' is' : 's are'} not checked yet. Finish anyway?`)) return;
        S.step = 4; render();
      });
    } else {
      const sh = S.result && S.result.shift;
      b.innerHTML = `<div class="wc-ok"><i class="fas fa-circle-check"></i><h4>${S.action === 'in' ? 'Have a great shift!' : 'Thanks, see you next time!'}</h4>
        <p>Clocked ${verb()} as ${esc(sh && sh.type_label ? sh.type_label : roleName())} at ${new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}.${linked() ? ' Logged in LionShift too.' : ''}</p></div>
        ${linked() && S.action === 'in' && location.pathname !== '/arena/my-shift' ? '<a class="wc-myshift" href="/arena/my-shift"><i class="fas fa-list-check"></i><span><b>Your tasks are on My Shift.</b> Check them off as you go. You can clock out once they\'re all done.</span></a>' : ''}
        ${S.result && S.result.schedule_changed ? '<div class="wc-warn" style="margin-top:14px"><i class="fas fa-circle-info"></i> Your shift was changed on the schedule while you were clocking in. You\'re clocked in for the shift you were shown, and your director has been notified.</div>' : ''}
        <button type="button" class="wc-ghost" data-wc="close2" style="margin-top:16px">Close</button>`;
      b.querySelector('[data-wc="close2"]').addEventListener('click', close);
    }
  }

  function pickerHtml(showAction) {
    const rooms = S.rooms;
    return `${showAction !== false ? `<div class="wc-lbl">I want to</div>
      <div class="wc-seg"><button type="button" data-a="in" class="${S.action === 'in' ? 'on' : ''}"><i class="fas fa-right-to-bracket"></i> Clock in</button>
        <button type="button" data-a="out" class="out ${S.action === 'out' ? 'on' : ''}"><i class="fas fa-right-from-bracket"></i> Clock out</button></div>` : ''}
      <div class="wc-lbl">My shift</div>
      <div class="wc-roles">${ROLES.map(([k, n, ic]) => `<button type="button" data-r="${k}" class="${S.role === k ? 'on' : ''}"><i class="fas ${ic}"></i> ${n}</button>`).join('')}</div>
      ${rooms.length > 1 ? `<div class="wc-lbl">Room</div><select class="wc-room" id="wc-room">${rooms.map(r => `<option value="${esc(r.id)}" ${r.id === S.room ? 'selected' : ''}>${esc(r.name || r.id)}</option>`).join('')}</select>` : ''}
      <button type="button" class="wc-open ${S.action === 'out' ? 'out' : ''}" data-wc="open"><i class="fas fa-arrow-up-right-from-square"></i> Open Purdue WebClock</button>
      <div class="wc-note">WebClock opens in a small window on top of Nova. Sign in with Purdue, clock ${verb()}, then come back here.</div>`;
  }
  function wirePicker(b) {
    b.querySelectorAll('[data-a]').forEach(x => x.addEventListener('click', () => { S.action = x.dataset.a; render(); }));
    b.querySelectorAll('[data-r]').forEach(x => x.addEventListener('click', () => { S.role = x.dataset.r; render(); }));
    const rs = $('wc-room'); if (rs) rs.addEventListener('change', () => { S.room = rs.value; });
    b.querySelector('[data-wc="open"]').addEventListener('click', openWebClock);
  }

  async function openWebClock() {
    S.error = '';
    // Re-check right before sending them to WebClock, so nobody clocks in on Purdue and then gets refused here.
    if (linked() && S.step === 1) {
      const fresh = await loadMe(S.action === 'in' ? 'in' : null);
      if (fresh) {
        const st = status();
        if (S.action === 'in' && (st.clocked_in || (S.me.enforce && !st.eligible))) { render(); return; }
        if (S.action === 'out' && !st.clocked_in) { S.error = 'You aren\'t clocked in anymore. Refresh if this looks wrong.'; render(); return; }
        if (S.action === 'out' && S.me.tasks_block) { render(); return; }
      }
    }
    const w = 500, h = 720;
    const left = Math.max(0, (window.screenX || 0) + (window.outerWidth - w) / 2), top = Math.max(0, (window.screenY || 0) + (window.outerHeight - h) / 2);
    if (S.popup && !S.popup.closed) { S.popup.focus(); }
    else S.popup = window.open(URL_WEBCLOCK, 'pnwWebClock', `popup=yes,width=${w},height=${h},left=${Math.round(left)},top=${Math.round(top)}`);
    if (!S.popup) { window.open(URL_WEBCLOCK, '_blank', 'noopener'); }   // pop-up blocked: fall back to a tab
    S.step = 2; render();
    stopPoll();
    S.poll = setInterval(() => { if (!S.popup || S.popup.closed) { stopPoll(); if (S.step === 2) render(); } }, 800);
  }
  function stopPoll() { if (S.poll) { clearInterval(S.poll); S.poll = null; } }

  async function confirmDone() {
    if (S.saving) return;
    stopPoll();
    try { if (S.popup && !S.popup.closed) S.popup.close(); } catch (e) {}
    S.saving = true; S.error = ''; render();
    let d = null, ok = false;
    for (let attempt = 0; attempt < 2 && !ok; attempt++) {
      try {
        const r = await fetch('/api/shift/clock', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action: S.action, role: S.role, room: S.room }) });
        d = await r.json().catch(() => ({}));
        ok = r.ok && d.success;
        if (!r.ok) break;                     // a real "no" from the server: don't retry
      } catch (e) { d = { error: 'Couldn\'t reach Nova. Check your connection.' }; await new Promise(res => setTimeout(res, 900)); }
    }
    S.saving = false;
    if (!ok) {
      S.error = (d && d.error) || 'Something went wrong saving your clock-' + verb() + '.';
      if (d && d.status && S.me) { S.me.status = d.status; S.step = 1; }
      if (d && d.code === 'tasks_incomplete' && S.me) { S.me.tasks_block = true; S.me.tasks_left = d.tasks_left; S.error = ''; }
      render(); return;
    }
    S.result = d;
    if (d.shift) { S.role = d.shift.type || S.role; S.room = d.shift.room || S.room; }
    S.step = 4; render();   // tasks are on the My Shift page now (no checklist step here)
    try { window.dispatchEvent(new CustomEvent('nova:clock', { detail: { action: S.action, result: d } })); } catch (e) {}
  }

  async function loadDuties() {
    try {
      const r = await fetch('/api/lionshift/shift-duties'); const d = await r.json();
      if (d && d.success) {
        S.duties = d.duties || {}; S.rooms = d.rooms || [];
        if (!S.room || !S.duties[S.room]) {
          const withTasks = S.rooms.find(r => ROLES.some(([k]) => (((S.duties[r.id] || {})[k] || {}).tasks || []).length));
          S.room = (withTasks || S.rooms[0] || {}).id || null;
        }
      }
    } catch (e) {}
  }
  async function loadMe(intent) {
    try {
      const r = await fetch('/api/shift/me' + (intent ? '?intent=' + intent : ''), { cache: 'no-store' });
      if (!r.ok) return false;
      S.me = await r.json(); return true;
    } catch (e) { return false; }
  }

  // Keep the first screen in step with the live schedule while the panel is open:
  // re-check every 20s and whenever the tab comes back into focus.
  const sig = me => JSON.stringify(me && me.status ? [me.linked, me.enforce, me.status.eligible, me.status.clocked_in, me.status.reason, me.status.shift, me.status.next_shift, me.status.stale_clock_in] : me);
  async function refreshLive() {
    const ov = $('wc-ov');
    if (!ov || !ov.classList.contains('show') || S.step !== 1 || S.loading || !S.me || (!S.me.linked && !S.me.blocked_unlinked)) return;
    const before = sig(S.me);
    if (await loadMe() && sig(S.me) !== before && S.step === 1) { S.error = ''; render(); }
  }
  window.addEventListener('focus', refreshLive);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refreshLive(); });

  async function open() {
    build();
    S.step = 1; S.role = guessRole(); S.action = 'in'; S.error = ''; S.result = null; S.loading = true;
    $('wc-ov').classList.add('show');
    render();
    await Promise.all([loadMe(), loadDuties()]);
    S.loading = false;
    if (S.me && S.me.status && S.me.status.shift) { S.role = S.me.status.shift.type || S.role; S.room = S.me.status.shift.room || S.room; }
    render();
    clearInterval(S.live); S.live = setInterval(refreshLive, 20000);
    // Keep "Starts in…", "Late by…" and the progress bar ticking while it's open.
    clearInterval(S.tick); S.tick = setInterval(() => {
      const st = status();
      if (S.step === 1 && !S.loading && linked() && (st.eligible || st.clocked_in) && !document.hidden) render();
    }, 30000);
  }
  function close() { stopPoll(); clearInterval(S.live); clearInterval(S.tick); S.live = S.tick = null; const o = $('wc-ov'); if (o) o.classList.remove('show'); }

  window.novaWebClock = { open, close };
})();
