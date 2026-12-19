/* ===========================================================
   NOVA GUIDE — in-app manual / help drawer
   Self-contained module: injects its own styles + DOM on first open.
   base.html only needs the header button and this script include.

   Keys while open: Esc closes (or clears the search first), "/" focuses
   the search, arrow keys + Enter move through search results.

   "New window" pops the guide out to /guide (templates/nova_guide_window.html),
   which loads this same script in standalone mode: full window, no backdrop,
   the address follows the open page, and Nova links open in the main window.
   =========================================================== */
(function () {
    'use strict';

    var STYLE_ID = 'nova-guide-styles';
    var WIDE_KEY = 'novaGuideWide';
    var LAST_KEY = 'novaGuideLastPage';
    var POPUP_NAME = 'novaGuideWindow';                 // one guide window, re-used
    var STANDALONE = !!window.NOVA_GUIDE_STANDALONE;    // set by the /guide page
    var state = {
        tree: null,
        currentId: null,
        loading: false,
        searchTimer: null,
        searchSeq: 0,
        isAdmin: false,
        pendingId: null,
        media: {},          // id -> picture/video on the open page
        focusMedia: null,   // scroll to this one after the page re-renders
    };

    function injectStyles() {
        if (document.getElementById(STYLE_ID)) return;
        var css = `
        /* ---- frame ---- */
        #ng-backdrop{position:fixed;inset:0;background:rgba(4,4,7,.55);z-index:99990;display:none;opacity:0;transition:opacity .2s ease;}
        #ng-backdrop.show{display:block;opacity:1;}
        #ng-drawer{--ng-acc:var(--primary,#7c6cf2);--ng-acc-rgb:var(--primary-rgb,124,108,242);
            position:fixed;top:0;right:0;height:100%;width:min(980px,100vw);background:var(--background,#0b0b0e);
            border-left:1px solid var(--border-light,#2f2f38);z-index:99991;display:flex;flex-direction:column;
            transform:translateX(100%);transition:transform .24s cubic-bezier(.2,.8,.3,1),width .2s ease;box-shadow:-12px 0 40px rgba(0,0,0,.45);
            color:var(--text-secondary,#a0a0ab);font-size:13.5px;}
        #ng-drawer.show{transform:translateX(0);}
        #ng-drawer.ng-wide{width:min(1320px,100vw);}
        #ng-drawer *{box-sizing:border-box;}
        #ng-drawer button{font-family:inherit;}
        #ng-drawer.ng-standalone{width:100%;border-left:0;box-shadow:none;transform:none;transition:none;}
        #ng-drawer.ng-standalone #ng-close-btn,#ng-drawer.ng-standalone #ng-wide-btn,#ng-drawer.ng-standalone #ng-pop-btn{display:none;}

        /* ---- header ---- */
        .ng-head{display:flex;align-items:center;gap:10px;height:54px;padding:0 12px 0 16px;border-bottom:1px solid var(--border,#24242b);flex-shrink:0;}
        .ng-brand{display:flex;align-items:center;gap:9px;background:none;border:0;padding:4px 6px 4px 0;cursor:pointer;color:var(--text-primary,#ededf0);flex-shrink:0;border-radius:6px;}
        .ng-brand i{font-size:14px;color:var(--ng-acc);}
        .ng-brand span{font-family:var(--font-display,inherit);font-size:14.5px;font-weight:600;letter-spacing:-.01em;}
        .ng-search{position:relative;flex:1;max-width:460px;margin-left:8px;}
        .ng-search > i{position:absolute;left:11px;top:50%;transform:translateY(-50%);color:var(--text-muted,#6b6b76);font-size:12px;pointer-events:none;}
        .ng-search input{width:100%;height:34px;padding:0 44px 0 32px;border-radius:7px;background:var(--surface,#131317);border:1px solid var(--border,#24242b);color:var(--text-primary,#ededf0);font-size:13px;font-family:inherit;}
        .ng-search input::placeholder{color:var(--text-muted,#6b6b76);}
        .ng-search input:focus{outline:none;border-color:rgba(var(--ng-acc-rgb),.6);}
        .ng-search-key{position:absolute;right:8px;top:50%;transform:translateY(-50%);pointer-events:none;}
        .ng-head-btns{display:flex;align-items:center;gap:4px;margin-left:auto;flex-shrink:0;}
        .ng-icon-btn{height:32px;min-width:32px;padding:0 9px;border-radius:7px;border:1px solid transparent;background:transparent;color:var(--text-secondary,#a0a0ab);cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:7px;font-size:12.5px;}
        .ng-icon-btn:hover{background:var(--surface-hover,#1d1d23);border-color:var(--border,#24242b);color:var(--text-primary,#ededf0);}
        .ng-icon-btn:focus-visible,.ng-brand:focus-visible{outline:2px solid rgba(var(--ng-acc-rgb),.6);outline-offset:1px;}
        #ng-toc-btn{display:none;}

        /* ---- search results ---- */
        .ng-search-results{position:absolute;top:calc(100% + 6px);left:0;width:max(100%,420px);max-width:calc(100vw - 24px);max-height:min(64vh,520px);overflow-y:auto;
            background:var(--surface,#131317);border:1px solid var(--border-light,#2f2f38);border-radius:8px;box-shadow:0 16px 40px rgba(0,0,0,.5);display:none;z-index:5;padding:4px;}
        .ng-search-results.show{display:block;}
        .ng-search-row{padding:9px 10px;border-radius:6px;cursor:pointer;}
        .ng-search-row + .ng-search-row{margin-top:1px;}
        .ng-search-row:hover,.ng-search-row.on{background:var(--surface-hover,#1d1d23);}
        .ngs-title{display:flex;align-items:baseline;gap:8px;color:var(--text-primary,#ededf0);font-size:13px;font-weight:500;}
        .ngs-sec{margin-left:auto;font-size:11px;color:var(--text-muted,#6b6b76);white-space:nowrap;flex-shrink:0;}
        .ngs-snip{display:block;margin-top:3px;color:var(--text-muted,#8a8a95);font-size:12px;line-height:1.5;}
        .ng-search-results mark{background:rgba(var(--ng-acc-rgb),.22);color:var(--text-primary,#ededf0);border-radius:2px;padding:0 1px;}
        .ng-search-none{padding:14px 12px;color:var(--text-muted,#6b6b76);font-size:12.5px;}
        .ng-search-foot{padding:7px 10px 5px;border-top:1px solid var(--border,#24242b);margin-top:4px;font-size:11px;color:var(--text-muted,#6b6b76);display:flex;gap:12px;}

        /* ---- body ---- */
        .ng-body{flex:1;display:flex;min-height:0;position:relative;}
        .ng-tree{width:256px;flex-shrink:0;border-right:1px solid var(--border,#24242b);overflow-y:auto;padding:12px 8px 24px;background:var(--background,#0b0b0e);}
        .ng-tree-toolbar{padding:0 4px 10px;}
        .ng-folder{margin-bottom:2px;}
        .ng-folder-head{display:flex;align-items:center;gap:9px;padding:6px 8px;border-radius:6px;cursor:pointer;font-size:12.5px;font-weight:600;color:var(--text-primary,#ededf0);user-select:none;line-height:1.35;}
        .ng-folder-head > i:first-child{color:var(--text-muted,#6b6b76);font-size:12px;width:14px;text-align:center;flex-shrink:0;}
        .ng-folder-head:hover{background:var(--surface,#131317);}
        .ng-folder-head .ng-chev{margin-left:auto;font-size:9px;color:var(--text-muted,#6b6b76);transition:transform .15s;flex-shrink:0;}
        .ng-folder-actions + .ng-chev{margin-left:6px;}
        .ng-folder.open .ng-folder-head .ng-chev{transform:rotate(90deg);}
        .ng-folder-pages{display:none;margin:2px 0 8px 15px;padding-left:8px;border-left:1px solid var(--border,#24242b);}
        .ng-folder.open .ng-folder-pages{display:block;}
        .ng-page-row{position:relative;display:flex;align-items:flex-start;gap:8px;padding:5px 8px;border-radius:5px;cursor:pointer;font-size:12.5px;line-height:1.4;color:var(--text-secondary,#a0a0ab);}
        .ng-page-row > i{width:13px;text-align:center;font-size:10.5px;margin-top:3px;color:var(--text-muted,#6b6b76);flex-shrink:0;}
        .ng-page-row:hover{background:var(--surface,#131317);color:var(--text-primary,#ededf0);}
        .ng-page-row.active{background:var(--surface-hover,#1d1d23);color:var(--text-primary,#ededf0);}
        .ng-page-row.active > i{color:var(--ng-acc);}
        .ng-page-row.active::before{content:'';position:absolute;left:-9px;top:4px;bottom:4px;width:2px;border-radius:1px;background:var(--ng-acc);}
        .ng-note-count{margin-left:auto;font-size:10px;font-weight:600;color:var(--text-muted,#8a8a95);background:var(--surface-light,#18181d);border:1px solid var(--border,#24242b);border-radius:10px;padding:0 6px;line-height:16px;flex-shrink:0;}
        .ng-content{flex:1;min-width:0;overflow-y:auto;scroll-behavior:smooth;}
        .ng-page-inner{max-width:780px;padding:26px 40px 56px;animation:ngFade .18s ease;}
        @keyframes ngFade{from{opacity:0;}to{opacity:1;}}
        .ng-empty{color:var(--text-muted,#6b6b76);font-size:13px;text-align:center;padding:60px 20px;}

        /* ---- page typography ---- */
        .ng-crumb{display:flex;align-items:center;gap:7px;font-size:12px;color:var(--text-muted,#6b6b76);margin-bottom:14px;}
        .ng-crumb i{font-size:8px;}
        .ng-crumb .ng-tag{margin-left:6px;}
        .ng-tag{font-size:10.5px;font-weight:600;color:var(--text-secondary,#a0a0ab);background:var(--surface-light,#18181d);border:1px solid var(--border,#24242b);border-radius:4px;padding:1px 6px;}
        .ng-content h2{font-family:var(--font-display,inherit);font-size:23px;line-height:1.25;font-weight:600;letter-spacing:-.02em;color:var(--text-primary,#ededf0);margin:0 0 10px;}
        .ng-content h3{font-size:15px;font-weight:600;color:var(--text-primary,#ededf0);margin:30px 0 10px;padding-top:20px;border-top:1px solid var(--border,#24242b);scroll-margin-top:16px;}
        .ng-content h4{font-size:13.5px;font-weight:600;color:var(--text-primary,#ededf0);margin:20px 0 8px;}
        .ng-content p{font-size:13.5px;line-height:1.7;margin:0 0 12px;}
        .ng-content ul,.ng-content ol{font-size:13.5px;line-height:1.7;margin:0 0 14px;padding-left:20px;}
        .ng-content li{margin-bottom:4px;}
        .ng-content li::marker{color:var(--text-muted,#6b6b76);}
        .ng-content b,.ng-content strong{color:var(--text-primary,#ededf0);font-weight:600;}
        .ng-content i.fas,.ng-content i.fab,.ng-content i.far{font-size:.92em;}
        .ng-content code{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:12px;background:var(--surface-light,#18181d);border:1px solid var(--border,#24242b);padding:0 5px;border-radius:4px;color:var(--text-primary,#ededf0);white-space:nowrap;}
        .ng-content kbd,.ng-search-key kbd{display:inline-block;min-width:20px;padding:0 6px;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11px;line-height:18px;text-align:center;color:var(--text-primary,#ededf0);background:var(--surface-light,#18181d);border:1px solid var(--border-light,#2f2f38);border-bottom-width:2px;border-radius:4px;}
        .ng-content a[data-ng-link],.ng-content a[href]{color:var(--text-primary,#ededf0);cursor:pointer;text-decoration:underline;text-decoration-color:rgba(var(--ng-acc-rgb),.55);text-underline-offset:3px;text-decoration-thickness:1px;}
        .ng-content a[data-ng-link]:hover,.ng-content a[href]:hover{text-decoration-color:var(--ng-acc);}
        .ng-lead,.ng-content p.ng-lead{font-size:15px;line-height:1.6;color:var(--text-secondary,#a0a0ab);margin:0 0 22px;}
        .ng-content p.ng-small,.ng-small{font-size:12.5px;color:var(--text-muted,#6b6b76);}
        .ng-dot{display:inline-block;width:10px;height:10px;border-radius:50%;flex-shrink:0;vertical-align:-1px;}

        /* ---- on this page ---- */
        .ng-toc{margin:0 0 6px;padding:0 0 0 14px;border-left:2px solid var(--border,#24242b);}
        .ng-toc-head{font-size:11.5px;font-weight:600;color:var(--text-muted,#6b6b76);margin-bottom:6px;}
        .ng-toc ul{list-style:none;margin:0;padding:0;columns:2;column-gap:28px;}
        .ng-toc li{margin:0 0 4px;break-inside:avoid;line-height:1.45;}
        .ng-toc a{font-size:12.5px;color:var(--text-secondary,#a0a0ab);cursor:pointer;text-decoration:none;}
        .ng-toc a:hover{color:var(--text-primary,#ededf0);}

        /* ---- blocks ---- */
        .ng-callout{display:flex;gap:11px;align-items:flex-start;margin:14px 0;padding:11px 14px;border-radius:6px;font-size:13px;line-height:1.6;color:var(--text-secondary,#a0a0ab);
            background:rgba(var(--cl-rgb),.06);border:1px solid rgba(var(--cl-rgb),.16);border-left:3px solid rgb(var(--cl-rgb));}
        .ng-callout > i{margin-top:3px;flex-shrink:0;color:rgb(var(--cl-rgb));font-size:13px;width:14px;text-align:center;}
        .ng-callout > div{min-width:0;}
        .ng-callout-info{--cl-rgb:76,141,246;}
        .ng-callout-warn{--cl-rgb:224,161,58;}
        .ng-steps{margin:6px 0 18px;counter-reset:ngstep;}
        .ng-step{position:relative;display:flex;gap:14px;align-items:flex-start;padding:0 0 14px;}
        .ng-step:last-child{padding-bottom:2px;}
        .ng-step:not(:last-child)::before{content:'';position:absolute;left:11px;top:26px;bottom:3px;width:1px;background:var(--border-light,#2f2f38);}
        .ng-step-n{width:23px;height:23px;border-radius:50%;flex-shrink:0;display:flex;align-items:center;justify-content:center;font-size:11.5px;font-weight:600;
            color:var(--text-primary,#ededf0);background:var(--surface,#131317);border:1px solid var(--border-light,#2f2f38);}
        .ng-step > div:last-child{flex:1;min-width:0;padding-top:2px;font-size:13.5px;line-height:1.65;color:var(--text-secondary,#a0a0ab);}
        .ng-step ul{margin:6px 0 0;}
        .ng-legend{display:grid;gap:0 24px;margin:6px 0 16px;}
        .ng-legend > div{display:flex;align-items:baseline;gap:9px;padding:8px 0;border-bottom:1px solid var(--border,#24242b);font-size:13px;line-height:1.55;color:var(--text-secondary,#a0a0ab);}
        .ng-legend > div > .ng-dot{align-self:center;}
        .ng-table-wrap{margin:8px 0 18px;overflow-x:auto;border:1px solid var(--border,#24242b);border-radius:8px;}
        .ng-table{width:100%;border-collapse:collapse;font-size:13px;line-height:1.55;}
        .ng-table th{text-align:left;font-size:11.5px;font-weight:600;color:var(--text-muted,#8a8a95);background:var(--surface,#131317);padding:8px 14px;border-bottom:1px solid var(--border,#24242b);white-space:nowrap;}
        .ng-table td{padding:9px 14px;vertical-align:top;color:var(--text-secondary,#a0a0ab);border-top:1px solid var(--border,#24242b);}
        .ng-table tr:first-child td{border-top:0;}
        .ng-table td:first-child{color:var(--text-primary,#ededf0);min-width:140px;}
        .ng-fix{margin:0 0 10px;border:1px solid var(--border,#24242b);border-radius:8px;background:var(--surface,#131317);}
        .ng-fix-problem{display:flex;gap:10px;align-items:baseline;padding:10px 14px 0;font-size:13px;font-weight:600;color:var(--text-primary,#ededf0);line-height:1.5;}
        .ng-fix-problem > i{color:var(--text-muted,#6b6b76);width:14px;text-align:center;flex-shrink:0;font-size:12px;}
        .ng-fix-answer{padding:5px 14px 11px 38px;font-size:13px;line-height:1.6;color:var(--text-secondary,#a0a0ab);}
        .ng-example{margin:10px 0 8px;padding:11px 14px;border-radius:6px;font-size:13px;line-height:1.6;color:var(--text-secondary,#a0a0ab);background:var(--surface,#131317);border:1px solid var(--border,#24242b);border-left:3px solid var(--ex,#2fb67c);}
        .ng-example-good{--ex:var(--success,#2fb67c);}
        .ng-example-bad{--ex:var(--danger,#e5534b);}
        .ng-ex-label{display:flex;align-items:center;gap:7px;font-size:11.5px;font-weight:600;margin-bottom:6px;color:var(--ex) !important;}
        .ng-ex-note{margin-top:7px;font-size:12px;color:var(--text-muted,#8a8a95);}
        .ng-related{margin-top:34px;padding-top:16px;border-top:1px solid var(--border,#24242b);}
        .ng-related-h{font-size:12px;font-weight:600;color:var(--text-muted,#8a8a95);margin-bottom:8px;}
        .ng-related ul{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:4px 20px;}
        .ng-related li{margin:0;font-size:13px;}
        .ng-related a::before{content:'\\2192';display:inline-block;margin-right:7px;color:var(--text-muted,#6b6b76);text-decoration:none;}

        /* ---- previous / next ---- */
        .ng-pager{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:36px;}
        .ng-pager a{display:block;padding:11px 14px;border:1px solid var(--border,#24242b);border-radius:8px;cursor:pointer;text-decoration:none !important;min-width:0;}
        .ng-pager a:hover{border-color:var(--border-light,#2f2f38);background:var(--surface,#131317);}
        .ng-pager .ng-pg-next{text-align:right;grid-column:2;}
        .ng-pager small{display:block;font-size:11.5px;color:var(--text-muted,#6b6b76);margin-bottom:2px;}
        .ng-pager span{display:block;font-size:13.5px;color:var(--text-primary,#ededf0);font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}

        /* ---- home ---- */
        .ng-home h2{margin-bottom:8px;}
        .ng-start{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:0 0 8px;}
        .ng-start a{display:block;padding:12px 14px;border:1px solid var(--border,#24242b);border-radius:8px;background:var(--surface,#131317);cursor:pointer;text-decoration:none !important;}
        .ng-start a:hover{border-color:var(--border-light,#2f2f38);background:var(--surface-hover,#1d1d23);}
        .ng-start b{display:block;font-size:13.5px;margin-bottom:3px;}
        .ng-start small{display:block;font-size:12px;line-height:1.45;color:var(--text-muted,#8a8a95);}
        .ng-sec-block h3 i{color:var(--text-muted,#6b6b76);font-size:13px;margin-right:9px;width:14px;text-align:center;}
        .ng-sec-block h3 .ng-sec-count{font-size:12px;font-weight:400;color:var(--text-muted,#6b6b76);margin-left:8px;}
        .ng-sec-pages{list-style:none;padding:0 !important;margin:0 !important;columns:2;column-gap:28px;}
        .ng-sec-pages li{break-inside:avoid;margin:0 0 5px !important;line-height:1.45;font-size:13px;}
        .ng-sec-pages a{color:var(--text-secondary,#a0a0ab) !important;text-decoration:none !important;}
        .ng-sec-pages a:hover{color:var(--text-primary,#ededf0) !important;text-decoration:underline !important;}

        /* ---- staff notes ---- */
        .ng-notes{margin-top:36px;border-top:1px solid var(--border,#24242b);padding-top:20px;}
        .ng-notes-head{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:600;color:var(--text-primary,#ededf0);margin-bottom:4px;}
        .ng-notes-sub{font-size:12px;color:var(--text-muted,#6b6b76);margin:0 0 14px;}
        .ng-notes-empty{font-size:12.5px;color:var(--text-muted,#6b6b76);margin-bottom:6px;}
        .ng-note{background:var(--surface,#131317);border:1px solid var(--border,#24242b);border-radius:8px;padding:11px 14px;margin-bottom:8px;}
        .ng-note-top{display:flex;align-items:center;gap:9px;margin-bottom:6px;}
        .ng-note-av{width:24px;height:24px;border-radius:50%;background:var(--surface-light,#18181d);color:var(--text-secondary,#a0a0ab);border:1px solid var(--border-light,#2f2f38);font-size:10px;font-weight:600;display:flex;align-items:center;justify-content:center;flex-shrink:0;}
        .ng-note-author{font-size:12.5px;font-weight:600;color:var(--text-primary,#ededf0);}
        .ng-note-time{font-size:11px;color:var(--text-muted,#6b6b76);margin-left:auto;}
        .ng-note-text{font-size:13px;color:var(--text-secondary,#a0a0ab);line-height:1.6;white-space:pre-wrap;word-wrap:break-word;}
        .ng-note-edited{font-size:11px;color:var(--text-muted,#6b6b76);margin-top:4px;}
        .ng-note-actions{display:flex;gap:4px;margin-top:8px;}
        .ng-note-actions button{background:none;border:1px solid transparent;color:var(--text-muted,#8a8a95);font-size:11.5px;padding:3px 8px;border-radius:5px;cursor:pointer;display:inline-flex;align-items:center;gap:5px;}
        .ng-note-actions button:hover{color:var(--text-primary,#ededf0);border-color:var(--border,#24242b);background:var(--surface-light,#18181d);}
        .ng-note-edit{width:100%;min-height:60px;background:var(--background,#0b0b0e);border:1px solid rgba(var(--ng-acc-rgb),.5);border-radius:6px;padding:8px 10px;color:var(--text-primary,#ededf0);font-size:13px;font-family:inherit;resize:vertical;}
        .ng-note-add{display:flex;gap:8px;margin-top:12px;align-items:flex-end;}
        .ng-note-add textarea{flex:1;background:var(--surface,#131317);border:1px solid var(--border-light,#2f2f38);border-radius:7px;padding:9px 12px;color:var(--text-primary,#ededf0);font-size:13px;font-family:inherit;resize:vertical;min-height:42px;}
        .ng-note-add textarea:focus{outline:none;border-color:rgba(var(--ng-acc-rgb),.6);}
        .ng-btn-primary,.ng-note-add button,.ng-form-save{background:var(--ng-acc);color:var(--on-primary,#fff);border:0;border-radius:7px;padding:0 16px;height:36px;font-size:12.5px;font-weight:600;cursor:pointer;flex-shrink:0;}
        .ng-btn-primary:hover,.ng-note-add button:hover,.ng-form-save:hover{filter:brightness(1.08);}

        /* ---- admin authoring ---- */
        .ng-add-folder-btn{width:100%;display:flex;align-items:center;justify-content:center;gap:7px;background:transparent;border:1px dashed var(--border-light,#2f2f38);color:var(--text-secondary,#a0a0ab);font-size:12px;padding:7px;border-radius:6px;cursor:pointer;}
        .ng-add-folder-btn:hover{background:var(--surface,#131317);color:var(--text-primary,#ededf0);}
        .ng-folder-actions{display:flex;align-items:center;gap:2px;margin-left:auto;flex-shrink:0;}
        .ng-folder-actions i{font-size:10.5px;color:var(--text-muted,#6b6b76);padding:4px;border-radius:4px;}
        .ng-folder-actions i:hover{color:var(--text-primary,#ededf0);background:var(--surface-hover,#1d1d23);}
        .ng-inline-form{background:var(--surface,#131317);border:1px solid var(--border-light,#2f2f38);border-radius:8px;padding:12px;margin:6px 0 10px;}
        .ng-content > .ng-inline-form{margin:24px 40px;max-width:900px;}
        .ng-inline-form input[type=text],.ng-inline-form textarea{width:100%;background:var(--background,#0b0b0e);border:1px solid var(--border,#24242b);border-radius:6px;padding:8px 10px;color:var(--text-primary,#ededf0);font-size:12.5px;font-family:inherit;margin-bottom:8px;}
        .ng-inline-form input[type=text]:focus{outline:none;border-color:rgba(var(--ng-acc-rgb),.6);}
        .ng-inline-form textarea{min-height:90px;font-family:ui-monospace,Consolas,monospace;font-size:11.5px;resize:vertical;}
        .ng-inline-form label{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--text-secondary,#a0a0ab);margin-bottom:10px;}
        .ng-inline-form .ng-form-row{display:flex;gap:8px;}
        .ng-inline-form .ng-form-actions{display:flex;gap:8px;justify-content:flex-end;}
        .ng-inline-form .ng-form-save{height:30px;padding:0 14px;font-size:12px;}
        .ng-form-cancel{background:none;border:1px solid var(--border-light,#2f2f38);color:var(--text-secondary,#a0a0ab);border-radius:7px;height:30px;padding:0 13px;font-size:12px;cursor:pointer;}
        .ng-form-cancel:hover{color:var(--text-primary,#ededf0);}
        .ng-page-toolbar{display:flex;gap:6px;margin:-4px 0 16px;}
        .ng-page-toolbar button{background:var(--surface,#131317);border:1px solid var(--border,#24242b);color:var(--text-secondary,#a0a0ab);font-size:11.5px;padding:4px 10px;border-radius:6px;cursor:pointer;display:flex;align-items:center;gap:6px;}
        .ng-page-toolbar button:hover{color:var(--text-primary,#ededf0);border-color:var(--border-light,#2f2f38);}
        .ng-page-toolbar button.ng-danger:hover{color:var(--danger,#e5534b);border-color:rgba(229,83,75,.45);}
        .ng-field-label{font-size:11px;font-weight:600;color:var(--text-muted,#8a8a95);margin:4px 0 6px;}
        .ng-icon-picker{display:flex;flex-wrap:wrap;gap:4px;max-height:96px;overflow-y:auto;background:var(--background,#0b0b0e);border:1px solid var(--border,#24242b);border-radius:6px;padding:7px;margin-bottom:10px;}
        .ng-icon-picker i{width:26px;height:26px;display:flex;align-items:center;justify-content:center;border-radius:5px;color:var(--text-secondary,#a0a0ab);cursor:pointer;font-size:12px;flex-shrink:0;}
        .ng-icon-picker i:hover{background:var(--surface-hover,#1d1d23);color:var(--text-primary,#ededf0);}
        .ng-icon-picker i.ng-icon-sel{background:var(--ng-acc);color:var(--on-primary,#fff);}
        .ng-rte{border:1px solid var(--border,#24242b);border-radius:7px;overflow:hidden;margin-bottom:10px;background:var(--background,#0b0b0e);}
        .ng-rte-toolbar{display:flex;flex-wrap:wrap;gap:2px;padding:5px;background:var(--surface-light,#18181d);border-bottom:1px solid var(--border,#24242b);}
        .ng-rte-toolbar button{background:none;border:1px solid transparent;color:var(--text-secondary,#a0a0ab);font-size:11px;font-weight:600;width:26px;height:26px;border-radius:5px;cursor:pointer;display:flex;align-items:center;justify-content:center;flex-shrink:0;}
        .ng-rte-toolbar button:hover{background:var(--surface-hover,#1d1d23);color:var(--text-primary,#ededf0);}
        .ng-rte-toolbar button.ng-active{background:rgba(var(--ng-acc-rgb),.18);color:var(--text-primary,#ededf0);border-color:rgba(var(--ng-acc-rgb),.4);}
        .ng-rte-sep{width:1px;background:var(--border-light,#2f2f38);margin:3px 4px;}
        .ng-rte-canvas{min-height:200px;max-height:480px;overflow-y:auto;padding:14px 16px;color:var(--text-secondary,#a0a0ab);font-size:13px;line-height:1.65;}
        .ng-rte-canvas:focus{outline:none;}
        .ng-rte-canvas h2{font-size:18px;margin:6px 0 8px;color:var(--text-primary,#ededf0);}
        .ng-rte-canvas h3{font-size:14px;margin:16px 0 6px;color:var(--text-primary,#ededf0);}
        .ng-rte-canvas ul,.ng-rte-canvas ol{padding-left:20px;}
        .ng-rte-canvas a{color:var(--text-primary,#ededf0);text-decoration:underline;}
        .ng-rte-source{display:block;width:100%;min-height:200px;max-height:480px;background:transparent;border:none;color:var(--text-primary,#ededf0);font-family:ui-monospace,Consolas,monospace;font-size:11.5px;padding:12px 14px;resize:vertical;margin:0;}
        .ng-rte .ng-rte-source{margin-bottom:0;}

        /* ---- kiosk screen illustrations (starting-a-kiosk page) ---- */
        .ng-mock{border:1px solid var(--border-light,#2f2f38);border-radius:12px;overflow:hidden;max-width:360px;margin:12px 0 6px;}
        .ng-mock-bar{background:rgba(255,255,255,.05);padding:8px 10px;display:flex;gap:6px;}
        .ng-mock-bar span{width:9px;height:9px;border-radius:50%;background:rgba(255,255,255,.16);}
        .ng-mock-body{background:#0d1018;padding:34px 20px;text-align:center;}
        .ng-mock-ico{font-size:28px !important;color:#cfb991;margin-bottom:10px;}
        .ng-mock-title{font-size:16px;font-weight:700;color:#f5f3ee;}
        .ng-mock-sub{font-size:12px;color:#8890a5;margin-top:4px;}
        .ng-mock-btn{display:inline-block;margin-top:16px;background:#cfb991;color:#1b1706;font-weight:700;font-size:12.5px;padding:9px 22px;border-radius:8px;}
        .ng-mock-caption,.ng-content p.ng-mock-caption{font-size:12px;color:var(--text-muted,#6b6b76);margin:0 0 18px;}
        .ng-mock-loading{padding:40px 20px;text-align:center;background:#0d1018;}
        .ng-mock-spinner{width:30px;height:30px;border-radius:50%;border:3px solid rgba(207,185,145,.18);border-top-color:#cfb991;margin:0 auto 14px;animation:ngSpin .9s linear infinite;}
        @keyframes ngSpin{to{transform:rotate(360deg);}}
        .ng-mock-steps{font-size:11px;color:#5f6b85;margin-top:14px;display:flex;flex-direction:column;gap:5px;}
        .ng-mock-steps span{opacity:.55;}
        .ng-mock-steps span.on{opacity:1;color:#cfb991;}
        .ng-mock-warn{border:1px solid rgba(224,161,58,.35);border-radius:12px;overflow:hidden;max-width:380px;margin:12px 0 6px;background:#12141c;}
        .ng-mock-warn-head{display:flex;align-items:center;gap:10px;padding:13px 16px;border-bottom:1px solid rgba(255,255,255,.07);}
        .ng-mock-warn-head i{color:#e0a13a;font-size:15px;}
        .ng-mock-warn-head span{font-weight:700;font-size:13.5px;color:#fff;}
        .ng-mock-warn-body{padding:13px 16px;font-size:12px;color:#9aa3b8;line-height:1.6;}
        .ng-mock-warn-body b{color:#f2b8b5 !important;}
        .ng-mock-warn-foot{display:flex;gap:8px;padding:11px 16px;border-top:1px solid rgba(255,255,255,.06);justify-content:flex-end;}
        .ng-mock-warn-foot .ngw-btn{font-size:11.5px;font-weight:700;padding:7px 14px;border-radius:7px;}
        .ng-mock-warn-foot .ngw-cancel{background:rgba(255,255,255,.06);color:#c7cbd6;}
        .ng-mock-warn-foot .ngw-go{background:#cfb991;color:#1b1706;}
        .ng-mock-picker{border:1px solid var(--border-light,#2f2f38);border-radius:12px;overflow:hidden;max-width:400px;margin:12px 0 6px;background:#0e1424;}
        .ng-mock-picker-head{padding:18px 20px 6px;text-align:center;}
        .ng-mock-picker-eyebrow{font-size:10px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:#cfb991;}
        .ng-mock-picker-title{font-size:17px;font-weight:700;color:#f5f3ee;margin-top:4px;}
        .ng-mock-picker-card{margin:12px 18px 18px;background:#121a30;border:2px solid #26304f;border-radius:12px;padding:15px;}
        .ng-mock-picker-top{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;}
        .ng-mock-picker-ico{width:32px;height:32px;border-radius:8px;background:rgba(207,185,145,.12);border:1px solid rgba(207,185,145,.3);display:flex;align-items:center;justify-content:center;color:#e8d5a8;font-size:13px;}
        .ng-mock-picker-status{font-size:9px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 8px;border-radius:999px;color:#34d399;background:rgba(52,211,153,.12);border:1px solid rgba(52,211,153,.32);}
        .ng-mock-picker-name{font-size:15px;font-weight:700;color:#f5f3ee;}
        .ng-mock-picker-room{font-size:11.5px;color:#a0a4b8;margin-top:1px;}
        .ng-mock-picker-btn{margin-top:12px;display:inline-flex;align-items:center;gap:6px;font-weight:700;font-size:12px;color:#1b1706;padding:8px 13px;border-radius:8px;background:#cfb991;}

        /* ---- narrow screens ---- */

        /* ---- pictures & videos ---- */
        .ng-media-top:empty{display:none;}
        .ng-fig{margin:12px 0 22px;max-width:720px;}
        .ng-fig > button{display:block;width:100%;padding:0;border:1px solid var(--border,#24242b);border-radius:8px;overflow:hidden;background:var(--surface,#131317);cursor:pointer;position:relative;}
        .ng-fig > button:hover{border-color:var(--border-light,#2f2f38);}
        .ng-fig > button:focus-visible{outline:2px solid rgba(var(--ng-acc-rgb),.6);outline-offset:2px;}
        .ng-fig > .ng-img-open{cursor:zoom-in;}
        .ng-img-open img{display:block;width:100%;height:auto;max-height:440px;object-fit:contain;}
        .ng-fig > .ng-vid-start{aspect-ratio:16/9;background:#050507;}
        .ng-vid-start img{display:block;width:100%;height:100%;object-fit:contain;opacity:.8;}
        .ng-vid-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:58px;height:58px;border-radius:50%;background:rgba(8,8,11,.78);border:1px solid rgba(255,255,255,.22);color:#fff;font-size:17px;display:flex;align-items:center;justify-content:center;padding-left:3px;}
        .ng-vid-start:hover .ng-vid-play{background:var(--ng-acc);border-color:transparent;}
        .ng-vid-len{position:absolute;right:10px;bottom:10px;font-size:11.5px;font-weight:600;color:#fff;background:rgba(8,8,11,.75);padding:2px 7px;border-radius:5px;}
        .ng-vid{display:block;width:100%;max-height:72vh;border-radius:8px;border:1px solid var(--border,#24242b);background:#000;}
        .ng-fig figcaption{display:flex;flex-wrap:wrap;align-items:baseline;gap:3px 12px;margin-top:8px;font-size:12.5px;line-height:1.5;color:var(--text-secondary,#a0a0ab);}
        .ng-fig figcaption b{color:var(--text-primary,#ededf0);font-weight:600;}
        .ng-fig-meta{font-size:11.5px;color:var(--text-muted,#6b6b76);}
        .ng-fig-admin{margin-left:auto;display:flex;gap:12px;}
        .ng-fig-admin button{background:none;border:0;padding:0;font-size:11.5px;color:var(--text-muted,#8a8a95);cursor:pointer;font-family:inherit;}
        .ng-fig-admin button:hover{color:var(--text-primary,#ededf0);text-decoration:underline;}
        .ng-fig-admin button.ng-danger:hover{color:var(--danger,#e5534b);}
        #ng-lightbox{position:fixed;inset:0;z-index:99997;background:rgba(5,5,8,.9);display:flex;align-items:center;justify-content:center;padding:52px 32px 28px;cursor:zoom-out;}
        #ng-lightbox figure{margin:0;display:flex;flex-direction:column;align-items:center;gap:12px;max-width:100%;max-height:100%;}
        #ng-lightbox img{max-width:100%;max-height:calc(100vh - 130px);border-radius:6px;background:#131317;cursor:default;}
        #ng-lightbox figcaption{color:#d6d6dc;font:13px/1.5 Inter,sans-serif;text-align:center;max-width:720px;}
        .ng-lb-close{position:absolute;top:12px;right:12px;width:36px;height:36px;border-radius:8px;border:1px solid rgba(255,255,255,.18);background:rgba(20,20,24,.85);color:#fff;font-size:15px;cursor:pointer;}
        .ng-lb-close:hover{background:rgba(40,40,46,.95);}
        .ng-inline-form.ng-media-form{margin:0 0 20px;max-width:720px;}
        .ng-mf-title{font-size:13px;font-weight:600;color:var(--text-primary,#ededf0);margin-bottom:10px;}
        .ng-mf-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px 12px;margin-bottom:10px;}
        .ng-mf-wide{grid-column:1/-1;}
        .ng-inline-form .ng-mf-field{display:flex;flex-direction:column;align-items:stretch;gap:5px;margin:0;font-size:11.5px;font-weight:600;color:var(--text-muted,#8a8a95);}
        .ng-mf-field input,.ng-mf-field select{height:34px;background:var(--background,#0b0b0e);border:1px solid var(--border,#24242b);border-radius:6px;padding:0 10px;color:var(--text-primary,#ededf0);font-size:12.5px;font-family:inherit;font-weight:400;color-scheme:dark;margin:0;}
        .ng-mf-field input:focus,.ng-mf-field select:focus{outline:none;border-color:rgba(var(--ng-acc-rgb),.6);}
        .ng-inline-form .ng-mf-drop{display:flex;align-items:center;gap:12px;margin:0;padding:12px 14px;border:1px dashed var(--border-light,#2f2f38);border-radius:8px;background:var(--background,#0b0b0e);cursor:pointer;}
        .ng-mf-drop:hover{border-color:rgba(var(--ng-acc-rgb),.6);}
        .ng-mf-drop i{font-size:18px;color:var(--text-muted,#6b6b76);}
        .ng-mf-drop b{display:block;font-size:12.5px;color:var(--text-primary,#ededf0);font-weight:600;word-break:break-all;}
        .ng-mf-drop small{display:block;font-size:11.5px;color:var(--text-muted,#6b6b76);margin-top:2px;}
        .ng-mf-drop input{display:none;}
        .ng-mf-rules{font-size:11.5px;line-height:1.55;color:var(--text-muted,#8a8a95);margin:0 0 10px;padding-left:10px;border-left:2px solid var(--border-light,#2f2f38);}
        .ng-mf-bar{height:4px;border-radius:2px;background:var(--border,#24242b);overflow:hidden;margin:0 0 10px;}
        .ng-mf-bar span{display:block;height:100%;width:0;background:var(--ng-acc);transition:width .15s linear;}
        .ng-mf-err{font-size:12px;color:var(--danger-light,#f2877f);margin:0 0 10px;}
        .ng-mf-status{font-size:12px;color:var(--text-muted,#8a8a95);margin-right:auto;align-self:center;}

        /* ---- show me, and notes for a whole folder ---- */
        .ng-showme{display:inline-flex;align-items:center;gap:6px;height:26px;padding:0 10px;margin:0 0 0 6px;vertical-align:middle;border-radius:6px;border:1px solid rgba(var(--ng-acc-rgb),.45);background:rgba(var(--ng-acc-rgb),.1);color:var(--text-primary,#ededf0);font:600 11.5px Inter,sans-serif;cursor:pointer;white-space:nowrap;}
        .ng-showme:hover{background:rgba(var(--ng-acc-rgb),.2);}
        .ng-showme i{font-size:11px;color:var(--ng-acc);}
        .ng-section-note{display:flex;gap:9px;align-items:flex-start;font-size:12.5px;line-height:1.55;color:var(--text-secondary,#a0a0ab);background:var(--surface,#131317);border:1px solid var(--border,#24242b);border-radius:8px;padding:9px 12px;margin:0 0 18px;}
        .ng-section-note i{color:var(--text-muted,#6b6b76);margin-top:3px;font-size:12px;}
        #ng-spot{position:fixed;z-index:99995;border:2px solid var(--primary,#7c6cf2);border-radius:10px;box-shadow:0 0 0 100vmax rgba(4,4,7,.55);pointer-events:none;}
        #ng-spot-tip{position:fixed;z-index:99996;max-width:320px;display:flex;align-items:center;gap:12px;padding:10px 10px 10px 14px;border-radius:8px;background:var(--surface-light,#18181d);border:1px solid var(--border-light,#2f2f38);color:var(--text-primary,#ededf0);font:500 13px/1.45 Inter,sans-serif;box-shadow:0 12px 32px rgba(0,0,0,.5);}
        #ng-spot-tip button{flex-shrink:0;height:28px;padding:0 11px;border-radius:6px;border:0;background:var(--primary,#7c6cf2);color:#fff;font:600 12px Inter,sans-serif;cursor:pointer;}
        .ng-toast{position:fixed;left:50%;top:70px;transform:translateX(-50%);z-index:99996;max-width:min(460px,calc(100vw - 24px));padding:10px 14px;border-radius:8px;background:var(--surface-light,#18181d);border:1px solid var(--border-light,#2f2f38);color:var(--text-primary,#ededf0);font:500 13px/1.5 Inter,sans-serif;box-shadow:0 12px 32px rgba(0,0,0,.5);}
        @media (max-width:1100px){ .ng-page-inner{padding:22px 28px 48px;} }
        @media (max-width:760px){
            #ng-drawer,#ng-drawer.ng-wide{width:100vw;border-left:0;}
            .ng-head{flex-wrap:wrap;height:auto;padding:8px 10px;row-gap:8px;}
            .ng-search{order:3;flex-basis:100%;max-width:none;margin-left:0;}
            .ng-search-key,#ng-wide-btn,#ng-pop-btn{display:none !important;}
            #ng-toc-btn{display:inline-flex;}
            .ng-tree{position:absolute;inset:0 auto 0 0;width:min(320px,88vw);z-index:4;display:none;box-shadow:12px 0 30px rgba(0,0,0,.5);}
            #ng-drawer.ng-tree-open .ng-tree{display:block;}
            .ng-page-inner{padding:18px 16px 40px;}
            .ng-content > .ng-inline-form{margin:14px;}
            .ng-toc ul,.ng-sec-pages{columns:1;}
            .ng-pager{grid-template-columns:1fr;}
            .ng-pager .ng-pg-next{grid-column:1;}
            .ng-fix-answer{padding-left:14px;}
            .ng-content h2{font-size:20px;}
            .ng-mf-grid{grid-template-columns:1fr;}
            #ng-lightbox{padding:52px 10px 16px;}
        }
        @media (prefers-reduced-motion:reduce){ #ng-drawer,.ng-page-inner,.ng-content{transition:none;animation:none;scroll-behavior:auto;} }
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
        drawer.setAttribute('role', 'dialog');
        drawer.setAttribute('aria-label', 'Nova Guide');
        var wide = false;
        try { wide = localStorage.getItem(WIDE_KEY) === '1'; } catch (e) { /* ignore */ }
        if (wide && !STANDALONE) drawer.classList.add('ng-wide');
        if (STANDALONE) drawer.classList.add('ng-standalone');
        drawer.innerHTML = `
            <div class="ng-head">
                <button type="button" class="ng-brand" id="ng-home-btn" title="Guide home"><i class="fas fa-book"></i><span>Nova Guide</span></button>
                <div class="ng-search">
                    <i class="fas fa-magnifying-glass"></i>
                    <input type="text" id="ng-search-input" placeholder="Search the guide" autocomplete="off" spellcheck="false" aria-label="Search the guide">
                    <span class="ng-search-key"><kbd>/</kbd></span>
                    <div class="ng-search-results" id="ng-search-results" role="listbox"></div>
                </div>
                <div class="ng-head-btns">
                    <button type="button" class="ng-icon-btn" id="ng-toc-btn" title="Contents"><i class="fas fa-list"></i> Contents</button>
                    <button type="button" class="ng-icon-btn" id="ng-pop-btn" title="Open the guide in its own window, to keep beside Nova"><i class="fas fa-up-right-from-square"></i> New window</button>
                    <button type="button" class="ng-icon-btn" id="ng-wide-btn" title="${wide ? 'Narrower' : 'Wider'}"><i class="fas ${wide ? 'fa-compress' : 'fa-expand'}"></i></button>
                    <button type="button" class="ng-icon-btn" id="ng-close-btn" title="Close (Esc)"><i class="fas fa-xmark"></i></button>
                </div>
            </div>
            <div class="ng-body">
                <nav class="ng-tree" id="ng-tree" aria-label="Guide folders"><div class="ng-empty">Loading…</div></nav>
                <div class="ng-content" id="ng-content"><div class="ng-empty">Loading…</div></div>
            </div>
        `;
        document.body.appendChild(drawer);

        document.getElementById('ng-close-btn').addEventListener('click', close);
        document.getElementById('ng-home-btn').addEventListener('click', function () { renderHome(); toggleTree(false); });
        document.getElementById('ng-toc-btn').addEventListener('click', function () { toggleTree(); });
        document.getElementById('ng-wide-btn').addEventListener('click', toggleWide);
        document.getElementById('ng-pop-btn').addEventListener('click', popOut);

        var searchInput = document.getElementById('ng-search-input');
        searchInput.addEventListener('input', function () {
            clearTimeout(state.searchTimer);
            var q = searchInput.value.trim();
            if (q.length < 2) { hideResults(); return; }
            state.searchTimer = setTimeout(function () { runSearch(q); }, 200);
        });
        searchInput.addEventListener('keydown', onSearchKey);
        searchInput.addEventListener('focus', function () {
            var box = document.getElementById('ng-search-results');
            if (searchInput.value.trim().length >= 2 && box.innerHTML) box.classList.add('show');
        });
        drawer.addEventListener('mousedown', function (e) {
            if (!e.target.closest('.ng-search')) hideResults();
            if (drawer.classList.contains('ng-tree-open') && !e.target.closest('.ng-tree') && !e.target.closest('#ng-toc-btn')) toggleTree(false);
        });

        // In-page links like <a data-ng-link="section/page">
        document.getElementById('ng-content').addEventListener('click', function (e) {
            var t = e.target;
            if (!t.closest) return;
            if (!t.closest('.ng-rte')) {
                var hit = t.closest('.ng-showme');
                if (hit) { e.preventDefault(); requestShowMe(hit.getAttribute('data-ng-show')); return; }
                hit = t.closest('.ng-vid-start');
                if (hit) { e.preventDefault(); playVideo(hit); return; }
                hit = t.closest('.ng-img-open');
                if (hit) { e.preventDefault(); openLightbox(mediaFor(hit)); return; }
                hit = t.closest('[data-media-act]');
                if (hit) { e.preventDefault(); mediaAction(hit.getAttribute('data-media-act'), mediaFor(hit)); return; }
            }
            var a = t.closest('[data-ng-link]');
            if (a) { e.preventDefault(); openPage(a.getAttribute('data-ng-link')); return; }
            if (STANDALONE) openLinkFromWindow(e);
        });
        window.addEventListener('keydown', onKey, true);
    }

    function toggleWide() {
        var d = document.getElementById('ng-drawer');
        var on = !d.classList.contains('ng-wide');
        d.classList.toggle('ng-wide', on);
        try { localStorage.setItem(WIDE_KEY, on ? '1' : '0'); } catch (e) { /* ignore */ }
        var b = document.getElementById('ng-wide-btn');
        b.title = on ? 'Narrower' : 'Wider';
        b.innerHTML = '<i class="fas ' + (on ? 'fa-compress' : 'fa-expand') + '"></i>';
    }

    function guideUrl(id) {
        return '/guide' + (id ? '?page=' + encodeURIComponent(id).replace(/%2F/g, '/') : '');
    }

    // "New window": the guide in its own browser window on the right of the screen, open on
    // the same page, so a new worker can follow along beside Nova. Pressing it again re-uses
    // that window instead of opening another one.
    function popOut() {
        var sw = screen.availWidth || 1280, sh = screen.availHeight || 800;
        var w = Math.round(Math.min(1000, Math.max(600, sw * 0.42)));
        var h = Math.max(500, sh - 40);
        var left = (screen.availLeft || 0) + Math.max(0, sw - w);
        var top = screen.availTop || 0;
        var win = null;
        try {
            win = window.open(guideUrl(state.currentId), POPUP_NAME,
                'popup=yes,width=' + w + ',height=' + h + ',left=' + left + ',top=' + top);
        } catch (e) { win = null; }
        if (!win) {
            alert('Your browser blocked the new window. Allow pop-ups for Nova (the icon at the right end of the address bar), then press New window again.');
            return;
        }
        try { win.focus(); } catch (e) { /* ignore */ }
        close();
    }

    // In the pop-out window: keep the address and the window title on the open page, so a
    // refresh comes back to it.
    function syncWindow(id, title) {
        if (!STANDALONE) return;
        try { history.replaceState(null, '', guideUrl(id)); } catch (e) { /* ignore */ }
        document.title = title ? title + ' - Nova Guide' : 'Nova Guide';
    }

    // In the pop-out window, a link to a Nova page opens in the main Nova window (if it's
    // still open) instead of replacing the guide. Other links open in a new tab.
    function openLinkFromWindow(e) {
        var link = e.target.closest && e.target.closest('a[href]');
        if (!link || link.closest('.ng-rte')) return;
        var raw = link.getAttribute('href') || '';
        if (!raw || raw.charAt(0) === '#' || /^(mailto|tel):/i.test(raw)) return;
        e.preventDefault();
        var href = link.href;
        var main = null;
        try { main = window.opener && !window.opener.closed ? window.opener : null; } catch (x) { main = null; }
        if (main && href.indexOf(location.origin + '/') === 0) {
            try { main.location.href = href; main.focus(); return; } catch (x) { /* fall through to a tab */ }
        }
        window.open(href, '_blank', 'noopener');
    }

    function toggleTree(force) {
        var d = document.getElementById('ng-drawer');
        if (!d) return;
        var on = typeof force === 'boolean' ? force : !d.classList.contains('ng-tree-open');
        d.classList.toggle('ng-tree-open', on);
    }

    function isOpen() {
        var d = document.getElementById('ng-drawer');
        return !!(d && d.classList.contains('show'));
    }

    function hideResults() {
        var box = document.getElementById('ng-search-results');
        if (box) box.classList.remove('show');
    }

    // Keyboard handling while the guide is open. Runs in the capture phase so Nova's
    // page shortcuts ("?", "G then …") don't fire behind the drawer.
    function onKey(e) {
        if (!isOpen()) return;
        var t = e.target;
        var typing = t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
        var search = document.getElementById('ng-search-input');
        if (e.key === 'Escape') {
            if (document.getElementById('ng-lightbox')) { closeLightbox(); e.stopPropagation(); e.preventDefault(); return; }
            if (t === search && search.value) { search.value = ''; hideResults(); e.stopPropagation(); e.preventDefault(); return; }
            var d = document.getElementById('ng-drawer');
            if (d.classList.contains('ng-tree-open')) { toggleTree(false); e.stopPropagation(); return; }
            // Don't throw away a half-written note or page edit.
            if (typing && t !== search && (t.value || t.isContentEditable)) { t.blur(); e.stopPropagation(); return; }
            if (document.querySelector('#ng-drawer .ng-rte')) { e.stopPropagation(); return; }
            if (STANDALONE) return;                       // the window stays; close it like any window
            e.stopPropagation(); e.preventDefault();
            close();
            return;
        }
        if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
        if (e.key === '/') { e.preventDefault(); e.stopPropagation(); search.focus(); search.select(); return; }
        if (e.key.length === 1) e.stopPropagation();   // keep single-key page shortcuts from firing behind the guide
    }

    function onSearchKey(e) {
        var box = document.getElementById('ng-search-results');
        var rows = Array.prototype.slice.call(box.querySelectorAll('.ng-search-row[data-id]'));
        if (!rows.length) return;
        var i = rows.findIndex(function (r) { return r.classList.contains('on'); });
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault();
            box.classList.add('show');
            if (i >= 0) rows[i].classList.remove('on');
            i = e.key === 'ArrowDown' ? Math.min(rows.length - 1, i + 1) : Math.max(0, i - 1);
            rows[i].classList.add('on');
            rows[i].scrollIntoView({ block: 'nearest' });
        } else if (e.key === 'Enter') {
            e.preventDefault();
            openPage(rows[i >= 0 ? i : 0].getAttribute('data-id'));
            e.target.blur();
        }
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
        return d.toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
    }
    function highlight(text, terms) {
        var out = esc(text);
        terms.forEach(function (w) {
            if (!w) return;
            var re = new RegExp('(' + esc(w).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'ig');
            out = out.replace(re, '<mark>$1</mark>');
        });
        return out;
    }
    function apiPath(id) { return '/api/nova-guide/page/' + id.split('/').map(encodeURIComponent).join('/'); }
    function findPage(id) {
        if (!state.tree) return null;
        for (var s = 0; s < state.tree.length; s++) {
            var sec = state.tree[s];
            for (var p = 0; p < sec.pages.length; p++) if (sec.pages[p].id === id) return { sec: sec, page: sec.pages[p] };
        }
        return null;
    }
    function flatPages() {
        var out = [];
        (state.tree || []).forEach(function (sec) { sec.pages.forEach(function (p) { out.push({ sec: sec, page: p }); }); });
        return out;
    }

    async function loadTree() {
        try {
            var res = await fetch('/api/nova-guide/tree');
            var data = await res.json();
            state.tree = data.sections || [];
            state.isAdmin = !!data.is_admin;
            renderTree();
            var content = document.getElementById('ng-content');
            if (!state.currentId && content && !content.querySelector('.ng-page-inner') && !content.querySelector('.ng-inline-form')) renderHome();
            // A page opened before the tree arrived has no Previous / Next yet.
            var notes = content && content.querySelector('.ng-page-inner > .ng-notes');
            if (state.currentId && notes && !content.querySelector('.ng-pager')) notes.insertAdjacentHTML('beforebegin', pagerHtml(state.currentId));
            pruneLinks(content);
        } catch (e) {
            document.getElementById('ng-tree').innerHTML = '<div class="ng-empty">Couldn\'t load the guide. Check your connection and open it again.</div>';
        }
    }

    function renderTree() {
        var el = document.getElementById('ng-tree');
        if (!state.tree || !state.tree.length) { el.innerHTML = '<div class="ng-empty">No sections available.</div>'; return; }
        var toolbar = state.isAdmin ? '<div class="ng-tree-toolbar"><button class="ng-add-folder-btn" id="ng-add-folder-btn"><i class="fas fa-folder-plus"></i> New folder</button></div>' : '';
        var curFolder = state.currentId ? state.currentId.split('/')[0] : null;
        el.innerHTML = toolbar + state.tree.map(function (sec, i) {
            var pages = sec.pages.map(function (p) {
                var count = p.note_count ? '<span class="ng-note-count" title="Staff notes">' + p.note_count + '</span>' : '';
                return '<div class="ng-page-row" data-id="' + esc(p.id) + '" role="link" tabindex="0"><i class="fas ' + esc(p.icon || 'fa-file') + '"></i><span>' + esc(p.title) + '</span>' + count + '</div>';
            }).join('');
            var actions = '';
            if (state.isAdmin) {
                actions = '<div class="ng-folder-actions">'
                    + '<i class="fas fa-plus" title="Add a page" data-add-page="' + esc(sec.id) + '"></i>'
                    + (sec.dynamic ? '<i class="fas fa-trash" title="Delete this folder" data-del-folder="' + esc(sec.id) + '"></i>' : '')
                    + '</div>';
            }
            var open = curFolder ? sec.id === curFolder : i === 0;
            return '<div class="ng-folder' + (open ? ' open' : '') + '" data-folder="' + esc(sec.id) + '">'
                + '<div class="ng-folder-head"><i class="fas ' + esc(sec.icon || 'fa-folder') + '"></i><span>' + esc(sec.title) + '</span>' + actions + '<i class="fas fa-chevron-right ng-chev"></i></div>'
                + '<div class="ng-folder-pages">' + pages + '</div>'
                + '</div>';
        }).join('');
        el.querySelectorAll('.ng-folder-head').forEach(function (h) {
            h.addEventListener('click', function () { h.parentElement.classList.toggle('open'); });
        });
        el.querySelectorAll('.ng-page-row').forEach(function (r) {
            r.addEventListener('click', function () { openPage(r.getAttribute('data-id')); });
            r.addEventListener('keydown', function (e) { if (e.key === 'Enter') openPage(r.getAttribute('data-id')); });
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
        markActive();
    }

    function markActive() {
        var el = document.getElementById('ng-tree');
        if (!el) return;
        var active = null;
        el.querySelectorAll('.ng-page-row').forEach(function (r) {
            var on = r.getAttribute('data-id') === state.currentId;
            r.classList.toggle('active', on);
            if (on) active = r;
        });
        if (active) {
            var f = active.closest('.ng-folder');
            if (f) f.classList.add('open');
            var tr = el.getBoundingClientRect(), ar = active.getBoundingClientRect();
            if (ar.top < tr.top || ar.bottom > tr.bottom) active.scrollIntoView({ block: 'center' });
        }
    }

    async function runSearch(q) {
        var box = document.getElementById('ng-search-results');
        var seq = ++state.searchSeq;
        try {
            var res = await fetch('/api/nova-guide/search?q=' + encodeURIComponent(q));
            var data = await res.json();
            if (seq !== state.searchSeq) return;          // a newer search is on its way
            var results = data.results || [];
            var terms = q.toLowerCase().split(/\s+/).filter(function (w) { return w.length > 1; });
            if (!results.length) {
                box.innerHTML = '<div class="ng-search-none">Nothing matches “' + esc(q) + '”. Try a shorter word, or a button name such as “Push back”.</div>';
                box.classList.add('show');
                return;
            }
            box.innerHTML = results.map(function (r, i) {
                return '<div class="ng-search-row' + (i === 0 ? ' on' : '') + '" data-id="' + esc(r.id) + '" role="option">'
                    + '<div class="ngs-title"><span>' + highlight(r.title, terms) + '</span><span class="ngs-sec">' + esc(r.section_title) + '</span></div>'
                    + (r.snippet ? '<span class="ngs-snip">' + highlight(r.snippet, terms) + '</span>' : '')
                    + '</div>';
            }).join('') + '<div class="ng-search-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> to move</span><span><kbd>Enter</kbd> to open</span><span><kbd>Esc</kbd> to clear</span></div>';
            box.querySelectorAll('.ng-search-row[data-id]').forEach(function (row) {
                row.addEventListener('click', function () { openPage(row.getAttribute('data-id')); });
            });
            box.classList.add('show');
        } catch (e) { /* ignore: the next keystroke tries again */ }
    }

    async function openPage(id) {
        if (!id) return;
        state.currentId = id;
        syncWindow(id, null);
        try { localStorage.setItem(LAST_KEY, id); } catch (e) { /* ignore */ }
        hideResults();
        var search = document.getElementById('ng-search-input');
        if (search) search.value = '';
        toggleTree(false);
        markActive();
        var content = document.getElementById('ng-content');
        if (!content.querySelector('.ng-page-inner')) content.innerHTML = '<div class="ng-empty">Loading…</div>';
        try {
            var res = await fetch(apiPath(id));
            var data = await res.json();
            if (state.currentId !== id) return;           // another page was clicked meanwhile
            if (!data.success) { renderMissing(id); return; }
            renderPage(data);
        } catch (e) {
            content.innerHTML = '<div class="ng-empty">Couldn\'t load this page. Check your connection and try again.</div>';
        }
    }

    function renderMissing(id) {
        var content = document.getElementById('ng-content');
        var folder = (id || '').split('/')[0];
        // If this account can see the folder, the page itself was moved or removed.
        var canSeeFolder = !!(state.tree && state.tree.some(function (s) { return s.id === folder; }));
        var adminish = !canSeeFolder && ['admins', 'setup', 'troubleshooting'].indexOf(folder) >= 0;
        try { if (localStorage.getItem(LAST_KEY) === id) localStorage.removeItem(LAST_KEY); } catch (e) { /* ignore */ }
        state.currentId = null;
        markActive();
        content.innerHTML = '<div class="ng-page-inner"><h2>This page isn\'t available</h2>'
            + '<p class="ng-lead">' + (adminish
                ? 'It\'s in a part of the guide written for directors and admins, and your account can\'t open it.'
                : 'It may have been moved or removed, or your account can\'t open it.')
            + ' If you need it, ask your director.</p>'
            + '<p><a data-ng-link="getting-started/welcome">Go to Welcome to Nova</a></p></div>';
    }

    function renderHome() {
        state.currentId = null;
        syncWindow(null, null);
        markActive();
        var content = document.getElementById('ng-content');
        if (!content) return;
        if (!state.tree) { content.innerHTML = '<div class="ng-empty">Loading…</div>'; return; }
        var starts = [
            ['arena-staff/first-shift', 'New to the team?', 'What you need before your first shift.'],
            ['arena-staff/shift-routine', 'A shift, start to finish', 'Opening, during the shift, handover and closing.'],
            ['getting-started/whats-new', 'What\'s new', 'Everything that changed recently.'],
            ['admins/admin-overview', 'For admins', 'Where everything lives, and the limits to know.'],
            ['getting-started/glossary', 'Words you\'ll hear', 'GGLeap, holds, tiers, standing and more.'],
        ].filter(function (s) { return findPage(s[0]); }).slice(0, 4);
        var startHtml = starts.length ? '<div class="ng-start">' + starts.map(function (s) {
            return '<a data-ng-link="' + s[0] + '"><b>' + esc(s[1]) + '</b><small>' + esc(s[2]) + '</small></a>';
        }).join('') + '</div>' : '';
        var secs = state.tree.map(function (sec) {
            if (!sec.pages.length) return '';
            return '<div class="ng-sec-block"><h3><i class="fas ' + esc(sec.icon || 'fa-folder') + '"></i>' + esc(sec.title)
                + '<span class="ng-sec-count">' + sec.pages.length + (sec.pages.length === 1 ? ' page' : ' pages') + '</span></h3>'
                + '<ul class="ng-sec-pages">' + sec.pages.map(function (p) {
                    return '<li><a data-ng-link="' + esc(p.id) + '">' + esc(p.title) + '</a></li>';
                }).join('') + '</ul></div>';
        }).join('');
        content.innerHTML = '<div class="ng-page-inner ng-home"><h2>Nova Guide</h2>'
            + '<p class="ng-lead">How to run the arena and the LionByte systems, written for the people who use them. Search with the box above '
            + '(press <kbd>/</kbd>), or pick a page below.</p>'
            + startHtml + secs + '</div>';
        content.scrollTop = 0;
    }

    function buildToc(html) {
        var matches = html.match(/<h3[^>]*>(.*?)<\/h3>/g);
        if (!matches || matches.length < 3) return { html: html, toc: '' };
        var items = [];
        var i = 0;
        var withIds = html.replace(/<h3([^>]*)>(.*?)<\/h3>/g, function (full, attrs, text) {
            var anchor = 'ng-h-' + (i++);
            items.push('<li><a data-ng-jump="' + anchor + '">' + text.replace(/<[^>]+>/g, '') + '</a></li>');
            return '<h3' + attrs + ' id="' + anchor + '">' + text + '</h3>';
        });
        var toc = '<div class="ng-toc"><div class="ng-toc-head">On this page</div><ul>' + items.join('') + '</ul></div>';
        return { html: withIds, toc: toc };
    }

    // The lead paragraph sits right under the page title, before "On this page".
    function splitIntro(html) {
        var m = html.match(/^\s*(<h2[^>]*>[\s\S]*?<\/h2>)\s*(<p class="ng-lead">[\s\S]*?<\/p>)?/);
        if (!m) return { head: '', body: html };
        return { head: m[1] + (m[2] || ''), body: html.slice(m[0].length) };
    }

    function pagerHtml(id) {
        var all = flatPages();
        var i = all.findIndex(function (x) { return x.page.id === id; });
        if (i < 0) return '';
        var prev = i > 0 ? all[i - 1] : null, next = i < all.length - 1 ? all[i + 1] : null;
        if (!prev && !next) return '';
        function lbl(x, word) { return '<small>' + word + (x.sec.id !== all[i].sec.id ? ' · ' + esc(x.sec.title) : '') + '</small><span>' + esc(x.page.title) + '</span>'; }
        return '<div class="ng-pager">'
            + (prev ? '<a class="ng-pg-prev" data-ng-link="' + esc(prev.page.id) + '">' + lbl(prev, 'Previous') + '</a>' : '')
            + (next ? '<a class="ng-pg-next" data-ng-link="' + esc(next.page.id) + '">' + lbl(next, 'Next') + '</a>' : '')
            + '</div>';
    }

    function renderPage(data) {
        var content = document.getElementById('ng-content');
        syncWindow(data.id, data.title);
        if (typeof data.is_admin === 'boolean') state.isAdmin = data.is_admin;
        state.media = {};
        (data.media || []).forEach(function (m) { state.media[m.id] = m; });
        var note = data.section_note ? '<div class="ng-section-note"><i class="fas fa-circle-info"></i><span>' + esc(data.section_note) + '</span></div>' : '';
        var notesHtml = (data.notes || []).map(noteHtml).join('') || '<div class="ng-notes-empty">No notes yet.</div>';
        var overriddenTag = data.overridden ? '<span class="ng-tag" title="An admin edited this built-in page">Edited</span>' : '';
        var crumb = '<div class="ng-crumb">' + esc(data.section_title) + ' <i class="fas fa-chevron-right"></i> <span>' + esc(data.title) + '</span>' + overriddenTag + '</div>';
        var parts = splitIntro(data.content || '');
        var processed = buildToc(parts.body);
        var pageToolbar = '';
        if (state.isAdmin) {
            var delBtn = data.dynamic
                ? '<button class="ng-danger" id="ng-page-delete"><i class="fas fa-trash"></i> Delete page</button>'
                : (data.overridden ? '<button class="ng-danger" id="ng-page-delete"><i class="fas fa-rotate-left"></i> Reset to built-in</button>' : '');
            pageToolbar = '<div class="ng-page-toolbar"><button id="ng-page-edit"><i class="fas fa-pen"></i> Edit page</button>'
                + '<button id="ng-media-add"><i class="fas fa-photo-film"></i> Add picture or video</button>' + delBtn + '</div>';
        }
        var n = (data.notes || []).length;
        content.innerHTML = '<article class="ng-page-inner">' + crumb + pageToolbar + note + parts.head
            + '<div class="ng-media-top" id="ng-media-top"></div>' + processed.toc + processed.html
            + pagerHtml(data.id)
            + '<section class="ng-notes">'
            + '<div class="ng-notes-head">Staff notes' + (n ? ' <span class="ng-note-count">' + n + '</span>' : '') + '</div>'
            + '<p class="ng-notes-sub">Tips from the team. Everyone who can see this page can read them.</p>'
            + '<div id="ng-notes-list">' + notesHtml + '</div>'
            + '<div class="ng-note-add"><textarea id="ng-note-input" placeholder="Add a tip or reminder for other staff" maxlength="2000"></textarea><button id="ng-note-submit">Add note</button></div>'
            + '</section></article>';
        content.scrollTop = 0;
        placeMedia(content.querySelector('.ng-page-inner'), data.media);
        pruneLinks(content);
        content.querySelectorAll('[data-ng-jump]').forEach(function (a) {
            a.addEventListener('click', function (e) {
                e.preventDefault();
                var target = document.getElementById(a.getAttribute('data-ng-jump'));
                if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
            });
        });
        wireNoteActions(data.id);
        document.getElementById('ng-note-submit').addEventListener('click', function () { submitNote(data.id); });
        document.getElementById('ng-note-input').addEventListener('keydown', function (e) {
            if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); submitNote(data.id); }
        });
        if (state.isAdmin) {
            document.getElementById('ng-page-edit').addEventListener('click', function () { showEditPageForm(data); });
            document.getElementById('ng-media-add').addEventListener('click', function () { showMediaForm('add', null); });
            var delEl = document.getElementById('ng-page-delete');
            if (delEl) delEl.addEventListener('click', function () { deletePage(data); });
        }
        if (state.focusMedia) {
            var fig = content.querySelector('.ng-fig[data-media-id="' + state.focusMedia + '"]');
            state.focusMedia = null;
            if (fig) fig.scrollIntoView({ block: 'center' });
        }
    }

    // ---------- Pictures & videos ----------
    // They're stored beside the page (not inside its text), each placed at the top of the
    // page or under one of its headings. Videos don't load until someone presses play.

    function normHead(s) { return (s || '').replace(/\s+/g, ' ').trim().toLowerCase(); }
    function pad2(n) { return (n < 10 ? '0' : '') + n; }
    function localDay() { var d = new Date(); return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
    function fmtLen(sec) { sec = Math.round(sec || 0); return Math.floor(sec / 60) + ':' + pad2(sec % 60); }
    function fmtSize(b) { return b < 1048576 ? Math.max(1, Math.round(b / 1024)) + ' KB' : (b / 1048576).toFixed(1) + ' MB'; }
    function fmtDay(d) {
        var p = (d || '').split('-');
        if (p.length !== 3) return '';
        return new Date(+p[0], +p[1] - 1, +p[2]).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' });
    }
    function mediaFor(el) {
        var fig = el && el.closest('.ng-fig');
        return fig ? state.media[fig.getAttribute('data-media-id')] : null;
    }

    function mediaHtml(m) {
        var meta = m.recorded_on ? 'Recorded ' + fmtDay(m.recorded_on) : '';
        var admin = state.isAdmin ? '<span class="ng-fig-admin">'
            + '<button type="button" data-media-act="edit">Edit</button>'
            + '<button type="button" data-media-act="replace">Replace file</button>'
            + '<button type="button" data-media-act="remove" class="ng-danger">Remove</button></span>' : '';
        var cap = '<figcaption><span>' + (m.kind === 'video' ? '<b>Watch:</b> ' : '') + esc(m.caption) + '</span>'
            + (meta ? '<span class="ng-fig-meta">' + esc(meta) + '</span>' : '') + admin + '</figcaption>';
        var inner = m.kind === 'video'
            ? '<button type="button" class="ng-vid-start" aria-label="Play video: ' + esc(m.caption) + '">'
                + (m.poster_url ? '<img src="' + esc(m.poster_url) + '" alt="" loading="lazy">' : '')
                + '<span class="ng-vid-play"><i class="fas fa-play"></i></span>'
                + (m.duration ? '<span class="ng-vid-len">' + esc(fmtLen(m.duration)) + '</span>' : '') + '</button>'
            : '<button type="button" class="ng-img-open" aria-label="Enlarge picture: ' + esc(m.caption) + '">'
                + '<img src="' + esc(m.url) + '" alt="' + esc(m.caption) + '" loading="lazy"></button>';
        return '<figure class="ng-fig ng-fig-' + esc(m.kind) + '" data-media-id="' + esc(m.id) + '">' + inner + cap + '</figure>';
    }

    function placeMedia(article, list) {
        if (!article) return;
        var top = article.querySelector('#ng-media-top');
        var heads = Array.prototype.slice.call(article.querySelectorAll('h3'));
        (list || []).forEach(function (m) {
            var key = normHead(m.anchor);
            var h = key ? heads.filter(function (x) { return normHead(x.textContent) === key; })[0] : null;
            if (h) {
                var after = h;   // under the heading, after anything already placed there
                while (after.nextElementSibling && after.nextElementSibling.classList.contains('ng-fig')) after = after.nextElementSibling;
                after.insertAdjacentHTML('afterend', mediaHtml(m));
            } else if (top) {
                top.insertAdjacentHTML('beforeend', mediaHtml(m));   // no heading (or it was renamed): top of the page
            }
        });
    }

    function playVideo(btn) {
        var m = mediaFor(btn);
        if (!m) return;
        var v = document.createElement('video');
        v.className = 'ng-vid';
        v.controls = true;
        v.playsInline = true;
        v.preload = 'auto';
        if (m.poster_url) v.poster = m.poster_url;
        v.setAttribute('aria-label', m.caption);
        v.src = m.url;
        btn.replaceWith(v);
        var p = v.play();
        if (p && p.catch) p.catch(function () { /* the controls are there to press play */ });
    }

    function openLightbox(m) {
        if (!m) return;
        closeLightbox();
        var box = document.createElement('div');
        box.id = 'ng-lightbox';
        box.setAttribute('role', 'dialog');
        box.setAttribute('aria-label', m.caption);
        box.innerHTML = '<figure><img src="' + esc(m.url) + '" alt="' + esc(m.caption) + '"><figcaption>' + esc(m.caption) + '</figcaption></figure>'
            + '<button type="button" class="ng-lb-close" title="Close (Esc)" aria-label="Close"><i class="fas fa-xmark"></i></button>';
        box.addEventListener('click', function (e) {
            if (e.target === box || e.target.closest('.ng-lb-close') || e.target.tagName === 'FIGURE') closeLightbox();
        });
        document.body.appendChild(box);
        box.querySelector('.ng-lb-close').focus();
    }
    function closeLightbox() { var b = document.getElementById('ng-lightbox'); if (b) b.remove(); }

    // Reads a video in the browser before it's uploaded: is it playable here (so staff can
    // play it too), how long is it, and a still frame to show before anyone presses play.
    function probeVideo(file) {
        return new Promise(function (resolve) {
            var url = URL.createObjectURL(file), v = document.createElement('video'), done = false, timer;
            function finish(r) { if (done) return; done = true; clearTimeout(timer); URL.revokeObjectURL(url); resolve(r); }
            timer = setTimeout(function () { finish({ ok: false }); }, 20000);
            v.muted = true;
            v.preload = 'auto';
            v.playsInline = true;
            v.onerror = function () { finish({ ok: false }); };
            v.onloadedmetadata = function () {
                var d = isFinite(v.duration) ? v.duration : null;
                if (!v.videoWidth) { finish({ ok: false }); return; }
                v.onseeked = function () {
                    try {
                        var w = Math.min(960, v.videoWidth), h = Math.round(w * v.videoHeight / v.videoWidth);
                        var c = document.createElement('canvas');
                        c.width = w; c.height = h;
                        c.getContext('2d').drawImage(v, 0, 0, w, h);
                        c.toBlob(function (b) { finish({ ok: true, duration: d, poster: b }); }, 'image/jpeg', 0.82);
                    } catch (e) { finish({ ok: true, duration: d, poster: null }); }
                };
                v.currentTime = Math.min(1, (d || 4) / 4);
            };
            v.src = url;
        });
    }

    // fetch() can't report upload progress, so uploads use XHR.
    function sendForm(url, fd, onProgress) {
        return new Promise(function (resolve) {
            var x = new XMLHttpRequest();
            x.open('POST', url);
            x.upload.onprogress = function (e) { if (e.lengthComputable) onProgress(e.loaded / e.total); };
            x.onload = function () {
                var d = null;
                try { d = JSON.parse(x.responseText); } catch (e) { d = null; }
                if (x.status === 413) d = { success: false, error: 'That file is too big for the server.' };
                resolve(d || { success: false, error: 'Upload failed (' + x.status + ').' });
            };
            x.onerror = function () { resolve({ success: false, error: 'Upload failed. Check your connection.' }); };
            x.send(fd);
        });
    }

    // mode: 'add' (new), 'edit' (caption, place, date) or 'replace' (a new recording for the same spot)
    function showMediaForm(mode, m) {
        var article = document.querySelector('#ng-content .ng-page-inner');
        if (!article || !state.currentId) return;
        var old = article.querySelector('.ng-media-form');
        if (old) old.remove();
        var cur = m || {};
        var today = localDay();
        var heads = Array.prototype.slice.call(article.querySelectorAll('h3'))
            .map(function (h) { return h.textContent.replace(/\s+/g, ' ').trim(); }).filter(Boolean);
        var curKey = normHead(cur.anchor);
        var opts = '<option value="">At the top of the page</option>' + heads.map(function (h) {
            return '<option value="' + esc(h) + '"' + (normHead(h) === curKey ? ' selected' : '') + '>Under "' + esc(h) + '"</option>';
        }).join('');
        var fileRow = mode === 'edit' ? '' : '<label class="ng-mf-drop ng-mf-wide"><i class="fas fa-photo-film"></i><span>'
            + '<b class="ng-mf-fname">Choose a file</b><small>Pictures: PNG, JPG, WebP or GIF, up to 10 MB. Videos: MP4 or WebM, up to 60 MB.</small></span>'
            + '<input type="file" class="ng-mf-file" accept="image/png,image/jpeg,image/webp,image/gif,video/mp4,video/webm"></label>';
        var fields = mode === 'replace' ? '' :
            '<label class="ng-mf-field ng-mf-wide">Caption<input type="text" class="ng-mf-caption" maxlength="160" '
            + 'placeholder="What it shows, for example: Resolving a wellness check" value="' + esc(cur.caption || '') + '"></label>'
            + '<label class="ng-mf-field">Where it goes<select class="ng-mf-anchor">' + opts + '</select></label>';
        var dateField = '<label class="ng-mf-field">Recorded on<input type="date" class="ng-mf-date" value="'
            + esc(mode === 'edit' ? (cur.recorded_on || today) : today) + '" max="' + today + '"></label>';
        var title = mode === 'add' ? 'Add a picture or video' : mode === 'edit' ? 'Edit "' + esc(cur.caption) + '"' : 'Replace the file for "' + esc(cur.caption) + '"';
        var form = document.createElement('div');
        form.className = 'ng-inline-form ng-media-form';
        form.innerHTML = '<div class="ng-mf-title">' + title + '</div>'
            + '<div class="ng-mf-grid">' + fileRow + fields + dateField + '</div>'
            + (mode === 'edit' ? '' : '<p class="ng-mf-rules">Record with the Demo Kiosk and test names only: no real students, and never the kiosk staff passcode. '
                + 'One task per video, 10 to 40 seconds. Keep the written steps on the page too: search can\'t read a video.</p>')
            + '<div class="ng-mf-bar" hidden><span></span></div><div class="ng-mf-err" hidden></div>'
            + '<div class="ng-form-actions"><span class="ng-mf-status"></span><button type="button" class="ng-form-cancel">Cancel</button>'
            + '<button type="button" class="ng-form-save">' + (mode === 'edit' ? 'Save' : 'Upload') + '</button></div>';
        var fig = m ? article.querySelector('.ng-fig[data-media-id="' + esc(m.id) + '"]') : null;
        var anchorEl = fig || article.querySelector('.ng-page-toolbar') || article.firstElementChild;
        anchorEl.insertAdjacentElement('afterend', form);
        var fileIn = form.querySelector('.ng-mf-file');
        if (fileIn) fileIn.addEventListener('change', function () {
            var f = fileIn.files[0];
            form.querySelector('.ng-mf-fname').textContent = f ? f.name + ' (' + fmtSize(f.size) + ')' : 'Choose a file';
        });
        form.querySelector('.ng-form-cancel').addEventListener('click', function () { form.remove(); });
        form.querySelector('.ng-form-save').addEventListener('click', function () { submitMediaForm(form, mode, m); });
        form.scrollIntoView({ block: 'nearest' });
    }

    async function submitMediaForm(form, mode, m) {
        var err = form.querySelector('.ng-mf-err'), bar = form.querySelector('.ng-mf-bar'),
            status = form.querySelector('.ng-mf-status'), save = form.querySelector('.ng-form-save');
        function fail(msg) { err.textContent = msg; err.hidden = false; bar.hidden = true; status.textContent = ''; save.disabled = false; }
        err.hidden = true;
        var capEl = form.querySelector('.ng-mf-caption'), caption = capEl ? capEl.value.trim() : '';
        var anchorEl = form.querySelector('.ng-mf-anchor'), anchor = anchorEl ? anchorEl.value : '';
        var day = form.querySelector('.ng-mf-date').value;
        if (mode !== 'replace' && !caption) { fail('Add a caption that says what it shows.'); return; }
        save.disabled = true;
        if (mode === 'edit') {
            try {
                var res = await fetch('/api/nova-guide/media/' + encodeURIComponent(m.id), {
                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ caption: caption, anchor: anchor, recorded_on: day }),
                });
                var d = await res.json();
                if (!d.success) { fail(d.error || 'Could not save.'); return; }
            } catch (e) { fail('Could not save. Check your connection.'); return; }
            state.focusMedia = m.id;
            openPage(state.currentId);
            return;
        }
        var fileIn = form.querySelector('.ng-mf-file'), file = fileIn && fileIn.files[0];
        if (!file) { fail('Choose a file to upload.'); return; }
        var isVideo = /^video\//.test(file.type) || /\.(mp4|webm)$/i.test(file.name);
        var mb = isVideo ? 60 : 10;
        if (file.size > mb * 1048576) { fail('That ' + (isVideo ? 'video' : 'picture') + ' is too big. The limit is ' + mb + ' MB.'); return; }
        var fd = new FormData();
        fd.append('file', file);
        if (mode === 'add') { fd.append('caption', caption); fd.append('anchor', anchor); }
        fd.append('recorded_on', day);
        if (isVideo) {
            status.textContent = 'Checking the video…';
            var probe = await probeVideo(file);
            if (!probe.ok) { fail('This browser can\'t play that video, so staff couldn\'t either. Save it as MP4 (H.264) and try again.'); return; }
            if (probe.duration) fd.append('duration', String(probe.duration));
            if (probe.poster) fd.append('poster', probe.poster, 'poster.jpg');
        }
        bar.hidden = false;
        status.textContent = 'Uploading…';
        var url = mode === 'add' ? apiPath(state.currentId) + '/media' : '/api/nova-guide/media/' + encodeURIComponent(m.id) + '/file';
        var r = await sendForm(url, fd, function (p) {
            bar.firstChild.style.width = Math.round(p * 100) + '%';
            status.textContent = 'Uploading… ' + Math.round(p * 100) + '%';
        });
        if (!r || !r.success) { fail((r && r.error) || 'Upload failed.'); return; }
        state.focusMedia = r.media && r.media.id;
        openPage(state.currentId);
    }

    async function mediaAction(act, m) {
        if (!m) return;
        if (act === 'edit' || act === 'replace') { showMediaForm(act, m); return; }
        if (act !== 'remove' || !confirm('Remove "' + m.caption + '" from this page? The file is deleted.')) return;
        try {
            var res = await fetch('/api/nova-guide/media/' + encodeURIComponent(m.id), { method: 'DELETE' });
            var d = await res.json();
            if (!d.success) { alert(d.error || 'Could not remove it.'); return; }
        } catch (e) { alert('Could not remove it. Check your connection.'); return; }
        openPage(state.currentId);
    }

    // ---------- Links to pages this account can't open ----------
    // Built-in pages link across folders. Where the reader can't open the target (a student
    // worker and an admin page, say), the link becomes plain text and drops out of "Related pages".
    function pageVisible(id) {
        if (!state.tree || !id) return true;
        var hasFolder = id.indexOf('/') >= 0;
        return flatPages().some(function (x) { return hasFolder ? x.page.id === id : x.page.id.split('/').pop() === id; });
    }
    function pruneLinks(root) {
        if (!root || !state.tree) return;
        root.querySelectorAll('a[data-ng-link]').forEach(function (a) {
            if (a.closest('.ng-rte') || pageVisible(a.getAttribute('data-ng-link'))) return;
            var li = a.closest('.ng-related li');
            if (li) { li.remove(); return; }
            dropHiddenLink(a);
        });
        root.querySelectorAll('.ng-related').forEach(function (r) { if (!r.querySelector('li')) r.remove(); });
    }
    // "See X." goes, a page name left at the end of a point goes, a table row that only
    // pointed at hidden pages goes; anywhere else the words stay as plain text.
    function dropHiddenLink(a) {
        var cell = a.closest('td');
        if (cell) {
            var rest = cell.textContent;
            cell.querySelectorAll('a[data-ng-link]').forEach(function (x) {
                if (!pageVisible(x.getAttribute('data-ng-link'))) rest = rest.replace(x.textContent, '');
            });
            if (/^[\s,]*(and)?[\s,]*$/.test(rest) && cell.closest('tr')) { cell.closest('tr').remove(); return; }
        }
        var prev = a.previousSibling, next = a.nextSibling;
        var pt = prev && prev.nodeType === 3 ? prev.nodeValue : null;
        var nt = next && next.nodeType === 3 ? next.nodeValue : null;
        var see = /[;,]?\s*(see|setup steps:)\s*$/i;
        if (pt !== null && nt !== null && /^\s*\./.test(nt) && see.test(pt)) {
            var before = pt.replace(see, '');
            prev.nodeValue = before;
            if (/[.!?:]\s*$/.test(before) || !before.trim()) next.nodeValue = nt.replace(/^\s*\./, '');
            a.remove();
            return;
        }
        var last = !next || (nt !== null && !nt.trim() && !next.nextSibling);
        if (last && pt !== null && /[.!?)]\s*$/.test(pt) && /^(LI|P|DD)$/.test(a.parentElement.tagName)) {
            prev.nodeValue = pt.replace(/\s+$/, '');
            a.remove();
            return;
        }
        var span = document.createElement('span');
        while (a.firstChild) span.appendChild(a.firstChild);
        a.replaceWith(span);
    }

    // ---------- "Show me" ----------
    // A button on a guide page points at the real thing in Nova. paths: the Nova pages it's on
    // (null = every page); go: the page to open when it isn't on screen; sel: what to point at.
    var SHOW_ME = {
        'clock': { paths: null, go: '/arena/my-shift', sel: '#webclock-btn',
            say: 'This is the clock. Press it to clock in or out.' },
        'checkin': { paths: ['/arena', '/arena/', '/arena/live'], go: '/arena/live', sel: 'button[onclick="openCheckin()"]',
            say: 'Press Check In to check a visitor in yourself.' },
        'attention': { paths: ['/arena/sessions'], go: '/arena/sessions', sel: '#pcm-filters button[onclick="pcSetFilter(\'attention\')"]',
            say: 'Needs attention lists the stations to look at: unlocked, out of service, in Admin Mode, or with a wellness check due.' },
        'wellness': { paths: ['/arena/wellness'], go: '/arena/wellness', sel: '.wc-col-active',
            say: 'Checks that are due now show up here, most urgent first. Resolve each one on its card.' },
    };
    var SHOW_KEY = 'novaGuideShowMe';
    var spot = null;

    function onShowPage(spec, w) {
        try { return !spec.paths || spec.paths.indexOf(w.location.pathname) >= 0; } catch (e) { return false; }
    }
    function setShowPending(key) {
        try { localStorage.setItem(SHOW_KEY, JSON.stringify({ key: key, at: Date.now() })); } catch (e) { /* ignore */ }
    }

    // From a guide page: in the drawer, point in this window; in the guide's own window,
    // point in the main Nova window (opening the right page there first if needed).
    function requestShowMe(key) {
        var spec = SHOW_ME[key];
        if (!spec) return;
        var target = window;
        if (STANDALONE) {
            target = null;
            try { if (window.opener && !window.opener.closed && window.opener.location.host === location.host) target = window.opener; } catch (e) { target = null; }
        } else {
            close();
        }
        if (target && onShowPage(spec, target) && target.novaGuide && target.novaGuide.showMe) {
            target.novaGuide.showMe(key, true);
            try { target.focus(); } catch (e) { /* ignore */ }
            return;
        }
        setShowPending(key);
        if (target) {
            target.location.href = spec.go;
            try { target.focus(); } catch (e) { /* ignore */ }
        } else {
            window.open(spec.go, 'novaMainWindow');
        }
    }

    function visibleMatch(sel) {
        var list = document.querySelectorAll(sel);
        for (var i = 0; i < list.length; i++) {
            var r = list[i].getBoundingClientRect();
            if (r.width > 0 && r.height > 0) return list[i];
        }
        return null;
    }

    // Runs in the Nova page: wait for the thing to appear (lists load a moment after the page).
    function showMe(key, allowNavigate) {
        var spec = SHOW_ME[key];
        if (!spec) return;
        injectStyles();
        var started = Date.now(), wait = allowNavigate ? 1500 : 8000;
        (function look() {
            var el = visibleMatch(spec.sel);
            if (el) { spotlight(el, spec.say); return; }
            if (Date.now() - started < wait) { setTimeout(look, 200); return; }
            if (allowNavigate && spec.go && location.pathname !== spec.go) { setShowPending(key); location.href = spec.go; return; }
            toast('Couldn\'t find that on this page. Your account may not have it, or the page has changed. If it keeps happening, tell Jay (Mage).');
        })();
    }

    function spotlight(el, say) {
        clearSpot();
        el.scrollIntoView({ block: 'center', inline: 'nearest' });
        var ring = document.createElement('div');
        ring.id = 'ng-spot';
        var tip = document.createElement('div');
        tip.id = 'ng-spot-tip';
        tip.setAttribute('role', 'status');
        tip.innerHTML = '<span>' + esc(say) + '</span><button type="button">Got it</button>';
        document.body.appendChild(ring);
        document.body.appendChild(tip);
        spot = { el: el, ring: ring, tip: tip, until: Date.now() + 15000 };
        function place() {
            var r = el.getBoundingClientRect(), p = 6;
            ring.style.left = (r.left - p) + 'px';
            ring.style.top = (r.top - p) + 'px';
            ring.style.width = (r.width + p * 2) + 'px';
            ring.style.height = (r.height + p * 2) + 'px';
            var tw = tip.offsetWidth, th = tip.offsetHeight;
            var below = r.bottom + p + 10;
            tip.style.left = Math.min(Math.max(8, r.left + r.width / 2 - tw / 2), window.innerWidth - tw - 8) + 'px';
            tip.style.top = (below + th < window.innerHeight - 8 ? below : Math.max(8, r.top - p - 10 - th)) + 'px';
        }
        (function loop() {
            if (!spot || spot.ring !== ring) return;
            if (!document.body.contains(el) || Date.now() > spot.until) { clearSpot(); return; }
            place();
            requestAnimationFrame(loop);
        })();
        tip.querySelector('button').addEventListener('click', clearSpot);
        setTimeout(function () {
            document.addEventListener('mousedown', clearSpot, true);
            document.addEventListener('keydown', onSpotKey, true);
        }, 0);
    }
    function onSpotKey(e) { if (e.key === 'Escape') { clearSpot(); e.stopPropagation(); } }
    function clearSpot(e) {
        if (e && e.type === 'mousedown' && spot && spot.tip.contains(e.target)) return;   // its own button
        if (spot) { spot.ring.remove(); spot.tip.remove(); spot = null; }
        document.removeEventListener('mousedown', clearSpot, true);
        document.removeEventListener('keydown', onSpotKey, true);
    }
    function toast(msg) {
        var t = document.createElement('div');
        t.className = 'ng-toast';
        t.setAttribute('role', 'status');
        t.textContent = msg;
        document.body.appendChild(t);
        setTimeout(function () { t.remove(); }, 6000);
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
            var res = await fetch(apiPath(pageId) + '/notes', {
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
        ta.className = 'ng-note-edit';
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
    var NG_BLOCK_CLASSES = ['ng-callout', 'ng-mock', 'ng-mock-picker', 'ng-mock-warn', 'ng-steps', 'ng-fix', 'ng-example', 'ng-legend', 'ng-table-wrap', 'ng-related'];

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
                if (state.currentId && state.currentId.split('/')[0] === folderId) renderHome();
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
                    renderHome();
                    loadTree();
                }
            } else { alert(resData.error || 'Could not delete page.'); }
        } catch (e) { /* ignore */ }
    }

    function open() {
        injectStyles();
        buildDom();
        if (!STANDALONE) document.getElementById('ng-backdrop').classList.add('show');
        document.getElementById('ng-drawer').classList.add('show');
        if (!state.tree) {
            if (!state.currentId) {
                var last = null;
                try { last = localStorage.getItem(LAST_KEY); } catch (e) { /* ignore */ }
                if (last && !STANDALONE) openPage(last);    // the window opens on the page in its address
            }
            loadTree();
        }
    }

    function close() {
        var d = document.getElementById('ng-drawer');
        var b = document.getElementById('ng-backdrop');
        if (d) { d.classList.remove('show'); d.classList.remove('ng-tree-open'); }
        if (b) b.classList.remove('show');
        hideResults();
    }

    window.novaGuide = { open: open, close: close, openPage: openPage, popOut: popOut, showMe: showMe,
        home: function () { open(); renderHome(); } };

    // The /guide page: open straight away, on the page named in the address (or the home page).
    if (STANDALONE) {
        var startId = null;
        try { startId = new URLSearchParams(location.search).get('page'); } catch (e) { /* ignore */ }
        injectStyles();
        buildDom();
        if (startId) openPage(startId);
        open();
    }
    // A "Show me" from the guide's own window opened this page: point at the thing once it's here.
    if (!STANDALONE) {
        var pend = null;
        try { pend = JSON.parse(localStorage.getItem(SHOW_KEY) || 'null'); } catch (e) { pend = null; }
        if (pend && pend.key && SHOW_ME[pend.key]) {
            var fresh = Date.now() - (pend.at || 0) < 30000;
            if (!fresh || onShowPage(SHOW_ME[pend.key], window)) { try { localStorage.removeItem(SHOW_KEY); } catch (e) { /* ignore */ } }
            if (fresh && onShowPage(SHOW_ME[pend.key], window)) {
                var go = function () { showMe(pend.key, false); };
                if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else setTimeout(go, 150);
            }
        }
    }
})();
