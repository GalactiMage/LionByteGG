/* ===========================================================
   NOVA GUIDE — in-app manual / help drawer
   Self-contained module (mirrors the diagnostics panel pattern):
   injects its own styles + DOM on first open, nothing needed in
   base.html besides the header button and this script include.
   =========================================================== */
(function () {
    'use strict';

    var STYLE_ID = 'nova-guide-styles';
    var state = {
        tree: null,
        currentId: null,
        loading: false,
        searchTimer: null,
        isAdmin: false,
    };

    function injectStyles() {
        if (document.getElementById(STYLE_ID)) return;
        var css = `
        #ng-backdrop{position:fixed;inset:0;background:rgba(5,8,14,.55);backdrop-filter:blur(2px);z-index:99990;display:none;opacity:0;transition:opacity .25s ease;}
        #ng-backdrop.show{display:block;opacity:1;}
        #ng-drawer{position:fixed;top:0;right:0;height:100%;width:min(920px,94vw);background:var(--surface,#12141c);border-left:1px solid var(--border,rgba(255,255,255,.08));z-index:99991;display:flex;flex-direction:column;transform:translateX(100%);transition:transform .28s cubic-bezier(.16,.8,.3,1);box-shadow:-18px 0 60px rgba(0,0,0,.5);}
        #ng-drawer.show{transform:translateX(0);}
        .ng-head{display:flex;align-items:center;gap:12px;padding:16px 20px;background:linear-gradient(135deg,#4c1d95,#6d28d9 60%,#7c3aed);flex-shrink:0;}
        .ng-head-ico{width:38px;height:38px;border-radius:11px;background:rgba(255,255,255,.16);display:flex;align-items:center;justify-content:center;color:#fff;font-size:16px;flex-shrink:0;}
        .ng-head-txt{flex:1;min-width:0;}
        .ng-head-txt h3{margin:0;color:#fff;font-size:15px;font-weight:800;letter-spacing:.3px;}
        .ng-head-txt p{margin:2px 0 0;color:rgba(255,255,255,.65);font-size:11.5px;}
        .ng-close{width:34px;height:34px;border-radius:9px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.08);color:#fff;cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:15px;flex-shrink:0;transition:background .15s;}
        .ng-close:hover{background:rgba(255,255,255,.2);}
        .ng-search-wrap{padding:12px 16px;border-bottom:1px solid var(--border,rgba(255,255,255,.08));flex-shrink:0;}
        .ng-search{position:relative;}
        .ng-search input{width:100%;background:var(--surface-light,rgba(255,255,255,.05));border:1px solid var(--border,rgba(255,255,255,.1));border-radius:10px;padding:9px 14px 9px 34px;color:var(--text-primary,#fff);font-size:13.5px;font-family:inherit;}
        .ng-search input:focus{outline:none;border-color:#a78bfa;}
        .ng-search i{position:absolute;left:12px;top:50%;transform:translateY(-50%);color:var(--text-muted,#888);font-size:12px;}
        .ng-search-results{max-height:260px;overflow-y:auto;margin-top:8px;border:1px solid var(--border,rgba(255,255,255,.08));border-radius:10px;display:none;}
        .ng-search-results.show{display:block;}
        .ng-search-row{padding:9px 12px;cursor:pointer;border-bottom:1px solid var(--border,rgba(255,255,255,.06));font-size:12.5px;}
        .ng-search-row:last-child{border-bottom:none;}
        .ng-search-row:hover{background:rgba(167,139,250,.1);}
        .ng-search-row b{color:var(--text-primary,#fff);}
        .ng-search-row .ngs-sec{color:#a78bfa;font-size:10.5px;text-transform:uppercase;letter-spacing:.4px;font-weight:700;}
        .ng-search-row .ngs-snip{color:var(--text-muted,#888);display:block;margin-top:2px;}
        .ng-body{flex:1;display:flex;min-height:0;}
        .ng-tree{width:250px;flex-shrink:0;border-right:1px solid var(--border,rgba(255,255,255,.08));overflow-y:auto;padding:10px 8px;}
        .ng-folder{margin-bottom:4px;}
        .ng-folder-head{display:flex;align-items:center;gap:8px;padding:8px 10px;border-radius:9px;cursor:pointer;font-size:12.5px;font-weight:700;color:var(--text-secondary,#aaa);user-select:none;transition:background .12s;}
        .ng-folder-head:hover{background:rgba(255,255,255,.05);color:var(--text-primary,#fff);}
        .ng-folder-head i.ng-chev{font-size:10px;transition:transform .15s;margin-left:auto;color:var(--text-muted,#777);}
        .ng-folder.open .ng-folder-head i.ng-chev{transform:rotate(90deg);}
        .ng-folder-pages{display:none;padding-left:14px;}
        .ng-folder.open .ng-folder-pages{display:block;}
        .ng-page-row{display:flex;align-items:center;gap:8px;padding:7px 10px;border-radius:8px;cursor:pointer;font-size:12.5px;color:var(--text-secondary,#999);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
        .ng-page-row i{width:14px;text-align:center;font-size:11px;color:#a78bfa;flex-shrink:0;}
        .ng-page-row:hover{background:rgba(167,139,250,.08);color:var(--text-primary,#fff);}
        .ng-page-row.active{background:rgba(167,139,250,.16);color:#c4b5fd;font-weight:700;}
        .ng-content{flex:1;min-width:0;overflow-y:auto;padding:22px 26px 40px;}
        .ng-content h2{font-size:19px;font-weight:800;margin:0 0 14px;color:var(--text-primary,#fff);}
        .ng-content h3{font-size:14px;font-weight:800;margin:20px 0 8px;color:#c4b5fd;}
        .ng-content p{font-size:13.5px;line-height:1.65;color:var(--text-secondary,#bbb);margin:0 0 12px;}
        .ng-content ul,.ng-content ol{margin:0 0 14px;padding-left:20px;font-size:13.5px;line-height:1.75;color:var(--text-secondary,#bbb);}
        .ng-content li{margin-bottom:4px;}
        .ng-content code{background:rgba(255,255,255,.08);padding:1px 6px;border-radius:5px;font-size:12px;}
        .ng-content a[data-ng-link]{color:#a78bfa;cursor:pointer;text-decoration:underline dotted;}
        .ng-empty{color:var(--text-muted,#777);font-size:13px;text-align:center;padding:60px 20px;}
        .ng-callout{display:flex;gap:11px;align-items:flex-start;border-radius:11px;padding:12px 14px;margin:0 0 14px;font-size:12.5px;line-height:1.55;}
        .ng-callout i{margin-top:2px;flex-shrink:0;}
        .ng-callout-info{background:rgba(6,182,212,.08);border:1px solid rgba(6,182,212,.25);color:var(--text-secondary,#bbb);}
        .ng-callout-info i{color:#22d3ee;}
        .ng-callout-warn{background:rgba(245,158,11,.08);border:1px solid rgba(245,158,11,.28);color:var(--text-secondary,#bbb);}
        .ng-callout-warn i{color:#fbbf24;}
        .ng-steps{display:flex;flex-direction:column;gap:10px;margin-bottom:16px;}
        .ng-step{display:flex;gap:12px;align-items:flex-start;background:rgba(255,255,255,.025);border:1px solid var(--border,rgba(255,255,255,.07));border-radius:11px;padding:11px 13px;}
        .ng-step-n{width:24px;height:24px;border-radius:50%;background:linear-gradient(135deg,#a78bfa,#7c3aed);color:#fff;font-size:12px;font-weight:800;display:flex;align-items:center;justify-content:center;flex-shrink:0;}
        .ng-step div:last-child{font-size:13px;color:var(--text-secondary,#bbb);line-height:1.55;}
        .ng-legend{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-bottom:14px;}
        .ng-legend > div{display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--text-secondary,#bbb);background:rgba(255,255,255,.025);border:1px solid var(--border,rgba(255,255,255,.06));border-radius:9px;padding:7px 10px;}
        .ng-dot{width:11px;height:11px;border-radius:50%;flex-shrink:0;}
        .ng-fix{margin-bottom:10px;border:1px solid var(--border,rgba(255,255,255,.07));border-radius:11px;overflow:hidden;}
        .ng-fix-problem{background:rgba(255,255,255,.04);padding:9px 13px;font-size:13px;font-weight:700;color:var(--text-primary,#eee);display:flex;gap:9px;align-items:center;}
        .ng-fix-problem i{color:#fbbf24;width:14px;text-align:center;}
        .ng-fix-answer{padding:9px 13px;font-size:12.5px;color:var(--text-secondary,#bbb);line-height:1.55;}
        .ng-example{border-radius:11px;padding:12px 14px;margin-bottom:6px;font-size:12.5px;line-height:1.6;}
        .ng-example-good{background:rgba(34,197,94,.08);border:1px solid rgba(34,197,94,.28);color:var(--text-secondary,#bbb);}
        .ng-example-bad{background:rgba(239,68,68,.08);border:1px solid rgba(239,68,68,.28);color:var(--text-secondary,#bbb);}
        .ng-mock{border:1px solid var(--border,rgba(255,255,255,.1));border-radius:14px;overflow:hidden;max-width:360px;margin:10px 0;box-shadow:0 14px 34px -18px rgba(0,0,0,.6);animation:ngMockIn .35s ease;}
        @keyframes ngMockIn{ from{opacity:0;transform:translateY(6px) scale(.98);} to{opacity:1;transform:none;} }
        .ng-mock-bar{background:rgba(255,255,255,.06);padding:8px 10px;display:flex;gap:6px;}
        .ng-mock-bar span{width:9px;height:9px;border-radius:50%;background:rgba(255,255,255,.18);}
        .ng-mock-body{background:radial-gradient(circle at 50% 0%,rgba(6,182,212,.14),transparent 60%),#0d1420;padding:34px 20px;text-align:center;}
        .ng-mock-ico{font-size:30px;color:#22d3ee;margin-bottom:10px;}
        .ng-mock-title{font-size:16px;font-weight:800;color:#fff;}
        .ng-mock-sub{font-size:12px;color:#8890a5;margin-top:4px;}
        .ng-mock-btn{display:inline-block;margin-top:16px;background:linear-gradient(135deg,#06b6d4,#0891b2);color:#fff;font-weight:700;font-size:12.5px;padding:9px 22px;border-radius:9px;}
        .ng-mock-caption{font-size:12.5px;color:var(--text-muted,#888);margin:8px 0 20px;padding-left:10px;border-left:2px solid rgba(167,139,250,.35);line-height:1.5;}
        .ng-mock-loading{padding:44px 20px;}
        .ng-mock-spinner{width:34px;height:34px;border-radius:50%;border:3px solid rgba(6,182,212,.2);border-top-color:#22d3ee;margin:0 auto 14px;animation:ngSpin .8s linear infinite;}
        @keyframes ngSpin{ to{transform:rotate(360deg);} }
        .ng-mock-steps{font-size:11px;color:#5f6b85;margin-top:14px;display:flex;flex-direction:column;gap:5px;}
        .ng-mock-steps span{opacity:.5;}
        .ng-mock-steps span.on{opacity:1;color:#22d3ee;}
        .ng-mock-warn{border:1px solid rgba(251,191,36,.3);border-radius:14px;overflow:hidden;max-width:380px;margin:10px 0;background:#12141c;box-shadow:0 14px 34px -18px rgba(251,191,36,.25),0 14px 34px -20px rgba(0,0,0,.6);animation:ngMockIn .35s ease;}
        .ng-mock-warn-head{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid rgba(255,255,255,.08);}
        .ng-mock-warn-head i{color:#fbbf24;font-size:16px;}
        .ng-mock-warn-head span{font-weight:800;font-size:13.5px;color:#fff;}
        .ng-mock-warn-body{padding:14px 16px;font-size:12px;color:#9aa3b8;line-height:1.6;}
        .ng-mock-warn-body b{color:#fca5a5;}
        .ng-mock-warn-foot{display:flex;gap:8px;padding:12px 16px;border-top:1px solid rgba(255,255,255,.06);justify-content:flex-end;}
        .ng-mock-warn-foot .ngw-btn{font-size:11.5px;font-weight:700;padding:7px 14px;border-radius:8px;}
        .ng-mock-warn-foot .ngw-cancel{background:rgba(255,255,255,.06);color:#c7cbd6;}
        .ng-mock-warn-foot .ngw-go{background:linear-gradient(135deg,#06b6d4,#0891b2);color:#fff;}
        .ng-mock-picker{border:1px solid var(--border,rgba(255,255,255,.1));border-radius:16px;overflow:hidden;max-width:400px;margin:10px 0;background:radial-gradient(ellipse 120% 80% at 50% -10%,#131D3D 0,transparent 55%),linear-gradient(160deg,#0E1730 0%,#0B0E17 60%);box-shadow:0 14px 34px -18px rgba(0,0,0,.6);animation:ngMockIn .35s ease;}
        .ng-mock-picker-head{padding:20px 20px 8px;text-align:center;}
        .ng-mock-picker-eyebrow{font-size:10px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:#CFB991;}
        .ng-mock-picker-title{font-size:17px;font-weight:700;color:#F5F3EE;margin-top:4px;}
        .ng-mock-picker-card{margin:12px 18px 18px;background:linear-gradient(165deg,#131D3D 0%,#101526 60%,#0B0E17 100%);border:2px solid #26304F;border-radius:14px;padding:16px;transition:border-color .15s ease;}
        .ng-mock-picker-card:hover{border-color:#CFB991;}
        .ng-mock-picker-top{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;}
        .ng-mock-picker-ico{width:32px;height:32px;border-radius:9px;background:rgba(52,211,153,.14);border:1px solid rgba(52,211,153,.3);display:flex;align-items:center;justify-content:center;color:#E8D5A8;font-size:13px;}
        .ng-mock-picker-status{font-size:9px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 8px;border-radius:999px;color:#34D399;background:rgba(52,211,153,.14);border:1px solid rgba(52,211,153,.35);}
        .ng-mock-picker-name{font-size:15px;font-weight:700;color:#F5F3EE;}
        .ng-mock-picker-room{font-size:11.5px;color:#A0A4B8;margin-top:1px;}
        .ng-mock-picker-btn{margin-top:12px;display:inline-flex;align-items:center;gap:6px;font-weight:700;font-size:12px;color:#1B1706;padding:8px 13px;border-radius:9px;background:linear-gradient(135deg,#CFB991,#8A7B5C);}
        .ng-notes{margin-top:26px;border-top:1px solid var(--border,rgba(255,255,255,.08));padding-top:18px;}
        .ng-notes-head{display:flex;align-items:center;gap:8px;font-size:12.5px;font-weight:800;color:var(--text-secondary,#aaa);text-transform:uppercase;letter-spacing:.5px;margin-bottom:12px;}
        .ng-note{background:rgba(255,255,255,.03);border:1px solid var(--border,rgba(255,255,255,.07));border-radius:11px;padding:11px 13px;margin-bottom:9px;}
        .ng-note-top{display:flex;align-items:center;gap:8px;margin-bottom:5px;}
        .ng-note-av{width:24px;height:24px;border-radius:7px;background:linear-gradient(135deg,#a78bfa,#7c3aed);color:#fff;font-size:10.5px;font-weight:800;display:flex;align-items:center;justify-content:center;flex-shrink:0;}
        .ng-note-author{font-size:12px;font-weight:700;color:var(--text-primary,#eee);}
        .ng-note-time{font-size:10.5px;color:var(--text-muted,#777);margin-left:auto;}
        .ng-note-text{font-size:12.5px;color:var(--text-secondary,#bbb);line-height:1.55;white-space:pre-wrap;}
        .ng-note-edited{font-size:10.5px;color:var(--text-muted,#777);font-style:italic;margin-top:4px;}
        .ng-note-actions{display:flex;gap:6px;margin-top:8px;}
        .ng-note-actions button{background:none;border:1px solid var(--border,rgba(255,255,255,.1));color:var(--text-muted,#999);font-size:11px;padding:4px 10px;border-radius:7px;cursor:pointer;}
        .ng-note-actions button:hover{color:var(--text-primary,#fff);border-color:rgba(167,139,250,.5);}
        .ng-note-add{display:flex;gap:8px;margin-top:10px;}
        .ng-note-add textarea{flex:1;background:rgba(255,255,255,.04);border:1px solid var(--border,rgba(255,255,255,.1));border-radius:10px;padding:9px 12px;color:var(--text-primary,#fff);font-size:12.5px;font-family:inherit;resize:vertical;min-height:44px;}
        .ng-note-add textarea:focus{outline:none;border-color:#a78bfa;}
        .ng-note-add button{background:linear-gradient(135deg,#a78bfa,#7c3aed);color:#fff;border:none;border-radius:10px;padding:0 16px;font-size:12.5px;font-weight:700;cursor:pointer;flex-shrink:0;}
        .ng-note-count{margin-left:auto;font-size:10px;font-weight:800;color:#a78bfa;background:rgba(167,139,250,.14);border-radius:20px;padding:1px 6px;flex-shrink:0;}
        .ng-page-row{position:relative;}
        .ng-crumb{display:flex;align-items:center;gap:6px;font-size:11px;font-weight:700;color:var(--text-muted,#888);text-transform:uppercase;letter-spacing:.4px;margin-bottom:10px;}
        .ng-crumb i{font-size:9px;}
        .ng-crumb .cur{color:#c4b5fd;}
        .ng-toc{background:rgba(167,139,250,.05);border:1px solid rgba(167,139,250,.2);border-radius:12px;padding:12px 16px;margin-bottom:18px;}
        .ng-toc-head{font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;color:#a78bfa;margin-bottom:8px;display:flex;align-items:center;gap:7px;}
        .ng-toc ul{margin:0;padding-left:18px;}
        .ng-toc a{font-size:12.5px;color:var(--text-secondary,#bbb);cursor:pointer;text-decoration:none;}
        .ng-toc a:hover{color:#c4b5fd;text-decoration:underline;}
        .ng-content{animation:none;}
        .ng-page-inner{animation:ngFadeIn .2s ease;}
        @keyframes ngFadeIn{ from{opacity:0;transform:translateY(4px);} to{opacity:1;transform:none;} }
        @media (max-width:720px){ .ng-tree{width:0;display:none;} }
        .ng-tree-toolbar{padding:2px 4px 10px;}
        .ng-add-folder-btn{width:100%;display:flex;align-items:center;justify-content:center;gap:7px;background:rgba(167,139,250,.1);border:1px dashed rgba(167,139,250,.4);color:#c4b5fd;font-size:11.5px;font-weight:700;padding:8px;border-radius:9px;cursor:pointer;}
        .ng-add-folder-btn:hover{background:rgba(167,139,250,.18);}
        .ng-folder-actions{display:flex;align-items:center;gap:6px;margin-left:auto;flex-shrink:0;}
        .ng-folder-actions i{font-size:10.5px;color:var(--text-muted,#888);padding:3px;border-radius:5px;}
        .ng-folder-actions i:hover{color:#fff;background:rgba(255,255,255,.1);}
        .ng-folder-head i.ng-chev{margin-left:0;}
        .ng-inline-form{background:rgba(167,139,250,.06);border:1px solid rgba(167,139,250,.25);border-radius:10px;padding:10px;margin:6px 0;}
        .ng-inline-form input[type=text],.ng-inline-form textarea{width:100%;box-sizing:border-box;background:rgba(255,255,255,.05);border:1px solid var(--border,rgba(255,255,255,.12));border-radius:8px;padding:7px 10px;color:var(--text-primary,#fff);font-size:12px;font-family:inherit;margin-bottom:7px;}
        .ng-inline-form textarea{min-height:90px;font-family:ui-monospace,Consolas,monospace;font-size:11.5px;resize:vertical;}
        .ng-inline-form label{display:flex;align-items:center;gap:6px;font-size:11.5px;color:var(--text-secondary,#bbb);margin-bottom:8px;}
        .ng-inline-form .ng-form-row{display:flex;gap:8px;}
        .ng-inline-form .ng-form-actions{display:flex;gap:8px;justify-content:flex-end;}
        .ng-inline-form button{border:none;border-radius:7px;padding:6px 13px;font-size:11.5px;font-weight:700;cursor:pointer;}
        .ng-form-save{background:linear-gradient(135deg,#a78bfa,#7c3aed);color:#fff;}
        .ng-form-cancel{background:none;border:1px solid var(--border,rgba(255,255,255,.15)) !important;color:var(--text-muted,#999);}
        .ng-page-toolbar{display:flex;gap:8px;margin:-6px 0 16px;}
        .ng-page-toolbar button{background:rgba(255,255,255,.06);border:1px solid var(--border,rgba(255,255,255,.12));color:var(--text-secondary,#bbb);font-size:11.5px;padding:5px 12px;border-radius:8px;cursor:pointer;display:flex;align-items:center;gap:6px;}
        .ng-page-toolbar button:hover{color:#fff;border-color:rgba(167,139,250,.5);}
        .ng-page-toolbar button.ng-danger:hover{color:#f87171;border-color:rgba(248,113,113,.5);}
        .ng-field-label{font-size:10.5px;font-weight:800;color:var(--text-muted,#888);text-transform:uppercase;letter-spacing:.5px;margin:4px 0 6px;}
        .ng-icon-picker{display:flex;flex-wrap:wrap;gap:5px;max-height:96px;overflow-y:auto;background:rgba(255,255,255,.03);border:1px solid var(--border,rgba(255,255,255,.1));border-radius:8px;padding:8px;margin-bottom:8px;}
        .ng-icon-picker i{width:25px;height:25px;display:flex;align-items:center;justify-content:center;border-radius:6px;color:var(--text-secondary,#aaa);cursor:pointer;font-size:12px;flex-shrink:0;}
        .ng-icon-picker i:hover{background:rgba(255,255,255,.08);color:#fff;}
        .ng-icon-picker i.ng-icon-sel{background:linear-gradient(135deg,#a78bfa,#7c3aed);color:#fff;}
        .ng-rte{border:1px solid var(--border,rgba(255,255,255,.12));border-radius:9px;overflow:hidden;margin-bottom:8px;}
        .ng-rte-toolbar{display:flex;flex-wrap:wrap;gap:3px;padding:6px;background:rgba(255,255,255,.04);border-bottom:1px solid var(--border,rgba(255,255,255,.1));}
        .ng-rte-toolbar button{background:none;border:1px solid transparent;color:var(--text-secondary,#aaa);font-size:11px;font-weight:800;width:25px;height:25px;border-radius:6px;cursor:pointer;display:flex;align-items:center;justify-content:center;flex-shrink:0;}
        .ng-rte-toolbar button:hover{background:rgba(255,255,255,.08);color:#fff;border-color:rgba(167,139,250,.4);}
        .ng-rte-toolbar button.ng-active{background:rgba(167,139,250,.25);color:#fff;border-color:rgba(167,139,250,.5);}
        .ng-rte-sep{width:1px;background:var(--border,rgba(255,255,255,.14));margin:2px 3px;}
        .ng-rte-canvas{min-height:180px;max-height:420px;overflow-y:auto;padding:12px 14px;background:rgba(255,255,255,.02);color:var(--text-primary,#eee);font-size:13px;line-height:1.6;}
        .ng-rte-canvas:focus{outline:none;}
        .ng-rte-canvas h2{font-size:17px;margin:10px 0 8px;color:#fff;}
        .ng-rte-canvas h3{font-size:13.5px;margin:14px 0 6px;color:#c4b5fd;}
        .ng-rte-canvas ul,.ng-rte-canvas ol{padding-left:20px;}
        .ng-rte-canvas a{color:#a78bfa;}
        .ng-rte-source{display:block;width:100%;box-sizing:border-box;min-height:180px;max-height:420px;background:rgba(255,255,255,.02);border:none;color:var(--text-primary,#eee);font-family:ui-monospace,Consolas,monospace;font-size:11.5px;padding:12px 14px;resize:vertical;margin:0;}
        .ng-rte .ng-rte-source{min-height:180px;margin-bottom:0;}

        /* ---- Nova design system pass: calmer, smaller, accent used sparingly ---- */
        #ng-backdrop{background:rgba(3,3,6,.6);backdrop-filter:blur(3px);}
        #ng-drawer{width:min(880px,94vw);background:var(--background,#0b0b0e);border-left:1px solid var(--border-light,#2f2f38);box-shadow:-24px 0 70px rgba(0,0,0,.6);}
        .ng-head{gap:11px;padding:12px 16px;background:radial-gradient(70% 160% at 0% 0%,rgba(var(--primary-rgb,124,108,242),.16),transparent 70%),var(--background,#0b0b0e);border-bottom:1px solid var(--border,#24242b);}
        .ng-head-ico{width:30px;height:30px;border-radius:8px;font-size:13px;color:var(--primary-light,#a99ff7);background:rgba(var(--primary-rgb,124,108,242),.14);border:1px solid rgba(var(--primary-rgb,124,108,242),.3);}
        .ng-head-txt h3{font-family:var(--font-display,Inter);font-size:14.5px;font-weight:600;letter-spacing:-.01em;color:var(--text-primary,#ededf0);}
        .ng-head-txt p{font-size:11.5px;color:var(--text-muted,#6b6b76);}
        .ng-close{width:30px;height:30px;border-radius:8px;border:1px solid transparent;background:transparent;color:var(--text-secondary,#a0a0ab);font-size:13px;}
        .ng-close:hover{background:var(--surface-hover,#1d1d23);border-color:var(--border,#24242b);color:var(--text-primary,#fff);}
        .ng-search-wrap{padding:10px 14px;border-bottom-color:var(--border,#24242b);}
        .ng-search input{height:34px;padding:0 12px 0 32px;border-radius:8px;background:var(--surface,#131317);border-color:var(--border,#24242b);font-size:13px;}
        .ng-search input:focus{border-color:rgba(var(--primary-rgb,124,108,242),.65);box-shadow:0 0 0 3px rgba(var(--primary-rgb,124,108,242),.14);}
        .ng-search-results{border-color:var(--border-light,#2f2f38);background:var(--surface,#131317);border-radius:8px;}
        .ng-search-row:hover{background:rgba(255,255,255,.04);}
        .ng-search-row .ngs-sec{color:var(--text-muted,#6b6b76);text-transform:none;letter-spacing:0;font-weight:500;font-size:11px;}
        .ng-tree{width:232px;padding:10px 8px;border-right-color:var(--border,#24242b);}
        .ng-folder-head{padding:6px 9px;border-radius:6px;font-size:12.5px;font-weight:600;color:var(--text-secondary,#a0a0ab);}
        .ng-folder-head > i:first-child{color:var(--text-muted,#6b6b76);font-size:12px;width:14px;text-align:center;}
        .ng-folder-head:hover{background:rgba(255,255,255,.04);}
        .ng-folder-pages{padding-left:12px;margin-left:8px;border-left:1px solid var(--border,#24242b);}
        .ng-page-row{padding:5px 9px;border-radius:6px;font-size:12.5px;color:var(--text-secondary,#a0a0ab);}
        .ng-page-row i{color:var(--text-muted,#6b6b76);}
        .ng-page-row:hover{background:rgba(255,255,255,.04);color:var(--text-primary,#ededf0);}
        .ng-page-row.active{background:rgba(255,255,255,.07);color:var(--text-primary,#ededf0);font-weight:500;}
        .ng-page-row.active i{color:var(--primary-light,#a99ff7);}
        .ng-page-row.active::before{content:'';position:absolute;left:0;top:5px;bottom:5px;width:2px;border-radius:2px;background:var(--primary,#7c6cf2);box-shadow:0 0 8px rgba(var(--primary-rgb,124,108,242),.7);}
        .ng-note-count{color:var(--text-secondary,#a0a0ab);background:rgba(255,255,255,.07);font-weight:600;}
        .ng-content{padding:20px 28px 40px;}
        .ng-page-inner{max-width:720px;}
        .ng-crumb{font-size:11.5px;font-weight:500;text-transform:none;letter-spacing:0;color:var(--text-muted,#6b6b76);}
        .ng-crumb .cur{color:var(--text-secondary,#a0a0ab);}
        .ng-content h2{font-family:var(--font-display,Inter);font-size:20px;font-weight:600;letter-spacing:-.02em;margin-bottom:12px;}
        .ng-content h3{font-size:14px;font-weight:600;color:var(--text-primary,#ededf0);margin:22px 0 8px;}
        .ng-content h4{font-size:13px;font-weight:600;color:var(--text-primary,#ededf0);margin:16px 0 6px;}
        .ng-content p,.ng-content ul,.ng-content ol{font-size:13px;line-height:1.7;color:var(--text-secondary,#a0a0ab);}
        .ng-content b,.ng-content strong{color:var(--text-primary,#ededf0);font-weight:600;}
        .ng-content code{background:var(--surface-light,#18181d);border:1px solid var(--border,#24242b);padding:0 5px;border-radius:4px;font-size:11.5px;color:var(--text-primary,#ededf0);}
        .ng-content a[data-ng-link]{color:var(--primary-light,#a99ff7);text-decoration:none;border-bottom:1px solid rgba(var(--primary-rgb,124,108,242),.35);}
        .ng-callout{border-radius:8px;padding:11px 13px;font-size:12.5px;background:var(--surface,#131317);border:1px solid var(--border,#24242b);box-shadow:inset 2px 0 0 var(--cl,#4c8df6);}
        .ng-callout-info{--cl:var(--primary,#7c6cf2);}.ng-callout-info i{color:var(--primary-light,#a99ff7);}
        .ng-callout-warn{--cl:#e0a13a;background:var(--surface,#131317);border-color:var(--border,#24242b);}.ng-callout-warn i{color:#f0c06a;}
        .ng-steps{gap:0;border:1px solid var(--border,#24242b);border-radius:10px;overflow:hidden;background:var(--surface,#131317);}
        .ng-step{border:0;border-bottom:1px solid var(--border,#24242b);border-radius:0;background:transparent;padding:10px 13px;}
        .ng-step:last-child{border-bottom:0;}
        .ng-step-n{width:22px;height:22px;font-size:11.5px;font-weight:600;background:rgba(var(--primary-rgb,124,108,242),.16);color:var(--primary-light,#a99ff7);border:1px solid rgba(var(--primary-rgb,124,108,242),.35);}
        .ng-legend > div{background:var(--surface,#131317);border-color:var(--border,#24242b);border-radius:7px;}
        .ng-fix{border-color:var(--border,#24242b);border-radius:8px;}
        .ng-fix-problem{background:var(--surface,#131317);font-weight:600;font-size:12.5px;}
        .ng-fix-problem i{color:#f0c06a;}
        .ng-example{border-radius:8px;}
        .ng-toc{background:var(--surface,#131317);border-color:var(--border,#24242b);border-radius:8px;}
        .ng-toc-head{color:var(--text-muted,#6b6b76);text-transform:none;letter-spacing:0;font-weight:500;font-size:11.5px;}
        .ng-toc a:hover{color:var(--text-primary,#ededf0);}
        .ng-notes{border-top-color:var(--border,#24242b);}
        .ng-notes-head{text-transform:none;letter-spacing:0;font-weight:600;font-size:13px;color:var(--text-primary,#ededf0);}
        .ng-note{background:var(--surface,#131317);border-color:var(--border,#24242b);border-radius:8px;}
        .ng-note-av{border-radius:50%;background:var(--surface-light,#18181d);color:var(--text-secondary,#a0a0ab);border:1px solid var(--border-light,#2f2f38);font-weight:600;}
        .ng-note-add textarea{background:var(--surface,#131317);border-color:var(--border-light,#2f2f38);border-radius:8px;}
        .ng-note-add textarea:focus{border-color:rgba(var(--primary-rgb,124,108,242),.65);}
        .ng-note-add button,.ng-form-save{background:var(--primary,#7c6cf2);color:var(--on-primary,#fff);border-radius:7px;font-weight:500;}
        .ng-add-folder-btn{background:transparent;border-color:var(--border-light,#2f2f38);color:var(--text-secondary,#a0a0ab);font-weight:500;border-radius:7px;}
        .ng-add-folder-btn:hover{background:rgba(255,255,255,.04);color:var(--text-primary,#ededf0);}
        .ng-page-toolbar button{border-radius:7px;background:var(--surface-light,#18181d);}
        .ng-step-n,.ng-note-av{flex-shrink:0;}

        /* ---- density: match the rest of Nova ---- */
        #ng-drawer{width:min(780px,94vw);}
        .ng-head{padding:10px 14px;}
        .ng-head-ico{width:28px;height:28px;font-size:12px;}
        .ng-head-txt h3{font-size:14px;}
        .ng-head-txt p{font-size:11px;margin-top:0;}
        .ng-search-wrap{padding:8px 12px;}
        .ng-search input{height:32px;font-size:12.5px;}
        .ng-tree{width:224px;padding:8px 6px;}
        .ng-tree-toolbar{padding:2px 2px 8px;}
        .ng-add-folder-btn{padding:6px;font-size:11.5px;}
        .ng-folder-head{padding:5px 8px;font-size:12px;line-height:1.35;}
        .ng-folder-pages{padding-left:8px;margin-left:10px;}
        .ng-page-row{padding:4px 8px;font-size:12px;line-height:1.4;white-space:normal;align-items:flex-start;}
        .ng-page-row i{font-size:10.5px;margin-top:3px;}
        .ng-content{padding:16px 24px 36px;}
        .ng-crumb{font-size:11px;margin-bottom:8px;}
        .ng-page-toolbar{margin:-2px 0 12px;}
        .ng-page-toolbar button{font-size:11px;padding:4px 10px;}
        .ng-toc{padding:10px 14px;margin-bottom:14px;}
        .ng-toc a{font-size:12px;}
        .ng-content h2{font-size:18px;margin-bottom:10px;}
        .ng-content h3{font-size:13px;margin:18px 0 6px;}
        .ng-content p,.ng-content ul,.ng-content ol{font-size:12.5px;line-height:1.65;}
        .ng-content li{margin-bottom:2px;}
        .ng-callout{padding:9px 12px;font-size:12px;}
        .ng-step{padding:8px 12px;}
        .ng-step div:last-child{font-size:12.5px;}
        .ng-step-n{width:20px;height:20px;font-size:11px;}
        .ng-legend{gap:6px;}
        .ng-legend > div{font-size:12px;padding:6px 9px;}
        .ng-fix-problem,.ng-fix-answer{padding:8px 12px;font-size:12px;}
        .ng-note{padding:9px 12px;}
        .ng-note-text{font-size:12px;}
        `;
        var style = document.createElement('style');
        style.id = STYLE_ID;
        style.textContent = css;
        document.head.appendChild(style);
    }

    function buildDom() {
        if (document.getElementById('ng-drawer')) return;
        var backdrop = document.createElement('div');
        backdrop.id = 'ng-backdrop';
        backdrop.addEventListener('click', close);
        document.body.appendChild(backdrop);

        var drawer = document.createElement('div');
        drawer.id = 'ng-drawer';
        drawer.innerHTML = `
            <div class="ng-head">
                <div class="ng-head-ico"><i class="fas fa-book"></i></div>
                <div class="ng-head-txt"><h3>Nova Guide</h3><p>Manual, how-tos, and staff notes</p></div>
                <button class="ng-close" id="ng-close-btn" title="Close"><i class="fas fa-times"></i></button>
            </div>
            <div class="ng-search-wrap">
                <div class="ng-search">
                    <i class="fas fa-magnifying-glass"></i>
                    <input type="text" id="ng-search-input" placeholder="Search the guide…" autocomplete="off">
                </div>
                <div class="ng-search-results" id="ng-search-results"></div>
            </div>
            <div class="ng-body">
                <div class="ng-tree" id="ng-tree"><div class="ng-empty">Loading…</div></div>
                <div class="ng-content" id="ng-content"><div class="ng-empty"><i class="fas fa-book-open" style="font-size:30px;margin-bottom:10px;display:block;"></i>Pick a page from the folders on the left, or search above.</div></div>
            </div>
        `;
        document.body.appendChild(drawer);

        document.getElementById('ng-close-btn').addEventListener('click', close);
        var searchInput = document.getElementById('ng-search-input');
        searchInput.addEventListener('input', function () {
            clearTimeout(state.searchTimer);
            var q = searchInput.value.trim();
            if (q.length < 2) { document.getElementById('ng-search-results').classList.remove('show'); return; }
            state.searchTimer = setTimeout(function () { runSearch(q); }, 250);
        });

        // Delegate clicks on in-content links like <a data-ng-link="section/page">
        document.getElementById('ng-content').addEventListener('click', function (e) {
            var a = e.target.closest && e.target.closest('[data-ng-link]');
            if (a) { e.preventDefault(); openPage(a.getAttribute('data-ng-link')); }
        });
    }

    function esc(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : s; return d.innerHTML; }
    function initials(name) {
        var p = (name || '').trim().split(/\s+/).filter(Boolean);
        if (!p.length) return '?';
        return (p[0][0] + (p.length > 1 ? p[p.length - 1][0] : '')).toUpperCase();
    }
    function timeAgo(iso) {
        if (!iso) return '';
        var d = new Date(iso);
        return d.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
    }

    async function loadTree() {
        try {
            var res = await fetch('/api/nova-guide/tree');
            var data = await res.json();
            state.tree = data.sections || [];
            state.isAdmin = !!data.is_admin;
            renderTree();
        } catch (e) {
            document.getElementById('ng-tree').innerHTML = '<div class="ng-empty">Failed to load.</div>';
        }
    }

    function renderTree() {
        var el = document.getElementById('ng-tree');
        if (!state.tree || !state.tree.length) { el.innerHTML = '<div class="ng-empty">No sections available.</div>'; return; }
        var toolbar = state.isAdmin ? '<div class="ng-tree-toolbar"><button class="ng-add-folder-btn" id="ng-add-folder-btn"><i class="fas fa-folder-plus"></i> New Folder</button></div>' : '';
        el.innerHTML = toolbar + state.tree.map(function (sec, i) {
            var pages = sec.pages.map(function (p) {
                var count = p.note_count ? '<span class="ng-note-count">' + p.note_count + '</span>' : '';
                return '<div class="ng-page-row" data-id="' + esc(p.id) + '"><i class="fas ' + esc(p.icon || 'fa-file') + '"></i>' + esc(p.title) + count + '</div>';
            }).join('');
            var actions = '';
            if (state.isAdmin) {
                actions = '<div class="ng-folder-actions">'
                    + '<i class="fas fa-plus" title="Add a manual" data-add-page="' + esc(sec.id) + '"></i>'
                    + (sec.dynamic ? '<i class="fas fa-trash" title="Delete this folder" data-del-folder="' + esc(sec.id) + '"></i>' : '')
                    + '</div>';
            }
            return '<div class="ng-folder' + (i === 0 ? ' open' : '') + '" data-folder="' + esc(sec.id) + '">'
                + '<div class="ng-folder-head"><i class="fas ' + esc(sec.icon || 'fa-folder') + '"></i>' + esc(sec.title) + actions + '<i class="fas fa-chevron-right ng-chev"></i></div>'
                + '<div class="ng-folder-pages">' + pages + '</div>'
                + '</div>';
        }).join('');
        el.querySelectorAll('.ng-folder-head').forEach(function (h) {
            h.addEventListener('click', function () { h.parentElement.classList.toggle('open'); });
        });
        el.querySelectorAll('.ng-page-row').forEach(function (r) {
            r.addEventListener('click', function () { openPage(r.getAttribute('data-id')); });
        });
        el.querySelectorAll('[data-add-page]').forEach(function (i) {
            i.addEventListener('click', function (e) {
                e.stopPropagation();
                var folderId = i.getAttribute('data-add-page');
                var folderEl = el.querySelector('.ng-folder[data-folder="' + folderId + '"]');
                if (folderEl) folderEl.classList.add('open');
                showAddPageForm(folderId);
            });
        });
        el.querySelectorAll('[data-del-folder]').forEach(function (i) {
            i.addEventListener('click', function (e) { e.stopPropagation(); deleteFolder(i.getAttribute('data-del-folder')); });
        });
        var addFolderBtn = document.getElementById('ng-add-folder-btn');
        if (addFolderBtn) addFolderBtn.addEventListener('click', showAddFolderForm);
        if (state.currentId) {
            el.querySelectorAll('.ng-page-row').forEach(function (r) { r.classList.toggle('active', r.getAttribute('data-id') === state.currentId); });
            var folderId = state.currentId.split('/')[0];
            var folderEl = el.querySelector('.ng-folder[data-folder="' + folderId + '"]');
            if (folderEl) folderEl.classList.add('open');
        }
    }

    async function runSearch(q) {
        var box = document.getElementById('ng-search-results');
        try {
            var res = await fetch('/api/nova-guide/search?q=' + encodeURIComponent(q));
            var data = await res.json();
            var results = data.results || [];
            if (!results.length) { box.innerHTML = '<div class="ng-search-row" style="cursor:default;color:var(--text-muted,#777);">No matches.</div>'; box.classList.add('show'); return; }
            box.innerHTML = results.map(function (r) {
                return '<div class="ng-search-row" data-id="' + esc(r.id) + '"><span class="ngs-sec">' + esc(r.section_title) + '</span><br><b>' + esc(r.title) + '</b><span class="ngs-snip">…' + esc(r.snippet) + '…</span></div>';
            }).join('');
            box.querySelectorAll('.ng-search-row[data-id]').forEach(function (row) {
                row.addEventListener('click', function () { openPage(row.getAttribute('data-id')); box.classList.remove('show'); });
            });
            box.classList.add('show');
        } catch (e) { /* ignore */ }
    }

    async function openPage(id) {
        state.currentId = id;
        try { localStorage.setItem('novaGuideLastPage', id); } catch (e) { /* ignore */ }
        document.getElementById('ng-search-results').classList.remove('show');
        document.getElementById('ng-search-input').value = '';
        document.querySelectorAll('.ng-page-row').forEach(function (r) { r.classList.toggle('active', r.getAttribute('data-id') === id); });
        var content = document.getElementById('ng-content');
        content.innerHTML = '<div class="ng-empty">Loading…</div>';
        try {
            var res = await fetch('/api/nova-guide/page/' + id.split('/').map(encodeURIComponent).join('/'));
            var data = await res.json();
            if (!data.success) { content.innerHTML = '<div class="ng-empty">No access to this page, or it does not exist.</div>'; return; }
            renderPage(data);
        } catch (e) { content.innerHTML = '<div class="ng-empty">Failed to load this page.</div>'; }
    }

    function buildToc(html) {
        var matches = html.match(/<h3>(.*?)<\/h3>/g);
        if (!matches || matches.length < 2) return { html: html, toc: '' };
        var items = [];
        var i = 0;
        var withIds = html.replace(/<h3>(.*?)<\/h3>/g, function (full, text) {
            var anchor = 'ng-h-' + (i++);
            items.push('<li><a data-ng-jump="' + anchor + '">' + text + '</a></li>');
            return '<h3 id="' + anchor + '">' + text + '</h3>';
        });
        var toc = '<div class="ng-toc"><div class="ng-toc-head"><i class="fas fa-list"></i> On this page</div><ul>' + items.join('') + '</ul></div>';
        return { html: withIds, toc: toc };
    }

    function renderPage(data) {
        var content = document.getElementById('ng-content');
        var notesHtml = (data.notes || []).map(noteHtml).join('') || '<div style="font-size:12.5px;color:var(--text-muted,#777);">No notes yet — be the first to leave one.</div>';
        var overriddenTag = data.overridden ? ' <span class="ng-note-count" title="This built-in manual has admin edits">Edited</span>' : '';
        var crumb = '<div class="ng-crumb">' + esc(data.section_title) + ' <i class="fas fa-chevron-right"></i> <span class="cur">' + esc(data.title) + '</span>' + overriddenTag + '</div>';
        var processed = buildToc(data.content);
        var pageToolbar = '';
        if (state.isAdmin) {
            var delBtn = data.dynamic
                ? '<button class="ng-danger" id="ng-page-delete"><i class="fas fa-trash"></i> Delete Manual</button>'
                : (data.overridden ? '<button class="ng-danger" id="ng-page-delete"><i class="fas fa-rotate-left"></i> Reset to Default</button>' : '');
            pageToolbar = '<div class="ng-page-toolbar"><button id="ng-page-edit"><i class="fas fa-pen"></i> Edit Manual</button>' + delBtn + '</div>';
        }
        content.innerHTML = '<div class="ng-page-inner">' + crumb + pageToolbar + processed.toc + processed.html
            + '<div class="ng-notes">'
            + '<div class="ng-notes-head"><i class="fas fa-note-sticky"></i> Staff Notes' + (data.notes && data.notes.length ? ' <span class="ng-note-count">' + data.notes.length + '</span>' : '') + '</div>'
            + '<div id="ng-notes-list">' + notesHtml + '</div>'
            + '<div class="ng-note-add"><textarea id="ng-note-input" placeholder="Leave a tip or note for other staff…" maxlength="2000"></textarea><button id="ng-note-submit">Add</button></div>'
            + '</div></div>';
        content.scrollTop = 0;
        content.querySelectorAll('[data-ng-jump]').forEach(function (a) {
            a.addEventListener('click', function (e) {
                e.preventDefault();
                var target = document.getElementById(a.getAttribute('data-ng-jump'));
                if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
            });
        });
        wireNoteActions(data.id);
        document.getElementById('ng-note-submit').addEventListener('click', function () { submitNote(data.id); });
        if (state.isAdmin) {
            document.getElementById('ng-page-edit').addEventListener('click', function () { showEditPageForm(data); });
            var delEl = document.getElementById('ng-page-delete');
            if (delEl) delEl.addEventListener('click', function () { deletePage(data); });
        }
    }

    function noteHtml(n) {
        var edited = n.edited_by ? '<div class="ng-note-edited">Edited by ' + esc(n.edited_by) + '</div>' : '';
        return '<div class="ng-note" data-note-id="' + esc(n.id) + '">'
            + '<div class="ng-note-top"><div class="ng-note-av">' + esc(initials(n.author)) + '</div>'
            + '<div class="ng-note-author">' + esc(n.author) + '</div>'
            + '<div class="ng-note-time">' + esc(timeAgo(n.updated_at || n.created_at)) + '</div></div>'
            + '<div class="ng-note-text">' + esc(n.text) + '</div>' + edited
            + '<div class="ng-note-actions"><button data-act="edit"><i class="fas fa-pen"></i> Edit</button><button data-act="delete"><i class="fas fa-trash"></i> Delete</button></div>'
            + '</div>';
    }

    function wireNoteActions(pageId) {
        document.querySelectorAll('#ng-notes-list .ng-note').forEach(function (el) {
            var noteId = el.getAttribute('data-note-id');
            el.querySelector('[data-act="edit"]').addEventListener('click', function () { editNote(el, noteId, pageId); });
            el.querySelector('[data-act="delete"]').addEventListener('click', function () { deleteNote(noteId, pageId); });
        });
    }

    async function submitNote(pageId) {
        var input = document.getElementById('ng-note-input');
        var text = input.value.trim();
        if (!text) return;
        try {
            var res = await fetch('/api/nova-guide/page/' + pageId.split('/').map(encodeURIComponent).join('/') + '/notes', {
                method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: text })
            });
            var data = await res.json();
            if (data.success) { openPage(pageId); loadTree(); }
        } catch (e) { /* ignore */ }
    }

    function editNote(el, noteId, pageId) {
        var textEl = el.querySelector('.ng-note-text');
        var current = textEl.textContent;
        var ta = document.createElement('textarea');
        ta.value = current;
        ta.style.cssText = 'width:100%;min-height:50px;background:rgba(255,255,255,.05);border:1px solid #a78bfa;border-radius:8px;padding:8px 10px;color:#fff;font-size:12.5px;font-family:inherit;';
        textEl.replaceWith(ta);
        ta.focus();
        var actions = el.querySelector('.ng-note-actions');
        actions.innerHTML = '<button data-act="save"><i class="fas fa-check"></i> Save</button><button data-act="cancel"><i class="fas fa-xmark"></i> Cancel</button>';
        actions.querySelector('[data-act="save"]').addEventListener('click', async function () {
            var newText = ta.value.trim();
            if (!newText) return;
            try {
                var res = await fetch('/api/nova-guide/notes/' + noteId, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: newText }) });
                var data = await res.json();
                if (data.success) openPage(pageId);
            } catch (e) { /* ignore */ }
        });
        actions.querySelector('[data-act="cancel"]').addEventListener('click', function () { openPage(pageId); });
    }

    async function deleteNote(noteId, pageId) {
        if (!confirm('Delete this note? This cannot be undone.')) return;
        try {
            var res = await fetch('/api/nova-guide/notes/' + noteId, { method: 'DELETE' });
            var data = await res.json();
            if (data.success) { openPage(pageId); loadTree(); }
        } catch (e) { /* ignore */ }
    }

    // ---- Admin authoring: folders & manuals ----

    var ICON_CHOICES = ['fa-file-lines', 'fa-book', 'fa-book-open', 'fa-folder', 'fa-folder-open', 'fa-desktop',
        'fa-key', 'fa-shield-halved', 'fa-wrench', 'fa-screwdriver-wrench', 'fa-gear', 'fa-gears', 'fa-bell',
        'fa-bullhorn', 'fa-users', 'fa-user-group', 'fa-user-shield', 'fa-headset', 'fa-chart-line', 'fa-circle-info',
        'fa-triangle-exclamation', 'fa-circle-question', 'fa-clipboard-list', 'fa-list-ol', 'fa-list-check',
        'fa-lock', 'fa-unlock', 'fa-plug', 'fa-server', 'fa-database', 'fa-code', 'fa-terminal', 'fa-microchip',
        'fa-network-wired', 'fa-wifi', 'fa-power-off', 'fa-clock', 'fa-calendar-days', 'fa-envelope', 'fa-comment',
        'fa-star', 'fa-flag', 'fa-bug', 'fa-toolbox', 'fa-gamepad', 'fa-trophy', 'fa-compass', 'fa-map', 'fa-tag'];

    function iconPickerHtml(fieldId, selected) {
        selected = selected || 'fa-file-lines';
        var opts = ICON_CHOICES.map(function (ic) {
            return '<i class="fas ' + ic + (ic === selected ? ' ng-icon-sel' : '') + '" data-icon-opt="' + ic + '" title="' + ic + '"></i>';
        }).join('');
        return '<input type="hidden" id="' + fieldId + '" value="' + esc(selected) + '">'
            + '<div class="ng-icon-picker" data-for="' + fieldId + '">' + opts + '</div>';
    }

    function wireIconPicker(container, fieldId) {
        var picker = container.querySelector('.ng-icon-picker[data-for="' + fieldId + '"]');
        if (!picker) return;
        picker.querySelectorAll('[data-icon-opt]').forEach(function (el) {
            el.addEventListener('click', function () {
                picker.querySelectorAll('[data-icon-opt]').forEach(function (o) { o.classList.remove('ng-icon-sel'); });
                el.classList.add('ng-icon-sel');
                document.getElementById(fieldId).value = el.getAttribute('data-icon-opt');
            });
        });
    }

    // Special content boxes (callouts, mockups, step lists, etc.) render as solid
    // blocks with no natural "blank line" to click into right after/between them.
    // These helpers guarantee one always exists while editing, and strip out any
    // that the user never actually typed into before saving.
    var NG_BLOCK_CLASSES = ['ng-callout', 'ng-mock', 'ng-mock-picker', 'ng-steps', 'ng-fix', 'ng-example', 'ng-legend'];

    function _ngIsSpecialBlock(el) {
        return !!(el && el.nodeType === 1 && NG_BLOCK_CLASSES.some(function (c) { return el.classList.contains(c); }));
    }
    function _ngIsGapParagraph(el) {
        if (!el || el.tagName !== 'P') return false;
        var t = (el.textContent || '').replace(/\u00a0/g, ' ').trim();
        return t === '' && !el.querySelector('img,a,strong,em,b,i,u');
    }
    function _ngNormalizeEditableHtml(html) {
        var wrap = document.createElement('div');
        wrap.innerHTML = html;
        Array.prototype.slice.call(wrap.children).forEach(function (el) {
            if (!_ngIsSpecialBlock(el)) return;
            var next = el.nextElementSibling;
            if (!next || _ngIsSpecialBlock(next)) {
                var gap = document.createElement('p');
                gap.innerHTML = '<br>';
                el.parentNode.insertBefore(gap, next);
            }
        });
        if (!_ngIsGapParagraph(wrap.lastElementChild)) {
            var endGap = document.createElement('p');
            endGap.innerHTML = '<br>';
            wrap.appendChild(endGap);
        }
        return wrap.innerHTML;
    }
    function _ngStripGapParagraphs(html) {
        var wrap = document.createElement('div');
        wrap.innerHTML = html;
        Array.prototype.slice.call(wrap.children).forEach(function (el) {
            if (_ngIsGapParagraph(el)) wrap.removeChild(el);
        });
        return wrap.innerHTML;
    }

    function richEditorHtml(fieldId, initialHtml) {
        initialHtml = _ngNormalizeEditableHtml(initialHtml || '<p>Type your manual here…</p>');
        return '<div class="ng-rte" data-field="' + fieldId + '">'
            + '<div class="ng-rte-toolbar">'
            + '<button type="button" data-cmd="bold" title="Bold"><i class="fas fa-bold"></i></button>'
            + '<button type="button" data-cmd="italic" title="Italic"><i class="fas fa-italic"></i></button>'
            + '<button type="button" data-cmd="underline" title="Underline"><i class="fas fa-underline"></i></button>'
            + '<span class="ng-rte-sep"></span>'
            + '<button type="button" data-block="H2" title="Section heading">H2</button>'
            + '<button type="button" data-block="H3" title="Sub-heading">H3</button>'
            + '<button type="button" data-block="P" title="Normal text">¶</button>'
            + '<span class="ng-rte-sep"></span>'
            + '<button type="button" data-cmd="insertUnorderedList" title="Bullet list"><i class="fas fa-list-ul"></i></button>'
            + '<button type="button" data-cmd="insertOrderedList" title="Numbered list"><i class="fas fa-list-ol"></i></button>'
            + '<button type="button" data-link="1" title="Insert link"><i class="fas fa-link"></i></button>'
            + '<span class="ng-rte-sep"></span>'
            + '<button type="button" data-callout="info" title="Info callout"><i class="fas fa-circle-info"></i></button>'
            + '<button type="button" data-callout="warn" title="Warning callout"><i class="fas fa-triangle-exclamation"></i></button>'
            + '<button type="button" data-steps="1" title="Numbered steps block"><i class="fas fa-list-check"></i></button>'
            + '<button type="button" data-insert-gap="1" title="Insert a blank line here (use if you are stuck inside a box)"><i class="fas fa-square-plus"></i></button>'
            + '<span class="ng-rte-sep"></span>'
            + '<button type="button" data-cmd="undo" title="Undo"><i class="fas fa-rotate-left"></i></button>'
            + '<button type="button" data-cmd="redo" title="Redo"><i class="fas fa-rotate-right"></i></button>'
            + '<span class="ng-rte-sep"></span>'
            + '<button type="button" data-toggle-src="1" title="View/edit raw HTML (advanced)"><i class="fas fa-code"></i></button>'
            + '</div>'
            + '<div class="ng-rte-canvas" id="' + fieldId + '_canvas" contenteditable="true">' + initialHtml + '</div>'
            + '<textarea class="ng-rte-source" id="' + fieldId + '_source" style="display:none;">' + esc(initialHtml) + '</textarea>'
            + '</div>';
    }

    // Walks up from a selection node to find the nearest special-box ancestor
    // (if the caret is anywhere inside one), so Enter/insert actions can escape
    // out to a real sibling paragraph instead of nesting inside the box.
    function _ngClosestSpecialBlock(canvas, node) {
        var el = node;
        while (el && el !== canvas) {
            if (el.nodeType === 1 && _ngIsSpecialBlock(el)) return el;
            el = el.parentNode;
        }
        return null;
    }
    function _ngPlaceCaretAt(el, atStart) {
        var range = document.createRange();
        range.selectNodeContents(el);
        range.collapse(!!atStart);
        var sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
    }
    function _ngEscapeToNewParagraphAfter(canvas, blockEl) {
        var p = document.createElement('p');
        p.innerHTML = '<br>';
        if (blockEl.nextSibling) blockEl.parentNode.insertBefore(p, blockEl.nextSibling);
        else blockEl.parentNode.appendChild(p);
        _ngPlaceCaretAt(p, true);
        p.scrollIntoView({ block: 'nearest' });
    }
    // Inserts new block HTML as a real sibling after the current box (if the
    // caret is inside one) instead of nesting it via execCommand at the raw
    // caret position, which would otherwise corrupt the box's own markup.
    function _ngInsertBlockHtmlSmart(canvas, htmlString) {
        var sel = window.getSelection();
        var node = sel.rangeCount ? sel.getRangeAt(0).startContainer : null;
        var block = node ? _ngClosestSpecialBlock(canvas, node) : null;
        if (!block) { document.execCommand('insertHTML', false, htmlString); return; }
        var temp = document.createElement('div');
        temp.innerHTML = htmlString;
        var nodes = Array.prototype.slice.call(temp.childNodes);
        var anchor = block.nextSibling;
        var lastInserted = null;
        nodes.forEach(function (n) { lastInserted = block.parentNode.insertBefore(n, anchor); });
        if (lastInserted && lastInserted.nodeType === 1) _ngPlaceCaretAt(lastInserted, false);
        if (lastInserted) lastInserted.scrollIntoView({ block: 'nearest' });
    }

    function wireRichEditor(fieldId) {
        var root = document.querySelector('.ng-rte[data-field="' + fieldId + '"]');
        if (!root) return;
        var canvas = document.getElementById(fieldId + '_canvas');
        var source = document.getElementById(fieldId + '_source');
        // Pressing Enter while the caret is anywhere inside a special box would
        // otherwise just add a line break inside that box — escape out to a
        // real new paragraph right after it instead.
        canvas.addEventListener('keydown', function (e) {
            if (e.key !== 'Enter' || e.shiftKey || e.ctrlKey || e.metaKey) return;
            var sel = window.getSelection();
            if (!sel.rangeCount) return;
            var block = _ngClosestSpecialBlock(canvas, sel.getRangeAt(0).startContainer);
            if (block) { e.preventDefault(); _ngEscapeToNewParagraphAfter(canvas, block); }
        });
        root.querySelectorAll('[data-cmd]').forEach(function (btn) {
            btn.addEventListener('click', function () { canvas.focus(); document.execCommand(btn.getAttribute('data-cmd'), false, null); });
        });
        root.querySelectorAll('[data-block]').forEach(function (btn) {
            btn.addEventListener('click', function () { canvas.focus(); document.execCommand('formatBlock', false, btn.getAttribute('data-block')); });
        });
        var linkBtn = root.querySelector('[data-link]');
        if (linkBtn) linkBtn.addEventListener('click', function () {
            var url = prompt('Link URL (https://…):');
            if (url) { canvas.focus(); document.execCommand('createLink', false, url); }
        });
        root.querySelectorAll('[data-callout]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                var kind = btn.getAttribute('data-callout');
                var icon = kind === 'warn' ? 'fa-triangle-exclamation' : 'fa-circle-info';
                var html = '<div class="ng-callout ng-callout-' + kind + '"><i class="fas ' + icon + '"></i><div>Type your note here…</div></div><p><br></p>';
                _ngInsertBlockHtmlSmart(canvas, html);
                canvas.focus();
            });
        });
        var stepsBtn = root.querySelector('[data-steps]');
        if (stepsBtn) stepsBtn.addEventListener('click', function () {
            var html = '<div class="ng-steps">'
                + '<div class="ng-step"><div class="ng-step-n">1</div><div>First step…</div></div>'
                + '<div class="ng-step"><div class="ng-step-n">2</div><div>Second step…</div></div>'
                + '</div><p><br></p>';
            _ngInsertBlockHtmlSmart(canvas, html);
            canvas.focus();
        });
        var gapBtn = root.querySelector('[data-insert-gap]');
        if (gapBtn) gapBtn.addEventListener('click', function () {
            var sel = window.getSelection();
            var node = sel.rangeCount ? sel.getRangeAt(0).startContainer : null;
            var block = node ? _ngClosestSpecialBlock(canvas, node) : null;
            if (block) { _ngEscapeToNewParagraphAfter(canvas, block); }
            else { canvas.focus(); document.execCommand('insertHTML', false, '<p><br></p>'); }
            canvas.focus();
        });
        var toggleBtn = root.querySelector('[data-toggle-src]');
        if (toggleBtn) toggleBtn.addEventListener('click', function () {
            var showingSource = source.style.display !== 'none';
            if (showingSource) {
                canvas.innerHTML = source.value;
                canvas.style.display = '';
                source.style.display = 'none';
                toggleBtn.classList.remove('ng-active');
            } else {
                source.value = canvas.innerHTML;
                source.style.display = '';
                canvas.style.display = 'none';
                toggleBtn.classList.add('ng-active');
            }
        });
    }

    function getRichEditorValue(fieldId) {
        var canvas = document.getElementById(fieldId + '_canvas');
        var source = document.getElementById(fieldId + '_source');
        var raw = (source && source.style.display !== 'none') ? source.value : (canvas ? canvas.innerHTML : '');
        return _ngStripGapParagraphs(raw).trim();
    }

    function showAddFolderForm() {
        var el = document.getElementById('ng-tree');
        if (el.querySelector('.ng-inline-form')) return;
        var form = document.createElement('div');
        form.className = 'ng-inline-form';
        form.innerHTML = '<input type="text" id="ng-nf-title" placeholder="Folder name…" maxlength="80">'
            + '<div class="ng-field-label">Icon</div>' + iconPickerHtml('ng-nf-icon', 'fa-folder-open')
            + '<label><input type="checkbox" id="ng-nf-admin"> Admins only</label>'
            + '<div class="ng-form-actions"><button class="ng-form-cancel" id="ng-nf-cancel">Cancel</button><button class="ng-form-save" id="ng-nf-save">Create</button></div>';
        el.insertBefore(form, el.children[1] || null);
        wireIconPicker(form, 'ng-nf-icon');
        document.getElementById('ng-nf-title').focus();
        document.getElementById('ng-nf-cancel').addEventListener('click', function () { form.remove(); });
        document.getElementById('ng-nf-save').addEventListener('click', submitAddFolder);
    }

    async function submitAddFolder() {
        var title = document.getElementById('ng-nf-title').value.trim();
        if (!title) return;
        var icon = document.getElementById('ng-nf-icon').value || 'fa-folder-open';
        var adminOnly = document.getElementById('ng-nf-admin').checked;
        try {
            var res = await fetch('/api/nova-guide/folders', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title: title, icon: icon, admin_only: adminOnly })
            });
            var data = await res.json();
            if (data.success) { loadTree(); } else { alert(data.error || 'Could not create folder.'); }
        } catch (e) { /* ignore */ }
    }

    function showAddPageForm(folderId) {
        var folderEl = document.querySelector('.ng-folder[data-folder="' + folderId + '"] .ng-folder-pages');
        if (!folderEl || folderEl.querySelector('.ng-inline-form')) return;
        var form = document.createElement('div');
        form.className = 'ng-inline-form';
        form.innerHTML = '<input type="text" id="ng-np-title" placeholder="Manual title…" maxlength="120">'
            + '<div class="ng-field-label">Icon</div>' + iconPickerHtml('ng-np-icon', 'fa-file-lines')
            + '<div class="ng-field-label">Content</div>' + richEditorHtml('ng-np-content', '')
            + '<div class="ng-form-actions"><button class="ng-form-cancel" id="ng-np-cancel">Cancel</button><button class="ng-form-save" id="ng-np-save">Create</button></div>';
        folderEl.insertBefore(form, folderEl.firstChild);
        wireIconPicker(form, 'ng-np-icon');
        wireRichEditor('ng-np-content');
        document.getElementById('ng-np-title').focus();
        document.getElementById('ng-np-cancel').addEventListener('click', function () { form.remove(); });
        document.getElementById('ng-np-save').addEventListener('click', function () { submitAddPage(folderId); });
    }

    async function submitAddPage(folderId) {
        var title = document.getElementById('ng-np-title').value.trim();
        var content = getRichEditorValue('ng-np-content');
        if (!title || !content) return;
        var icon = document.getElementById('ng-np-icon').value || 'fa-file-lines';
        try {
            var res = await fetch('/api/nova-guide/folders/' + encodeURIComponent(folderId) + '/pages', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title: title, icon: icon, content: content })
            });
            var data = await res.json();
            if (data.success) { loadTree(); openPage(folderId + '/' + data.page.id); } else { alert(data.error || 'Could not create page.'); }
        } catch (e) { /* ignore */ }
    }

    async function deleteFolder(folderId) {
        if (!confirm('Delete this whole folder and all its manuals? This cannot be undone.')) return;
        try {
            var res = await fetch('/api/nova-guide/folders/' + encodeURIComponent(folderId), { method: 'DELETE' });
            var data = await res.json();
            if (data.success) {
                if (state.currentId && state.currentId.split('/')[0] === folderId) {
                    state.currentId = null;
                    document.getElementById('ng-content').innerHTML = '<div class="ng-empty">Pick a page from the folders on the left, or search above.</div>';
                }
                loadTree();
            } else { alert(data.error || 'Could not delete folder.'); }
        } catch (e) { /* ignore */ }
    }

    function showEditPageForm(data) {
        var content = document.getElementById('ng-content');
        var folderId = data.id.split('/')[0];
        var pageId = data.id.split('/')[1];
        content.innerHTML = '<div class="ng-inline-form">'
            + '<input type="text" id="ng-ep-title" placeholder="Manual title…" maxlength="120" value="' + esc(data.title) + '">'
            + '<div class="ng-field-label">Icon</div>' + iconPickerHtml('ng-ep-icon', data.icon)
            + '<div class="ng-field-label">Content</div>' + richEditorHtml('ng-ep-content', data.content)
            + '<div class="ng-form-actions"><button class="ng-form-cancel" id="ng-ep-cancel">Cancel</button><button class="ng-form-save" id="ng-ep-save">Save Changes</button></div>'
            + '</div>';
        wireIconPicker(content, 'ng-ep-icon');
        wireRichEditor('ng-ep-content');
        document.getElementById('ng-ep-cancel').addEventListener('click', function () { openPage(data.id); });
        document.getElementById('ng-ep-save').addEventListener('click', function () { submitEditPage(folderId, pageId); });
    }

    async function submitEditPage(folderId, pageId) {
        var title = document.getElementById('ng-ep-title').value.trim();
        var content = getRichEditorValue('ng-ep-content');
        if (!title || !content) return;
        var icon = document.getElementById('ng-ep-icon').value || 'fa-file-lines';
        try {
            var res = await fetch('/api/nova-guide/folders/' + encodeURIComponent(folderId) + '/pages/' + encodeURIComponent(pageId), {
                method: 'PUT', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title: title, icon: icon, content: content })
            });
            var data = await res.json();
            if (data.success) { loadTree(); openPage(folderId + '/' + pageId); } else { alert(data.error || 'Could not save page.'); }
        } catch (e) { /* ignore */ }
    }

    async function deletePage(data) {
        var isReset = !data.dynamic && data.overridden;
        var msg = isReset ? 'Reset this manual back to its original built-in content? Your edits will be lost.' : 'Delete this manual? This cannot be undone.';
        if (!confirm(msg)) return;
        var folderId = data.id.split('/')[0];
        var pageId = data.id.split('/')[1];
        try {
            var res = await fetch('/api/nova-guide/folders/' + encodeURIComponent(folderId) + '/pages/' + encodeURIComponent(pageId), { method: 'DELETE' });
            var resData = await res.json();
            if (resData.success) {
                if (isReset) {
                    loadTree(); openPage(data.id);
                } else {
                    state.currentId = null;
                    document.getElementById('ng-content').innerHTML = '<div class="ng-empty">Pick a page from the folders on the left, or search above.</div>';
                    loadTree();
                }
            } else { alert(resData.error || 'Could not delete page.'); }
        } catch (e) { /* ignore */ }
    }

    function open() {
        injectStyles();
        buildDom();
        document.getElementById('ng-backdrop').classList.add('show');
        document.getElementById('ng-drawer').classList.add('show');
        if (!state.tree) {
            loadTree();
            if (!state.currentId) {
                var last = null;
                try { last = localStorage.getItem('novaGuideLastPage'); } catch (e) { /* ignore */ }
                if (last) openPage(last);
            }
        }
    }

    function close() {
        var d = document.getElementById('ng-drawer');
        var b = document.getElementById('ng-backdrop');
        if (d) d.classList.remove('show');
        if (b) b.classList.remove('show');
    }

    window.novaGuide = { open: open, close: close, openPage: openPage };
})();
