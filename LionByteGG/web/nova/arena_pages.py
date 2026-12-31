"""WebClock link and the Arena Staff pages.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from flask import jsonify, make_response, redirect, render_template, request, Response, url_for
import os

from .core import (
    api_auth_required, api_perm_required, app, _is_full_access_user, login_required,
    page_permission_required,
)
from .arena_kiosk import (
    _arena_kiosk_auth_cookie_name, _arena_kiosk_auth_cookie_value, _arena_kiosk_cfg,
    _arena_kiosk_launch_key, _arena_kiosk_public, _arena_kiosk_request_authorized, _clean_str,
    load_arena_config,
)


# -- WebClock (top-bar clock button) ---------------------------------------
# Purdue's WebClock can't be embedded (it sends X-Frame-Options: DENY), so the
# Nova clock panel opens it in a pop-up and records the worker's confirmation here.
NOVA_WEBCLOCK_URL = (os.environ.get("NOVA_WEBCLOCK_URL")
                     or "https://webclockd5beba80c.us2.hana.ondemand.com/webclock/saml/login").strip()
app.jinja_env.globals['NOVA_WEBCLOCK_URL'] = NOVA_WEBCLOCK_URL


@app.route('/api/arena/webclock/log', methods=['POST'])
@api_auth_required
@api_perm_required('arena.webclock')
def api_webclock_log():
    # Same rules as /api/shift/clock: linked student workers must have a shift today.
    from .shift_clock import _shift_clock
    data = request.get_json(silent=True) or {}
    code, payload = _shift_clock(data.get("action"), data.get("role"), _clean_str(data.get("room"), 40))
    return jsonify(payload), code


# -- Arena staff pages -----------------------------------------------------

@app.route('/arena')
@app.route('/arena/')
@app.route('/arena/live')
@login_required
@page_permission_required(['page.arena_live', 'page.arena_logs', 'page.arena_controls'])
def arena_live():
    return render_template('arena.html', active_tab='live')


@app.route('/arena/logs')
@login_required
@page_permission_required('page.arena_logs')
def arena_logs():
    # Sign-in Logs now live inside Activity ("All entries" view).
    return render_template('arena.html', active_tab='entries')


@app.route('/arena/sessions')
@login_required
@page_permission_required('page.arena_sessions')
def arena_sessions():
    return render_template('arena.html', active_tab='sessions')


@app.route('/arena/controls')
@login_required
@page_permission_required('page.arena_controls')
def arena_controls():
    return render_template('arena.html', active_tab='controls')


@app.route('/arena/activity')
@login_required
@page_permission_required('page.arena_logs')
def arena_activity():
    return render_template('arena.html', active_tab='activity')


@app.route('/arena/students')
@login_required
@page_permission_required('page.arena_students')
def arena_students():
    return render_template('arena.html', active_tab='students')


@app.route('/arena/reports')
@login_required
@page_permission_required('page.arena_reports')
def arena_reports():
    return render_template('arena.html', active_tab='reports')


@app.route('/arena/wellness')
@login_required
@page_permission_required('page.arena_wellness')
def arena_wellness():
    return render_template('arena.html', active_tab='wellness')


@app.route('/arena/staff-log')
@login_required
@page_permission_required('arena.staff_log')
def arena_staff_log_page():
    return render_template('arena.html', active_tab='stafflog')


@app.route('/arena/kiosk')
def arena_kiosk():
    """Public kiosk picker — choose which kiosk this device is. Admin-only kiosks
    (e.g. the Demo Kiosk) are hidden from non-admins."""
    cfg = load_arena_config()
    is_admin = _is_full_access_user()
    kiosks = []
    for i, kid in enumerate(cfg.get("kiosks", {}).keys()):
        kc = _arena_kiosk_cfg(cfg, kid)
        if kc.get("admin_only") and not is_admin:
            continue
        kiosks.append({"id": kid, **kc, "num": i + 1})
    return render_template('arena_kiosk.html', kiosks=kiosks, arena_name=cfg.get("arena_name"))


def _arena_normalize_kid(kid):
    """Accept '1'/'2' (legacy), 'demo', or a full 'kiosk-3' id ? canonical 'kiosk-N'."""
    kid = str(kid or "").strip().lower()
    if kid.isdigit():
        return "kiosk-" + kid
    if kid and not kid.startswith("kiosk-"):
        return "kiosk-" + kid
    return kid


@app.route('/arena/kiosk/<kid>')
def arena_kiosk_device(kid):
    """Public fullscreen sign-in kiosk for any room. The template is chosen by the
    kiosk's type: 'pc' ? GGLeap station picker, anything else ? simple visiting flow.

    Locked down so it only ever renders for staff previewing it from Nova, or a
    device that was actually launched via that kiosk's real Launch-<Label>.bat
    (which has the one secret key baked in) — never for someone who just typed
    or guessed the URL in an ordinary browser."""
    cfg = load_arena_config()
    kid = _arena_normalize_kid(kid)
    if kid not in cfg.get("kiosks", {}):
        return ("Kiosk not found", 404)
    kcfg = _arena_kiosk_cfg(cfg, kid)
    # Admin-only kiosks (e.g. the Demo/Test kiosk) require a Nova admin session.
    if kcfg.get("admin_only") and not _is_full_access_user():
        return redirect(url_for('login', next=request.path))
    if not _arena_kiosk_request_authorized(cfg, kid):
        return _arena_kiosk_locked_response()
    template = 'arena_kiosk1.html' if kcfg.get("type") == "pc" else 'arena_kiosk2.html'
    resp = make_response(render_template(template, kiosk=_arena_kiosk_public(cfg, kid)))
    if request.args.get('k'):
        # Remember this browser so future loads (config polling reloads, etc.)
        # don't need the key back in the URL every time.
        launch_key = _arena_kiosk_launch_key(cfg, kid)
        resp.set_cookie(_arena_kiosk_auth_cookie_name(kid), _arena_kiosk_auth_cookie_value(kid, launch_key),
                         max_age=60 * 60 * 24 * 3650, httponly=True, samesite='Lax')
    return resp


def _arena_kiosk_locked_response():
    """Shown instead of the real kiosk when a device reaches this URL without
    going through its launcher — deliberately gives away nothing about how to
    get in."""
    html = """<!DOCTYPE html><html><head><meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Kiosk Locked</title>
    <style>
        *{margin:0;padding:0;box-sizing:border-box;}
        body{min-height:100vh;display:flex;align-items:center;justify-content:center;
             font-family:'Inter',sans-serif;color:#F5F3EE;text-align:center;padding:24px;
             background:linear-gradient(160deg,#0E1730 0%,#0B0E17 45%,#05060A 100%);}
        .box{max-width:420px;}
        .ico{width:64px;height:64px;border-radius:18px;background:linear-gradient(135deg,#CFB991,#8A7B5C);
             display:flex;align-items:center;justify-content:center;font-size:28px;color:#1B1706;
             margin:0 auto 20px;}
        h1{font-size:20px;font-weight:700;margin-bottom:10px;}
        p{color:#A0A4B8;font-size:14px;line-height:1.6;}
    </style></head>
    <body><div class="box"><div class="ico">&#128274;</div>
        <h1>This Kiosk Isn't Started</h1>
        <p>This screen can only run after being started the proper way. If you're
        setting up this device, use its official launcher — ask an arena staff
        member if you're not sure how.</p>
    </div></body></html>"""
    return (html, 403)


# The kiosk's key blocker (a low-level keyboard hook): the Windows keys, Alt+Tab, Alt+Esc, Alt+F4 and
# Ctrl+Esc / Ctrl+Shift+Esc do nothing. Ctrl+Alt+Del can't be caught by any program; the watchdog takes
# everything but Cancel off its screen instead. Maintenance Mode stops this process (kiosk_maint.ps1).
_KIOSK_WINKEY_BLOCKER_PS = r"""
$m=New-Object System.Threading.Mutex($false,'Local\LionByteGGKioskKeys2')
if(-not $m.WaitOne(0)){exit}
Add-Type -TypeDefinition @'
using System;using System.Runtime.InteropServices;
public static class LbgKeyBlock{
 public delegate IntPtr P(int n,IntPtr w,IntPtr l);
 static P p=H;static IntPtr h=IntPtr.Zero;
 [DllImport("user32.dll")]static extern IntPtr SetWindowsHookEx(int i,P f,IntPtr m,uint t);
 [DllImport("user32.dll")]static extern bool UnhookWindowsHookEx(IntPtr k);
 [DllImport("user32.dll")]static extern IntPtr CallNextHookEx(IntPtr k,int n,IntPtr w,IntPtr l);
 [DllImport("kernel32.dll")]static extern IntPtr GetModuleHandle(string n);
 [DllImport("user32.dll")]static extern short GetAsyncKeyState(int k);
 public static void Start(){IntPtr o=h;h=SetWindowsHookEx(13,p,GetModuleHandle(null),0);if(o!=IntPtr.Zero)UnhookWindowsHookEx(o);}
 public static void Warm(){H(-1,IntPtr.Zero,IntPtr.Zero);GetAsyncKeyState(0x11);}
 static IntPtr H(int n,IntPtr w,IntPtr l){if(n>=0){int v=Marshal.ReadInt32(l);bool alt=(Marshal.ReadInt32(l,8)&0x20)!=0;bool ctl=(GetAsyncKeyState(0x11)&0x8000)!=0;
  if(v==0x5B||v==0x5C)return (IntPtr)1;
  if(alt&&(v==0x09||v==0x1B||v==0x73))return (IntPtr)1;
  if(ctl&&v==0x1B)return (IntPtr)1;}
  return CallNextHookEx(h,n,w,l);}
}
'@
Add-Type -AssemblyName System.Windows.Forms
try{[Diagnostics.Process]::GetCurrentProcess().PriorityClass='High'}catch{}
[LbgKeyBlock]::Warm()
[LbgKeyBlock]::Start()
$t=New-Object System.Windows.Forms.Timer
$t.Interval=5000
$t.add_Tick({[LbgKeyBlock]::Start()})
$t.Start()
[System.Windows.Forms.Application]::Run()
"""


_KIOSK_WATCHDOG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "launcher", "kiosk_watchdog.ps1")
_KIOSK_SHOW_FILE = os.path.join(os.path.dirname(_KIOSK_WATCHDOG_FILE), "kiosk_show.cs")
_KIOSK_SETUP_FILE = os.path.join(os.path.dirname(_KIOSK_WATCHDOG_FILE), "kiosk_setup.ps1")
_KIOSK_MAINT_FILE = os.path.join(os.path.dirname(_KIOSK_WATCHDOG_FILE), "kiosk_maint.ps1")


def _arena_kiosk_launcher_bat(setup_lines):
    """Build the full kiosk lockdown + watchdog launcher. `setup_lines` must set
    KIOSK_URL, KIOSK_DISPLAY (address shown on screen, without the secret key),
    KIOSK_LABEL and PROFILE. Used for BOTH the per-kiosk download in
    Nova and the local Launch Kiosk *.bat files, so they can never drift apart.

    The download also sets KIOSK_INSTALL: run from anywhere but the Startup folder, it shows
    the set-up window (launcher/kiosk_setup.ps1) instead of locking the PC. "Yes" copies the
    file into the Startup folder and restarts; from there it starts the kiosk.

    The work is done by launcher/kiosk_watchdog.ps1 (lockdown, live status window and the
    shutdown timer), which is added to the end of the file; the batch part just runs it, and
    runs it again if it ever stops. If PowerShell won't run it at all, the plain batch
    watchdog takes over so the kiosk still works (just without the shutdown timer)."""
    import base64 as _b64
    winkey_b64 = _b64.b64encode(_KIOSK_WINKEY_BLOCKER_PS.strip().encode("utf-16-le")).decode("ascii")
    with open(_KIOSK_WATCHDOG_FILE, encoding="ascii") as f:
        watchdog = f.read().splitlines()
    with open(_KIOSK_SHOW_FILE, encoding="ascii") as f:      # the start-up screen goes inside the watchdog
        show = f.read().splitlines()
    at = watchdog.index("#KIOSK-SHOW-CODE#")
    watchdog[at:at + 1] = ["$ShowCode = @'", *show, "'@"]
    with open(_KIOSK_SETUP_FILE, encoding="ascii") as f:     # and so does the set-up window
        setup = f.read().splitlines()
    at = watchdog.index("#KIOSK-SETUP-CODE#")
    watchdog[at:at + 1] = setup
    with open(_KIOSK_MAINT_FILE, encoding="ascii") as f:     # and Maintenance Mode (Pause watchdog)
        maint = f.read().splitlines()
    at = watchdog.index("#KIOSK-MAINT-CODE#")
    watchdog[at:at + 1] = maint
    lines = [
        "@echo off",
        "setlocal EnableExtensions EnableDelayedExpansion",
        "REM ==========================================================================",
        "REM  LionByteGG Nova - Kiosk Lockdown + Watchdog",
        "REM  1) Blocks the Windows key   2) Kills Windows Explorer (taskbar/Start)",
        "REM  3) Opens the kiosk in Chrome --kiosk (true locked fullscreen)",
        "REM  4) Stays open as a WATCHDOG: re-kills Explorer, relaunches the browser",
        "REM     and keeps the Windows-key blocker alive for the whole session.",
        "REM  5) Turns this PC off at the time set in Nova (Settings - Arena - Kiosks).",
        "REM  6) Leaves only Cancel on the Ctrl+Alt+Del screen (no Task Manager, Lock, Sign out...).",
        "REM  Run the file you downloaded and click Yes: it puts itself in the Startup folder (shell:startup)",
        "REM  and restarts the PC. From then on the kiosk starts every time the PC turns on.",
        "REM  To get the desktop: Pause watchdog in the kiosk's Admin Panel (Maintenance Mode).",
        "REM  Maintenance Mode also has Uninstall kiosk, which turns this back into a normal PC.",
        "REM ==========================================================================",
        "",
        'set "KIOSK_INSTALL="',
        *setup_lines,
        "",
        "REM ---- Just downloaded, so not in the Startup folder yet? Then ask first, and set this PC up. ----",
        'set "KIOSK_SETUP="',
        'set "KIOSK_SIZE=/max"',
        'set "KIOSK_HERE=%~dp0"',
        'if defined KIOSK_INSTALL if /i "!KIOSK_HERE:\\Startup\\=!"=="!KIOSK_HERE!" set "KIOSK_SETUP=1"',
        'if defined KIOSK_SETUP set "KIOSK_SIZE=/min"',
        "",
        "REM ---- Open in a window of our own that can go full screen (Windows Terminal can't be told to) ----",
        "if defined KIOSK_WINDOW goto in_window",
        'set "KIOSK_WINDOW=1"',
        'start "" %KIOSK_SIZE% "%SystemRoot%\\System32\\conhost.exe" "%ComSpec%" /c call "%~f0" %* && exit /b 0',
        ":in_window",
        "if defined KIOSK_SETUP goto after_folders",
        "",
        "REM ---- Chrome's folder lives in AppData. It used to be made next to this file, and Windows opens",
        "REM      everything in the Startup folder, so File Explorer popped up every time the PC started. ----",
        'if not exist "%LOCALAPPDATA%\\LionByteGG\\" mkdir "%LOCALAPPDATA%\\LionByteGG" >nul 2>&1',
        'if exist "%~dp0.kiosk-profile\\" if not exist "%PROFILE%\\" move "%~dp0.kiosk-profile" "%PROFILE%" >nul 2>&1',
        'if exist "%~dp0.kiosk-profile\\" if exist "%PROFILE%\\Local State" rd /s /q "%~dp0.kiosk-profile" >nul 2>&1',
        'if exist "%~dp0.kiosk-profile-power-*.json" del /q "%~dp0.kiosk-profile-power-*.json" >nul 2>&1',
        ":after_folders",
        "",
        'set "KIOSK_SELF=%~f0"',
        'set "KIOSK_RESTARTED="',
        f'set "WINKEY_PS={winkey_b64}"',
        'title LIONBYTEGG KIOSK - WATCHDOG - %KIOSK_LABEL%',
        "mode con: cols=100 lines=32 >nul 2>&1",
        "color 07",
        "cls",
        "",
        "REM ---- Find Chrome (preferred); fall back to Edge ----",
        'set "BROWSER="',
        "for %%P in (",
        '  "%ProgramFiles%\\Google\\Chrome\\Application\\chrome.exe"',
        '  "%ProgramFiles(x86)%\\Google\\Chrome\\Application\\chrome.exe"',
        '  "%LocalAppData%\\Google\\Chrome\\Application\\chrome.exe"',
        ') do if not defined BROWSER if exist %%~P set "BROWSER=%%~P"',
        "if not defined BROWSER (",
        "  for %%P in (",
        '    "%ProgramFiles(x86)%\\Microsoft\\Edge\\Application\\msedge.exe"',
        '    "%ProgramFiles%\\Microsoft\\Edge\\Application\\msedge.exe"',
        '  ) do if not defined BROWSER if exist %%~P set "BROWSER=%%~P"',
        ")",
        "if defined KIOSK_SETUP goto set_up",
        "if not defined BROWSER (",
        "  color 0C",
        "  echo.",
        "  echo     [ERROR] Google Chrome or Microsoft Edge was not found.",
        "  echo     Install Google Chrome on this PC, then run this file again.",
        "  echo.",
        "  pause",
        "  exit /b 1",
        ")",
        'set "BROWSER_EXE=chrome.exe"',
        'echo "%BROWSER%" | find /i "msedge.exe" >nul && set "BROWSER_EXE=msedge.exe"',
        "",
        "REM ---- Run the watchdog at the end of this file. It only comes back here if it stopped. ----",
        'set "WD_RUNS=0"',
        ":run_watchdog",
        "set /a WD_RUNS+=1",
        """powershell -NoProfile -ExecutionPolicy Bypass -Command "$m='#KIOSK'+'-WATCHDOG#'; $t=[IO.File]::ReadAllText($env:KIOSK_SELF); & ([scriptblock]::Create($t.Substring($t.IndexOf($m))))\"""",
        'set "KIOSK_RESTARTED=1"',
        "timeout /t 2 /nobreak >nul",
        "if %WD_RUNS% lss 4 goto run_watchdog",
        "",
        "REM ---- Backup: the plain watchdog, if the one above can't run on this PC (no shutdown timer) ----",
        "cls",
        "color 0E",
        "echo.",
        "echo     LIONBYTEGG KIOSK - backup watchdog - %KIOSK_LABEL%",
        "echo     The main watchdog could not start, so the shutdown timer is off.",
        "echo     DO NOT CLOSE THIS WINDOW.",
        "echo.",
        'reg add "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer" /v NoWinKeys /t REG_DWORD /d 1 /f >nul 2>&1',
        "REM This backup has no Maintenance Mode, so Ctrl+Alt+Del opens back up: staff can always get to Task Manager.",
        "for %%V in (DisableTaskMgr DisableLockWorkstation DisableChangePassword) do reg delete \"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\System\" /v %%V /f >nul 2>&1",
        "for %%V in (NoLogoff NoClose) do reg delete \"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer\" /v %%V /f >nul 2>&1",
        "call :start_winkey",
        "call :kill_explorer",
        'tasklist /FI "IMAGENAME eq %BROWSER_EXE%" 2>nul | find /i "%BROWSER_EXE%" >nul',
        "if errorlevel 1 call :launch_browser",
        'set "WD_TICK=0"',
        "",
        ":watchdog",
        "timeout /t 3 /nobreak >nul",
        "set /a WD_TICK+=1",
        'tasklist /FI "IMAGENAME eq explorer.exe" 2>nul | find /i "explorer.exe" >nul',
        "if not errorlevel 1 (",
        "  echo   [!time:~0,8!] WATCHDOG: Explorer came back - terminating it again",
        "  call :kill_explorer",
        ")",
        'tasklist /FI "IMAGENAME eq %BROWSER_EXE%" 2>nul | find /i "%BROWSER_EXE%" >nul',
        "if errorlevel 1 (",
        "  echo   [!time:~0,8!] WATCHDOG: Kiosk browser closed - relaunching",
        "  call :launch_browser",
        ")",
        "REM Every ~30s re-assert the key blocker (its mutex makes extra copies exit instantly).",
        "if !WD_TICK! geq 10 (",
        '  set "WD_TICK=0"',
        "  call :start_winkey",
        "  echo   [!time:~0,8!] WATCHDOG: All systems secure",
        ")",
        "goto watchdog",
        "",
        "REM ---------------------------------------------------------------- the set-up window (then we're done: it never locks this PC by itself)",
        ":set_up",
        'set "BROWSER_EXE=chrome.exe"',
        """powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command "$m='#KIOSK'+'-WATCHDOG#'; $t=[IO.File]::ReadAllText($env:KIOSK_SELF); & ([scriptblock]::Create($t.Substring($t.IndexOf($m))))\"""",
        "exit /b 0",
        "",
        "REM ---------------------------------------------------------------- subroutines",
        ":start_winkey",
        'start "" /min powershell -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -EncodedCommand %WINKEY_PS%',
        "exit /b 0",
        "",
        ":kill_explorer",
        'set "EXP_TRY=0"',
        ":kill_explorer_retry",
        "set /a EXP_TRY+=1",
        "taskkill /F /IM explorer.exe >nul 2>&1",
        "timeout /t 1 /nobreak >nul",
        'tasklist /FI "IMAGENAME eq explorer.exe" 2>nul | find /i "explorer.exe" >nul',
        "if not errorlevel 1 (",
        "  if !EXP_TRY! lss 5 goto kill_explorer_retry",
        "  echo        [WARN] Explorer is still running after 5 attempts - the watchdog will keep trying.",
        "  exit /b 0",
        ")",
        "echo        Windows Explorer terminated.",
        "exit /b 0",
        "",
        ":launch_browser",
        'start "" "%BROWSER%" ^',
        "  --kiosk ^",
        "  --start-fullscreen ^",
        '  --user-data-dir="%PROFILE%" ^',
        "  --no-first-run ^",
        "  --no-default-browser-check ^",
        "  --noerrdialogs ^",
        "  --disable-infobars ^",
        "  --disable-session-crashed-bubble ^",
        "  --disable-features=TranslateUI,Translate,AutofillServerCommunication ^",
        "  --disable-pinch ^",
        "  --overscroll-history-navigation=0 ^",
        "  --disable-dev-tools ^",
        "  --disable-extensions ^",
        "  --disable-plugins-discovery ^",
        "  --disable-background-networking ^",
        "  --disable-component-update ^",
        "  --disable-translate ^",
        "  --disable-save-password-bubble ^",
        "  --disable-notifications ^",
        "  --disable-popup-blocking ^",
        "  --no-context-menu ^",
        "  --autoplay-policy=no-user-gesture-required ^",
        "  --check-for-update-interval=31536000 ^",
        "  --password-store=basic ^",
        '  "%KIOSK_URL%"',
        "exit /b 0",
        "",
        "REM ---------------------------------------------------------------- the watchdog (PowerShell)",
        *watchdog,
        "",
    ]
    return "\r\n".join(lines)


def _arena_bat_safe(text):
    """Strip characters that break a cmd.exe `set`/`echo` with delayed expansion on."""
    return "".join(c for c in str(text or "") if c not in '^&%!<>|"')


@app.route('/arena/kiosk/<kid>/launcher.bat')
def arena_kiosk_launcher(kid):
    """Generate this kiosk's ready-to-run lockdown + watchdog launcher, with this
    server's address and the kiosk's launch key baked in. Fully self-contained:
    the Windows-key blocker is embedded, so no other files are needed."""
    cfg = load_arena_config()
    kid = _arena_normalize_kid(kid)
    if kid not in cfg.get("kiosks", {}):
        return ("Kiosk not found", 404)
    kcfg = _arena_kiosk_cfg(cfg, kid)
    if kcfg.get("admin_only") and not _is_full_access_user():
        return redirect(url_for('login', next=request.path))
    # The host the client used to reach us is exactly the address that machine can
    # reach the server at — bake it straight into the launcher.
    server = request.host  # e.g. "192.168.1.50:5000"
    kid_path = kid.replace("kiosk-", "") if kid.startswith("kiosk-") else kid
    label = _arena_bat_safe(kcfg.get("label") or kid) or kid
    launch_key = _arena_kiosk_launch_key(cfg, kid)
    kiosk_url = _arena_bat_safe(f"http://{server}/arena/kiosk/{kid_path}?k={launch_key}")
    bat = _arena_kiosk_launcher_bat([
        f'set "KIOSK_URL={kiosk_url}"',
        f'set "KIOSK_DISPLAY={_arena_bat_safe(f"http://{server}/arena/kiosk/{kid_path}")}"',
        f'set "KIOSK_LABEL={label}"',
        f'set "PROFILE=%LOCALAPPDATA%\\LionByteGG\\kiosk-{_arena_bat_safe(kid_path)}"',
        'set "KIOSK_INSTALL=1"',
    ])
    safe_name = "".join(c for c in str(kcfg.get("label") or kid) if c.isalnum() or c in " -_").strip().replace(" ", "-")
    resp = Response(bat, mimetype="application/bat")
    resp.headers["Content-Disposition"] = f'attachment; filename="Launch-{safe_name or kid}.bat"'
    return resp
