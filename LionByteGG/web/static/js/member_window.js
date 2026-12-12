/* ===========================================================
   NOVA MEMBER WINDOW: one member profile for the whole site.
   Server Members, Moderation, the top search bar, Dashboard,
   Logs and Guests all open this same window, so a person's
   Discord info, esports status, moderation record and all the
   staff actions live in one place.

   Self-contained: injects its own styles + DOM on first use.
   base.html sets window.NOVA_MEMBER_CFG (permissions) and loads
   this file. Pages call NovaMember.open(id, {list, hint}).
   Fires a "nova-member-changed" event on window after anything
   is changed, so a page can refresh its own lists.
   =========================================================== */
(function () {
    'use strict';

    var CFG = window.NOVA_MEMBER_CFG || { perms: {} };
    var P = CFG.perms || {};
    var S = { id: null, list: null, hint: null, data: null, filter: 'all', seq: 0, tpl: null, dlg: null, busy: false, err: null };
    var R = null;   // DOM refs

    /* ---------------- small helpers ---------------- */
    function E(v) {
        return v == null ? '' : String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }
    function toast(msg, type) { if (typeof window.showToast === 'function') window.showToast(msg, type || 'info'); }
    function fmtDate(iso, opts) {
        if (!iso) return 'Unknown';
        var d = new Date(iso);
        return isNaN(d) ? 'Unknown' : d.toLocaleDateString('en-US', opts || { month: 'short', day: 'numeric', year: 'numeric' });
    }
    function fmtDateTime(iso) {
        if (!iso) return 'Unknown time';
        var d = new Date(iso);
        return isNaN(d) ? 'Unknown time' : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }) + ', ' + d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
    }
    function ago(iso) {
        if (!iso) return '';
        var d = new Date(iso);
        if (isNaN(d)) return '';
        var days = Math.floor((Date.now() - d) / 86400000);
        if (days < 1) return 'today';
        if (days < 31) return days + ' day' + (days === 1 ? '' : 's') + ' ago';
        var mo = Math.floor(days / 30.44);
        if (mo < 12) return mo + ' month' + (mo === 1 ? '' : 's') + ' ago';
        var y = Math.floor(days / 365.25), rm = Math.floor((days - y * 365.25) / 30.44);
        return y + ' year' + (y === 1 ? '' : 's') + (rm ? ' ' + rm + ' mo' : '') + ' ago';
    }
    var ST_LABEL = { online: 'Online', idle: 'Idle', dnd: 'Do not disturb', offline: 'Offline' };
    var ST_COLOR = { online: '#23a55a', idle: '#f0b232', dnd: '#f23f43', offline: '#80848e' };
    var ROSTER_ST = { active: ['Active', '#22c55e'], bench: ['Benched', '#f59e0b'], tryout: ['Tryout', '#8b5cf6'], inactive: ['Inactive', '#6b7280'],
                      injured: ['Injured', '#f97316'], leave: ['On leave', '#06b6d4'], suspended: ['Suspended', '#ef4444'] };
    var TYPES = { varsity: 'Varsity', jv: 'JV', sub_varsity: 'Varsity Sub', sub_jv: 'JV Sub', coach: 'Coach' };
    function statusOf(m) { return m && ['online', 'idle', 'dnd'].indexOf(m.status) >= 0 ? m.status : 'offline'; }
    function roleColor(m) {
        var roles = (m && m.roles) || [];
        var top = roles.filter(function (r) { return r.name === m.top_role; })[0];
        if (top && top.color && top.color !== '#000000') return top.color;
        var any = roles.filter(function (r) { return r.color && r.color !== '#000000'; })[0];
        return any ? any.color : '#5865f2';
    }
    function nameOf(m) { return (m && (m.display_name || m.nick || m.name || m.username)) || 'Unknown user'; }
    function userOf(m) { return (m && (m.name || m.username)) || ''; }
    function cap(t) { t = String(t || ''); return t.charAt(0).toUpperCase() + t.slice(1); }
    /* a Discord ID has the account's creation time built in */
    function idDate(id) {
        try { if (!/^\d{15,21}$/.test(String(id))) return null; return new Date(Number((BigInt(id) >> 22n) + 1420070400000n)).toISOString(); } catch (e) { return null; }
    }
    function initial(n) { return (Array.from(String(n || '?').trim())[0] || '?').toUpperCase(); }
    function avatar(m, cls) {
        var st = statusOf(m), show = m && m.status;
        var src = m && (m.avatar || m.avatar_url);
        return '<div class="nmw-av ' + (cls || '') + '" style="--rc:' + E(roleColor(m || {})) + '">' +
            (src ? '<img src="' + E(src) + '" alt="" onerror="this.remove()">' : '') + '<span class="nmw-av-i">' + E(initial(nameOf(m))) + '</span>' +
            (show ? '<span class="nmw-dot ' + st + '" title="' + ST_LABEL[st] + '"></span>' : '') + '</div>';
    }

    /* record types */
    var RT = {
        violation: ['Violations', 'fa-exclamation-triangle', '#eab308'],
        automod: ['AutoMod', 'fa-robot', '#a78bfa'],
        timeout: ['Timeouts', 'fa-clock', '#f59e0b'],
        kick: ['Kicks', 'fa-user-minus', '#f97316'],
        ban: ['Bans', 'fa-ban', '#ef4444'],
        unban: ['Unbans', 'fa-undo', '#22c55e'],
        note: ['Notes', 'fa-sticky-note', '#60a5fa'],
        other: ['Other', 'fa-circle-info', '#9ca3af']
    };
    function rtype(t) {
        t = String(t || '').toLowerCase();
        if (t.indexOf('automod') >= 0) return 'automod';
        if (t.indexOf('warn') >= 0 || t.indexOf('violation') >= 0) return 'violation';
        if (t.indexOf('timeout') >= 0 || t.indexOf('mute') >= 0) return 'timeout';
        if (t.indexOf('unban') >= 0) return 'unban';
        if (t.indexOf('kick') >= 0) return 'kick';
        if (t.indexOf('ban') >= 0) return 'ban';
        if (t.indexOf('note') >= 0 || t === 'info') return 'note';
        return 'other';
    }

    /* ---------------- styles + DOM ---------------- */
    var CSS = `
    .nmw-ov{position:fixed;inset:0;z-index:9990;background:rgba(4,4,8,.72);backdrop-filter:blur(4px);display:flex;align-items:center;justify-content:center;padding:16px;opacity:0;visibility:hidden;transition:opacity .2s,visibility .2s}
    .nmw-ov.on{opacity:1;visibility:visible}
    .nmw-ov2{z-index:9995;background:rgba(4,4,8,.6)}
    .nmw-win{width:min(1040px,100%);max-height:94vh;display:flex;flex-direction:column;background:#0f0f14;border:1px solid rgba(255,255,255,.09);border-radius:16px;box-shadow:0 30px 80px rgba(0,0,0,.6);overflow:hidden;transform:translateY(8px) scale(.99);transition:transform .2s}
    .nmw-ov.on .nmw-win,.nmw-ov.on .nmw-card{transform:none}
    .nmw-head{display:flex;align-items:center;gap:10px;padding:12px 14px 12px 20px;border-bottom:1px solid rgba(255,255,255,.06);flex-shrink:0}
    .nmw-title{flex:1;min-width:0;color:#fff;font-weight:800;font-size:15px;display:flex;align-items:center;gap:9px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .nmw-title i{color:#8b93f8}
    .nmw-x{width:34px;height:34px;border-radius:9px;border:0;background:transparent;color:#a1a1aa;font-size:18px;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0}
    .nmw-x:hover{background:rgba(255,255,255,.08);color:#fff}
    .nmw-body{overflow-y:auto;flex:1;min-height:0}
    .nmw-load{padding:80px 20px;text-align:center;color:#8b8b97}
    .nmw-load i{font-size:24px;display:block;margin-bottom:10px;color:#8b93f8}
    .nmw-banner{height:108px;background:linear-gradient(120deg,color-mix(in srgb,var(--rc,#5865f2) 70%,#000),color-mix(in srgb,var(--rc,#5865f2) 22%,#0f0f14));background-size:cover;background-position:center}
    .nmw-hero-row{display:flex;align-items:flex-end;gap:18px;padding:0 22px;margin-top:-46px;flex-wrap:wrap}
    .nmw-av{position:relative;width:46px;height:46px;border-radius:50%;background:color-mix(in srgb,var(--rc,#5865f2) 30%,#1b1b22);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:17px;flex-shrink:0}
    .nmw-av img{position:absolute;inset:0;width:100%;height:100%;border-radius:50%;object-fit:cover;z-index:1}
    .nmw-dot{position:absolute;right:-1px;bottom:-1px;width:14px;height:14px;border-radius:50%;border:3px solid #0f0f14;background:#80848e;z-index:2}
    .nmw-dot.online{background:#23a55a}.nmw-dot.idle{background:#f0b232}.nmw-dot.dnd{background:#f23f43}
    .nmw-av.big{width:104px;height:104px;font-size:38px;border:6px solid #0f0f14;box-sizing:content-box}
    .nmw-av.big .nmw-dot{width:22px;height:22px;border-width:5px;right:4px;bottom:4px}
    .nmw-av.sm{width:38px;height:38px;font-size:15px}
    .nmw-av.sm .nmw-dot{width:12px;height:12px;border-width:2px}
    .nmw-id{flex:1;min-width:220px;padding-bottom:6px}
    .nmw-id h2{margin:0;font-size:25px;font-weight:800;color:#fff;letter-spacing:-.3px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;line-height:1.15}
    .nmw-id .u{color:#8b8b97;font-size:13.5px;margin-top:3px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
    .nmw-idchip{display:inline-flex;align-items:center;gap:5px;font-family:Consolas,monospace;font-size:11.5px;color:#a1a1aa;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08);border-radius:6px;padding:1px 7px;cursor:pointer}
    .nmw-idchip:hover{color:#fff;border-color:rgba(255,255,255,.2)}
    .nmw-acts{display:flex;gap:8px;padding-bottom:10px;flex-wrap:wrap}
    .nmw-tags{display:flex;gap:6px;flex-wrap:wrap;padding:12px 22px 0}
    .nmw-tag{display:inline-flex;align-items:center;gap:5px;max-width:100%;padding:2px 8px;border-radius:6px;font-size:11px;font-weight:700;background:color-mix(in srgb,var(--c,#8b8b97) 14%,transparent);color:color-mix(in srgb,var(--c,#8b8b97) 80%,#fff);border:1px solid color-mix(in srgb,var(--c,#8b8b97) 30%,transparent);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .nmw-btn{border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.04);color:#e5e5ea;padding:8px 14px;border-radius:9px;font-size:13px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:7px;font-family:inherit;text-decoration:none;line-height:1.2;transition:background .15s,border-color .15s,color .15s}
    .nmw-btn:hover{background:rgba(255,255,255,.08);color:#fff}
    .nmw-btn:disabled{opacity:.45;cursor:default}
    .nmw-btn.c{border-color:color-mix(in srgb,var(--c) 40%,transparent);color:color-mix(in srgb,var(--c) 40%,#fff);background:color-mix(in srgb,var(--c) 10%,transparent)}
    .nmw-btn.c:hover{background:color-mix(in srgb,var(--c) 22%,transparent);color:#fff}
    .nmw-btn.solid{background:var(--c,#5865f2);border-color:var(--c,#5865f2);color:#fff}
    .nmw-btn.solid:hover{filter:brightness(1.1);background:var(--c,#5865f2)}
    .nmw-btn.sm{padding:5px 10px;font-size:12px;border-radius:7px}
    .nmw-alert{display:flex;gap:12px;align-items:flex-start;margin:14px 22px 0;padding:12px 14px;border-radius:12px;border:1px solid color-mix(in srgb,var(--c) 45%,transparent);background:color-mix(in srgb,var(--c) 12%,transparent)}
    .nmw-alert>i{width:34px;height:34px;border-radius:10px;background:var(--c);color:#fff;display:flex;align-items:center;justify-content:center;flex-shrink:0}
    .nmw-alert .t{flex:1;min-width:0}
    .nmw-alert b{display:block;color:#fff;font-size:14px}
    .nmw-alert p{margin:2px 0 0;font-size:12.5px;color:color-mix(in srgb,var(--c) 35%,#fff);line-height:1.5}
    .nmw-why{margin-top:6px;padding:6px 10px;border-left:3px solid var(--c);background:rgba(0,0,0,.25);border-radius:0 7px 7px 0;color:#fff;font-size:12.5px;white-space:pre-wrap;overflow-wrap:anywhere}
    .nmw-alert .nmw-btn{align-self:center;flex-shrink:0}
    .nmw-tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;padding:16px 22px 0}
    .nmw-tile{padding:11px 13px;border-radius:11px;background:#121218;border:1px solid rgba(255,255,255,.07);min-width:0}
    .nmw-tile .k{font-size:10.5px;text-transform:uppercase;letter-spacing:.6px;color:#8b8b97;font-weight:700}
    .nmw-tile .v{color:#fff;font-weight:700;font-size:14.5px;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .nmw-tile .s{color:#6b6b76;font-size:11.5px;margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .nmw-tile.warn .v{color:#fca5a5}.nmw-tile.ok .v{color:#86efac}
    .nmw-cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;padding:16px 22px 0}
    .nmw-box{background:#121218;border:1px solid rgba(255,255,255,.07);border-radius:13px;overflow:hidden}
    .nmw-box+.nmw-box{margin-top:16px}
    .nmw-box-h{display:flex;align-items:center;gap:9px;padding:11px 14px;font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.6px;color:#c9c9d2;border-bottom:1px solid rgba(255,255,255,.07)}
    .nmw-box-h>i{color:var(--c,#8b93f8)}
    .nmw-box-h .r{margin-left:auto;text-transform:none;letter-spacing:0;font-weight:600;color:#8b8b97;font-size:11.5px;display:flex;align-items:center;gap:8px}
    .nmw-box-b{padding:12px 14px}
    .nmw-kv{display:flex;gap:10px;padding:6px 0;font-size:13px;border-bottom:1px dashed rgba(255,255,255,.07)}
    .nmw-kv:last-child{border-bottom:0}
    .nmw-kv span{color:#8b8b97;min-width:110px}
    .nmw-kv b{color:#e5e5ea;font-weight:600;min-width:0;overflow-wrap:anywhere}
    .nmw-row{display:flex;gap:6px;flex-wrap:wrap}
    .nmw-roles{display:flex;flex-wrap:wrap;gap:6px}
    .nmw-role{display:inline-flex;align-items:center;gap:6px;padding:4px 10px 4px 8px;border-radius:7px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08);color:#dcdce3;font-size:12px;font-weight:600}
    .nmw-role i{width:9px;height:9px;border-radius:50%;background:var(--c,#80848e)}
    .nmw-team{display:inline-flex;align-items:center;gap:6px;padding:3px 9px;border-radius:7px;font-size:12px;font-weight:700;color:#fff;background:color-mix(in srgb,var(--c) 18%,transparent);border:1px solid color-mix(in srgb,var(--c) 45%,transparent)}
    .nmw-team i{width:8px;height:8px;border-radius:3px;background:var(--c)}
    .nmw-empty{text-align:center;color:#6b6b76;padding:18px 8px;font-size:13px}
    .nmw-empty>i{display:block;font-size:22px;color:#23a55a;margin-bottom:6px}
    .nmw-rec{margin:16px 22px 22px}
    .nmw-counts{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;margin-bottom:12px}
    .nmw-count{border:1px solid rgba(255,255,255,.07);background:rgba(255,255,255,.02);border-radius:10px;padding:9px 10px;cursor:pointer;text-align:left;font-family:inherit;color:inherit;transition:border-color .15s,background .15s}
    .nmw-count:hover{border-color:color-mix(in srgb,var(--c) 45%,transparent)}
    .nmw-count b{display:flex;align-items:center;gap:7px;font-size:19px;font-weight:800;color:#fff;font-variant-numeric:tabular-nums}
    .nmw-count b i{font-size:12px;color:var(--c)}
    .nmw-count span{font-size:11px;color:#8b8b97;font-weight:700}
    .nmw-count.zero b{color:#4b4b55}.nmw-count.zero b i{color:#4b4b55}
    .nmw-count.on{border-color:var(--c);background:color-mix(in srgb,var(--c) 12%,transparent)}
    .nmw-hist{display:flex;flex-direction:column;gap:8px}
    .nmw-h{position:relative;display:flex;gap:11px;padding:11px 12px;border-radius:10px;background:rgba(255,255,255,.025);border:1px solid rgba(255,255,255,.06);border-left:3px solid var(--c)}
    .nmw-h>i{width:30px;height:30px;border-radius:8px;display:flex;align-items:center;justify-content:center;background:color-mix(in srgb,var(--c) 18%,transparent);color:var(--c);font-size:12px;flex-shrink:0}
    .nmw-h .t{min-width:0;flex:1}
    .nmw-h b{color:#fff;font-size:13px}
    .nmw-h p{margin:2px 0 5px;font-size:12.5px;color:#c4c4cc;white-space:pre-wrap;overflow-wrap:anywhere}
    .nmw-h small{color:#6b6b76;font-size:11px;display:flex;gap:12px;flex-wrap:wrap}
    .nmw-h .del{position:absolute;top:8px;right:8px;width:26px;height:26px;border-radius:7px;border:0;background:transparent;color:#6b6b76;cursor:pointer;opacity:0;transition:opacity .15s,background .15s,color .15s}
    .nmw-h:hover .del,.nmw-h .del:focus-visible{opacity:1}
    .nmw-h .del:hover{background:rgba(239,68,68,.15);color:#f87171}
    .nmw-nav{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:11px 20px;border-top:1px solid rgba(255,255,255,.07);background:#0c0c10;flex-shrink:0}
    .nmw-nav span{color:#6b6b76;font-size:12px}
    .nmw-nav:empty{display:none}
    /* dialogs */
    .nmw-card{width:min(560px,100%);max-height:94vh;display:flex;flex-direction:column;background:#111117;border:1px solid rgba(255,255,255,.09);border-radius:16px;box-shadow:0 30px 80px rgba(0,0,0,.65);overflow:hidden;transform:translateY(8px) scale(.99);transition:transform .2s}
    .nmw-card.wide{width:min(640px,100%)}
    .nmw-dh{position:relative;display:flex;align-items:center;gap:14px;padding:18px 18px 16px 20px;background:linear-gradient(135deg,color-mix(in srgb,var(--c) 26%,#111117),#111117 75%);border-bottom:1px solid rgba(255,255,255,.07);flex-shrink:0}
    .nmw-dh .ic{width:44px;height:44px;border-radius:12px;background:var(--c);color:#fff;display:flex;align-items:center;justify-content:center;font-size:18px;flex-shrink:0;box-shadow:0 6px 20px color-mix(in srgb,var(--c) 40%,transparent)}
    .nmw-dh .tx{flex:1;min-width:0}
    .nmw-dh h3{margin:0;color:#fff;font-size:17px;font-weight:800}
    .nmw-dh p{margin:2px 0 0;color:#a1a1aa;font-size:12.5px}
    .nmw-db{padding:18px 20px;overflow-y:auto;min-height:0}
    .nmw-df{display:flex;gap:10px;justify-content:flex-end;align-items:center;padding:14px 20px;border-top:1px solid rgba(255,255,255,.07);background:#0d0d12;flex-shrink:0}
    .nmw-df .hint{margin-right:auto;color:#6b6b76;font-size:11.5px}
    .nmw-df .hint kbd{font-family:inherit;font-size:10.5px;border:1px solid rgba(255,255,255,.14);border-radius:4px;padding:0 5px;color:#a1a1aa}
    .nmw-target{display:flex;align-items:center;gap:12px;padding:10px 12px;border-radius:12px;background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.07);margin-bottom:16px}
    .nmw-target .n{color:#fff;font-weight:700;font-size:14px}
    .nmw-target .s{color:#8b8b97;font-size:12px}
    .nmw-target .grow{flex:1;min-width:0}
    .nmw-lbl{display:flex;align-items:center;gap:8px;color:#d4d4dc;font-size:12.5px;font-weight:700;margin:0 0 7px}
    .nmw-lbl .opt{margin-left:auto;color:#6b6b76;font-weight:600;font-size:11px}
    .nmw-field{margin-bottom:16px}
    .nmw-in,.nmw-ta,.nmw-sel{width:100%;box-sizing:border-box;background:#0b0b0f;border:1px solid rgba(255,255,255,.12);border-radius:10px;color:#f4f4f5;font:inherit;font-size:13.5px;padding:10px 12px;outline:0;transition:border-color .15s,box-shadow .15s}
    .nmw-ta{resize:vertical;min-height:84px;line-height:1.5}
    .nmw-in:focus,.nmw-ta:focus,.nmw-sel:focus{border-color:color-mix(in srgb,var(--c,#5865f2) 70%,transparent);box-shadow:0 0 0 3px color-mix(in srgb,var(--c,#5865f2) 18%,transparent)}
    .nmw-sel{appearance:auto}
    .nmw-2{display:grid;grid-template-columns:1fr 1fr;gap:8px}
    .nmw-pills{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px}
    .nmw-pill{border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.03);color:#d4d4dc;border-radius:8px;padding:6px 12px;font-size:12.5px;font-weight:700;cursor:pointer;font-family:inherit}
    .nmw-pill.on{background:color-mix(in srgb,var(--c) 22%,transparent);border-color:var(--c);color:#fff}
    .nmw-note{display:flex;gap:10px;padding:11px 12px;border-radius:10px;background:color-mix(in srgb,var(--c) 9%,transparent);border:1px solid color-mix(in srgb,var(--c) 28%,transparent);color:#d4d4dc;font-size:12.5px;line-height:1.5}
    .nmw-note>i{color:var(--c);margin-top:2px}
    .nmw-opts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
    .nmw-opts.three{grid-template-columns:repeat(3,minmax(0,1fr))}
    .nmw-opt{position:relative;display:flex;gap:10px;align-items:center;padding:11px 12px;border-radius:11px;border:1px solid rgba(255,255,255,.1);background:rgba(255,255,255,.02);cursor:pointer;transition:border-color .15s,background .15s}
    .nmw-opt input{position:absolute;opacity:0;pointer-events:none}
    .nmw-opt .oi{width:32px;height:32px;border-radius:9px;display:flex;align-items:center;justify-content:center;background:color-mix(in srgb,var(--oc) 18%,transparent);color:var(--oc);flex-shrink:0}
    .nmw-opt b{display:block;color:#fff;font-size:13px}
    .nmw-opt small{color:#8b8b97;font-size:11.5px}
    .nmw-opt:hover{border-color:rgba(255,255,255,.22)}
    .nmw-opt:has(input:checked){border-color:var(--oc);background:color-mix(in srgb,var(--oc) 12%,transparent)}
    .nmw-count-chars{text-align:right;color:#6b6b76;font-size:11px;margin-top:5px}
    .nmw-count-chars.over{color:#f87171}
    .nmw-pv{margin-top:4px;border-radius:12px;background:#313338;padding:14px 16px;font-family:'gg sans','Noto Sans',Inter,system-ui,sans-serif}
    .nmw-pv-k{font-size:10.5px;text-transform:uppercase;letter-spacing:.7px;color:#6b6b76;font-weight:800;margin:0 0 7px;display:flex;align-items:center;gap:6px}
    .nmw-pv-msg{display:flex;gap:14px}
    .nmw-pv-bot{width:40px;height:40px;border-radius:50%;background:#5865f2 center/cover;flex-shrink:0}
    .nmw-pv-name{color:#f2f3f5;font-weight:600;font-size:15px;display:flex;align-items:center;gap:6px}
    .nmw-pv-name .app{background:#5865f2;color:#fff;font-size:10px;font-weight:700;border-radius:4px;padding:1px 5px;letter-spacing:.2px}
    .nmw-pv-name small{color:#949ba4;font-size:12px;font-weight:500}
    .nmw-pv-embed{margin-top:4px;display:flex;gap:14px;max-width:440px;background:#2b2d31;border-left:4px solid #5865f2;border-radius:4px;padding:10px 14px 12px 12px}
    .nmw-pv-embed .et{color:#f2f3f5;font-weight:700;font-size:14.5px;margin-bottom:5px}
    .nmw-pv-embed .ed{color:#dbdee1;font-size:14px;line-height:1.4;white-space:pre-wrap;overflow-wrap:anywhere;min-height:19px}
    .nmw-pv-embed .ed.ph{color:#6d6f78;font-style:italic}
    .nmw-pv-embed .ef{color:#949ba4;font-size:11.5px;margin-top:9px}
    .nmw-pv-embed .th{width:56px;height:56px;border-radius:4px;background:#1e1f22 center/contain no-repeat;flex-shrink:0}
    .nmw-done{text-align:center;padding:26px 10px 10px}
    .nmw-done .big{width:72px;height:72px;border-radius:50%;margin:0 auto 14px;display:flex;align-items:center;justify-content:center;font-size:30px;color:var(--c);background:color-mix(in srgb,var(--c) 15%,transparent)}
    .nmw-done h4{margin:0 0 6px;color:#fff;font-size:18px}
    .nmw-done p{margin:0 auto;color:#a1a1aa;font-size:13.5px;max-width:400px;line-height:1.55}
    .nmw-steps{margin:14px 0 0;padding:12px 14px 12px 32px;background:rgba(255,255,255,.03);border-radius:10px;color:#c4c4cc;font-size:13px;line-height:1.8;text-align:left}
    @media (max-width:900px){.nmw-cols{grid-template-columns:1fr}.nmw-tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.nmw-counts{grid-template-columns:repeat(3,minmax(0,1fr))}}
    @media (max-width:600px){
      .nmw-ov{padding:8px}
      .nmw-acts{width:100%}
      .nmw-nav .nmw-btn span,.nmw-nav .kh{display:none}
      .nmw-alert{flex-wrap:wrap}
      .nmw-opts,.nmw-opts.three,.nmw-2{grid-template-columns:1fr}
      .nmw-df .hint{display:none}
      .nmw-pv-embed .th{display:none}
      .nmw-h .del{opacity:1}
    }`;

    function ensure() {
        if (R) return R;
        var st = document.createElement('style');
        st.id = 'nmw-styles';
        st.textContent = CSS;
        document.head.appendChild(st);
        var wrap = document.createElement('div');
        wrap.innerHTML =
            '<div class="nmw-ov" id="nmw" aria-hidden="true">' +
            '  <div class="nmw-win" role="dialog" aria-modal="true" aria-labelledby="nmw-title">' +
            '    <div class="nmw-head"><div class="nmw-title" id="nmw-title"><i class="fas fa-user"></i><span>Member</span></div>' +
            '      <button class="nmw-x" data-a="close" title="Close (Esc)" aria-label="Close"><i class="fas fa-times"></i></button></div>' +
            '    <div class="nmw-body" id="nmw-body"></div>' +
            '    <div class="nmw-nav" id="nmw-nav"></div>' +
            '  </div>' +
            '</div>' +
            '<div class="nmw-ov nmw-ov2" id="nmw-dlg" aria-hidden="true"><div class="nmw-card" id="nmw-card" role="dialog" aria-modal="true"></div></div>';
        while (wrap.firstChild) document.body.appendChild(wrap.firstChild);
        R = {
            ov: document.getElementById('nmw'), body: document.getElementById('nmw-body'), nav: document.getElementById('nmw-nav'),
            title: document.getElementById('nmw-title'), dlg: document.getElementById('nmw-dlg'), card: document.getElementById('nmw-card')
        };
        R.ov.addEventListener('mousedown', function (e) { R.ov._down = e.target === R.ov; });
        R.ov.addEventListener('click', function (e) { if (e.target === R.ov && R.ov._down) close(); });
        R.dlg.addEventListener('mousedown', function (e) { R.dlg._down = e.target === R.dlg; });
        R.dlg.addEventListener('click', function (e) { if (e.target === R.dlg && R.dlg._down && !S.busy) dlgClose(); });
        R.ov.addEventListener('click', onClick);
        R.card.addEventListener('click', onClick);
        R.card.addEventListener('input', onInput);
        return R;
    }

    /* ---------------- data ---------------- */
    async function getJson(url, opts) {
        var r = await fetch(url, Object.assign({ headers: { 'Accept': 'application/json' } }, opts || {}));
        var d = null;
        try { d = await r.json(); } catch (e) { d = null; }
        return { ok: r.ok, status: r.status, d: d };
    }
    function postJson(url, body, method) {
        return getJson(url, { method: method || 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, body: body == null ? undefined : JSON.stringify(body) });
    }
    function normRegs(raw) {
        if (!raw) return [];
        var arr = Array.isArray(raw) ? raw : [raw];
        // the server sends {} when there is no sign-up: skip anything without real content
        return arr.filter(function (x) { return x && typeof x === 'object' && (x.status || x.data || x.timestamp || x.game); }).map(function (r) {
            if (r.data || !('game' in r)) {
                var d = r.data || {};
                return { game: d['Primary Game Title'] || '', player_type: d.player_type || '', status: r.status || 'Pending', timestamp: r.timestamp || null };
            }
            return r;
        });
    }
    async function load(id) {
        var enc = encodeURIComponent(id);
        if (P.members) {
            var a = await getJson('/api/members/' + enc);
            if (a.ok && a.d && a.d.member) {
                return { member: a.d.member, records: a.d.records || [], guest: a.d.guest_time || null, regs: normRegs(a.d.varsity_registration),
                         watch: a.d.watchlist || null, roster: a.d.roster || null, invite: a.d.varsity_invite || null };
            }
        }
        var b = await getJson('/api/user/' + enc + '/full-profile');
        if (!b.ok || !b.d || b.d.error) throw new Error((b.d && b.d.error) || ('Server said ' + b.status));
        var m = null;
        if (b.d.member) {
            m = Object.assign({}, b.d.member);
            m.name = m.username || m.name;
            m.avatar = m.avatar || m.avatar_url;
            var h = S.hint && String(S.hint.id) === String(id) ? S.hint : null;
            if (h) ['status', 'top_role', 'nick', 'banner_url'].forEach(function (k) { if (m[k] == null && h[k] != null) m[k] = h[k]; });
        }
        var watch = null;
        try { var w = await getJson('/api/watchlist/check/' + enc); if (w.ok && w.d) watch = w.d.watchlist_entry || null; } catch (e) { /* optional */ }
        return { member: m, records: b.d.records || [], guest: b.d.guest_time || null, regs: normRegs(b.d.varsity_registrations), watch: watch, roster: null };
    }
    function changed(what) {
        try { window.dispatchEvent(new CustomEvent('nova-member-changed', { detail: { id: S.id, what: what } })); } catch (e) { /* old browser */ }
    }
    /* who a dialog is about: the open profile, or what the page told us */
    function who(id, info) {
        var d = S.data && String(S.id) === String(id) ? S.data : null;
        var m = d && d.member ? d.member : null;
        info = info || {};
        if (!m && S.hint && String(S.hint.id) === String(id)) m = S.hint;
        return {
            id: String(id),
            name: (m && nameOf(m)) || info.name || info.displayName || 'User ' + id,
            user: (m && userOf(m)) || info.username || '',
            avatar: (m && (m.avatar || m.avatar_url)) || info.avatar || '',
            m: m || { id: id, display_name: info.name || info.displayName, name: info.username, avatar: info.avatar }
        };
    }

    /* ---------------- open / render ---------------- */
    function isOpen() { return !!(R && R.ov.classList.contains('on')); }
    function lockScroll(on) {
        if (on) document.body.classList.add('modal-open');
        else if (!document.querySelector('.modal-overlay.active')) document.body.classList.remove('modal-open');
    }

    async function open(id, opts) {
        if (id == null || id === '') return;
        opts = opts || {};
        ensure();
        if (opts.list) S.list = opts.list.map(String);
        else if (!opts.keepList) S.list = null;
        if (opts.hint) S.hint = Object.assign({ id: String(id) }, opts.hint);
        else if (!S.hint || String(S.hint.id) !== String(id)) S.hint = null;
        var same = String(S.id) === String(id);
        S.id = String(id);
        if (!same) { S.filter = 'all'; S.data = null; }
        S.err = null;
        var seq = ++S.seq;
        var nm = S.hint ? nameOf(S.hint) : (same && S.data && S.data.member ? nameOf(S.data.member) : '');
        setTitle(nm || 'Member profile');
        if (!same || !S.data) {
            R.body.innerHTML = '<div class="nmw-load"><i class="fas fa-circle-notch fa-spin"></i>Loading ' + E(nm || 'profile') + '…</div>';
            renderNav();
        }
        if (!isOpen()) {
            R.ov.classList.add('on');
            R.ov.setAttribute('aria-hidden', 'false');
            lockScroll(true);
            var gs = document.querySelector('.search-results-dropdown.active');
            if (gs) gs.classList.remove('active');
        }
        try {
            var data = await load(id);
            if (seq !== S.seq) return;
            S.data = data;
            render(!same);
        } catch (e) {
            if (seq !== S.seq) return;
            S.err = e.message || String(e);
            R.body.innerHTML = '<div class="nmw-load"><i class="fas fa-exclamation-circle" style="color:#f87171"></i>Couldn\'t load this profile.<div style="font-size:12px;margin:6px 0 14px">' + E(S.err) + '</div><button class="nmw-btn" data-a="retry"><i class="fas fa-redo"></i> Try again</button></div>';
        }
    }
    function refresh() { if (S.id && isOpen()) return open(S.id, { keepList: true }); }
    function close() {
        if (!R) return;
        if (S.dlg) dlgClose();
        R.ov.classList.remove('on');
        R.ov.setAttribute('aria-hidden', 'true');
        S.seq++;
        lockScroll(false);
        if (document.activeElement && R.ov.contains(document.activeElement)) document.activeElement.blur();
    }
    function step(dir) {
        if (!S.list) return;
        var i = S.list.indexOf(String(S.id));
        var next = S.list[i + dir];
        if (i >= 0 && next) open(next, { keepList: true });
    }
    function setTitle(t) { if (R) R.title.innerHTML = '<i class="fas fa-user"></i><span>' + E(t) + '</span>'; }
    function renderNav() {
        var i = S.list ? S.list.indexOf(String(S.id)) : -1;
        if (i < 0) { R.nav.innerHTML = ''; return; }
        R.nav.innerHTML =
            '<button class="nmw-btn" data-a="prev" ' + (i === 0 ? 'disabled' : '') + ' title="Previous (left arrow)"><i class="fas fa-arrow-left"></i> <span>Previous</span></button>' +
            '<span>' + (i + 1) + ' of ' + S.list.length + '<span class="kh"> · use ← → keys</span></span>' +
            '<button class="nmw-btn" data-a="next" ' + (i >= S.list.length - 1 ? 'disabled' : '') + ' title="Next (right arrow)"><span>Next</span> <i class="fas fa-arrow-right"></i></button>';
    }

    function alertBox(color, icon, title, text, why, btn) {
        return '<div class="nmw-alert" style="--c:' + color + '"><i class="fas ' + icon + '"></i><div class="t"><b>' + E(title) + '</b><p>' + E(text) + '</p>' +
            (why ? '<div class="nmw-why">' + E(why) + '</div>' : '') + '</div>' + (btn || '') + '</div>';
    }

    function render(scrollTop) {
        var d = S.data, m = d.member, id = S.id;
        var gone = !m;
        var hint = S.hint && String(S.hint.id) === id ? S.hint : {};
        var shown = m || { id: id, display_name: hint.display_name || hint.name, name: hint.username || hint.name, avatar: hint.avatar };
        var dn = m ? nameOf(m) : (hint.display_name || hint.username || hint.name || 'User ' + id);
        var rc = roleColor(shown);
        var roles = ((m && m.roles) || []).filter(function (r) { return r.name !== '@everyone'; });
        var roster = d.roster, watch = d.watch;
        var records = (d.records || []).map(function (r, i) { return Object.assign({ _i: i, _t: rtype(r.type) }, r); })
            .sort(function (a, b) { return new Date(b.timestamp || 0) - new Date(a.timestamp || 0); });
        var bot = !!(m && m.bot);
        var accountDays = m && m.created_at ? (Date.now() - new Date(m.created_at)) / 86400000 : 9999;
        var st = statusOf(m);
        var created = (m && m.created_at) || idDate(id);
        setTitle(dn);

        /* alerts */
        var alerts = '';
        if (gone) {
            alerts += alertBox('#64748b', 'fa-user-slash', 'Not in the server right now',
                'This person isn\'t in the Discord member list. They may have left, been kicked or been banned. Their moderation record is still kept here.', '');
        }
        if (roster && roster.status === 'suspended') {
            alerts += alertBox('#ef4444', 'fa-ban', 'Suspended from their team',
                (roster.full_name || dn) + ' is suspended in Team Manager' + (roster.status_since ? ' since ' + fmtDate(roster.status_since, { month: 'long', day: 'numeric', year: 'numeric' }) : '') + '. They shouldn\'t play in matches or practices.',
                roster.status_note);
        }
        if (roster && roster.arena_suspended) {
            alerts += alertBox('#f97316', 'fa-door-closed', 'Arena access suspended',
                'They can\'t sign in at the arena' + (roster.arena_suspended.since ? ' (since ' + fmtDate(roster.arena_suspended.since) + ')' : '') + '.', roster.arena_suspended.reason);
        }
        if (watch) {
            var lvl = watch.alert_level || 'normal';
            alerts += alertBox('#f59e0b', 'fa-eye', 'On the watchlist' + (lvl !== 'normal' ? ' (' + lvl + ' alert)' : ''),
                'Added by ' + (watch.added_by || 'staff') + ' on ' + fmtDate(watch.added_at) + '.', [watch.reason, watch.notes].filter(Boolean).join('\n'),
                P.watch ? '<button class="nmw-btn c sm" style="--c:#22c55e" data-a="unwatch"><i class="fas fa-eye-slash"></i> Stop watching</button>' : '');
        }
        if (d.guest && d.guest.expires_at) {
            var left = Math.ceil((new Date(d.guest.expires_at) - Date.now()) / 86400000);
            alerts += left > 0
                ? alertBox('#06b6d4', 'fa-user-clock', 'Guest pass', 'Expires in ' + left + ' day' + (left === 1 ? '' : 's') + ' (' + fmtDate(d.guest.expires_at, { month: 'long', day: 'numeric', year: 'numeric' }) + ').', '')
                : alertBox('#ef4444', 'fa-user-clock', 'Guest pass expired', 'It ran out on ' + fmtDate(d.guest.expires_at, { month: 'long', day: 'numeric', year: 'numeric' }) + '.', '');
        }
        if (m && !bot && accountDays < 30) {
            alerts += alertBox('#3b82f6', 'fa-seedling', 'New Discord account', 'This account was made ' + ago(m.created_at) + '.', '');
        }

        /* tags */
        var rst = roster ? (ROSTER_ST[roster.status] || [roster.status, '#9ca3af']) : null;
        var tags = [
            m && m.status ? '<span class="nmw-tag" style="--c:' + ST_COLOR[st] + '"><i class="fas fa-circle" style="font-size:7px"></i>' + ST_LABEL[st] + '</span>' : '',
            bot ? '<span class="nmw-tag" style="--c:#5865f2"><i class="fas fa-robot"></i>Bot</span>' : '',
            m && m.top_role && m.top_role !== '@everyone' ? '<span class="nmw-tag" style="--c:' + E(rc) + '">' + E(m.top_role) + '</span>' : '',
            roster ? '<span class="nmw-tag" style="--c:#d4af37"><i class="fas fa-trophy"></i>' + E(roster.player_type === 'coach' ? (roster.coach_title || 'Coach') : ((TYPES[roster.player_type] || 'Roster') + ' roster')) + '</span>' : '',
            roster && roster.is_captain ? '<span class="nmw-tag" style="--c:#fbbf24"><i class="fas fa-crown"></i>Captain</span>' : '',
            roster && roster.status !== 'active' ? '<span class="nmw-tag" style="--c:' + rst[1] + '">' + E(rst[0]) + '</span>' : '',
            watch ? '<span class="nmw-tag" style="--c:#f59e0b"><i class="fas fa-eye"></i>Watched</span>' : '',
            gone ? '<span class="nmw-tag" style="--c:#64748b"><i class="fas fa-user-slash"></i>Not in server</span>' : ''
        ].join('');

        /* hero actions */
        var acts = [
            P.dm && m && !bot ? '<button class="nmw-btn c" style="--c:#5865f2" data-a="dm"><i class="fas fa-paper-plane"></i> Message</button>' : '',
            P.notes ? '<button class="nmw-btn" data-a="note"><i class="fas fa-sticky-note"></i> Add note</button>' : '',
            '<button class="nmw-btn" data-a="copy" title="' + E(id) + '"><i class="fas fa-copy"></i> Copy ID</button>'
        ].join('');

        /* tiles */
        var last = records[0];
        var tiles =
            '<div class="nmw-tiles">' +
            '<div class="nmw-tile"><div class="k">Joined server</div><div class="v">' + E(m ? fmtDate(m.joined_at) : '—') + '</div><div class="s">' + E(m ? ago(m.joined_at) : 'Not in the server') + '</div></div>' +
            '<div class="nmw-tile ' + (m && !bot && accountDays < 30 ? 'warn' : '') + '"><div class="k">Account created</div><div class="v">' + E(created ? fmtDate(created) : '—') + '</div><div class="s">' + E(created ? ago(created) : '') + '</div></div>' +
            '<div class="nmw-tile"><div class="k">Roles</div><div class="v">' + (m ? roles.length : '—') + '</div><div class="s">' + (roles.length ? 'Top: ' + E((m && m.top_role && m.top_role !== '@everyone') ? m.top_role : roles[0].name) : 'No roles') + '</div></div>' +
            '<div class="nmw-tile ' + (records.length ? 'warn' : 'ok') + '"><div class="k">Moderation</div><div class="v">' + (records.length ? records.length + ' record' + (records.length === 1 ? '' : 's') : 'Clean') + '</div><div class="s">' +
            (last ? 'Last: ' + E(String(last.type || 'action').toLowerCase()) + ', ' + E(ago(last.timestamp)) : 'No warnings or bans') + '</div></div>' +
            '</div>';

        /* esports */
        var esp = '';
        if (roster) {
            esp += '<div class="nmw-kv"><span>Name</span><b>' + E(roster.full_name || '—') + '</b></div>' +
                '<div class="nmw-kv"><span>Team status</span><b><span class="nmw-tag" style="--c:' + rst[1] + '">' + E(rst[0]) + '</span></b></div>' +
                '<div class="nmw-kv"><span>Type</span><b>' + E(roster.player_type === 'coach' ? (roster.coach_title || 'Coach') : (TYPES[roster.player_type] || roster.player_type || '—')) + (roster.is_captain ? ' · Captain' : '') + '</b></div>' +
                '<div class="nmw-kv"><span>Teams</span><b>' + (roster.teams && roster.teams.length ? '<span class="nmw-row">' + roster.teams.map(function (t) { return '<span class="nmw-team" style="--c:' + E(t.color || '#10b981') + '"><i></i>' + E(t.name) + '</span>'; }).join('') + '</span>' : 'Not on a team') + '</b></div>' +
                '<div class="nmw-kv"><span>Game</span><b>' + E([roster.game, roster.ign ? '@' + roster.ign : '', roster.rank].filter(Boolean).join(' · ') || '—') + '</b></div>';
        } else if (P.rosters && m && !bot) {
            esp += '<div class="nmw-empty" style="padding:10px"><i class="fas fa-user-slash" style="color:#6b6b76"></i>Not on a Team Manager roster</div>';
        }
        var reg = d.regs && d.regs.length ? d.regs[d.regs.length - 1] : null;
        if (reg) {
            var rs = String(reg.status || 'Pending');
            esp += '<div class="nmw-kv"><span>Varsity sign-up</span><b>' + E(rs.charAt(0).toUpperCase() + rs.slice(1)) + (reg.game ? ' · ' + E(reg.game) : '') + (reg.timestamp ? ' · ' + E(fmtDate(reg.timestamp)) : '') + '</b></div>';
        }
        var inv = d.invite;
        if (inv && P.varsity) {
            var ist = { active: ['Waiting for them', '#d4af37'], submitted: ['Form sent', '#22c55e'], expired: ['Expired', '#6b6b76'],
                        replaced: ['Replaced', '#6b6b76'], cancelled: ['Cancelled', '#6b6b76'] }[inv.status] || [inv.status, '#6b6b76'];
            var idet = inv.status === 'submitted' ? 'on ' + fmtDate(inv.submitted_at)
                : inv.status === 'active' ? (inv.dm_status === 'failed' ? 'DM didn\'t reach them' : inv.open_count ? 'Opened ' + inv.open_count + '×' : 'Not opened yet') + ' · works until ' + fmtDate(inv.expires_at)
                : 'sent ' + fmtDate(inv.created_at);
            esp += '<div class="nmw-kv"><span>Website link</span><b><span class="nmw-tag" style="--c:' + ist[1] + '">' + E(ist[0]) + '</span> ' + E(TYPES[inv.player_type] || inv.team || '') +
                ' · ' + E(idet) + (inv.status === 'active' ? ' <button class="nmw-btn c" style="--c:#ef4444;padding:3px 9px;font-size:11.5px;margin-left:4px" data-a="vlink-cancel"><i class="fas fa-link-slash"></i> Cancel link</button>' : '') + '</b></div>';
        }
        var espBtns = [
            P.varsity && m && !bot ? '<button class="nmw-btn c" style="--c:#d4af37" data-a="varsity"><i class="fas fa-trophy"></i> Send varsity sign-up</button>' : '',
            roster && P.rosters ? '<a class="nmw-btn c" style="--c:#a78bfa" href="/rosters?player=' + encodeURIComponent(id) + '"><i class="fas fa-users"></i> Open in Team Manager</a>' : ''
        ].join('');

        /* moderate */
        var mod = !m || bot ? '' : [
            P.watch && !watch ? '<button class="nmw-btn c" style="--c:#f59e0b" data-a="watch"><i class="fas fa-eye"></i> Watch</button>' : '',
            P.warn ? '<button class="nmw-btn c" style="--c:#eab308" data-a="act" data-t="warn"><i class="fas fa-exclamation-triangle"></i> Violation</button>' : '',
            P.timeout ? '<button class="nmw-btn c" style="--c:#f59e0b" data-a="act" data-t="timeout"><i class="fas fa-clock"></i> Timeout</button>' : '',
            P.kick ? '<button class="nmw-btn c" style="--c:#f97316" data-a="act" data-t="kick"><i class="fas fa-user-minus"></i> Kick</button>' : '',
            P.ban ? '<button class="nmw-btn c" style="--c:#ef4444" data-a="act" data-t="ban"><i class="fas fa-ban"></i> Ban</button>' : ''
        ].join('');

        var left = (esp || espBtns ? '<div class="nmw-box"><div class="nmw-box-h" style="--c:#d4af37"><i class="fas fa-trophy"></i> Esports</div><div class="nmw-box-b">' + esp +
                    (espBtns ? '<div class="nmw-row" style="margin-top:' + (esp ? '10px' : '0') + '">' + espBtns + '</div>' : '') + '</div></div>' : '') +
            '<div class="nmw-box"><div class="nmw-box-h" style="--c:#8b93f8"><i class="fas fa-tags"></i> Roles <span class="r">' + roles.length + '</span></div><div class="nmw-box-b">' +
            (roles.length ? '<div class="nmw-roles">' + roles.map(function (r) { return '<span class="nmw-role" style="--c:' + E(r.color && r.color !== '#000000' ? r.color : '#80848e') + '"><i></i>' + E(r.name) + '</span>'; }).join('') + '</div>'
                : '<div class="nmw-empty" style="padding:8px">' + (m ? 'No roles' : 'Not in the server') + '</div>') + '</div></div>';
        var right = mod ? '<div class="nmw-box"><div class="nmw-box-h" style="--c:#ef4444"><i class="fas fa-gavel"></i> Moderate</div><div class="nmw-box-b"><div class="nmw-row">' + mod + '</div></div></div>' : '';
        if (!right) right = '<div class="nmw-box"><div class="nmw-box-h" style="--c:#22c55e"><i class="fas fa-info-circle"></i> About</div><div class="nmw-box-b">' +
            '<div class="nmw-kv"><span>Discord ID</span><b style="font-family:Consolas,monospace">' + E(id) + '</b></div>' +
            (m ? '<div class="nmw-kv"><span>Username</span><b>@' + E(userOf(m)) + '</b></div>' : '') + '</div></div>';
        else right += '<div class="nmw-box"><div class="nmw-box-h" style="--c:#22c55e"><i class="fas fa-info-circle"></i> About</div><div class="nmw-box-b">' +
            '<div class="nmw-kv"><span>Discord ID</span><b style="font-family:Consolas,monospace">' + E(id) + '</b></div>' +
            (m ? '<div class="nmw-kv"><span>Username</span><b>@' + E(userOf(m)) + '</b></div>' : '') +
            (m && m.nick && m.nick !== dn ? '<div class="nmw-kv"><span>Nickname</span><b>' + E(m.nick) + '</b></div>' : '') + '</div></div>';

        R.body.innerHTML =
            '<div style="--rc:' + E(rc) + '">' +
            '<div class="nmw-banner" ' + (m && m.banner_url ? 'style="background-image:url(\'' + E(m.banner_url) + '\')"' : '') + '></div>' +
            '<div class="nmw-hero-row">' + avatar(shown, 'big') +
            '<div class="nmw-id"><h2>' + E(dn) + '</h2><div class="u">' + (userOf(shown) ? '@' + E(userOf(shown)) : '') +
            '<span class="nmw-idchip" data-a="copy" title="Copy Discord ID"><i class="fas fa-fingerprint"></i>' + E(id) + '</span></div></div>' +
            '<div class="nmw-acts">' + acts + '</div></div>' +
            '<div class="nmw-tags">' + tags + '</div></div>' +
            alerts + tiles +
            '<div class="nmw-cols"><div>' + left + '</div><div>' + right + '</div></div>' +
            '<div class="nmw-rec" id="nmw-rec">' + recordHtml(records) + '</div>';
        renderNav();
        if (scrollTop) R.body.scrollTop = 0;
    }

    function recordHtml(records) {
        var counts = {};
        records.forEach(function (r) { counts[r._t] = (counts[r._t] || 0) + 1; });
        var keys = ['violation', 'automod', 'timeout', 'kick', 'ban'];
        if (counts.note) keys.push('note');
        else if (counts.unban) keys.push('unban');
        else if (counts.other) keys.push('other');
        else keys.push('note');
        var f = S.filter;
        var list = f === 'all' ? records : records.filter(function (r) { return r._t === f; });
        var cards = keys.map(function (k) {
            var t = RT[k], n = counts[k] || 0;
            return '<button class="nmw-count ' + (n ? '' : 'zero') + (f === k ? ' on' : '') + '" style="--c:' + t[2] + '" data-a="filter" data-f="' + k + '" title="Show only ' + t[0].toLowerCase() + '">' +
                '<b><i class="fas ' + t[1] + '"></i>' + n + '</b><span>' + t[0] + '</span></button>';
        }).join('');
        var items = list.length ? '<div class="nmw-hist">' + list.map(function (r) {
            var t = RT[r._t];
            var src = r.source === 'website' ? 'Dashboard' : r.source === 'discord' ? 'Discord' : r.source ? String(r.source) : '';
            var autoMod = r.moderator_id === 'auto_mod' || r._t === 'automod';
            return '<div class="nmw-h" style="--c:' + t[2] + '"><i class="fas ' + t[1] + '"></i><div class="t">' +
                '<b>' + E(cap(r.type) || 'Action') + '</b><p>' + E(r.reason || 'No reason given') + '</p>' +
                '<small><span><i class="far fa-clock"></i> ' + E(fmtDateTime(r.timestamp)) + '</span>' +
                (r.moderator ? '<span><i class="fas ' + (autoMod ? 'fa-robot' : 'fa-user-shield') + '"></i> ' + E(r.moderator) + '</span>' : '') +
                (src ? '<span><i class="fas fa-link"></i> ' + E(src) + '</span>' : '') + '</small></div>' +
                (P.records ? '<button class="del" data-a="delrec" data-i="' + r._i + '" title="Remove this record"><i class="fas fa-trash-alt"></i></button>' : '') + '</div>';
        }).join('') + '</div>'
            : (records.length ? '<div class="nmw-empty">Nothing of this type. <a href="#" data-a="filter" data-f="all" style="color:#8b93f8">Show everything</a></div>'
                : '<div class="nmw-empty"><i class="fas fa-check-circle"></i>Clean record. No warnings, timeouts, kicks or bans.</div>');
        return '<div class="nmw-box"><div class="nmw-box-h" style="--c:#f59e0b"><i class="fas fa-shield-alt"></i> Moderation record<span class="r">' +
            (f !== 'all' ? '<a href="#" data-a="filter" data-f="all" style="color:#8b93f8">Show all ' + records.length + '</a>' : records.length + ' total') +
            (P.records && records.length ? '<button class="nmw-btn c sm" style="--c:#ef4444" data-a="clearrec"><i class="fas fa-trash"></i> Clear all</button>' : '') +
            '</span></div><div class="nmw-box-b"><div class="nmw-counts">' + cards + '</div>' + items + '</div></div>';
    }
    function rerenderRecords() {
        var box = document.getElementById('nmw-rec');
        if (!box || !S.data) return;
        var records = (S.data.records || []).map(function (r, i) { return Object.assign({ _i: i, _t: rtype(r.type) }, r); })
            .sort(function (a, b) { return new Date(b.timestamp || 0) - new Date(a.timestamp || 0); });
        box.innerHTML = recordHtml(records);
    }

    /* ---------------- clicks ---------------- */
    function onClick(e) {
        var b = e.target.closest('[data-a]');
        if (!b || b.disabled) return;
        var a = b.getAttribute('data-a');
        if (b.tagName === 'A' && b.getAttribute('href') === '#') e.preventDefault();
        switch (a) {
            case 'close': close(); break;
            case 'retry': open(S.id, { keepList: true }); break;
            case 'prev': step(-1); break;
            case 'next': step(1); break;
            case 'copy': copy(S.id); break;
            case 'dm': dm(S.id); break;
            case 'note': note(S.id); break;
            case 'watch': watch(S.id); break;
            case 'unwatch': unwatch(S.id); break;
            case 'varsity': varsity(S.id); break;
            case 'vlink-cancel': cancelLink(S.id); break;
            case 'vlink-copy': copyLink(b); break;
            case 'act': action(S.id, b.getAttribute('data-t')); break;
            case 'filter': S.filter = S.filter === b.getAttribute('data-f') ? 'all' : b.getAttribute('data-f'); rerenderRecords(); break;
            case 'delrec': delRecord(S.id, +b.getAttribute('data-i')); break;
            case 'clearrec': clearRecords(S.id); break;
            case 'dlg-close': if (!S.busy) dlgClose(); break;
            case 'dur': pickDuration(+b.getAttribute('data-m'), b); break;
            case 'submit': if (S.onSubmit) S.onSubmit(); break;
            case 'again': if (S.onAgain) S.onAgain(); break;
        }
    }
    function onInput(e) { if (S.onInput) S.onInput(e); }

    function copy(text) {
        var done = function () { toast('Discord ID copied', 'success'); };
        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(String(text)).then(done, function () { legacyCopy(text) ? done() : toast('Couldn\'t copy the ID', 'error'); });
        } else if (legacyCopy(text)) done();
        else toast('Couldn\'t copy the ID', 'error');
    }
    function legacyCopy(text) {
        var ta = document.createElement('textarea');
        ta.value = String(text); ta.style.position = 'fixed'; ta.style.left = '-9999px';
        document.body.appendChild(ta); ta.select();
        var ok = false;
        try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
        ta.remove();
        return ok;
    }

    /* ---------------- dialogs ---------------- */
    function dlgOpen(kind, color, html, wide) {
        ensure();
        S.dlg = kind; S.busy = false; S.onSubmit = null; S.onInput = null; S.onAgain = null;
        R.card.className = 'nmw-card' + (wide ? ' wide' : '');
        R.card.style.setProperty('--c', color);
        R.card.innerHTML = html;
        R.dlg.classList.add('on');
        R.dlg.setAttribute('aria-hidden', 'false');
        lockScroll(true);
        setTimeout(function () { var f = R.card.querySelector('[autofocus]'); if (f) f.focus(); }, 60);
    }
    function dlgClose() {
        if (!R) return;
        R.dlg.classList.remove('on');
        R.dlg.setAttribute('aria-hidden', 'true');
        if (document.activeElement && R.dlg.contains(document.activeElement)) document.activeElement.blur();
        S.dlg = null; S.busy = false;
        if (S.onCancel) { var c = S.onCancel; S.onCancel = null; c(); }
        if (!isOpen()) lockScroll(false);
    }
    function head(icon, title, sub) {
        return '<div class="nmw-dh"><div class="ic"><i class="fas ' + icon + '"></i></div><div class="tx"><h3>' + E(title) + '</h3>' + (sub ? '<p>' + E(sub) + '</p>' : '') + '</div>' +
            '<button class="nmw-x" data-a="dlg-close" aria-label="Close"><i class="fas fa-times"></i></button></div>';
    }
    function target(w, extra) {
        return '<div class="nmw-target">' + avatar(w.m, 'sm') + '<div class="grow"><div class="n">' + E(w.name) + '</div><div class="s">' + (w.user ? '@' + E(w.user) + ' · ' : '') + E(w.id) + '</div></div>' + (extra || '') + '</div>';
    }
    function foot(okLabel, okIcon, hint) {
        return '<div class="nmw-df">' + (hint ? '<span class="hint">' + hint + '</span>' : '') +
            '<button class="nmw-btn" data-a="dlg-close">Cancel</button>' +
            '<button class="nmw-btn solid" data-a="submit" data-primary id="nmw-ok"><i class="fas ' + okIcon + '"></i> ' + E(okLabel) + '</button></div>';
    }
    function busy(on, label) {
        S.busy = on;
        var ok = document.getElementById('nmw-ok');
        if (!ok) return;
        if (on) { ok._html = ok._html || ok.innerHTML; ok.disabled = true; ok.innerHTML = '<i class="fas fa-circle-notch fa-spin"></i> ' + E(label || 'Working…'); }
        else { ok.disabled = false; if (ok._html) ok.innerHTML = ok._html; }
    }
    function afterChange(what, delay) {
        changed(what);
        if (isOpen() && S.id) setTimeout(function () { if (isOpen()) refresh(); }, delay || 0);
    }

    /* confirm (replaces the browser's ugly confirm box) */
    function ask(opts) {
        return new Promise(function (resolve) {
            dlgOpen('confirm', opts.color || '#ef4444',
                head(opts.icon || 'fa-question', opts.title, opts.sub) +
                '<div class="nmw-db"><div style="color:#d4d4dc;font-size:14px;line-height:1.55">' + opts.text + '</div></div>' +
                '<div class="nmw-df"><button class="nmw-btn" data-a="dlg-close">Cancel</button><button class="nmw-btn solid" data-a="submit" data-primary id="nmw-ok" autofocus><i class="fas ' + (opts.okIcon || 'fa-check') + '"></i> ' + E(opts.ok || 'OK') + '</button></div>');
            S.onCancel = function () { resolve(false); };
            S.onSubmit = function () { S.onCancel = null; dlgClose(); resolve(true); };
        });
    }

    /* --- send message --- */
    var LIMIT = 4000;
    var BOT_AVATAR = '/static/images/LionByteGGLogo.png';
    var EMBED_THUMB = 'https://cdn.discordapp.com/attachments/1173057958052630639/1175193751114293248/PNW-eSports-Logo-1.png';
    function dm(id, info) {
        if (!P.dm) return toast('You don\'t have permission to send messages', 'error');
        var w = who(id, info);
        var first = String(w.name).split(/\s+/)[0];
        var now = new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
        dlgOpen('dm', '#5865f2',
            head('fa-paper-plane', 'Send a message', 'LionByteGG delivers it to their Discord DMs') +
            '<div class="nmw-db">' + target(w, '<span class="nmw-tag" style="--c:#5865f2"><i class="fab fa-discord"></i>Direct message</span>') +
            '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-pen"></i> Your message</div>' +
            '<textarea class="nmw-ta" id="nmw-dm-text" rows="5" maxlength="' + (LIMIT + 500) + '" placeholder="Hi ' + E(first) + ', …" autofocus></textarea>' +
            '<div class="nmw-count-chars" id="nmw-dm-count">0 / ' + LIMIT + '</div></div>' +
            '<div class="nmw-pv"><div class="nmw-pv-k"><i class="fas fa-eye"></i> What they will see</div>' +
            '<div class="nmw-pv-msg"><div class="nmw-pv-bot" style="background-image:url(\'' + BOT_AVATAR + '\')"></div><div style="min-width:0;flex:1">' +
            '<div class="nmw-pv-name">LionByteGG <span class="app">APP</span> <small>Today at ' + E(now) + '</small></div>' +
            '<div class="nmw-pv-embed"><div style="min-width:0;flex:1"><div class="et">📬 Message from Staff</div><div class="ed ph" id="nmw-dm-pv">Your message will show here.</div>' +
            '<div class="ef">PNW eSports | From: ' + E(CFG.me || 'Staff') + ' • Today at ' + E(now) + '</div></div>' +
            '<div class="th" style="background-image:url(\'' + EMBED_THUMB + '\')"></div></div></div></div></div>' +
            '</div>' + foot('Send message', 'fa-paper-plane', '<kbd>Ctrl</kbd> + <kbd>Enter</kbd> to send'), true);
        var ok = document.getElementById('nmw-ok');
        ok.disabled = true;
        S.onInput = function () {
            var v = document.getElementById('nmw-dm-text').value;
            var n = v.length, pv = document.getElementById('nmw-dm-pv'), c = document.getElementById('nmw-dm-count');
            c.textContent = n + ' / ' + LIMIT;
            c.classList.toggle('over', n > LIMIT);
            pv.textContent = v.trim() ? v : 'Your message will show here.';
            pv.classList.toggle('ph', !v.trim());
            ok.disabled = !v.trim() || n > LIMIT || S.busy;
        };
        S.onSubmit = async function () {
            var text = document.getElementById('nmw-dm-text').value;
            if (!text.trim() || text.length > LIMIT || S.busy) return;
            busy(true, 'Sending…');
            try {
                var r = await postJson('/api/send-dm', { user_id: w.id, message: text });
                if (r.d && r.d.success) {
                    changed('dm');
                    R.card.innerHTML = head('fa-paper-plane', 'Send a message', 'LionByteGG delivers it to their Discord DMs') +
                        '<div class="nmw-db"><div class="nmw-done" style="--c:#22c55e"><div class="big"><i class="fas fa-check"></i></div>' +
                        '<h4>Message on its way to ' + E(w.name) + '</h4>' +
                        '<p>LionByteGG will send it in the next few seconds. You\'ll get a bell notification when it\'s delivered. If their DMs are closed, the bell will tell you that too.</p></div></div>' +
                        '<div class="nmw-df"><button class="nmw-btn" data-a="again"><i class="fas fa-plus"></i> Send another</button><button class="nmw-btn solid" style="--c:#22c55e" data-a="dlg-close" data-primary autofocus>Done</button></div>';
                    S.busy = false;
                    S.onAgain = function () { dm(w.id, { name: w.name, username: w.user, avatar: w.avatar }); };
                    S.onSubmit = null;
                } else {
                    busy(false);
                    toast((r.d && r.d.message) || 'Couldn\'t send the message', 'error');
                }
            } catch (e) { busy(false); toast('Couldn\'t send the message: ' + e.message, 'error'); }
        };
    }

    /* --- violation / timeout / kick / ban --- */
    var ACT = {
        warn: { c: '#eab308', i: 'fa-exclamation-triangle', t: 'Issue a violation', s: 'Adds an official violation to their record', ok: 'Issue violation',
                n: 'They get a DM with the reason, and it goes on their record.' },
        timeout: { c: '#f59e0b', i: 'fa-clock', t: 'Timeout', s: 'Temporarily stops them talking in the server', ok: 'Apply timeout',
                   n: 'They can\'t send messages, react or join voice until the timeout ends.' },
        kick: { c: '#f97316', i: 'fa-user-minus', t: 'Kick from the server', s: 'Removes them from the server', ok: 'Kick',
                n: 'They are removed from the server but can rejoin with an invite link.' },
        ban: { c: '#ef4444', i: 'fa-ban', t: 'Ban from the server', s: 'Removes them and blocks them from coming back', ok: 'Ban',
               n: 'They are removed and can\'t rejoin unless someone unbans them. This is serious, so double-check the person and the reason.' }
    };
    var DUR = [[5, '5 min'], [10, '10 min'], [30, '30 min'], [60, '1 hour'], [360, '6 hours'], [1440, '1 day'], [10080, '1 week']];
    function pickDuration(min, btn) {
        var inp = document.getElementById('nmw-dur');
        if (inp) inp.value = min;
        R.card.querySelectorAll('[data-a="dur"]').forEach(function (b) { b.classList.toggle('on', b === btn); });
    }
    async function loadTemplates() {
        if (S.tpl) return S.tpl;
        try { var r = await getJson('/api/moderation/templates'); S.tpl = (r.d && r.d.templates) || []; } catch (e) { S.tpl = []; }
        return S.tpl;
    }
    function action(id, type, info) {
        var cfg = ACT[type];
        if (!cfg) return;
        if (!P[type]) return toast('You don\'t have permission to do that', 'error');
        var w = who(id, info);
        dlgOpen('act', cfg.c,
            head(cfg.i, cfg.t, cfg.s) +
            '<div class="nmw-db">' + target(w) +
            (type === 'timeout' ? '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-hourglass-half"></i> How long</div><div class="nmw-pills">' +
                DUR.map(function (d) { return '<button class="nmw-pill ' + (d[0] === 10 ? 'on' : '') + '" data-a="dur" data-m="' + d[0] + '">' + d[1] + '</button>'; }).join('') +
                '</div><div style="display:flex;align-items:center;gap:8px"><input type="number" class="nmw-in" id="nmw-dur" min="1" max="40320" value="10" style="width:120px"><span style="color:#8b8b97;font-size:12.5px">minutes (up to 28 days)</span></div></div>' : '') +
            '<div class="nmw-field" id="nmw-tpl-wrap" style="display:none"><div class="nmw-lbl"><i class="fas fa-clipboard-list"></i> Reason template <span class="opt">Optional</span></div>' +
            '<div class="nmw-2"><select class="nmw-sel" id="nmw-tpl-cat"><option value="">All categories</option></select><select class="nmw-sel" id="nmw-tpl"><option value="">Pick a template…</option></select></div></div>' +
            '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-comment-alt"></i> Reason <span class="opt">They will see this</span></div>' +
            '<textarea class="nmw-ta" id="nmw-reason" rows="3" placeholder="What happened?" autofocus></textarea></div>' +
            '<div class="nmw-note"><i class="fas fa-info-circle"></i><div>' + E(cfg.n) + '</div></div>' +
            '</div>' + foot(cfg.ok, cfg.i, '<kbd>Ctrl</kbd> + <kbd>Enter</kbd> to confirm'));
        loadTemplates().then(function (tpl) {
            if (S.dlg !== 'act' || !tpl.length) return;
            var cat = document.getElementById('nmw-tpl-cat'), sel = document.getElementById('nmw-tpl');
            if (!cat || !sel) return;
            document.getElementById('nmw-tpl-wrap').style.display = '';
            var cats = Array.from(new Set(tpl.map(function (t) { return t.category; }).filter(Boolean))).sort();
            cat.innerHTML = '<option value="">All categories</option>' + cats.map(function (c) { return '<option value="' + E(c) + '">' + E(c) + '</option>'; }).join('');
            var fill = function () {
                var c = cat.value;
                var list = tpl.filter(function (t) { return !c || t.category === c; }).slice().sort(function (a, b) {
                    var am = a.suggested_action === type, bm = b.suggested_action === type;
                    return am === bm ? String(a.name).localeCompare(String(b.name)) : (am ? -1 : 1);
                });
                sel.innerHTML = '<option value="">Pick a template…</option>' + list.map(function (t) { return '<option value="' + E(t.id) + '">' + E(t.name) + (t.suggested_action === type ? ' ✓' : '') + '</option>'; }).join('');
            };
            fill();
            cat.addEventListener('change', fill);
            sel.addEventListener('change', function () {
                var t = tpl.filter(function (x) { return String(x.id) === sel.value; })[0];
                if (t) document.getElementById('nmw-reason').value = t.reason || '';
            });
        });
        S.onSubmit = async function () {
            if (S.busy) return;
            var reason = document.getElementById('nmw-reason').value.trim() || 'No reason provided';
            var dur = null;
            if (type === 'timeout') {
                dur = parseInt(document.getElementById('nmw-dur').value, 10);
                if (!(dur >= 1 && dur <= 40320)) return toast('Pick a timeout between 1 minute and 28 days', 'warning');
            }
            busy(true, 'Working…');
            try {
                var r = await postJson('/api/members/' + encodeURIComponent(w.id) + '/action', { action: type, reason: reason, duration: dur });
                if (r.d && r.d.success) {
                    toast(r.d.message || 'Done', 'success');
                    dlgClose();
                    afterChange(type, 900);
                } else { busy(false); toast((r.d && (r.d.message || r.d.error)) || 'That didn\'t work', 'error'); }
            } catch (e) { busy(false); toast('That didn\'t work: ' + e.message, 'error'); }
        };
    }

    /* --- watchlist --- */
    function watch(id, info) {
        if (!P.watch) return toast('You don\'t have permission to use the watchlist', 'error');
        var w = who(id, info);
        var lv = function (v, label, desc, c, ic, on) {
            return '<label class="nmw-opt" style="--oc:' + c + '"><input type="radio" name="nmw-lvl" value="' + v + '"' + (on ? ' checked' : '') + '><span class="oi"><i class="fas ' + ic + '"></i></span><span><b>' + label + '</b><small>' + desc + '</small></span></label>';
        };
        dlgOpen('watch', '#f59e0b',
            head('fa-eye', 'Add to watchlist', 'Keep an eye on them without taking action') +
            '<div class="nmw-db">' + target(w) +
            '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-bell"></i> Alert level</div><div class="nmw-opts three">' +
            lv('low', 'Low', 'Quiet tracking', '#22c55e', 'fa-feather') + lv('normal', 'Normal', 'Standard alerts', '#f59e0b', 'fa-bell', true) + lv('high', 'High', 'Alert right away', '#ef4444', 'fa-bolt') +
            '</div></div>' +
            '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-comment-alt"></i> Why are we watching them? <span class="opt">Required</span></div><textarea class="nmw-ta" id="nmw-w-reason" rows="2" autofocus></textarea></div>' +
            '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-sticky-note"></i> Notes <span class="opt">Optional</span></div><textarea class="nmw-ta" id="nmw-w-notes" rows="2"></textarea></div>' +
            '<div class="nmw-note"><i class="fas fa-info-circle"></i><div>You\'ll get alerts when they join, chat or hop in voice, depending on the alert level.</div></div>' +
            '</div>' + foot('Add to watchlist', 'fa-eye'));
        S.onSubmit = async function () {
            if (S.busy) return;
            var reason = document.getElementById('nmw-w-reason').value.trim();
            if (!reason) { document.getElementById('nmw-w-reason').focus(); return toast('Write a short reason first', 'warning'); }
            var lvl = (R.card.querySelector('input[name="nmw-lvl"]:checked') || {}).value || 'normal';
            busy(true, 'Adding…');
            try {
                var r = await postJson('/api/watchlist', { user_id: w.id, reason: reason, notes: document.getElementById('nmw-w-notes').value.trim(), alert_level: lvl });
                if (r.d && r.d.success) { toast('Added to the watchlist', 'success'); dlgClose(); afterChange('watch'); }
                else { busy(false); toast((r.d && (r.d.error || r.d.message)) || 'Couldn\'t add them', 'error'); }
            } catch (e) { busy(false); toast('Couldn\'t add them: ' + e.message, 'error'); }
        };
    }
    async function unwatch(id, info) {
        if (!P.watch) return;
        var w = who(id, info);
        var ok = await ask({ title: 'Stop watching?', icon: 'fa-eye-slash', color: '#22c55e', ok: 'Stop watching', okIcon: 'fa-eye-slash',
                             text: 'Take <b>' + E(w.name) + '</b> off the watchlist? You won\'t get alerts about them any more.' });
        if (!ok) return;
        try {
            var r = await postJson('/api/watchlist/' + encodeURIComponent(w.id), null, 'DELETE');
            if (r.d && r.d.success) { toast('Removed from the watchlist', 'success'); afterChange('unwatch'); }
            else toast((r.d && (r.d.error || r.d.message)) || 'Couldn\'t remove them', 'error');
        } catch (e) { toast('Couldn\'t remove them: ' + e.message, 'error'); }
    }

    /* --- notes --- */
    function note(id, info) {
        if (!P.notes) return;
        var w = who(id, info);
        dlgOpen('note', '#60a5fa',
            head('fa-sticky-note', 'Add a note', 'Only staff can see notes. They aren\'t sent to the person.') +
            '<div class="nmw-db">' + target(w) +
            '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-tag"></i> Type</div><div class="nmw-opts three">' +
            '<label class="nmw-opt" style="--oc:#60a5fa"><input type="radio" name="nmw-nt" value="Note" checked><span class="oi"><i class="fas fa-sticky-note"></i></span><span><b>Note</b><small>General note</small></span></label>' +
            '<label class="nmw-opt" style="--oc:#a78bfa"><input type="radio" name="nmw-nt" value="Info"><span class="oi"><i class="fas fa-info"></i></span><span><b>Info</b><small>Good to know</small></span></label>' +
            '<label class="nmw-opt" style="--oc:#eab308"><input type="radio" name="nmw-nt" value="Violation"><span class="oi"><i class="fas fa-exclamation-triangle"></i></span><span><b>Violation</b><small>Record only, no DM</small></span></label>' +
            '</div></div>' +
            '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-pen"></i> Note</div><textarea class="nmw-ta" id="nmw-note" rows="4" autofocus></textarea></div>' +
            '</div>' + foot('Save note', 'fa-check', '<kbd>Ctrl</kbd> + <kbd>Enter</kbd> to save'));
        S.onSubmit = async function () {
            if (S.busy) return;
            var text = document.getElementById('nmw-note').value.trim();
            if (!text) { document.getElementById('nmw-note').focus(); return toast('Write the note first', 'warning'); }
            var t = (R.card.querySelector('input[name="nmw-nt"]:checked') || {}).value || 'Note';
            busy(true, 'Saving…');
            try {
                var r = await postJson('/api/user/' + encodeURIComponent(w.id) + '/add-note', { type: t, note: text });
                if (r.d && r.d.success) { toast('Note saved', 'success'); dlgClose(); afterChange('note'); }
                else { busy(false); toast((r.d && (r.d.message || r.d.error)) || 'Couldn\'t save the note', 'error'); }
            } catch (e) { busy(false); toast('Couldn\'t save the note: ' + e.message, 'error'); }
        };
    }

    /* --- records --- */
    async function delRecord(id, index) {
        var rec = S.data && S.data.records ? S.data.records[index] : null;
        var ok = await ask({ title: 'Remove this record?', icon: 'fa-trash-alt', ok: 'Remove', okIcon: 'fa-trash-alt',
                             text: rec ? 'This removes the <b>' + E(rec.type || 'record') + '</b> from ' + E(fmtDate(rec.timestamp)) + ':<div class="nmw-why" style="--c:#ef4444;margin-top:10px">' + E(rec.reason || 'No reason given') + '</div><div style="margin-top:10px;color:#a1a1aa;font-size:12.5px">You can\'t undo this.</div>' : 'You can\'t undo this.' });
        if (!ok) return;
        try {
            var r = await postJson('/api/user-records/' + encodeURIComponent(id) + '/remove-record', { index: index });
            if (r.d && r.d.success) { toast('Record removed', 'success'); afterChange('records'); }
            else toast((r.d && r.d.message) || 'Couldn\'t remove it', 'error');
        } catch (e) { toast('Couldn\'t remove it: ' + e.message, 'error'); }
    }
    async function clearRecords(id) {
        var n = S.data && S.data.records ? S.data.records.length : 0;
        var w = who(id);
        var ok = await ask({ title: 'Clear the whole record?', icon: 'fa-trash', ok: 'Clear all ' + n, okIcon: 'fa-trash',
                             text: 'This deletes <b>all ' + n + '</b> record' + (n === 1 ? '' : 's') + ' for <b>' + E(w.name) + '</b>: violations, timeouts, kicks, bans and notes. You can\'t undo this.' });
        if (!ok) return;
        try {
            var r = await postJson('/api/user-records/' + encodeURIComponent(id) + '/clear', null);
            if (r.d && r.d.success) { toast('Record cleared', 'success'); S.filter = 'all'; afterChange('records'); }
            else toast((r.d && r.d.message) || 'Couldn\'t clear it', 'error');
        } catch (e) { toast('Couldn\'t clear it: ' + e.message, 'error'); }
    }

    /* --- varsity sign-up --- */
    function varsity(id, info) {
        if (!P.varsity) return;
        var w = who(id, info);
        var opt = function (name, v, label, desc, c, ic, on) {
            return '<label class="nmw-opt" style="--oc:' + c + '"><input type="radio" name="' + name + '" value="' + v + '"' + (on ? ' checked' : '') + '><span class="oi"><i class="' + (ic.indexOf(' ') > -1 ? ic : 'fas ' + ic) + '"></i></span><span><b>' + label + '</b><small>' + desc + '</small></span></label>';
        };
        var NOTE = {
            discord: 'They fill out the form in Discord. When they send it, it shows up in Varsity Registrations for review. They have 48 hours.',
            web: 'LionByteGG DMs them a private link to a sign-up page that works on phones and computers. It asks the same questions and shows up in Varsity Registrations the same way. ' +
                 'The link works once (then it shuts off for good), for 7 days, and only the newest link works. If their DMs are off you get the link to send another way.'
        };
        dlgOpen('varsity', '#d4af37',
            head('fa-trophy', 'Send varsity sign-up', 'They get a sign-up form from LionByteGG in their Discord DMs') +
            '<div class="nmw-db">' + target(w) +
            '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-medal"></i> Player type <span class="opt">Required</span></div><div class="nmw-opts">' +
            opt('nmw-pt', 'varsity', 'Varsity', 'Main roster player', '#d4af37', 'fa-star') + opt('nmw-pt', 'jv', 'JV', 'Junior varsity', '#a78bfa', 'fa-medal') +
            opt('nmw-pt', 'sub_varsity', 'Varsity Sub', 'Backup player', '#60a5fa', 'fa-user-plus') + opt('nmw-pt', 'sub_jv', 'JV Sub', 'JV backup', '#34d399', 'fa-user-tag') +
            '</div></div>' +
            '<div class="nmw-field"><div class="nmw-lbl"><i class="fas fa-route"></i> How to send</div><div class="nmw-opts">' +
            opt('nmw-how', 'web', 'Website form <span class="nmw-tag" style="--c:#22c55e;margin-left:4px">Recommended</span>', 'Phone &amp; computer sign-up page', '#22c55e', 'fa-globe', true) +
            opt('nmw-how', 'discord', 'Discord form', 'Fill it out inside Discord', '#5865f2', 'fab fa-discord') +
            '</div></div>' +
            '<div class="nmw-note"><i class="fas fa-paper-plane"></i><div id="nmw-vnote">' + NOTE.web + '</div></div>' +
            '</div>' + foot('Send sign-up', 'fa-paper-plane'));
        S.onInput = function (e) {
            if (e.target && e.target.name === 'nmw-how') { var n = document.getElementById('nmw-vnote'); if (n) n.textContent = NOTE[e.target.value]; }
        };
        S.onSubmit = async function () {
            if (S.busy) return;
            var pt = (R.card.querySelector('input[name="nmw-pt"]:checked') || {}).value;
            var how = (R.card.querySelector('input[name="nmw-how"]:checked') || {}).value || 'web';
            if (!pt) return toast('Pick a player type first', 'warning');
            if (how === 'web') return sendLink(w, pt, false);
            busy(true, 'Sending…');
            try {
                var r = await postJson('/api/members/' + encodeURIComponent(w.id) + '/send-varsity-registration', { player_type: pt });
                if (!(r.d && r.d.success)) { busy(false); return toast((r.d && r.d.message) || 'Couldn\'t send it', 'error'); }
                changed('varsity');
                if (!r.d.job_id) { varsityDone(w, true); return; }
                varsityWaiting(w);
                pollVarsity(w, r.d.job_id, 0);
            } catch (e) { busy(false); toast('Couldn\'t send it: ' + e.message, 'error'); }
        };
    }
    function varsityWaiting(w) {
        R.card.querySelector('.nmw-db').innerHTML = '<div class="nmw-done" style="--c:#d4af37"><div class="big"><i class="fas fa-circle-notch fa-spin"></i></div><h4>Sending to ' + E(w.name) + '…</h4><p>Waiting for LionByteGG to deliver the DM. This usually takes a few seconds.</p></div>';
        R.card.querySelector('.nmw-df').innerHTML = '<button class="nmw-btn" data-a="dlg-close">Close</button>';
        S.busy = false; S.onSubmit = null;
    }
    async function pollVarsity(w, job, n, link) {
        if (S.dlg !== 'varsity') return;
        try {
            var r = await getJson('/api/rosters/registration-status/' + encodeURIComponent(job));
            var d = r.d || {};
            if (d.dm_status === 'failed' || d.status === 'dm_failed') return varsityDone(w, false, d.dm_error, false, link);
            if (d.dm_status === 'success' || d.status === 'sent') return varsityDone(w, true, null, false, link);
            if (d.status === 'skipped') return varsityDone(w, false, 'This link was replaced or cancelled before it was sent, so LionByteGG skipped it.', false, null);
            if (d.status === 'not_found') return varsityDone(w, true, null, true, link);
        } catch (e) { /* keep trying */ }
        if (n >= 30) return varsityDone(w, false, link ? 'LionByteGG hasn\'t picked it up yet. The bot might be offline or need a restart. The link still works: copy it below and send it to them another way.'
                                                     : 'It timed out. The bot might not be running. Check the bot status and try again.', false, link);
        setTimeout(function () { pollVarsity(w, job, n + 1, link); }, 1000);
    }
    /* website form (recommended): make a private link and have LionByteGG DM it */
    async function sendLink(w, pt, confirmed) {
        busy(true, 'Sending…');
        try {
            var r = await postJson('/api/members/' + encodeURIComponent(w.id) + '/send-varsity-link', { player_type: pt, confirm: !!confirmed });
            var d = r.d || {};
            if (r.status === 409 && d.code === 'needs_confirm') {
                busy(false);
                R.card.querySelector('.nmw-db').innerHTML = target(w) +
                    '<div class="nmw-done" style="--c:#f59e0b;padding-top:14px"><div class="big"><i class="fas fa-triangle-exclamation"></i></div><h4>Send another link?</h4><p>' + E(d.message || 'They already have a link.') + '</p></div>';
                R.card.querySelector('.nmw-df').innerHTML = '<button class="nmw-btn" data-a="dlg-close">Cancel</button>' +
                    '<button class="nmw-btn solid" style="--c:#f59e0b" data-a="submit" data-primary id="nmw-ok" autofocus><i class="fas fa-paper-plane"></i> Send new link</button>';
                S.onSubmit = function () { if (!S.busy) sendLink(w, pt, true); };
                return;
            }
            if (!d.success) { busy(false); return toast(d.message || 'Couldn\'t send it', r.status === 429 ? 'warning' : 'error'); }
            changed('varsity');
            varsityWaiting(w);
            R.card.querySelector('.nmw-done p').textContent = 'Waiting for LionByteGG to DM them the sign-up link. This usually takes a few seconds.';
            pollVarsity(w, d.job_id, 0, d.link);
        } catch (e) { busy(false); toast('Couldn\'t send it: ' + e.message, 'error'); }
    }
    function linkBox(link) {
        return '<div style="display:flex;gap:8px;margin-top:14px;text-align:left"><input class="nmw-in" readonly value="' + E(link) + '" aria-label="Sign-up link" style="flex:1;min-width:0;font-family:Consolas,monospace;font-size:12px" onfocus="this.select()">' +
            '<button class="nmw-btn solid" style="--c:#22c55e;white-space:nowrap" data-a="vlink-copy" data-link="' + E(link) + '"><i class="fas fa-copy"></i> Copy link</button></div>' +
            '<p style="margin-top:8px;font-size:12px;color:#8b8b97">Only share it with them. It works once and stops working in 7 days.</p>';
    }
    function copyLink(b) {
        var t = b.getAttribute('data-link') || '';
        var done = function () { toast('Link copied', 'success'); };
        if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(t).then(done, function () { legacyCopy(t) ? done() : toast('Couldn\'t copy. Select the link and copy it.', 'error'); });
        else if (legacyCopy(t)) done();
        else toast('Couldn\'t copy. Select the link and copy it.', 'error');
    }
    async function cancelLink(id) {
        var w = who(id);
        var ok = await ask({ title: 'Cancel the sign-up link?', icon: 'fa-link-slash', ok: 'Cancel link', okIcon: 'fa-link-slash',
                             text: 'The website sign-up link sent to <b>' + E(w.name) + '</b> will stop working right away. You can send a new one later.' });
        if (!ok) return;
        try {
            var r = await postJson('/api/varsity-invites/' + encodeURIComponent(id) + '/cancel', {});
            if (r.d && r.d.success) { toast(r.d.message || 'Link cancelled', 'success'); afterChange('varsity'); }
            else toast((r.d && r.d.message) || 'Couldn\'t cancel it', 'error');
        } catch (e) { toast('Couldn\'t cancel it: ' + e.message, 'error'); }
    }
    function varsityDone(w, ok, err, unsure, link) {
        if (S.dlg !== 'varsity') { toast(ok ? 'Varsity sign-up sent to ' + w.name : 'Varsity sign-up couldn\'t be delivered', ok ? 'success' : 'error'); return; }
        var body = R.card.querySelector('.nmw-db');
        var web = !!link;
        body.innerHTML = ok
            ? '<div class="nmw-done" style="--c:#22c55e"><div class="big"><i class="fas fa-check"></i></div><h4>' + (unsure ? 'Sign-up handed to LionByteGG' : (web ? 'Sign-up link sent to ' : 'Sign-up sent to ') + E(w.name)) + '</h4><p>' +
              (unsure ? 'Check the bell for the delivery result.' : web ? 'They have 7 days to fill it out. It will show up in Varsity Registrations when they do.' : 'They have 48 hours to fill it out. It will show up in Varsity Registrations when they do.') + '</p>' +
              (web && unsure ? linkBox(link) : '') + '</div>'
            : '<div class="nmw-done" style="--c:#f59e0b"><div class="big"><i class="fas fa-envelope-open"></i></div><h4>' + (web ? 'The link didn\'t reach their DMs' : 'Couldn\'t reach their DMs') + '</h4><p>' + E(err || 'They may have DMs turned off for this server.') + '</p>' +
              (web ? linkBox(link) + '<p style="margin-top:10px;font-size:12.5px">Or turn their DMs on and send a new link (it replaces this one):</p>' : '') +
              '<ol class="nmw-steps"><li>Ask them to right-click the server icon</li><li>Open <b>Privacy Settings</b></li><li>Turn on <b>Allow direct messages from server members</b></li><li>Then send the sign-up again</li></ol></div>';
        R.card.querySelector('.nmw-df').innerHTML = '<button class="nmw-btn solid" style="--c:' + (ok ? '#22c55e' : '#f59e0b') + '" data-a="dlg-close" data-primary autofocus>Got it</button>';
        if (web) afterChange('varsity');
    }

    /* ---------------- keyboard ---------------- */
    window.addEventListener('keydown', function (e) {
        if (!R) return;
        if (S.dlg && R.dlg.classList.contains('on')) {
            if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); if (!S.busy) dlgClose(); }
            else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
                var b = R.card.querySelector('[data-primary]');
                if (b && !b.disabled) { e.preventDefault(); e.stopImmediatePropagation(); b.click(); }
            }
            return;
        }
        if (!isOpen()) return;
        var ae = document.activeElement;
        var typing = ae && R.ov.contains(ae) && (/^(INPUT|TEXTAREA|SELECT)$/.test(ae.tagName) || ae.isContentEditable);
        if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); close(); }
        else if (!typing && e.key === 'ArrowLeft') { e.preventDefault(); e.stopImmediatePropagation(); step(-1); }
        else if (!typing && e.key === 'ArrowRight') { e.preventDefault(); e.stopImmediatePropagation(); step(1); }
        else if (!typing && e.key === '/') { e.stopImmediatePropagation(); }
    }, true);

    window.NovaMember = {
        open: open, close: close, step: step, refresh: refresh, isOpen: isOpen,
        dm: dm, action: action, watch: watch, unwatch: unwatch, note: note, varsity: varsity, copy: copy,
        get currentId() { return S.id; }
    };
})();
