/* ===========================================================
   MASTER TERMINAL — live LionByteGG server console (admin-only)
   Lives inside Settings → Master Terminal (embedded) and can pop
   out full screen. Streams the bot's and Nova's console output,
   shows every service live, and runs whitelisted commands.
   Client extras: aliases, watch, chaining (&& ;), history (!!, !n),
   pinned commands, level filters, font size, and toasts when a
   service goes up or down.
   Self-contained: injects its own styles + DOM on first use.
   =========================================================== */
(function () {
    'use strict';

    var SOURCES = { lionbytegg: 'LionByteGG bot', nova: 'Nova server' };
    var MAX_LINES = 3000;
    // name, args hint, description, group
    var CMDS = [
        ['help', '', 'Every command, grouped and clickable', 'info'],
        ['status', '', 'Every service: state, PID, CPU, memory, uptime', 'info'],
        ['health', '', 'Full health check across services, bot, GGLeap, kiosks, databases', 'info'],
        ['stats', '', "Today's check-ins, sessions, bookings, incidents", 'info'],
        ['errors', '[n]', 'Most recent errors from every console', 'info'],
        ['grep', '<text>', 'Search the bot and Nova console output', 'info'],
        ['logs', '<lionbytegg|nova> [n]', 'Last n console lines from one service', 'info'],
        ['activity', '[n] [text]', 'Nova activity log: who did what', 'info'],
        ['changes', '[n]', 'Recent settings changes', 'info'],
        ['who', '<name|email>', 'Look up an arena visitor: visits, last seen, ban/watch', 'arena'],
        ['pc', '<name>', "One station's live status and who's on it", 'arena'],
        ['pcs', '', 'Live PC counts', 'arena'],
        ['sessions', '', 'Who is on which PC right now', 'arena'],
        ['kiosks', '', 'Every kiosk: online state, last check-in', 'arena'],
        ['bookings', '', "Today's online bookings", 'arena'],
        ['flags', '[n]', 'Recent sign-in flags (bans, name mismatches, limits)', 'arena'],
        ['incidents', '[all]', 'Open incident reports', 'arena'],
        ['wellness', '', 'Active wellness checks', 'arena'],
        ['arena', '[open|close]', 'Arena state, or flip the master switch', 'arena'],
        ['announce', '<text>|off', 'Set or clear the kiosk announcement banner', 'arena'],
        ['kiosk', 'reload|unlock <id|all>', 'Reload or unlock kiosks remotely', 'arena'],
        ['signage', 'reload', 'Reload every signage TV', 'arena'],
        ['get', '<path>', 'Read an arena setting, e.g. get signin_guard', 'arena'],
        ['fix', '', 'Quick Fix: restart crashed services, refresh GGLeap, repair databases', 'fix'],
        ['restart', '<service|all>', 'Restart a service (bot, shift, minecraft, music, lavalink, nova)', 'fix'],
        ['start', '<service>', "Start a service that isn't running", 'fix'],
        ['backup', '', 'Back up every database (keeps the last 10)', 'fix'],
        ['backups', '', 'List existing backups', 'fix'],
        ['net', '', 'Internet, Discord, GGLeap, music-bot reachability + timings', 'sys'],
        ['top', '', 'Heaviest processes on the server', 'sys'],
        ['ports', '', 'Which ports each service listens on', 'sys'],
        ['sys', '', 'Host CPU, RAM, disk, uptime', 'sys'],
        ['disk', '', 'Biggest files in the data folder', 'sys'],
        ['db', '', 'Database files, sizes, integrity', 'sys'],
        ['bot', '', 'LionByteGG bot heartbeat', 'sys'],
        ['ggleap', '', 'GGLeap API budget and freshness', 'sys'],
        ['music', '', 'Music bot players and listeners', 'sys'],
        ['jobs', '', 'Bot job queue: safe to restart?', 'sys'],
        ['env', '', 'Which settings are configured (values hidden)', 'sys'],
        ['time', '', 'Server clock and whether the arena is open', 'sys'],
        ['uptime', '', 'Nova and server uptime', 'sys'],
        ['whoami', '', 'Your Nova account', 'sys'],
        ['version', '', 'Nova and runtime versions', 'sys'],
        ['reboot', '[seconds]', 'Restart the server machine (asks first, cancellable)', 'power'],
        ['shutdown', '[seconds]', 'Turn the server machine off (asks first, cancellable)', 'power'],
        ['cancel', '', 'Cancel a scheduled reboot / shutdown', 'power'],
        ['watch', '<sec> <command>', 'Re-run a command every few seconds (unwatch to stop)', 'term'],
        ['unwatch', '', 'Stop watching', 'term'],
        ['alias', '[name=command]', 'Make a shortcut, e.g. alias h=health; alias alone lists them', 'term'],
        ['unalias', '<name>', 'Remove a shortcut', 'term'],
        ['history', '[clear]', 'Commands you ran (!! repeats the last, !3 runs #3)', 'term'],
        ['pin', '<command>', 'Pin a command as a one-click button', 'term'],
        ['unpin', '<command>', 'Remove a pinned command', 'term'],
        ['open', '<settings|arena|history|logs|kiosks|booking>', 'Go to a Nova page', 'term'],
        ['font', '<+|-|reset>', 'Make the text bigger or smaller', 'term'],
        ['copy', '', 'Copy the last command\'s output', 'term'],
        ['export', '', 'Download what\'s on screen as a .txt file', 'term'],
        ['clear', '', 'Clear the screen (Ctrl+L)', 'term'],
        ['exit', '', 'Close full screen', 'term'],
    ];
    var GROUPS = { info: 'Look around', arena: 'Arena', fix: 'Fix things', sys: 'Server', power: 'Power', term: 'Terminal' };
    var NAMES = CMDS.map(function (c) { return c[0]; });
    var PRIVATE_RX = /^\s*(who|student|lookup|grep|find|search|pc|station|activity|audit)\b/i;

    function load(k, d) { try { var v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch (e) { return d; } }
    function save(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { } }

    var st = {
        mode: null, host: null, view: 'lionbytegg', follow: true, filter: '', level: 'all', paused: false,
        offsets: { lionbytegg: -1, nova: -1 }, buf: { lionbytegg: [], nova: [] }, pending: { lionbytegg: [], nova: [] }, cmdlog: [],
        history: load('mc_history', []).filter(function (h) { return !PRIVATE_RX.test(h); }).slice(-200), hIdx: -1, timers: [], cpuHist: {}, missing: {}, lastOk: 0, latency: null, power: null, sugIdx: -1,
        aliases: load('mc_aliases', {}), pins: load('mc_pins', ['status', 'health', 'errors', 'stats', 'kiosks']), font: load('mc_font', 12.5),
        showTime: load('mc_time', true), wrap: load('mc_wrap', true), svcState: {}, watch: null, home: null, sideOpen: false,
    };
    var R = null;   // the console root element (kept even while detached)

    function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
    function $(id) { return R ? R.querySelector('#' + id) : null; }
    function dur(s) {
        if (s == null) return '—';
        s = Math.round(s);
        var d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
        return d ? d + 'd ' + h + 'h' : h ? h + 'h ' + m + 'm' : m ? m + 'm ' + (s % 60) + 's' : s + 's';
    }
    function hue(str) { var h = 0; for (var i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) % 360; return h; }

    function injectStyles() {
        if (document.getElementById('mc-styles')) return;
        var f = document.createElement('link');
        f.rel = 'stylesheet';
        f.href = 'https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&display=swap';
        document.head.appendChild(f);
        var css = `
        #mc-root{--acc:var(--primary-rgb,124,108,242);--mono:'JetBrains Mono',Consolas,monospace;--fs:12.5px;position:fixed;inset:0;z-index:99980;display:none;flex-direction:column;background:#07070a;color:#e7e7ea;font-family:Inter,sans-serif;font-size:13px;overflow:hidden;
            background-image:radial-gradient(70% 45% at 50% -8%,rgba(var(--acc),.16),transparent 70%),radial-gradient(1px 1px at 1px 1px,rgba(255,255,255,.028) 1px,transparent 0);background-size:auto,22px 22px;}
        #mc-root.show{display:flex;animation:mcIn .26s cubic-bezier(.2,.8,.2,1);}
        #mc-root.embed{position:relative;inset:auto;z-index:auto;display:flex;height:100%;min-height:520px;border:1px solid #1d1d25;border-radius:14px;box-shadow:0 20px 50px -24px rgba(0,0,0,.8);}
        @keyframes mcIn{from{opacity:0;transform:scale(.99);}to{opacity:1;transform:none;}}
        #mc-root *{box-sizing:border-box;}
        .mc-top{display:flex;align-items:center;gap:12px;padding:10px 14px;border-bottom:1px solid #1b1b22;background:rgba(9,9,13,.78);backdrop-filter:blur(12px);flex-shrink:0;min-width:0;}
        .mc-brand{display:flex;align-items:center;gap:11px;min-width:0;flex:1;}
        .mc-mark{width:32px;height:32px;border-radius:10px;display:flex;align-items:center;justify-content:center;font:600 13px var(--mono);color:#fff;flex-shrink:0;
            background:linear-gradient(135deg,rgba(var(--acc),.95),rgba(var(--acc),.45));box-shadow:0 0 0 1px rgba(255,255,255,.08),0 8px 22px -8px rgba(var(--acc),.9);}
        .mc-title{font-size:15px;font-weight:650;letter-spacing:-.01em;white-space:nowrap;}
        .mc-sub{font-size:11.5px;color:#7a7a86;margin-top:1px;font-family:var(--mono);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
        .mc-top-r{display:flex;align-items:center;gap:6px;flex-shrink:0;}
        .mc-chip{display:inline-flex;align-items:center;gap:7px;height:28px;padding:0 11px;border-radius:999px;border:1px solid #22222a;background:#0d0d12;font-size:12px;color:#a1a1ab;font-family:var(--mono);white-space:nowrap;}
        .mc-chip .d{width:7px;height:7px;border-radius:50%;background:#2fb67c;animation:mcPulse 1.8s infinite;}
        .mc-chip.bad .d{background:#e5534b;animation:none;}
        .mc-chip.paused .d{background:#e0a13a;animation:none;}
        @keyframes mcPulse{0%{box-shadow:0 0 0 0 rgba(47,182,124,.55);}70%{box-shadow:0 0 0 7px rgba(47,182,124,0);}100%{box-shadow:0 0 0 0 rgba(47,182,124,0);}}
        .mc-btn{display:inline-flex;align-items:center;gap:7px;height:30px;padding:0 11px;border-radius:8px;border:1px solid #25252e;background:#111117;color:#d4d4da;font-size:12.5px;font-weight:550;cursor:pointer;font-family:inherit;white-space:nowrap;transition:background .15s,border-color .15s,color .15s;}
        .mc-btn:hover{background:#18181f;border-color:#34343f;color:#fff;}
        .mc-btn:disabled{opacity:.45;cursor:default;}
        .mc-btn.icon{width:30px;padding:0;justify-content:center;}
        .mc-btn.on{border-color:rgba(var(--acc),.6);color:#fff;background:rgba(var(--acc),.14);}
        .mc-btn.pri{border-color:transparent;color:#fff;background:linear-gradient(135deg,rgba(var(--acc),1),rgba(var(--acc),.7));box-shadow:0 6px 18px -8px rgba(var(--acc),.9);}
        .mc-btn.pri:hover{filter:brightness(1.1);}
        .mc-btn.danger{border-color:rgba(229,83,75,.45);color:#f2877f;background:rgba(229,83,75,.08);}
        .mc-btn.danger:hover{background:rgba(229,83,75,.18);color:#fff;}
        .mc-btn .lbl{display:inline;}
        .mc-seg{display:inline-flex;border:1px solid #25252e;border-radius:8px;overflow:hidden;height:28px;}
        .mc-seg button{border:0;background:#0f0f15;color:#8b8b96;font:500 11.5px var(--mono);padding:0 9px;cursor:pointer;}
        .mc-seg button+button{border-left:1px solid #25252e;}
        .mc-seg button.on{background:rgba(var(--acc),.18);color:#fff;}
        .mc-seg button[data-lv="warn"].on{background:rgba(224,161,58,.18);color:#f0c06a;}
        .mc-seg button[data-lv="err"].on{background:rgba(229,83,75,.18);color:#f2877f;}
        .mc-power{display:none;align-items:center;gap:12px;padding:9px 16px;background:linear-gradient(90deg,rgba(229,83,75,.22),rgba(229,83,75,.06));border-bottom:1px solid rgba(229,83,75,.4);color:#ffd2ce;font-size:13px;flex-shrink:0;}
        .mc-power.show{display:flex;}
        .mc-power b{color:#fff;font-family:var(--mono);}
        .mc-power i.fa-power-off{color:#f2877f;animation:mcBlink 1s infinite;}
        @keyframes mcBlink{50%{opacity:.3;}}
        .mc-power .mc-btn{margin-left:auto;}
        .mc-body{flex:1;min-height:0;display:grid;grid-template-columns:310px minmax(0,1fr);position:relative;}
        #mc-root.noside .mc-body{grid-template-columns:minmax(0,1fr);}
        #mc-root.noside .mc-side{display:none;}
        .mc-side{border-right:1px solid #1b1b22;overflow-y:auto;padding:14px 12px 22px;display:flex;flex-direction:column;gap:18px;background:rgba(7,7,10,.6);}
        .mc-h{font-size:11px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#5f5f6a;margin:0 4px 8px;display:flex;align-items:center;justify-content:space-between;}
        .mc-h b{color:#a1a1ab;font-weight:500;letter-spacing:0;text-transform:none;font-family:var(--mono);}
        .mc-qa{display:grid;grid-template-columns:1fr 1fr;gap:6px;}
        .mc-qa button{display:flex;align-items:center;gap:9px;padding:9px 10px;border-radius:10px;border:1px solid #1d1d25;background:#0c0c11;color:#d4d4da;font:inherit;font-size:12.5px;font-weight:550;cursor:pointer;text-align:left;transition:all .15s;min-width:0;}
        .mc-qa button span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
        .mc-qa button i{width:16px;text-align:center;color:rgb(var(--acc));flex-shrink:0;}
        .mc-qa button:hover{border-color:#30303b;background:#121218;color:#fff;transform:translateY(-1px);}
        .mc-qa button.big{grid-column:1 / 3;padding:12px 13px;background:linear-gradient(135deg,rgba(var(--acc),.2),rgba(var(--acc),.06));border-color:rgba(var(--acc),.45);}
        .mc-qa button.big small{display:block;font-size:11px;font-weight:400;color:#9a9aa6;margin-top:1px;white-space:normal;}
        .mc-qa button.pw i{color:#f2877f;}
        .mc-qa button.pw:hover{border-color:rgba(229,83,75,.5);background:rgba(229,83,75,.08);}
        .mc-pins{display:flex;flex-wrap:wrap;gap:6px;}
        .mc-pin{display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 4px 0 10px;border-radius:999px;border:1px solid #23232c;background:#0c0c11;color:#d4d4da;font:500 12px var(--mono);cursor:pointer;}
        .mc-pin:hover{border-color:rgba(var(--acc),.55);color:#fff;}
        .mc-pin .x{width:20px;height:20px;border-radius:50%;display:grid;place-items:center;color:#5d5d68;font-size:10px;}
        .mc-pin .x:hover{background:rgba(255,255,255,.08);color:#fff;}
        .mc-svc{position:relative;display:grid;grid-template-columns:10px minmax(0,1fr) auto;column-gap:10px;row-gap:5px;align-items:center;padding:10px 11px;border-radius:11px;border:1px solid #1b1b22;background:linear-gradient(180deg,rgba(255,255,255,.02),transparent),#0c0c11;margin-bottom:6px;}
        .mc-svc.clickable{cursor:pointer;}
        .mc-svc.clickable:hover{border-color:#2c2c36;}
        .mc-svc.sel{border-color:rgba(var(--acc),.55);box-shadow:inset 0 0 0 1px rgba(var(--acc),.18);}
        .mc-svc .dot{width:8px;height:8px;border-radius:50%;background:#e5534b;}
        .mc-svc.up .dot{background:#2fb67c;box-shadow:0 0 10px rgba(47,182,124,.7);}
        .mc-svc .nm{font-weight:600;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
        .mc-svc .rl{font-size:11px;color:#6b6b76;}
        .mc-svc .st{display:flex;align-items:center;gap:6px;font:500 11px var(--mono);color:#8b8b96;text-align:right;white-space:nowrap;}
        .mc-svc.down{border-color:rgba(229,83,75,.3);}
        .mc-svc.down .st{color:#e5534b;}
        .mc-svc .rs{width:26px;height:26px;border-radius:7px;border:1px solid #26262f;background:#121218;color:#8b8b96;cursor:pointer;display:grid;place-items:center;font-size:10.5px;}
        .mc-svc .rs:hover{color:#fff;border-color:rgba(var(--acc),.6);background:rgba(var(--acc),.18);}
        .mc-svc.down .rs{color:#7ee2b4;border-color:rgba(47,182,124,.45);}
        .mc-svc .spark{grid-column:2 / 4;height:22px;width:100%;}
        .mc-svc .meta{grid-column:2 / 4;display:flex;gap:12px;font:500 10.5px var(--mono);color:#6b6b76;flex-wrap:wrap;}
        .mc-svc .meta b{color:#c8c8d0;font-weight:500;}
        .mc-meter{margin:0 4px 11px;}
        .mc-meter-top{display:flex;justify-content:space-between;font-size:12px;color:#a1a1ab;margin-bottom:5px;}
        .mc-meter-top b{font:500 12px var(--mono);color:#e7e7ea;}
        .mc-bar{height:5px;border-radius:99px;background:#1a1a21;overflow:hidden;}
        .mc-bar i{display:block;height:100%;border-radius:inherit;background:rgb(var(--acc));transition:width .6s cubic-bezier(.4,0,.2,1);}
        .mc-bar i.warn{background:#e0a13a;}.mc-bar i.bad{background:#e5534b;}
        .mc-sig{display:flex;align-items:center;gap:10px;padding:7px 10px;border-radius:9px;margin-bottom:2px;}
        .mc-sig:hover{background:rgba(255,255,255,.025);}
        .mc-sig i{width:16px;text-align:center;color:#6b6b76;font-size:12px;}
        .mc-sig .l{flex:1;font-size:12.5px;color:#c8c8d0;}
        .mc-sig .v{font:500 11.5px var(--mono);color:#8b8b96;}
        .mc-sig .v.ok{color:#5fd39f;}.mc-sig .v.warn{color:#f0c06a;}.mc-sig .v.bad{color:#f2877f;}
        .mc-term{display:flex;flex-direction:column;min-width:0;min-height:0;}
        .mc-tabs{display:flex;align-items:center;gap:2px;padding:0 10px 0 6px;border-bottom:1px solid #1b1b22;flex-shrink:0;min-width:0;}
        .mc-tabscroll{display:flex;gap:2px;overflow-x:auto;scrollbar-width:none;flex-shrink:1;min-width:0;}
        .mc-tabscroll::-webkit-scrollbar{display:none;}
        .mc-tab{position:relative;padding:11px 11px;border:0;background:none;color:#7a7a86;font:500 12.5px Inter,sans-serif;cursor:pointer;display:flex;align-items:center;gap:7px;white-space:nowrap;flex-shrink:0;}
        .mc-tab:hover{color:#e7e7ea;}
        .mc-tab.on{color:#fff;}
        .mc-tab.on::after{content:'';position:absolute;left:8px;right:8px;bottom:-1px;height:2px;border-radius:2px;background:rgb(var(--acc));box-shadow:0 0 10px rgba(var(--acc),.8);}
        .mc-tab .c{font:500 10.5px var(--mono);color:#6b6b76;}
        .mc-tools{margin-left:auto;display:flex;align-items:center;gap:5px;padding:6px 0;flex-shrink:0;}
        .mc-filter{height:28px;width:190px;border-radius:7px;border:1px solid #22222a;background:#0b0b10;color:#e7e7ea;padding:0 44px 0 28px;font:12px var(--mono);}
        #mc-root .mc-filter:focus{outline:none;box-shadow:none;border-color:rgba(var(--acc),.6);}
        .mc-fwrap{position:relative;}
        .mc-fwrap i{position:absolute;left:10px;top:50%;transform:translateY(-50%);font-size:11px;color:#5d5d68;}
        .mc-fwrap .n{position:absolute;right:8px;top:50%;transform:translateY(-50%);font:500 10.5px var(--mono);color:#6b6b76;}
        .mc-screen{flex:1;min-height:0;overflow-y:auto;padding:12px 0 8px;font:var(--fs)/1.65 var(--mono);background:linear-gradient(180deg,rgba(0,0,0,.25),transparent 120px);overscroll-behavior:contain;}
        .mc-ln{display:grid;grid-template-columns:76px 52px minmax(0,1fr);gap:0 10px;padding:0 16px;white-space:pre-wrap;word-break:break-word;}
        #mc-root.nowrap .mc-ln{white-space:pre;}
        #mc-root.nowrap .mc-screen{overflow-x:auto;}
        #mc-root.notime .mc-ln{grid-template-columns:52px minmax(0,1fr);}
        #mc-root.notime .mc-ln .t{display:none;}
        .mc-ln:hover{background:rgba(255,255,255,.025);}
        .mc-ln.new{animation:mcLn .35s ease;}
        @keyframes mcLn{from{background:rgba(var(--acc),.14);}to{background:transparent;}}
        .mc-ln .t{color:#4f4f5a;}
        .mc-ln .s{font-size:10.5px;font-weight:600;letter-spacing:.04em;align-self:start;margin-top:2px;text-align:center;border-radius:4px;line-height:16px;}
        .mc-ln .s.bot{color:#f0c06a;background:rgba(224,161,58,.1);}
        .mc-ln .s.nova{color:#a99ff7;background:rgba(124,108,242,.12);}
        .mc-ln .x{color:#cfcfd6;}
        .mc-ln.SYS .x{color:#7a7a86;font-style:italic;}
        .mc-ln.lv-err{background:rgba(229,83,75,.05);}
        .mc-ln mark{background:rgba(var(--acc),.4);color:#fff;border-radius:2px;}
        .mc-tag{font-weight:600;}
        .mc-err{color:#f2877f;}.mc-warn{color:#f0c06a;}.mc-ok{color:#5fd39f;}
        .mc-block{margin:10px 16px;border:1px solid #1f1f27;border-radius:11px;background:#0a0a0f;overflow:hidden;animation:mcBlock .25s ease;}
        .mc-block.run{border-color:rgba(var(--acc),.4);}
        .mc-block.watch{border-color:rgba(47,182,124,.45);}
        .mc-block.collapsed .mc-block-b{display:none;}
        @keyframes mcBlock{from{opacity:0;transform:translateY(4px);}to{opacity:1;transform:none;}}
        .mc-block-h{display:flex;align-items:center;gap:8px;padding:6px 6px 6px 12px;border-bottom:1px solid #1a1a21;background:rgba(255,255,255,.02);color:#c8c8d0;font-size:12px;font-family:var(--mono);}
        .mc-block-h .p{color:rgb(var(--acc));}
        .mc-block-h .cmd{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;}
        .mc-block-h .w{margin-left:auto;color:#4f4f5a;font-size:11px;white-space:nowrap;}
        .mc-block-h .ab{border:0;background:none;color:#5d5d68;cursor:pointer;width:26px;height:24px;border-radius:5px;font-size:11px;flex-shrink:0;}
        .mc-block-h .ab:hover{color:#fff;background:rgba(255,255,255,.06);}
        .mc-block-h .ab.on{color:#f0c06a;}
        .mc-block-b{padding:8px 12px;white-space:pre;overflow-x:auto;color:#cfcfd6;font:var(--fs)/1.6 var(--mono);}
        .mc-block-b .head{color:#fff;font-weight:600;}.mc-block-b .ok{color:#5fd39f;}.mc-block-b .warn{color:#f0c06a;}.mc-block-b .err{color:#f2877f;}.mc-block-b .dim{color:#5d5d68;}
        .mc-help{white-space:normal;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px 22px;padding:4px 0;}
        .mc-help h4{margin:0 0 6px;font:600 11px Inter,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:#6b6b76;}
        .mc-help a{display:grid;grid-template-columns:auto 1fr;gap:10px;padding:4px 6px;border-radius:6px;color:#cfcfd6;text-decoration:none;cursor:pointer;align-items:baseline;}
        .mc-help a:hover{background:rgba(var(--acc),.12);}
        .mc-help a b{font-weight:600;color:#fff;white-space:nowrap;}
        .mc-help a b em{font-style:normal;color:#6b6b76;font-weight:400;margin-left:5px;}
        .mc-help a span{font:12px Inter,sans-serif;color:#8b8b96;}
        .mc-help .g-power b{color:#f2877f;}.mc-help .g-fix b{color:#7ee2b4;}.mc-help .g-arena b{color:#f0c06a;}
        .mc-spin{display:inline-block;width:10px;height:10px;border:2px solid rgba(var(--acc),.3);border-top-color:rgb(var(--acc));border-radius:50%;animation:mcSpin .7s linear infinite;vertical-align:-1px;margin-right:6px;}
        @keyframes mcSpin{to{transform:rotate(360deg);}}
        .mc-banner{padding:4px 16px 12px;color:#6b6b76;font-family:Inter,sans-serif;font-size:12.5px;}
        .mc-banner b{color:#e7e7ea;font-weight:600;}
        .mc-banner .acc{color:rgb(var(--acc));}
        .mc-empty{margin:24px 16px;padding:16px 18px;border:1px dashed #2a2a33;border-radius:10px;color:#8b8b96;font:12.5px/1.6 Inter,sans-serif;}
        .mc-empty b{color:#e7e7ea;}
        .mc-promptwrap{position:relative;flex-shrink:0;}
        .mc-chiprow{display:none;gap:6px;padding:8px 12px 0;overflow-x:auto;scrollbar-width:none;border-top:1px solid #1b1b22;background:#09090d;}
        .mc-chiprow::-webkit-scrollbar{display:none;}
        .mc-chiprow button{flex-shrink:0;height:30px;padding:0 12px;border-radius:999px;border:1px solid #25252e;background:#0f0f15;color:#d4d4da;font:500 12px var(--mono);}
        .mc-chiprow button.fix{color:#7ee2b4;border-color:rgba(47,182,124,.45);}
        .mc-sugs{position:absolute;left:12px;right:12px;bottom:calc(100% + 6px);background:#0f0f15;border:1px solid #26262f;border-radius:12px;box-shadow:0 18px 40px -12px rgba(0,0,0,.8);padding:5px;display:none;max-height:320px;overflow-y:auto;z-index:3;}
        .mc-sugs.show{display:block;}
        .mc-sug{display:grid;grid-template-columns:auto minmax(0,1fr);gap:2px 12px;align-items:baseline;padding:7px 10px;border-radius:8px;cursor:pointer;}
        .mc-sug:hover,.mc-sug.on{background:rgba(var(--acc),.14);}
        .mc-sug .n{font:600 12.5px var(--mono);color:#fff;}
        .mc-sug .n em{font-style:normal;color:#6b6b76;font-weight:400;margin-left:6px;}
        .mc-sug .d{font-size:12px;color:#8b8b96;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
        .mc-sug.power .n{color:#f2877f;}.mc-sug.fix .n{color:#7ee2b4;}.mc-sug.arena .n{color:#f0c06a;}.mc-sug.alias .n{color:#a99ff7;}
        .mc-prompt{display:flex;align-items:center;gap:10px;padding:10px 16px;border-top:1px solid #1b1b22;background:#09090d;font:13px var(--mono);}
        .mc-ps{color:#5fd39f;white-space:nowrap;}
        .mc-ps b{color:rgb(var(--acc));font-weight:500;}
        #mc-root .mc-input,#mc-root .mc-input:focus{flex:1;min-width:0;height:auto;padding:0;margin:0;background:none!important;border:0!important;border-radius:0;box-shadow:none!important;outline:none!important;color:#fff;font:inherit;caret-color:rgb(var(--acc));}
        .mc-run{display:none;}
        .mc-hint{color:#4f4f5a;font-size:11px;white-space:nowrap;}
        .mc-statusbar{display:flex;align-items:center;gap:14px;padding:5px 16px;border-top:1px solid #15151b;background:#060609;font:500 11px var(--mono);color:#5d5d68;flex-shrink:0;overflow:hidden;white-space:nowrap;}
        .mc-statusbar b{color:#a1a1ab;font-weight:500;}
        .mc-statusbar .ok{color:#5fd39f;}.mc-statusbar .bad{color:#f2877f;}
        .mc-statusbar .r{margin-left:auto;}
        .mc-jump{position:absolute;right:22px;bottom:12px;display:none;z-index:2;}
        .mc-jump.show{display:inline-flex;}
        .mc-termwrap{position:relative;display:flex;flex-direction:column;min-height:0;flex:1;}
        .mc-modal{position:absolute;inset:0;z-index:5;display:none;align-items:center;justify-content:center;background:rgba(3,3,6,.72);backdrop-filter:blur(6px);padding:20px;}
        .mc-modal.show{display:flex;animation:mcIn .2s ease;}
        .mc-mbox{width:min(480px,100%);background:#0f0f15;border:1px solid #2a2a33;border-radius:16px;box-shadow:0 30px 80px -20px rgba(0,0,0,.9);overflow:hidden;}
        .mc-mhead{display:flex;gap:14px;align-items:center;padding:20px 22px 6px;}
        .mc-mico{width:44px;height:44px;border-radius:12px;display:grid;place-items:center;font-size:18px;flex-shrink:0;background:rgba(var(--acc),.15);color:rgb(var(--acc));}
        .mc-mico.danger{background:rgba(229,83,75,.15);color:#f2877f;}
        .mc-mhead h3{margin:0;font-size:17px;font-weight:650;}
        .mc-mbody{padding:8px 22px 18px;color:#a1a1ab;font-size:13.5px;line-height:1.55;}
        .mc-mbody b{color:#fff;}
        .mc-delays{display:flex;gap:6px;margin-top:14px;}
        .mc-delays button{flex:1;padding:8px 0;border-radius:8px;border:1px solid #26262f;background:#121218;color:#c8c8d0;font:500 12.5px var(--mono);cursor:pointer;}
        .mc-delays button.on{border-color:rgba(229,83,75,.6);background:rgba(229,83,75,.14);color:#fff;}
        .mc-mfoot{display:flex;justify-content:flex-end;gap:8px;padding:14px 22px;border-top:1px solid #1d1d25;background:#0b0b10;}
        .mc-mfoot .mc-btn{height:34px;padding:0 16px;}
        .mc-mfoot .mc-btn.dz{background:linear-gradient(135deg,#e5534b,#b4372f);border-color:transparent;color:#fff;}
        .mc-toasts{position:absolute;right:14px;top:62px;z-index:6;display:flex;flex-direction:column;gap:8px;pointer-events:none;}
        .mc-toast{pointer-events:auto;display:flex;align-items:center;gap:10px;padding:10px 14px;border-radius:10px;border:1px solid #2a2a33;background:#111117;box-shadow:0 14px 34px -10px rgba(0,0,0,.8);font-size:12.5px;animation:mcIn .2s ease;max-width:340px;}
        .mc-toast.ok i{color:#5fd39f;}.mc-toast.bad{border-color:rgba(229,83,75,.5);}.mc-toast.bad i{color:#f2877f;}
        .mc-scrim{display:none;}
        .mc-term{container-type:inline-size;container-name:mcterm;}
        @container mcterm (max-width:860px){
            .mc-tabs{flex-wrap:wrap;padding-right:6px;}
            .mc-tools{width:100%;margin-left:0;justify-content:flex-end;flex-wrap:wrap;border-top:1px solid #15151b;padding:6px 4px;}
            .mc-fwrap{margin-right:auto;flex:1 1 120px;min-width:100px;}
            .mc-fwrap .mc-filter{width:100%;}
            .mc-seg{flex-shrink:0;}
            .mc-hint{display:none;}
        }
        @container mcterm (max-width:520px){
            .mc-tools .opt,.mc-seg{display:none;}
            .mc-filter{width:120px;}
            .mc-ln{grid-template-columns:40px minmax(0,1fr);} .mc-ln .t{display:none;}
        }
        @media (max-width:1150px){.mc-body{grid-template-columns:270px minmax(0,1fr);}.mc-filter{width:140px;}}
        @media (max-width:900px){
            .mc-body{grid-template-columns:minmax(0,1fr)!important;}
            .mc-side{display:flex!important;position:absolute;left:0;top:0;bottom:0;width:min(320px,86%);z-index:4;transform:translateX(-102%);transition:transform .22s cubic-bezier(.2,.8,.2,1);background:#09090d;box-shadow:20px 0 50px -10px rgba(0,0,0,.8);}
            #mc-root.side-open .mc-side{transform:none;}
            #mc-root.side-open .mc-scrim{display:block;position:absolute;inset:0;z-index:3;background:rgba(0,0,0,.5);}
            .mc-hint,#mc-clock,.mc-btn .lbl,#mc-scan{display:none!important;}
            .mc-chiprow{display:flex;}
            .mc-ln{grid-template-columns:58px 40px minmax(0,1fr);padding:0 10px;}
            #mc-root.notime .mc-ln{grid-template-columns:40px minmax(0,1fr);}
            .mc-block{margin:8px 10px;}
            .mc-filter{width:110px;}
            .mc-run{display:inline-flex;}
        }
        @media (max-width:600px){
            .mc-top{padding:8px 10px;gap:8px;}
            .mc-sub,#mc-live-t{display:none;}
            .mc-chip#mc-live{padding:0 9px;}
            .mc-seg{display:none;}
            .mc-tools .mc-btn.opt{display:none;}
            .mc-ln .t{display:none;}
            .mc-ln{grid-template-columns:36px minmax(0,1fr);}
            .mc-ps{display:none;}
            .mc-prompt{padding:10px 12px;font-size:16px;}
            .mc-statusbar .hide-s{display:none;}
            .mc-toasts{left:10px;right:10px;}
            .mc-mfoot{flex-direction:column-reverse;}
            .mc-mfoot .mc-btn{justify-content:center;}
        }
        `;
        var s = document.createElement('style');
        s.id = 'mc-styles';
        s.textContent = css;
        document.head.appendChild(s);
    }

    function buildDom() {
        if (R) return;
        R = document.createElement('div');
        R.id = 'mc-root';
        R.setAttribute('role', 'region');
        R.setAttribute('aria-label', 'Master Terminal');
        R.innerHTML = `
            <div class="mc-top">
                <button class="mc-btn icon" id="mc-sidebtn" title="Services & quick actions" aria-label="Toggle side panel"><i class="fas fa-table-columns"></i></button>
                <div class="mc-brand">
                    <div class="mc-mark">&gt;_</div>
                    <div style="min-width:0"><div class="mc-title">Master Terminal</div><div class="mc-sub" id="mc-host">connecting…</div></div>
                </div>
                <div class="mc-top-r">
                    <span class="mc-chip" id="mc-live" title="Streaming status"><span class="d"></span><span id="mc-live-t">Live</span></span>
                    <span class="mc-chip" id="mc-clock">--:--:--</span>
                    <button class="mc-btn pri" data-run="fix" title="Restart crashed services, refresh GGLeap, repair databases"><i class="fas fa-wand-magic-sparkles"></i><span class="lbl"> Quick Fix</span></button>
                    <button class="mc-btn" id="mc-scan" title="Endpoint-by-endpoint diagnostics scan"><i class="fas fa-stethoscope"></i><span class="lbl"> Deep Scan</span></button>
                    <button class="mc-btn icon" id="mc-full" title="Full screen" aria-label="Full screen"><i class="fas fa-expand"></i></button>
                    <button class="mc-btn icon" id="mc-close" title="Close (Esc)" aria-label="Close"><i class="fas fa-xmark"></i></button>
                </div>
            </div>
            <div class="mc-power" id="mc-power"><i class="fas fa-power-off"></i><span id="mc-power-t"></span><button class="mc-btn" data-run="cancel"><i class="fas fa-ban"></i> Cancel</button></div>
            <div class="mc-body">
                <div class="mc-scrim" id="mc-scrim"></div>
                <aside class="mc-side" id="mc-side">
                    <div><div class="mc-h"><span>Quick actions</span></div>
                        <div class="mc-qa">
                            <button class="big" data-run="fix"><i class="fas fa-wand-magic-sparkles"></i><span>Quick Fix<small>Find and repair common problems automatically</small></span></button>
                            <button data-run="health"><i class="fas fa-heart-pulse"></i><span>Health check</span></button>
                            <button data-run="errors"><i class="fas fa-bug"></i><span>Recent errors</span></button>
                            <button data-run="stats"><i class="fas fa-chart-simple"></i><span>Today's stats</span></button>
                            <button data-run="net"><i class="fas fa-wifi"></i><span>Network test</span></button>
                            <button data-run="kiosks"><i class="fas fa-tablet-screen-button"></i><span>Kiosks</span></button>
                            <button data-run="sessions"><i class="fas fa-desktop"></i><span>Who's on</span></button>
                            <button data-run="backup"><i class="fas fa-box-archive"></i><span>Back up data</span></button>
                            <button data-run="signage reload"><i class="fas fa-tv"></i><span>Reload TVs</span></button>
                        </div></div>
                    <div><div class="mc-h"><span>Pinned</span><b id="mc-pin-n"></b></div><div class="mc-pins" id="mc-pins"></div></div>
                    <div><div class="mc-h"><span>Services</span><b id="mc-svc-count">–</b></div><div id="mc-svcs"></div></div>
                    <div><div class="mc-h"><span>Server</span><b id="mc-boot"></b></div><div id="mc-host-meters"></div>
                        <div class="mc-qa" style="margin-top:8px">
                            <button class="pw" data-run="reboot"><i class="fas fa-power-off"></i><span>Reboot server</span></button>
                            <button class="pw" data-run="shutdown"><i class="fas fa-plug-circle-xmark"></i><span>Shut down</span></button>
                        </div></div>
                    <div><div class="mc-h"><span>Signals</span></div><div id="mc-sigs"></div></div>
                </aside>
                <section class="mc-term">
                    <div class="mc-tabs">
                        <div class="mc-tabscroll">
                            <button class="mc-tab on" data-view="lionbytegg"><i class="fas fa-robot"></i> Bot <span class="c" id="mc-c-lionbytegg"></span></button>
                            <button class="mc-tab" data-view="nova"><i class="fas fa-server"></i> Nova <span class="c" id="mc-c-nova"></span></button>
                            <button class="mc-tab" data-view="all"><i class="fas fa-layer-group"></i> Combined</button>
                            <button class="mc-tab" data-view="cmds"><i class="fas fa-terminal"></i> Commands <span class="c" id="mc-c-cmds"></span></button>
                        </div>
                        <div class="mc-tools">
                            <div class="mc-fwrap"><i class="fas fa-filter"></i><input class="mc-filter" id="mc-filter" placeholder="filter" autocomplete="off" spellcheck="false" aria-label="Filter output"><span class="n" id="mc-fn"></span></div>
                            <div class="mc-seg" role="group" aria-label="Level"><button data-lv="all" class="on">all</button><button data-lv="warn">warn</button><button data-lv="err">err</button></div>
                            <button class="mc-btn icon" id="mc-pause" title="Pause the live stream"><i class="fas fa-pause"></i></button>
                            <button class="mc-btn icon on" id="mc-follow" title="Auto-scroll to new output"><i class="fas fa-arrow-down"></i></button>
                            <button class="mc-btn icon opt" id="mc-time" title="Show / hide timestamps"><i class="fas fa-clock"></i></button>
                            <button class="mc-btn icon opt" id="mc-wrap" title="Wrap long lines"><i class="fas fa-arrow-turn-down"></i></button>
                            <button class="mc-btn icon opt" id="mc-fminus" title="Smaller text"><i class="fas fa-minus"></i></button>
                            <button class="mc-btn icon opt" id="mc-fplus" title="Bigger text"><i class="fas fa-plus"></i></button>
                            <button class="mc-btn icon opt" id="mc-dl" title="Download what's on screen"><i class="fas fa-download"></i></button>
                            <button class="mc-btn icon" id="mc-clear" title="Clear the screen (Ctrl+L)"><i class="fas fa-eraser"></i></button>
                        </div>
                    </div>
                    <div class="mc-termwrap">
                        <div class="mc-screen" id="mc-screen" tabindex="0" aria-live="off"></div>
                        <button class="mc-btn mc-jump" id="mc-jump"><i class="fas fa-arrow-down"></i> New output</button>
                        <div class="mc-modal" id="mc-modal"><div class="mc-mbox" id="mc-mbox"></div></div>
                    </div>
                    <div class="mc-promptwrap">
                        <div class="mc-sugs" id="mc-sugs" role="listbox"></div>
                        <div class="mc-chiprow" id="mc-chiprow"></div>
                        <div class="mc-prompt">
                            <span class="mc-ps">admin@lionbytegg <b>~</b> ❯</span>
                            <input class="mc-input" id="mc-input" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="send" placeholder="type a command, or “help”" aria-label="Terminal command">
                            <button class="mc-btn pri mc-run" id="mc-go" aria-label="Run"><i class="fas fa-arrow-right"></i></button>
                            <span class="mc-hint">Tab complete · ↑↓ history · Ctrl+L clear</span>
                        </div>
                    </div>
                    <div class="mc-statusbar" id="mc-statusbar"></div>
                </section>
            </div>
            <div class="mc-toasts" id="mc-toasts"></div>`;

        $('mc-close').onclick = close;
        $('mc-full').onclick = function () { st.mode === 'overlay' && st.home ? dock() : popOut(); };
        $('mc-scan').onclick = function () { if (st.mode === 'overlay') close(); if (window.diagnostics) window.diagnostics.openDiagnostics(); };
        $('mc-sidebtn').onclick = toggleSide;
        $('mc-scrim').onclick = function () { setSide(false); };
        R.querySelectorAll('.mc-tab').forEach(function (b) { b.onclick = function () { setView(b.dataset.view); }; });
        $('mc-filter').oninput = function (e) { st.filter = e.target.value.trim().toLowerCase(); render(true); };
        R.querySelectorAll('.mc-seg button').forEach(function (b) { b.onclick = function () { setLevel(b.dataset.lv); }; });
        $('mc-pause').onclick = function () { setPaused(!st.paused); };
        $('mc-follow').onclick = function () { setFollow(!st.follow); };
        $('mc-jump').onclick = function () { setFollow(true); };
        $('mc-time').onclick = function () { st.showTime = !st.showTime; save('mc_time', st.showTime); applyPrefs(); };
        $('mc-wrap').onclick = function () { st.wrap = !st.wrap; save('mc_wrap', st.wrap); applyPrefs(); };
        $('mc-fminus').onclick = function () { setFont(st.font - 1); };
        $('mc-fplus').onclick = function () { setFont(st.font + 1); };
        $('mc-clear').onclick = clearScreen;
        $('mc-dl').onclick = download;
        $('mc-go').onclick = function () { var i = $('mc-input'); hideSugs(); run(i.value); i.value = ''; i.focus(); };
        R.addEventListener('click', function (e) {
            var r = e.target.closest('[data-run]');
            if (r) { e.preventDefault(); e.stopPropagation(); if (window.innerWidth <= 900) setSide(false); run(r.dataset.run); return; }
            var fl = e.target.closest('[data-fill]');
            if (fl) { e.preventDefault(); var inp = $('mc-input'); inp.value = fl.dataset.fill; hideSugs(); inp.focus(); return; }
            var ba = e.target.closest('[data-ba]');
            if (ba) { blockAction(+ba.dataset.i, ba.dataset.ba, ba); return; }
            var up = e.target.closest('[data-unpin]');
            if (up) { e.stopPropagation(); unpin(up.dataset.unpin); return; }
            var sg = e.target.closest('[data-sug]');
            if (sg) { var inp2 = $('mc-input'); inp2.value = sg.dataset.sug + ' '; hideSugs(); inp2.focus(); }
        });
        var scr = $('mc-screen');
        scr.addEventListener('scroll', function () {
            var atBottom = scr.scrollHeight - scr.scrollTop - scr.clientHeight < 40;
            if (!atBottom && st.follow) setFollow(false, true);
            if (atBottom && !st.follow) setFollow(true, true);
        });
        var inp = $('mc-input');
        inp.addEventListener('keydown', onKey);
        inp.addEventListener('input', showSugs);
        inp.addEventListener('blur', function () { setTimeout(hideSugs, 150); });
        R.addEventListener('keydown', function (e) {
            if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') { e.preventDefault(); $('mc-filter').focus(); $('mc-filter').select(); }
            else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); $('mc-input').focus(); }
            else if ((e.ctrlKey || e.metaKey) && (e.key === '=' || e.key === '+')) { e.preventDefault(); setFont(st.font + 1); }
            else if ((e.ctrlKey || e.metaKey) && e.key === '-') { e.preventDefault(); setFont(st.font - 1); }
        });
        R.addEventListener('mousedown', function (e) {
            if (e.target.closest('.mc-screen') && !e.target.closest('a,button') && !window.getSelection().toString() && window.innerWidth > 900)
                setTimeout(function () { if (!window.getSelection().toString()) inp.focus(); }, 0);
        });
        applyPrefs(); renderPins();
    }

    function applyPrefs() {
        if (!R) return;
        R.style.setProperty('--fs', st.font + 'px');
        R.classList.toggle('notime', !st.showTime);
        R.classList.toggle('nowrap', !st.wrap);
        $('mc-time').classList.toggle('on', st.showTime);
        $('mc-wrap').classList.toggle('on', st.wrap);
    }
    function setFont(v) { st.font = Math.max(10, Math.min(20, v)); save('mc_font', st.font); applyPrefs(); }
    function setSide(on) { st.sideOpen = on; if (!R) return; if (window.innerWidth <= 900) { R.classList.toggle('side-open', on); R.classList.remove('noside'); } else { R.classList.toggle('noside', !on); save('mc_side', on); } $('mc-sidebtn').classList.toggle('on', on); }
    function toggleSide() { setSide(window.innerWidth <= 900 ? !R.classList.contains('side-open') : R.classList.contains('noside')); }
    function setLevel(lv) { st.level = lv; R.querySelectorAll('.mc-seg button').forEach(function (b) { b.classList.toggle('on', b.dataset.lv === lv); }); render(true); }
    function setPaused(p) {
        st.paused = p;
        $('mc-pause').classList.toggle('on', p);
        $('mc-pause').innerHTML = p ? '<i class="fas fa-play"></i>' : '<i class="fas fa-pause"></i>';
        if (!p) ['lionbytegg', 'nova'].forEach(function (s) { var q = st.pending[s]; st.pending[s] = []; if (q.length) appendLines(s, q); });
        liveChip();
    }

    function setFollow(on, silent) {
        st.follow = on;
        $('mc-follow').classList.toggle('on', on);
        $('mc-jump').classList.toggle('show', !on);
        if (on && !silent) { var s = $('mc-screen'); s.scrollTop = s.scrollHeight; }
        if (on) $('mc-jump').classList.remove('show');
    }

    function setView(v) {
        st.view = v;
        R.querySelectorAll('.mc-tab').forEach(function (b) { b.classList.toggle('on', b.dataset.view === v); });
        render(true);
        setFollow(true);
    }

    // ---- Highlighting ----
    var ERR_RX = /\b(Traceback|Exception|ERROR|Error|error|failed|Failed|FAILED|refused|timed out|CRITICAL)\b/;
    var WARN_RX = /\b(WARN(?:ING)?|Warning|warning|rate.?limited|stale|SLOW)\b/;
    function lvOf(l) { return (ERR_RX.test(l.text || '') || l.lvl === 'ERR' && ERR_RX.test(l.text || '')) ? 'err' : WARN_RX.test(l.text || '') ? 'warn' : ''; }
    function highlight(text) {
        var h = esc(text);
        h = h.replace(/^(\s*)\[([A-Za-z0-9 _:./-]{2,24})\]/, function (_, sp, tag) {
            return sp + '<span class="mc-tag" style="color:hsl(' + hue(tag) + ' 70% 68%)">[' + tag + ']</span>';
        });
        h = h.replace(/\b(Traceback|Exception|ERROR|Error|error|failed|Failed|FAILED|refused|timed out|CRITICAL)\b/g, '<span class="mc-err">$1</span>');
        h = h.replace(/\b(WARN(?:ING)?|Warning|warning|rate.?limited|stale|SLOW)\b/g, '<span class="mc-warn">$1</span>');
        h = h.replace(/\b(OK|ready|Ready|connected|Connected|success|Success|online|Online|Logged in as)\b/g, '<span class="mc-ok">$1</span>');
        if (st.filter && st.filter.length > 1) {
            var rx = new RegExp('(' + st.filter.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/&/g, '&amp;').replace(/</g, '&lt;') + ')(?![^<]*>)', 'gi');
            h = h.replace(rx, '<mark>$1</mark>');
        }
        return h;
    }

    function lineHTML(l, src, fresh) {
        var lv = lvOf(l);
        return '<div class="mc-ln ' + esc(l.lvl) + (lv ? ' lv-' + lv : '') + (fresh ? ' new' : '') + '"><span class="t">' + esc(l.t) + '</span><span class="s ' + (src === 'nova' ? 'nova">NOVA' : 'bot">BOT') + '</span><span class="x">' + highlight(l.text) + '</span></div>';
    }

    function blockHTML(c, i) {
        var body;
        if (c.running) body = '<span class="dim"><span class="mc-spin"></span>running…</span>';
        else if (c.html) body = c.html;
        else body = c.lines.length ? c.lines.map(function (r) { return '<span class="' + esc(r.cls || '') + '">' + esc(r.text) + '</span>'; }).join('\n') : '<span class="dim">(no output)</span>';
        var pinned = st.pins.indexOf(c.cmd) >= 0;
        return '<div class="mc-block' + (c.running ? ' run' : '') + (c.watch ? ' watch' : '') + (c.collapsed ? ' collapsed' : '') + '"><div class="mc-block-h"><span class="p">' + (c.watch ? '<i class="fas fa-eye"></i>' : '❯') + '</span><span class="cmd">' + esc(c.cmd) + '</span><span class="w">' + esc(c.at) + '</span>' +
            (c.running ? '' : (c.local ? '' : '<button class="ab" data-ba="rerun" data-i="' + i + '" title="Run again"><i class="fas fa-rotate-right"></i></button><button class="ab' + (pinned ? ' on' : '') + '" data-ba="pin" data-i="' + i + '" title="' + (pinned ? 'Unpin' : 'Pin as a button') + '"><i class="fas fa-thumbtack"></i></button>') +
                '<button class="ab" data-ba="copy" data-i="' + i + '" title="Copy output"><i class="fas fa-copy"></i></button><button class="ab" data-ba="fold" data-i="' + i + '" title="Collapse"><i class="fas fa-chevron-' + (c.collapsed ? 'down' : 'up') + '"></i></button>') +
            '</div><div class="mc-block-b">' + body + '</div></div>';
    }

    function passes(l) {
        if (st.filter && (l.text || '').toLowerCase().indexOf(st.filter) < 0) return false;
        if (st.level !== 'all') { var lv = lvOf(l); if (st.level === 'err' ? lv !== 'err' : !lv) return false; }
        return true;
    }
    function visible(src) { return st.buf[src].filter(passes); }

    function render(full) {
        var scr = $('mc-screen');
        if (!scr) return;
        var html = [];
        var cmdsOnly = st.view === 'cmds';
        if (!cmdsOnly) html.push('<div class="mc-banner"><span class="acc">●</span> Connected to <b>' + esc(st.host || 'LionByteGG server') + '</b>. Live output from the LionByteGG bot and Nova. Type <b>help</b> for every command.</div>');
        var srcs = cmdsOnly ? [] : st.view === 'all' ? ['lionbytegg', 'nova'] : [st.view];
        srcs.forEach(function (src) {
            if (st.missing[src] && !st.buf[src].length) {
                html.push('<div class="mc-empty"><b>' + esc(SOURCES[src]) + '</b> hasn\'t written any console output here yet. ' +
                    (src === 'lionbytegg' ? 'Capture starts the next time the bot restarts.' : 'Nova starts streaming here after its next restart.') + '</div>');
            }
        });
        var rows = [];
        srcs.forEach(function (src) { visible(src).forEach(function (l) { rows.push({ l: l, src: src }); }); });
        if (st.view === 'all') rows.sort(function (a, b) { return (a.l.d + a.l.t + (a.l.seq || 0)).localeCompare(b.l.d + b.l.t + (b.l.seq || 0)); });
        var shown = rows.slice(-1500);
        shown.forEach(function (r) { html.push(lineHTML(r.l, r.src, false)); });
        if (cmdsOnly && !st.cmdlog.length) html.push('<div class="mc-empty">No commands yet. Try <b>status</b>, <b>stats</b> or <b>help</b>.</div>');
        st.cmdlog.forEach(function (c, i) { html.push(blockHTML(c, i)); });
        scr.innerHTML = html.join('');
        if (st.follow) scr.scrollTop = scr.scrollHeight;
        ['lionbytegg', 'nova'].forEach(function (s) { var c = $('mc-c-' + s); if (c) c.textContent = st.buf[s].length ? st.buf[s].length.toLocaleString() : ''; });
        var cc = $('mc-c-cmds'); if (cc) cc.textContent = st.cmdlog.length || '';
        var fn = $('mc-fn'); if (fn) fn.textContent = (st.filter || st.level !== 'all') && !cmdsOnly ? rows.length.toLocaleString() : '';
    }

    function appendLines(src, lines) {
        if (!lines.length) return;
        if (st.paused) { Array.prototype.push.apply(st.pending[src], lines); liveChip(); return; }
        var buf = st.buf[src];
        lines.forEach(function (l, i) { l.seq = Date.now() + i; buf.push(l); });
        if (buf.length > MAX_LINES) buf.splice(0, buf.length - MAX_LINES);
        var shown = st.view === src || st.view === 'all';
        var c = $('mc-c-' + src); if (c) c.textContent = buf.length.toLocaleString();
        if (!shown) return;
        if (st.cmdlog.length || st.view === 'all' || st.level !== 'all' || st.filter) { render(); return; }
        var scr = $('mc-screen');
        var html = lines.filter(passes).map(function (l) { return lineHTML(l, src, true); }).join('');
        if (!html) return;
        scr.insertAdjacentHTML('beforeend', html);
        while (scr.childElementCount > 1600) scr.removeChild(scr.children[1]);
        if (st.follow) scr.scrollTop = scr.scrollHeight;
        else $('mc-jump').classList.add('show');
    }

    function clearScreen() { st.buf.lionbytegg = []; st.buf.nova = []; st.cmdlog = st.cmdlog.filter(function (c) { return c.watch; }); render(true); }

    function download() {
        var srcs = st.view === 'cmds' ? [] : st.view === 'all' ? ['lionbytegg', 'nova'] : [st.view];
        var lines = [];
        srcs.forEach(function (s) { visible(s).forEach(function (l) { lines.push((l.d || '') + ' ' + l.t + ' ' + (s === 'nova' ? 'NOVA' : 'BOT ') + ' ' + l.text); }); });
        lines.sort();
        st.cmdlog.forEach(function (c) { lines.push('', '> ' + c.cmd + '   (' + c.at + ')'); (c.lines || []).forEach(function (r) { lines.push(r.text); }); });
        var a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([lines.join('\r\n')], { type: 'text/plain' }));
        a.download = 'lionbyte-terminal-' + new Date().toISOString().slice(0, 19).replace(/[T:]/g, '-') + '.txt';
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
    }

    function copyText(txt, btn) {
        var done = function () { if (btn) { btn.innerHTML = '<i class="fas fa-check"></i>'; setTimeout(function () { btn.innerHTML = '<i class="fas fa-copy"></i>'; }, 1200); } else toast('Copied', 'ok'); };
        if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(txt).then(done, function () { });
        else { var t = document.createElement('textarea'); t.value = txt; document.body.appendChild(t); t.select(); try { document.execCommand('copy'); done(); } catch (e) { } t.remove(); }
    }
    function blockText(c) { return '> ' + c.cmd + '\n' + (c.lines || []).map(function (r) { return r.text; }).join('\n'); }

    function blockAction(i, act, btn) {
        var c = st.cmdlog[i]; if (!c) return;
        if (act === 'copy') copyText(blockText(c), btn);
        else if (act === 'rerun') run(c.cmd, { noHistory: true });
        else if (act === 'pin') { st.pins.indexOf(c.cmd) >= 0 ? unpin(c.cmd) : pin(c.cmd); render(); }
        else if (act === 'fold') { c.collapsed = !c.collapsed; render(); }
    }

    // ---- Pins ----
    function renderPins() {
        var box = $('mc-pins'); if (!box) return;
        box.innerHTML = st.pins.length ? st.pins.map(function (p) { return '<span class="mc-pin" data-run="' + esc(p) + '" title="Run ' + esc(p) + '">' + esc(p) + '<span class="x" data-unpin="' + esc(p) + '" title="Unpin">✕</span></span>'; }).join('')
            : '<span style="color:#5d5d68;font-size:12px;padding:0 4px">Pin any command with the 📌 on its output.</span>';
        $('mc-pin-n').textContent = st.pins.length || '';
        var row = $('mc-chiprow');
        if (row) row.innerHTML = '<button class="fix" data-run="fix"><i class="fas fa-wand-magic-sparkles"></i> fix</button>' + st.pins.map(function (p) { return '<button data-run="' + esc(p) + '">' + esc(p) + '</button>'; }).join('') + '<button data-run="help">help</button>';
    }
    function pin(c) { if (st.pins.indexOf(c) < 0) { st.pins.push(c); if (st.pins.length > 16) st.pins.shift(); save('mc_pins', st.pins); renderPins(); toast('Pinned “' + c + '”', 'ok'); } }
    function unpin(c) { st.pins = st.pins.filter(function (x) { return x !== c; }); save('mc_pins', st.pins); renderPins(); }

    // ---- Toasts ----
    function toast(msg, kind) {
        var box = $('mc-toasts'); if (!box) return;
        var t = document.createElement('div');
        t.className = 'mc-toast ' + (kind || '');
        t.innerHTML = '<i class="fas ' + (kind === 'bad' ? 'fa-circle-exclamation' : 'fa-circle-check') + '"></i><span>' + esc(msg) + '</span>';
        box.appendChild(t);
        setTimeout(function () { t.style.transition = 'opacity .3s'; t.style.opacity = '0'; setTimeout(function () { t.remove(); }, 300); }, kind === 'bad' ? 6000 : 3000);
    }

    // ---- Polling ----
    function active() { return R && R.isConnected && (st.mode === 'overlay' ? R.classList.contains('show') : st.mode === 'embed'); }
    async function pollLogs(src) {
        if (!active()) return;
        try {
            var r = await fetch('/api/console/logs?source=' + src + '&offset=' + st.offsets[src], { cache: 'no-store' });
            if (!r.ok) throw new Error('HTTP ' + r.status);
            var d = await r.json();
            st.missing[src] = !!d.missing;
            st.offsets[src] = d.offset;
            if (d.reset) { st.buf[src] = []; st.pending[src] = []; var p = st.paused; st.paused = false; appendLines(src, d.lines || []); st.paused = p; render(); }
            else appendLines(src, d.lines || []);
            st.lastOk = Date.now();
        } catch (e) { }
    }

    async function pollOverview() {
        if (!active()) { if (R && !R.isConnected) stopTimers(); return; }
        var t0 = performance.now();
        try {
            var r = await fetch('/api/console/overview', { cache: 'no-store' });
            if (!r.ok) throw new Error('HTTP ' + r.status);
            var d = await r.json();
            st.lastOk = Date.now(); st.latency = Math.round(performance.now() - t0);
            st.host = d.host && d.host.host;
            $('mc-host').textContent = (d.host.host || 'server') + ' · Nova ' + d.version + ' · ' + (d.host.os || '');
            renderServices(d.services);
            renderHost(d.host);
            renderSignals(d.beats);
            renderStatus(d);
            st.power = d.power ? { action: d.power.action, at: Date.now() + d.power.in_s * 1000, by: d.power.by } : null;
            tickPower();
        } catch (e) { }
        liveChip();
    }
    function liveChip() {
        var live = $('mc-live'); if (!live) return;
        var ok = Date.now() - st.lastOk < 8000, q = st.pending.lionbytegg.length + st.pending.nova.length;
        live.classList.toggle('bad', !ok); live.classList.toggle('paused', ok && st.paused);
        $('mc-live-t').textContent = !ok ? 'Reconnecting…' : st.paused ? 'Paused' + (q ? ' · ' + q + ' new' : '') : 'Live';
    }

    function tickPower() {
        var bar = $('mc-power'); if (!bar) return;
        var p = st.power, left = p ? Math.max(0, Math.round((p.at - Date.now()) / 1000)) : 0;
        bar.classList.toggle('show', !!p && left > 0);
        if (p && left > 0) $('mc-power-t').innerHTML = 'Server <b>' + (p.action === 'reboot' ? 'reboot' : 'shutdown') + '</b> in <b>' + Math.floor(left / 60) + ':' + String(left % 60).padStart(2, '0') + '</b>' + (p.by ? ' · requested by ' + esc(p.by) : '');
    }

    function spark(id, v) {
        var h = st.cpuHist[id] = (st.cpuHist[id] || []);
        if (v != null) h.push(v);
        if (h.length > 40) h.shift();
        if (v != null && h.length === 1) h.unshift(v);
        if (h.length < 2) return '<svg class="spark" viewBox="0 0 100 22" preserveAspectRatio="none"><line x1="0" y1="20" x2="100" y2="20" style="stroke:#26262f;stroke-dasharray:2 3" vector-effect="non-scaling-stroke"/></svg>';
        var max = Math.max(5, Math.max.apply(null, h));
        var pts = h.map(function (y, i) { return (i / (h.length - 1) * 100).toFixed(1) + ',' + (20 - y / max * 18).toFixed(1); }).join(' ');
        return '<svg class="spark" viewBox="0 0 100 22" preserveAspectRatio="none"><polyline points="0,22 ' + pts + ' 100,22" style="fill:rgba(var(--primary-rgb,124,108,242),.13);stroke:none"/><polyline points="' + pts + '" style="fill:none;stroke:rgb(var(--primary-rgb,124,108,242));stroke-width:1.4" vector-effect="non-scaling-stroke"/></svg>';
    }

    function renderServices(list) {
        var up = list.filter(function (s) { return s.running; }).length;
        $('mc-svc-count').textContent = up + '/' + list.length + ' running';
        list.forEach(function (s) {
            var was = st.svcState[s.id];
            if (was !== undefined && was !== s.running) toast(s.name + (s.running ? ' is back online' : ' went offline'), s.running ? 'ok' : 'bad');
            st.svcState[s.id] = s.running;
        });
        $('mc-svcs').innerHTML = list.map(function (s) {
            var clickable = !!s.log, sel = clickable && st.view === s.log;
            var cpu = s.cpu == null ? '…' : s.cpu + '%', act = s.running ? 'restart' : 'start';
            return '<div class="mc-svc ' + (s.running ? 'up' : 'down') + (clickable ? ' clickable' : '') + (sel ? ' sel' : '') + '"' + (clickable ? ' data-log="' + esc(s.log) + '" title="Show its console"' : '') + '>' +
                '<span class="dot"></span><div style="min-width:0"><div class="nm">' + esc(s.name) + '</div><div class="rl">' + esc(s.role) + '</div></div>' +
                '<div class="st">' + (s.running ? cpu : 'offline') + '<button class="rs" data-run="' + act + ' ' + esc(s.id) + '" title="' + (s.running ? 'Restart ' : 'Start ') + esc(s.name) + '" aria-label="' + (s.running ? 'Restart ' : 'Start ') + esc(s.name) + '"><i class="fas ' + (s.running ? 'fa-rotate-right' : 'fa-play') + '"></i></button></div>' +
                (s.running ? spark(s.id, s.cpu) + '<div class="meta"><span>pid <b>' + s.pid + '</b></span><span><b>' + s.mem_mb + '</b> MB</span><span>up <b>' + dur(s.uptime_s) + '</b></span></div>' : '') +
                '</div>';
        }).join('');
        $('mc-svcs').querySelectorAll('[data-log]').forEach(function (el) { el.onclick = function (e) { if (!e.target.closest('[data-run]')) { setView(el.dataset.log); if (window.innerWidth <= 900) setSide(false); } }; });
        st.svcUp = up; st.svcTotal = list.length;
    }

    function meter(label, pct, detail) {
        var cls = pct >= 90 ? 'bad' : pct >= 75 ? 'warn' : '';
        return '<div class="mc-meter"><div class="mc-meter-top"><span>' + label + ' <span style="color:#5d5d68">' + esc(detail || '') + '</span></span><b>' + Math.round(pct) + '%</b></div><div class="mc-bar"><i class="' + cls + '" style="width:' + Math.min(100, pct) + '%"></i></div></div>';
    }

    function renderHost(h) {
        st.hostInfo = h;
        if (!h || h.cpu == null) { $('mc-host-meters').innerHTML = '<div class="mc-sig"><span class="l">Host metrics unavailable</span></div>'; return; }
        $('mc-boot').textContent = 'up ' + dur(h.boot_s);
        $('mc-host-meters').innerHTML = meter('CPU', h.cpu, h.cores + ' cores') + meter('Memory', h.ram_pct, h.ram_used_gb + '/' + h.ram_total_gb + ' GB') + meter('Disk', h.disk_pct, h.disk_free_gb + ' GB free');
    }

    function renderStatus() {
        var b = $('mc-statusbar'); if (!b) return;
        var h = st.hostInfo || {};
        var allUp = st.svcUp === st.svcTotal;
        b.innerHTML = '<span class="' + (allUp ? 'ok' : 'bad') + '">● ' + (st.svcUp == null ? '–' : st.svcUp + '/' + st.svcTotal) + ' services</span>' +
            (h.cpu != null ? '<span>CPU <b>' + Math.round(h.cpu) + '%</b></span><span>RAM <b>' + Math.round(h.ram_pct) + '%</b></span><span class="hide-s">Disk <b>' + Math.round(h.disk_pct) + '%</b></span>' : '') +
            (st.watch ? '<span class="ok hide-s"><i class="fas fa-eye"></i> watching “' + esc(st.watch.cmd) + '” every ' + st.watch.sec + 's</span>' : '') +
            '<span class="r hide-s">' + (st.latency != null ? 'poll <b>' + st.latency + ' ms</b> · ' : '') + 'font <b>' + st.font + '</b></span>';
    }

    function sig(icon, label, value, cls) {
        return '<div class="mc-sig"><i class="fas ' + icon + '"></i><span class="l">' + label + '</span><span class="v ' + (cls || '') + '">' + esc(value) + '</span></div>';
    }

    function renderSignals(b) {
        var out = [];
        var age = b.bot && b.bot.age_s;
        out.push(sig('fa-heart-pulse', 'Bot heartbeat', age == null ? 'none' : dur(age) + ' ago', age != null && age < 120 ? 'ok' : 'warn'));
        if (b.bot && b.bot.latency_ms != null) out.push(sig('fa-satellite-dish', 'Discord latency', b.bot.latency_ms + ' ms', b.bot.latency_ms < 250 ? 'ok' : 'warn'));
        if (b.ggleap) {
            var pct = b.ggleap.limit ? Math.round(b.ggleap.used / b.ggleap.limit * 100) : 0;
            out.push(sig('fa-gauge-high', 'GGLeap budget', b.ggleap.used.toLocaleString() + ' · ' + pct + '%', pct < 80 ? 'ok' : 'warn'));
            out.push(sig('fa-database', 'GGLeap cache', b.ggleap.fresh ? 'fresh' : 'stale', b.ggleap.fresh ? 'ok' : 'warn'));
        }
        if (b.arena && b.arena.kiosks != null) {
            out.push(sig('fa-door-open', 'Arena', b.arena.open ? 'open' : 'closed', b.arena.open ? 'ok' : ''));
            out.push(sig('fa-tablet-screen-button', 'Kiosks online', b.arena.kiosks_online + '/' + b.arena.kiosks, b.arena.kiosks_online === b.arena.kiosks ? 'ok' : 'warn'));
            out.push(sig('fa-users', 'Active sessions', String(b.arena.sessions)));
        }
        Object.keys(SOURCES).forEach(function (s) {
            var lg = b.logs && b.logs[s];
            out.push(sig('fa-terminal', SOURCES[s] + ' log', lg ? 'last line ' + dur(lg.age_s) + ' ago' : 'not captured yet', lg ? 'ok' : 'warn'));
        });
        $('mc-sigs').innerHTML = out.join('');
    }

    // ---- Suggestions ----
    function matches(v) {
        v = v.trim().toLowerCase();
        if (!v || v.indexOf(' ') >= 0) return [];
        var al = Object.keys(st.aliases).filter(function (a) { return a.indexOf(v) === 0; }).map(function (a) { return [a, '', '→ ' + st.aliases[a], 'alias']; });
        return al.concat(CMDS.filter(function (c) { return c[0].indexOf(v) === 0 || (v.length > 2 && c[2].toLowerCase().indexOf(v) >= 0); })).slice(0, 9);
    }
    function showSugs() {
        var m = matches($('mc-input').value), box = $('mc-sugs');
        st.sugIdx = -1;
        if (!m.length || (m.length === 1 && m[0][0] === $('mc-input').value.trim().toLowerCase())) { hideSugs(); return; }
        box.innerHTML = m.map(function (c) {
            return '<div class="mc-sug ' + c[3] + '" role="option" data-sug="' + esc(c[0]) + '"><span class="n">' + esc(c[0]) + (c[1] ? '<em>' + esc(c[1]) + '</em>' : '') + '</span><span class="d">' + esc(c[2]) + '</span></div>';
        }).join('');
        box.classList.add('show');
    }
    function hideSugs() { var b = $('mc-sugs'); if (b) b.classList.remove('show'); st.sugIdx = -1; }
    function sugMove(step) {
        var items = $('mc-sugs').querySelectorAll('.mc-sug');
        if (!items.length) return false;
        st.sugIdx = (st.sugIdx + step + items.length) % items.length;
        items.forEach(function (x, i) { x.classList.toggle('on', i === st.sugIdx); });
        items[st.sugIdx].scrollIntoView({ block: 'nearest' });
        return true;
    }

    function onKey(e) {
        var inp = e.target, sugOpen = $('mc-sugs').classList.contains('show');
        if (e.key === 'Enter') {
            e.preventDefault();
            if (sugOpen && st.sugIdx >= 0) { inp.value = $('mc-sugs').querySelectorAll('.mc-sug')[st.sugIdx].dataset.sug + ' '; hideSugs(); return; }
            hideSugs(); run(inp.value); inp.value = ''; st.hIdx = -1;
        }
        else if (e.key === 'ArrowUp') { e.preventDefault(); if (sugOpen && sugMove(-1)) return; if (st.history.length) { st.hIdx = Math.min(st.history.length - 1, st.hIdx + 1); inp.value = st.history[st.history.length - 1 - st.hIdx]; } }
        else if (e.key === 'ArrowDown') { e.preventDefault(); if (sugOpen && sugMove(1)) return; st.hIdx = Math.max(-1, st.hIdx - 1); inp.value = st.hIdx < 0 ? '' : st.history[st.history.length - 1 - st.hIdx]; }
        else if (e.key === 'Tab') {
            e.preventDefault();
            var m = matches(inp.value);
            if (sugOpen && st.sugIdx >= 0) { inp.value = $('mc-sugs').querySelectorAll('.mc-sug')[st.sugIdx].dataset.sug + ' '; hideSugs(); return; }
            if (m.length) { inp.value = m[0][0] + ' '; hideSugs(); }
        }
        else if (e.key === 'Escape' && sugOpen) { e.stopPropagation(); e.preventDefault(); hideSugs(); }
        else if (e.key === 'Escape' && st.watch) { e.stopPropagation(); e.preventDefault(); stopWatch(true); }
        else if (e.key === 'l' && e.ctrlKey) { e.preventDefault(); clearScreen(); }
        else if (e.key === 'c' && e.ctrlKey && !inp.selectionStart && !window.getSelection().toString() && st.watch) { e.preventDefault(); stopWatch(true); }
    }

    function addBlock(cmd, lines, extra) {
        st.cmdlog.push(Object.assign({ cmd: cmd, lines: lines || [], at: new Date().toLocaleTimeString(), local: true }, extra || {}));
        if (st.cmdlog.length > 40) st.cmdlog.shift();
        setFollow(true, true);
        render();
    }

    // In-terminal confirmation dialog.
    function ask(opts) {
        return new Promise(function (resolve) {
            var m = $('mc-modal'), box = $('mc-mbox'), delay = opts.delay || null;
            box.innerHTML = '<div class="mc-mhead"><span class="mc-mico ' + (opts.danger ? 'danger' : '') + '"><i class="fas ' + opts.icon + '"></i></span><h3>' + esc(opts.title) + '</h3></div>' +
                '<div class="mc-mbody">' + opts.html + (delay ? '<div class="mc-delays">' + [30, 60, 120, 300].map(function (s) { return '<button type="button" data-d="' + s + '" class="' + (s === delay ? 'on' : '') + '">' + (s < 60 ? s + 's' : s / 60 + ' min') + '</button>'; }).join('') + '</div>' : '') + '</div>' +
                '<div class="mc-mfoot"><button class="mc-btn" data-a="no">Cancel</button><button class="mc-btn ' + (opts.danger ? 'dz' : 'pri') + '" data-a="yes">' + esc(opts.ok) + '</button></div>';
            m.classList.add('show');
            var done = function (v) { m.classList.remove('show'); document.removeEventListener('keydown', onEsc, true); $('mc-input').focus(); resolve(v); };
            var onEsc = function (e) { if (e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); done(null); } };
            document.addEventListener('keydown', onEsc, true);
            box.onclick = function (e) {
                var d = e.target.closest('[data-d]');
                if (d) { delay = +d.dataset.d; box.querySelectorAll('[data-d]').forEach(function (x) { x.classList.toggle('on', x === d); }); return; }
                var a = e.target.closest('[data-a]'); if (a) done(a.dataset.a === 'yes' ? { delay: delay } : null);
            };
            m.onclick = function (e) { if (e.target === m) done(null); };
            setTimeout(function () { var b = box.querySelector('[data-a="no"]'); if (b) b.focus(); }, 30);
        });
    }

    var SVC_NAMES = { lionbytegg: 'LionByteGG bot', bot: 'LionByteGG bot', lionshiftgg: 'LionShiftGG bot', shift: 'LionShiftGG bot', boilercraftgg: 'BoilerCraftGG bot', minecraft: 'BoilerCraftGG bot',
        lionbeatsgg: 'LionBeatsGG music bot', music: 'LionBeatsGG music bot', lavalink: 'Lavalink audio server', audio: 'Lavalink audio server', nova: 'Nova (this dashboard)', web: 'Nova (this dashboard)', all: 'every service' };
    var OPEN = { settings: '/settings', history: '/settings#history', arena: '/arena/live', kiosks: '/settings#arena-kiosks', booking: '/settings#booking-site', bookings: '/arena/bookings', logs: '/logs', admin: '/admin', students: '/arena/students', pcs: '/arena/sessions', signage: '/arena/signage' };

    function helpHTML() {
        var by = {};
        CMDS.forEach(function (c) { (by[c[3]] = by[c[3]] || []).push(c); });
        var al = Object.keys(st.aliases);
        return '<div class="mc-help">' + Object.keys(GROUPS).map(function (g) {
            return '<div class="g-' + g + '"><h4>' + esc(GROUPS[g]) + '</h4>' + (by[g] || []).map(function (c) {
                var attr = c[1] && c[1].charAt(0) === '<' ? 'data-fill="' + esc(c[0]) + ' "' : 'data-run="' + esc(c[0]) + '"';
                return '<a ' + attr + '><b>' + esc(c[0]) + (c[1] ? '<em>' + esc(c[1]) + '</em>' : '') + '</b><span>' + esc(c[2]) + '</span></a>';
            }).join('') + '</div>';
        }).join('') + (al.length ? '<div><h4>Your aliases</h4>' + al.map(function (a) { return '<a data-run="' + esc(a) + '"><b>' + esc(a) + '</b><span>' + esc(st.aliases[a]) + '</span></a>'; }).join('') + '</div>' : '') +
            '</div><div style="white-space:normal;color:#6b6b76;font:12px Inter,sans-serif;margin-top:10px">Click a command to run it (or fill it in, if it needs more). Chain with <b style="color:#c8c8d0">&amp;&amp;</b> or <b style="color:#c8c8d0">;</b> · <b style="color:#c8c8d0">!!</b> repeats the last command · Ctrl+F filter · Ctrl+K prompt · Ctrl +/- text size · Esc stops a watch.</div>';
    }

    function stopWatch(say) {
        if (!st.watch) return;
        clearInterval(st.watch.timer);
        var slot = st.watch.slot; if (slot) { slot.watch = false; slot.at = 'stopped ' + new Date().toLocaleTimeString(); }
        st.watch = null; render(); renderStatus();
        if (say) toast('Stopped watching', 'ok');
    }

    // Client-side commands. Returns true when handled.
    function local(line, parts, cmd) {
        if (cmd === 'clear' || cmd === 'cls') { clearScreen(); return true; }
        if (cmd === 'exit' || cmd === 'quit') { close(); return true; }
        if (cmd === 'help' || cmd === '?') { addBlock('help', [], { html: helpHTML() }); return true; }
        if (cmd === 'history' && /^(clear|reset)$/i.test(parts[1] || '')) {
            st.history = []; save('mc_history', []); addBlock(line, [{ text: '✓ Command history cleared on this device.', cls: 'ok' }]); return true;
        }
        if (cmd === 'history') {
            addBlock('history', st.history.slice(-50).map(function (h, i, a) { return { text: String(st.history.length - a.length + i + 1).padStart(4) + '  ' + h }; }).concat([{ text: '!! repeats the last command · !n runs number n', cls: 'dim' }]));
            return true;
        }
        if (cmd === 'alias') {
            var rest = line.slice(5).trim();
            if (!rest) { var ks = Object.keys(st.aliases); addBlock(line, ks.length ? ks.map(function (k) { return { text: k.padEnd(14) + '→ ' + st.aliases[k] }; }) : [{ text: 'No aliases yet. Example: alias h=health', cls: 'dim' }]); return true; }
            var m = rest.match(/^([a-z0-9_-]+)\s*=\s*(.+)$/i);
            if (!m) { addBlock(line, [{ text: 'Usage: alias name=command   e.g. alias morning=status && kiosks && stats', cls: 'warn' }]); return true; }
            if (NAMES.indexOf(m[1].toLowerCase()) >= 0) { addBlock(line, [{ text: '“' + m[1] + '” is already a command. Pick another name.', cls: 'err' }]); return true; }
            st.aliases[m[1].toLowerCase()] = m[2].trim(); save('mc_aliases', st.aliases);
            addBlock(line, [{ text: '✓ ' + m[1].toLowerCase() + ' → ' + m[2].trim(), cls: 'ok' }]); return true;
        }
        if (cmd === 'unalias') { var n = (parts[1] || '').toLowerCase(); var had = !!st.aliases[n]; delete st.aliases[n]; save('mc_aliases', st.aliases); addBlock(line, [{ text: had ? '✓ Removed ' + n : 'No alias called ' + n, cls: had ? 'ok' : 'dim' }]); return true; }
        if (cmd === 'pin') { var p = parts.slice(1).join(' '); if (!p) { addBlock(line, [{ text: 'Usage: pin <command>', cls: 'warn' }]); return true; } pin(p); addBlock(line, [{ text: '✓ Pinned. It\'s a one-click button now.', cls: 'ok' }]); return true; }
        if (cmd === 'unpin') { unpin(parts.slice(1).join(' ')); addBlock(line, [{ text: '✓ Unpinned', cls: 'ok' }]); return true; }
        if (cmd === 'font') { var a = parts[1]; setFont(a === '+' ? st.font + 1 : a === '-' ? st.font - 1 : a === 'reset' ? 12.5 : (+a || st.font)); renderStatus(); addBlock(line, [{ text: 'Text size ' + st.font + 'px', cls: 'ok' }]); return true; }
        if (cmd === 'copy') { var last = st.cmdlog.filter(function (c) { return !c.running && c.cmd !== 'copy'; }).pop(); if (last) copyText(blockText(last)); else toast('Nothing to copy yet'); return true; }
        if (cmd === 'export') { download(); return true; }
        if (cmd === 'open') {
            var dest = OPEN[(parts[1] || '').toLowerCase()];
            if (!dest) { addBlock(line, [{ text: 'Usage: open <' + Object.keys(OPEN).join('|') + '>', cls: 'warn' }]); return true; }
            location.href = dest; return true;
        }
        if (cmd === 'unwatch') { if (st.watch) stopWatch(true); else addBlock(line, [{ text: 'Nothing is being watched.', cls: 'dim' }]); return true; }
        if (cmd === 'watch') {
            var secs = parseInt(parts[1], 10), inner = parts.slice(isNaN(secs) ? 1 : 2).join(' ');
            if (isNaN(secs)) secs = 5;
            secs = Math.max(2, Math.min(300, secs));
            if (!inner || /^(watch|reboot|shutdown|poweroff|restart|start|fix|backup|arena\s+(open|close)|announce|kiosk|signage)\b/i.test(inner)) {
                addBlock(line, [{ text: 'Usage: watch <seconds> <command>   e.g. watch 5 status', cls: 'warn' }, { text: 'Only read-only commands can be watched.', cls: 'dim' }]); return true;
            }
            stopWatch();
            st.cmdlog.push({ cmd: inner, lines: [], at: 'every ' + secs + 's', running: true, watch: true });
            var slot = st.cmdlog[st.cmdlog.length - 1];
            var tick = async function () {
                if (!active()) return;
                slot.lines = await exec(inner); slot.running = false; slot.at = 'every ' + secs + 's · ' + new Date().toLocaleTimeString(); render();
            };
            st.watch = { cmd: inner, sec: secs, slot: slot, timer: setInterval(tick, secs * 1000) };
            tick(); renderStatus();
            return true;
        }
        return false;
    }

    async function exec(line) {
        try {
            var r = await fetch('/api/console/exec', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cmd: line }) });
            var d = await r.json();
            return r.ok ? (d.lines || []) : [{ text: d.error || ('HTTP ' + r.status), cls: 'err' }];
        } catch (e) {
            return /^(restart|start)\s+(nova|web|dashboard|all)/i.test(line) ? [{ text: 'Nova is restarting. Reconnecting…', cls: 'warn' }] : [{ text: 'Could not reach the server: ' + e.message, cls: 'err' }];
        }
    }

    function expandAlias(line) {
        var parts = line.split(/\s+/), a = st.aliases[parts[0].toLowerCase()];
        return a ? (a + (parts.length > 1 ? ' ' + parts.slice(1).join(' ') : '')) : line;
    }

    async function run(line, opts) {
        opts = opts || {};
        line = (line || '').trim();
        if (!line) return;
        // history expansion
        if (line === '!!') { line = st.history[st.history.length - 1] || ''; if (!line) return; }
        else if (/^!\d+$/.test(line)) { line = st.history[+line.slice(1) - 1] || ''; if (!line) { addBlock(line, [{ text: 'No such history entry.', cls: 'err' }]); return; } }
        if (!opts.noHistory && !opts.chained) {
            if (st.history[st.history.length - 1] !== line) st.history.push(line);
            if (st.history.length > 200) st.history.shift();
            // Look-ups that contain a student's name/email stay in this tab only, never in saved history.
            save('mc_history', st.history.filter(function (h) { return !PRIVATE_RX.test(h); }));
        }
        // chaining: a && b (stop on error) · a ; b (always continue)
        if (!opts.chained && /&&|;/.test(line) && !/^(alias|announce)\b/i.test(line)) {
            var steps = line.split(/\s*(&&|;)\s*/);
            for (var i = 0; i < steps.length; i += 2) {
                var ok = await run(steps[i], { chained: true });
                if (steps[i + 1] === '&&' && ok === false) { addBlock('chain stopped', [{ text: 'Stopped: “' + steps[i] + '” reported an error.', cls: 'warn' }]); break; }
            }
            return;
        }
        var expanded = expandAlias(line);
        if (expanded !== line && /&&|;/.test(expanded) && !/^(alias|announce)\b/i.test(expanded)) return run(expanded, { noHistory: true });
        line = expanded;
        var parts = line.split(/\s+/), cmd = parts[0].toLowerCase();
        if (local(line, parts, cmd)) return true;

        // Confirmations for anything that interrupts service.
        if ((cmd === 'reboot' || cmd === 'shutdown' || cmd === 'poweroff') && parts.map(function (x) { return x.toLowerCase(); }).indexOf('confirm') < 0) {
            var isReboot = cmd === 'reboot', secs = parseInt(parts[1], 10) || 60;
            var ans = await ask({ danger: true, icon: isReboot ? 'fa-power-off' : 'fa-plug-circle-xmark', delay: [30, 60, 120, 300].indexOf(secs) >= 0 ? secs : 60,
                title: isReboot ? 'Reboot the server?' : 'Shut the server down?', ok: isReboot ? 'Schedule reboot' : 'Schedule shutdown',
                html: isReboot ? 'The whole server machine restarts. <b>Every bot, Nova, the kiosks and the signage go offline</b> for a few minutes until it boots back up.<br><br>Pick a countdown. You can cancel any time before it ends.'
                    : 'The server machine <b>turns off completely</b>. Everything goes offline and <b>nobody can turn it back on from Nova</b>. Someone has to press its power button.<br><br>Pick a countdown. You can cancel any time before it ends.' });
            if (!ans) { addBlock(line, [{ text: 'Cancelled. Nothing happened.', cls: 'dim' }]); return false; }
            line = cmd + ' confirm ' + ans.delay;
        } else if ((cmd === 'restart' || cmd === 'start') && parts[1] && parts.indexOf('--yes') < 0) {
            var who = SVC_NAMES[parts[1].toLowerCase()] || parts[1];
            var nova = /^(nova|web|dashboard|all)$/i.test(parts[1]);
            if (cmd === 'restart' || nova) {
                var ok2 = await ask({ icon: 'fa-rotate', title: (cmd === 'restart' ? 'Restart ' : 'Start ') + who + '?', ok: cmd === 'restart' ? 'Restart' : 'Start',
                    html: (cmd === 'restart' ? 'It goes offline for a few seconds and comes straight back.' : 'It starts in its own window on the server.') +
                        (nova ? '<br><br><b>Nova itself restarts.</b> This page loses its connection for about 10 seconds and reconnects by itself.' : '') });
                if (!ok2) { addBlock(line, [{ text: 'Cancelled. Nothing happened.', cls: 'dim' }]); return false; }
            }
        } else if (cmd === 'arena' && /^(close|off)$/i.test(parts[1] || '')) {
            var ok3 = await ask({ danger: true, icon: 'fa-door-closed', title: 'Close the arena?', ok: 'Close every kiosk', html: 'Every kiosk stops accepting sign-ins right away, no matter the hours. Turn it back on with <b>arena open</b>.' });
            if (!ok3) { addBlock(line, [{ text: 'Cancelled. Nothing happened.', cls: 'dim' }]); return false; }
        }

        var t0 = performance.now();
        st.cmdlog.push({ cmd: line, lines: [], at: '', running: true });
        if (st.cmdlog.length > 40) st.cmdlog.shift();
        var slot = st.cmdlog[st.cmdlog.length - 1];
        setFollow(true, true); render();
        slot.lines = await exec(line);
        slot.running = false;
        slot.at = new Date().toLocaleTimeString() + ' · ' + Math.round(performance.now() - t0) + ' ms';
        render();
        if (/^(reboot|shutdown|poweroff|cancel|restart|start|fix|arena)/.test(cmd)) setTimeout(pollOverview, 600);
        return !slot.lines.some(function (r) { return r.cls === 'err'; });
    }

    // ---- Lifecycle: overlay (full screen) or embedded (inside Settings) ----
    function tickClock() { var c = $('mc-clock'); if (c) c.textContent = new Date().toLocaleTimeString(); tickPower(); }
    function startTimers() {
        if (st.timers.length) return;
        pollOverview(); pollLogs('lionbytegg'); pollLogs('nova');
        st.timers = [
            setInterval(function () { if (!document.hidden) pollLogs('lionbytegg'); }, 1200),
            setInterval(function () { if (!document.hidden) pollLogs('nova'); }, 1500),
            setInterval(function () { if (!document.hidden) pollOverview(); }, 3000),
            setInterval(tickClock, 1000),
        ];
        tickClock();
    }
    function stopTimers() { st.timers.forEach(clearInterval); st.timers = []; if (st.watch) stopWatch(); }
    function prep() { injectStyles(); buildDom(); }
    function initSide() {
        var wantSide = load('mc_side', true);
        if (window.innerWidth <= 900) { R.classList.remove('noside'); R.classList.remove('side-open'); $('mc-sidebtn').classList.remove('on'); }
        else { R.classList.toggle('noside', !wantSide); $('mc-sidebtn').classList.toggle('on', wantSide); }
    }

    function open() {                                  // full screen overlay
        prep();
        if (st.mode === 'overlay' && R.classList.contains('show')) { $('mc-input').focus(); return; }
        if (R.parentNode !== document.body) document.body.appendChild(R);
        st.mode = 'overlay';
        R.classList.remove('embed'); R.classList.add('show');
        $('mc-full').innerHTML = '<i class="fas fa-compress"></i>'; $('mc-full').title = st.home ? 'Back into Settings' : 'Full screen';
        $('mc-full').style.display = st.home && st.home.isConnected ? '' : 'none';
        $('mc-close').style.display = '';
        document.body.classList.add('modal-open');
        initSide(); render(true); startTimers();
        setTimeout(function () { $('mc-input').focus(); }, 60);
    }
    function mount(el) {                               // embedded inside a page (Settings)
        prep();
        st.home = el;
        el.appendChild(R);
        st.mode = 'embed';
        R.classList.add('embed'); R.classList.remove('show');
        $('mc-full').innerHTML = '<i class="fas fa-expand"></i>'; $('mc-full').title = 'Full screen'; $('mc-full').style.display = '';
        $('mc-close').style.display = 'none';
        document.body.classList.remove('modal-open');
        initSide(); render(true); startTimers();
    }
    function popOut() { open(); }
    function dock() { if (st.home && st.home.isConnected) mount(st.home); else close(); }
    function close() {
        if (!R) return;
        hideSugs();
        $('mc-modal').classList.remove('show');
        document.body.classList.remove('modal-open');
        if (st.mode === 'overlay' && st.home && st.home.isConnected) { mount(st.home); return; }
        R.classList.remove('show');
        st.mode = null;
        stopTimers();
    }

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && R && st.mode === 'overlay' && R.classList.contains('show') && !$('mc-modal').classList.contains('show') && !st.watch) { e.preventDefault(); close(); }
        // Ctrl+` toggles the terminal full screen (admins only).
        if (e.key === '`' && (e.ctrlKey || e.metaKey) && window.NOVA_IS_ADMIN) { e.preventDefault(); if (R && st.mode === 'overlay' && R.classList.contains('show')) close(); else open(); }
    });
    window.addEventListener('resize', function () { if (R && R.isConnected && window.innerWidth > 900) R.classList.remove('side-open'); });

    window.masterConsole = { open: open, close: close, mount: mount, run: run };
})();
