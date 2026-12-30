@echo off
setlocal EnableExtensions EnableDelayedExpansion
REM ==========================================================================
REM  LionByteGG Nova - Kiosk Lockdown + Watchdog
REM  1) Blocks the Windows key   2) Kills Windows Explorer (taskbar/Start)
REM  3) Opens the kiosk in Chrome --kiosk (true locked fullscreen)
REM  4) Stays open as a WATCHDOG: re-kills Explorer, relaunches the browser
REM     and keeps the Windows-key blocker alive for the whole session.
REM  5) Turns this PC off at the time set in Nova (Settings - Arena - Kiosks).
REM  Run the file you downloaded and click Yes: it puts itself in the Startup folder (shell:startup)
REM  and restarts the PC. From then on the kiosk starts every time the PC turns on.
REM  Reboot the PC to get the normal desktop back.
REM ==========================================================================

set "KIOSK_INSTALL="
if "%KIOSK_SERVER%"=="" set "KIOSK_SERVER=127.0.0.1:5000"
set "KIOSK_PATH=%~1"
if "%KIOSK_PATH%"=="" set "KIOSK_PATH=1"
set "KIOSK_LABEL=Kiosk %KIOSK_PATH%"
if /i "%KIOSK_PATH%"=="demo" set "KIOSK_LABEL=Demo Kiosk"
set "KIOSK_KEY="
for /f "usebackq delims=" %%K in (`powershell -NoProfile -Command "(Get-Content -Raw '%~dp0data\arena_kiosk_config.json' | ConvertFrom-Json).kiosks.'kiosk-%KIOSK_PATH%'.launch_key"`) do set "KIOSK_KEY=%%K"
set "KIOSK_URL=http://%KIOSK_SERVER%/arena/kiosk/%KIOSK_PATH%?k=%KIOSK_KEY%"
set "KIOSK_DISPLAY=http://%KIOSK_SERVER%/arena/kiosk/%KIOSK_PATH%"
set "PROFILE=%LOCALAPPDATA%\LionByteGG\kiosk-%KIOSK_PATH%"

REM ---- Just downloaded, so not in the Startup folder yet? Then ask first, and set this PC up. ----
set "KIOSK_SETUP="
set "KIOSK_SIZE=/max"
set "KIOSK_HERE=%~dp0"
if defined KIOSK_INSTALL if /i "!KIOSK_HERE:\Startup\=!"=="!KIOSK_HERE!" set "KIOSK_SETUP=1"
if defined KIOSK_SETUP set "KIOSK_SIZE=/min"

REM ---- Open in a window of our own that can go full screen (Windows Terminal can't be told to) ----
if defined KIOSK_WINDOW goto in_window
set "KIOSK_WINDOW=1"
start "" %KIOSK_SIZE% "%SystemRoot%\System32\conhost.exe" "%ComSpec%" /c call "%~f0" %* && exit /b 0
:in_window
if defined KIOSK_SETUP goto after_folders

REM ---- Chrome's folder lives in AppData. It used to be made next to this file, and Windows opens
REM      everything in the Startup folder, so File Explorer popped up every time the PC started. ----
if not exist "%LOCALAPPDATA%\LionByteGG\" mkdir "%LOCALAPPDATA%\LionByteGG" >nul 2>&1
if exist "%~dp0.kiosk-profile\" if not exist "%PROFILE%\" move "%~dp0.kiosk-profile" "%PROFILE%" >nul 2>&1
if exist "%~dp0.kiosk-profile\" if exist "%PROFILE%\Local State" rd /s /q "%~dp0.kiosk-profile" >nul 2>&1
if exist "%~dp0.kiosk-profile-power-*.json" del /q "%~dp0.kiosk-profile-power-*.json" >nul 2>&1
:after_folders

set "KIOSK_SELF=%~f0"
set "KIOSK_RESTARTED="
set "WINKEY_PS=JABtAD0ATgBlAHcALQBPAGIAagBlAGMAdAAgAFMAeQBzAHQAZQBtAC4AVABoAHIAZQBhAGQAaQBuAGcALgBNAHUAdABlAHgAKAAkAGYAYQBsAHMAZQAsACcATABvAGMAYQBsAFwATABpAG8AbgBCAHkAdABlAEcARwBLAGkAbwBzAGsAVwBpAG4ASwBlAHkAJwApAAoAaQBmACgALQBuAG8AdAAgACQAbQAuAFcAYQBpAHQATwBuAGUAKAAwACkAKQB7AGUAeABpAHQAfQAKAEEAZABkAC0AVAB5AHAAZQAgAC0AVAB5AHAAZQBEAGUAZgBpAG4AaQB0AGkAbwBuACAAQAAnAAoAdQBzAGkAbgBnACAAUwB5AHMAdABlAG0AOwB1AHMAaQBuAGcAIABTAHkAcwB0AGUAbQAuAFIAdQBuAHQAaQBtAGUALgBJAG4AdABlAHIAbwBwAFMAZQByAHYAaQBjAGUAcwA7AAoAcAB1AGIAbABpAGMAIABzAHQAYQB0AGkAYwAgAGMAbABhAHMAcwAgAEwAYgBnAEsAZQB5AEIAbABvAGMAawB7AAoAIABwAHUAYgBsAGkAYwAgAGQAZQBsAGUAZwBhAHQAZQAgAEkAbgB0AFAAdAByACAAUAAoAGkAbgB0ACAAbgAsAEkAbgB0AFAAdAByACAAdwAsAEkAbgB0AFAAdAByACAAbAApADsACgAgAHMAdABhAHQAaQBjACAAUAAgAHAAPQBIADsAcwB0AGEAdABpAGMAIABJAG4AdABQAHQAcgAgAGgAPQBJAG4AdABQAHQAcgAuAFoAZQByAG8AOwAKACAAWwBEAGwAbABJAG0AcABvAHIAdAAoACIAdQBzAGUAcgAzADIALgBkAGwAbAAiACkAXQBzAHQAYQB0AGkAYwAgAGUAeAB0AGUAcgBuACAASQBuAHQAUAB0AHIAIABTAGUAdABXAGkAbgBkAG8AdwBzAEgAbwBvAGsARQB4ACgAaQBuAHQAIABpACwAUAAgAGYALABJAG4AdABQAHQAcgAgAG0ALAB1AGkAbgB0ACAAdAApADsACgAgAFsARABsAGwASQBtAHAAbwByAHQAKAAiAHUAcwBlAHIAMwAyAC4AZABsAGwAIgApAF0AcwB0AGEAdABpAGMAIABlAHgAdABlAHIAbgAgAEkAbgB0AFAAdAByACAAQwBhAGwAbABOAGUAeAB0AEgAbwBvAGsARQB4ACgASQBuAHQAUAB0AHIAIABrACwAaQBuAHQAIABuACwASQBuAHQAUAB0AHIAIAB3ACwASQBuAHQAUAB0AHIAIABsACkAOwAKACAAWwBEAGwAbABJAG0AcABvAHIAdAAoACIAawBlAHIAbgBlAGwAMwAyAC4AZABsAGwAIgApAF0AcwB0AGEAdABpAGMAIABlAHgAdABlAHIAbgAgAEkAbgB0AFAAdAByACAARwBlAHQATQBvAGQAdQBsAGUASABhAG4AZABsAGUAKABzAHQAcgBpAG4AZwAgAG4AKQA7AAoAIABwAHUAYgBsAGkAYwAgAHMAdABhAHQAaQBjACAAdgBvAGkAZAAgAFMAdABhAHIAdAAoACkAewBoAD0AUwBlAHQAVwBpAG4AZABvAHcAcwBIAG8AbwBrAEUAeAAoADEAMwAsAHAALABHAGUAdABNAG8AZAB1AGwAZQBIAGEAbgBkAGwAZQAoAG4AdQBsAGwAKQAsADAAKQA7AH0ACgAgAHMAdABhAHQAaQBjACAASQBuAHQAUAB0AHIAIABIACgAaQBuAHQAIABuACwASQBuAHQAUAB0AHIAIAB3ACwASQBuAHQAUAB0AHIAIABsACkAewBpAGYAKABuAD4APQAwACkAewBpAG4AdAAgAHYAPQBNAGEAcgBzAGgAYQBsAC4AUgBlAGEAZABJAG4AdAAzADIAKABsACkAOwBpAGYAKAB2AD0APQAwAHgANQBCAHwAfAB2AD0APQAwAHgANQBDACkAcgBlAHQAdQByAG4AIAAoAEkAbgB0AFAAdAByACkAMQA7AH0AcgBlAHQAdQByAG4AIABDAGEAbABsAE4AZQB4AHQASABvAG8AawBFAHgAKABoACwAbgAsAHcALABsACkAOwB9AAoAfQAKACcAQAAKAEEAZABkAC0AVAB5AHAAZQAgAC0AQQBzAHMAZQBtAGIAbAB5AE4AYQBtAGUAIABTAHkAcwB0AGUAbQAuAFcAaQBuAGQAbwB3AHMALgBGAG8AcgBtAHMACgBbAEwAYgBnAEsAZQB5AEIAbABvAGMAawBdADoAOgBTAHQAYQByAHQAKAApAAoAWwBTAHkAcwB0AGUAbQAuAFcAaQBuAGQAbwB3AHMALgBGAG8AcgBtAHMALgBBAHAAcABsAGkAYwBhAHQAaQBvAG4AXQA6ADoAUgB1AG4AKAApAA=="
title LIONBYTEGG KIOSK - WATCHDOG - %KIOSK_LABEL%
mode con: cols=100 lines=32 >nul 2>&1
color 07
cls

REM ---- Find Chrome (preferred); fall back to Edge ----
set "BROWSER="
for %%P in (
  "%ProgramFiles%\Google\Chrome\Application\chrome.exe"
  "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
  "%LocalAppData%\Google\Chrome\Application\chrome.exe"
) do if not defined BROWSER if exist %%~P set "BROWSER=%%~P"
if not defined BROWSER (
  for %%P in (
    "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
    "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
  ) do if not defined BROWSER if exist %%~P set "BROWSER=%%~P"
)
if defined KIOSK_SETUP goto set_up
if not defined BROWSER (
  color 0C
  echo.
  echo     [ERROR] Google Chrome or Microsoft Edge was not found.
  echo     Install Google Chrome on this PC, then run this file again.
  echo.
  pause
  exit /b 1
)
set "BROWSER_EXE=chrome.exe"
echo "%BROWSER%" | find /i "msedge.exe" >nul && set "BROWSER_EXE=msedge.exe"

REM ---- Run the watchdog at the end of this file. It only comes back here if it stopped. ----
set "WD_RUNS=0"
:run_watchdog
set /a WD_RUNS+=1
powershell -NoProfile -ExecutionPolicy Bypass -Command "$m='#KIOSK'+'-WATCHDOG#'; $t=[IO.File]::ReadAllText($env:KIOSK_SELF); & ([scriptblock]::Create($t.Substring($t.IndexOf($m))))"
set "KIOSK_RESTARTED=1"
timeout /t 2 /nobreak >nul
if %WD_RUNS% lss 4 goto run_watchdog

REM ---- Backup: the plain watchdog, if the one above can't run on this PC (no shutdown timer) ----
cls
color 0E
echo.
echo     LIONBYTEGG KIOSK - backup watchdog - %KIOSK_LABEL%
echo     The main watchdog could not start, so the shutdown timer is off.
echo     DO NOT CLOSE THIS WINDOW.
echo.
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v NoWinKeys /t REG_DWORD /d 1 /f >nul 2>&1
call :start_winkey
call :kill_explorer
tasklist /FI "IMAGENAME eq %BROWSER_EXE%" 2>nul | find /i "%BROWSER_EXE%" >nul
if errorlevel 1 call :launch_browser
set "WD_TICK=0"

:watchdog
timeout /t 3 /nobreak >nul
set /a WD_TICK+=1
tasklist /FI "IMAGENAME eq explorer.exe" 2>nul | find /i "explorer.exe" >nul
if not errorlevel 1 (
  echo   [!time:~0,8!] WATCHDOG: Explorer came back - terminating it again
  call :kill_explorer
)
tasklist /FI "IMAGENAME eq %BROWSER_EXE%" 2>nul | find /i "%BROWSER_EXE%" >nul
if errorlevel 1 (
  echo   [!time:~0,8!] WATCHDOG: Kiosk browser closed - relaunching
  call :launch_browser
)
REM Every ~30s re-assert the key blocker (its mutex makes extra copies exit instantly).
if !WD_TICK! geq 10 (
  set "WD_TICK=0"
  call :start_winkey
  echo   [!time:~0,8!] WATCHDOG: All systems secure
)
goto watchdog

REM ---------------------------------------------------------------- the set-up window (then we're done: it never locks this PC by itself)
:set_up
set "BROWSER_EXE=chrome.exe"
powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command "$m='#KIOSK'+'-WATCHDOG#'; $t=[IO.File]::ReadAllText($env:KIOSK_SELF); & ([scriptblock]::Create($t.Substring($t.IndexOf($m))))"
exit /b 0

REM ---------------------------------------------------------------- subroutines
:start_winkey
start "" /min powershell -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -EncodedCommand %WINKEY_PS%
exit /b 0

:kill_explorer
set "EXP_TRY=0"
:kill_explorer_retry
set /a EXP_TRY+=1
taskkill /F /IM explorer.exe >nul 2>&1
timeout /t 1 /nobreak >nul
tasklist /FI "IMAGENAME eq explorer.exe" 2>nul | find /i "explorer.exe" >nul
if not errorlevel 1 (
  if !EXP_TRY! lss 5 goto kill_explorer_retry
  echo        [WARN] Explorer is still running after 5 attempts - the watchdog will keep trying.
  exit /b 0
)
echo        Windows Explorer terminated.
exit /b 0

:launch_browser
start "" "%BROWSER%" ^
  --kiosk ^
  --start-fullscreen ^
  --user-data-dir="%PROFILE%" ^
  --no-first-run ^
  --no-default-browser-check ^
  --noerrdialogs ^
  --disable-infobars ^
  --disable-session-crashed-bubble ^
  --disable-features=TranslateUI,Translate,AutofillServerCommunication ^
  --disable-pinch ^
  --overscroll-history-navigation=0 ^
  --disable-dev-tools ^
  --disable-extensions ^
  --disable-plugins-discovery ^
  --disable-background-networking ^
  --disable-component-update ^
  --disable-translate ^
  --disable-save-password-bubble ^
  --disable-notifications ^
  --disable-popup-blocking ^
  --no-context-menu ^
  --autoplay-policy=no-user-gesture-required ^
  --check-for-update-interval=31536000 ^
  --password-store=basic ^
  "%KIOSK_URL%"
exit /b 0

REM ---------------------------------------------------------------- the watchdog (PowerShell)
#KIOSK-WATCHDOG#
# LionByteGG Nova - kiosk watchdog. Nova adds this file to the end of every kiosk launcher (.bat).
#  - keeps the kiosk locked: no Windows key, no desktop, kiosk screen always open
#  - turns the PC off at the time set in Nova (Settings > Arena > Kiosks), even if Nova is down
#  - restarts or turns off the PC when staff press the buttons in Nova's Settings
#  - tells Nova which USB keyboards it can see (the card scanner is one), and resets the scanner when staff ask
#  - shows the start-up screen (kiosk_show.cs, also added by Nova) the first time it runs
#  - or, in a launcher someone just downloaded, asks before turning the PC into a kiosk (kiosk_setup.ps1)
# Keep it plain ASCII (symbols come from character codes), and never start a line with a colon.
$ErrorActionPreference = 'Continue'
$E = [string][char]27

$K = @{
  Label = $env:KIOSK_LABEL; Url = $env:KIOSK_URL; Show = $env:KIOSK_DISPLAY; Profile = $env:PROFILE
  Browser = $env:BROWSER; Exe = ([string]$env:BROWSER_EXE -replace '\.exe$', ''); Pc = $env:COMPUTERNAME
  Key = ''; Base = ''; Id = ''; PlanFile = ''; DoneFile = ''
}
if ($K.Url -match '[?&]k=([^&]+)') { $K.Key = $Matches[1] }
if ($K.Show -match '^(https?://[^/]+)/arena/kiosk/([^/?]+)') { $K.Base = $Matches[1]; $K.Id = $Matches[2] }
$K.PlanFile = '{0}-power-{1}.json' -f $K.Profile, $K.Id      # our own copy of the shutdown times
$K.DoneFile = '{0}-order-{1}.txt' -f $K.Profile, $K.Id     # the last Restart / Shut down from Nova, so it's never done twice

# Everything the watchdog knows. "Server" = this PC is Nova itself, so it must never be turned off.
$S = @{
  Started = Get-Date; Nova = $null; Server = ($K.Base -match '^https?://(127\.|localhost|\[)'); Screen = $false
  On = $false; Week = @(-1, -1, -1, -1, -1, -1, -1); Skip = ''; Warn = 60; Offset = [TimeSpan]::Zero
  Order = $null; LastOrder = ''; Busy = $false; Armed = $null; Ends = $null; EndsFor = $null; Sent = ''
  NextPoll = [DateTime]::MinValue; NextLook = [DateTime]::MinValue; NextKeys = [DateTime]::MinValue
  Log = New-Object System.Collections.ArrayList; Tick = 0; Boot = @(); BootAt = 0
}

# The card scanner. To Windows it is just a USB keyboard ("HID Keyboard Device", no driver), so every
# 20 seconds we list the USB keyboards (vendor:product id and the name the device gives itself) and
# send that to Nova, which works out which one is the scanner. Reset scanner runs a Windows task that
# was made when this kiosk was set up (kiosk_setup.ps1): only Windows itself (SYSTEM) may restart a device.
$SC = @{
  Task = 'LionByteGG Scanner Reset'; Ask = (Join-Path $env:ProgramData 'LionByteGG\scanner-ask.txt')
  Result = (Join-Path $env:ProgramFiles 'LionByteGG\scanner-result.txt')
  Names = @{}; List = ''; Bad = $false; Next = [DateTime]::MinValue; HasTask = $null; NextTask = [DateTime]::MinValue
  Run = $null; Said = ''; Done = ''; State = ''; Name = ''
}

function Add-Log([string]$text) {
  [void]$S.Log.Insert(0, @{ At = (Get-Date); Text = $text })
  while ($S.Log.Count -gt 20) { $S.Log.RemoveAt(20) }
}

# ------------------------------------------------------------------ the lock-down
function Start-KeyBlock {
  if ($env:WINKEY_PS) {
    try { Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', $env:WINKEY_PS } catch { }
  }
}
function Set-KeyPolicy { & reg.exe add 'HKCU\Software\Microsoft\Windows\CurrentVersion\Policies\Explorer' /v NoWinKeys /t REG_DWORD /d 1 /f 2>&1 | Out-Null }
function Test-Desktop { [bool](Get-Process -Name explorer -ErrorAction SilentlyContinue) }
function Test-Screen { [bool](Get-Process -Name $K.Exe -ErrorAction SilentlyContinue) }
function Stop-Desktop {
  for ($i = 0; $i -lt 5; $i++) {
    & taskkill.exe /F /IM explorer.exe 2>&1 | Out-Null
    Start-Sleep -Seconds 1
    if (-not (Test-Desktop)) { return }
  }
}
function Start-Screen {
  $flags = '--kiosk --start-fullscreen --no-first-run --no-default-browser-check --noerrdialogs --disable-infobars ' +
    '--disable-session-crashed-bubble --disable-features=TranslateUI,Translate,AutofillServerCommunication --disable-pinch ' +
    '--overscroll-history-navigation=0 --disable-dev-tools --disable-extensions --disable-plugins-discovery ' +
    '--disable-background-networking --disable-component-update --disable-translate --disable-save-password-bubble ' +
    '--disable-notifications --disable-popup-blocking --no-context-menu --autoplay-policy=no-user-gesture-required ' +
    '--check-for-update-interval=31536000 --password-store=basic'
  Start-Process -FilePath $K.Browser -ArgumentList ('--user-data-dir="{0}" {1} "{2}"' -f $K.Profile, $flags, $K.Url)
}
function Watch-Kiosk {
  if (Test-Desktop) { Stop-Desktop; Add-Log 'Windows desktop came back, hid it again' }
  $S.Screen = Test-Screen
  if (-not $S.Screen) { Start-Screen; $S.Screen = $true; Add-Log 'Kiosk screen closed, opened it again' }
}
function Stop-ThisPC([string]$how = '/s') {
  & "$env:SystemRoot\System32\shutdown.exe" $how /f /t 0 /d p:0:0 2>&1 | Out-Null
  return $LASTEXITCODE
}

# ------------------------------------------------------------------ the shutdown timer
function Get-Reply([string]$state, [double]$left) {
  $u = '{0}/api/arena/kiosk/{1}/launcher?v=4&pc={2}&state={3}&left={4}' -f $K.Base, $K.Id, [Uri]::EscapeDataString([string]$K.Pc), $state, [int][Math]::Ceiling($left)
  if ($state -ne 'setup') {
    $u += '&kb={0}&kbx={1}&rs={2}&sc={3}' -f [Uri]::EscapeDataString($SC.List), $(if ($SC.Bad) { 1 } else { 0 }), $(if ($null -eq $SC.HasTask) { '' } elseif ($SC.HasTask) { 1 } else { 0 }), [Uri]::EscapeDataString($SC.Said)
  }
  $resp = $null
  try {
    $r = [Net.HttpWebRequest][Net.WebRequest]::Create($u)
    $r.Timeout = 4000; $r.ReadWriteTimeout = 4000; $r.Proxy = $null; $r.UserAgent = 'LionByteGG-Kiosk'
    $r.Headers.Add('X-Kiosk-Key', $K.Key)
    $resp = $r.GetResponse()
    $read = New-Object IO.StreamReader($resp.GetResponseStream())
    return ($read.ReadToEnd() | ConvertFrom-Json)
  } catch { return $null } finally { if ($resp) { $resp.Close() } }
}
function Save-Plan {
  try { [IO.File]::WriteAllText($K.PlanFile, (@{ on = $S.On; week = $S.Week; skip = $S.Skip } | ConvertTo-Json -Compress)) } catch { }
}
function Read-Plan {
  try { $S.LastOrder = [IO.File]::ReadAllText($K.DoneFile).Trim() } catch { }
  try {
    $p = [IO.File]::ReadAllText($K.PlanFile) | ConvertFrom-Json
    if (@($p.week).Count -eq 7) { $S.On = [bool]$p.on; $S.Week = @($p.week); $S.Skip = [string]$p.skip }
  } catch { }
}
function Sync-Nova([string]$state, [double]$left) {
  $S.Sent = $state
  $d = Get-Reply $state $left
  $up = [bool]($d -and $d.success)
  if ($S.Nova -ne $up) {
    if ($up -and $S.Nova -eq $false) { Add-Log 'Nova is back' }
    elseif (-not $up -and $S.Nova) { Add-Log 'Lost Nova, using the saved shutdown time' }
    $S.Nova = $up
  }
  if (-not $up) { $S.Busy = $false; return }
  if ($d.server) { $S.Server = $true }
  if ($d.label) { $K.Label = [string]$d.label }
  $S.Busy = [bool]$d.busy
  if ($d.warn) { $S.Warn = [int]$d.warn }
  try { $S.Offset = [DateTime]::ParseExact([string]$d.now, 's', [Globalization.CultureInfo]::InvariantCulture) - (Get-Date) } catch { }
  $was = '{0}|{1}|{2}' -f $S.On, ($S.Week -join ','), $S.Skip
  $S.On = [bool]$d.on; $S.Week = @($d.week); $S.Skip = [string]$d.skip
  if ($was -ne ('{0}|{1}|{2}' -f $S.On, ($S.Week -join ','), $S.Skip)) { Save-Plan }
  Read-Order $d.order
  Read-Scanner $d.scanner $d.reset
}
# Staff pressed Restart or Shut down in Nova's Settings (or called it off).
function Read-Order($ask) {
  if ($S.Server -or -not $ask -or -not $ask.id -or $ask.do -notin 'restart', 'shutdown') {
    if ($S.Order) { $S.Order = $null; Add-Log 'Staff called it off' }
    return
  }
  if ($ask.id -eq $S.LastOrder -or ($S.Order -and $S.Order.Id -eq $ask.id)) { return }
  $wait = [int]$ask.wait; if ($wait -lt 3 -or $wait -gt 60) { $wait = 15 }
  $S.Order = @{ Id = [string]$ask.id; Do = [string]$ask.do; Ends = (Get-Date).AddSeconds($wait) }
  Add-Log $(if ($ask.do -eq 'restart') { 'Staff asked for a restart' } else { 'Staff asked this PC to shut down' })
}
# ------------------------------------------------------------------ the card scanner
function Get-Keyboards {
  $out = @{}
  foreach ($d in @(Get-CimInstance -ClassName Win32_PnPEntity -Filter "PNPClass='Keyboard'" -ErrorAction Stop)) {
    if ($d.Present -eq $false -or $d.ConfigManagerErrorCode -eq 45) { continue }       # remembered, but not plugged in
    if ([string]$d.DeviceID -notmatch '^HID\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})') { continue }  # USB keyboards only
    $id = '{0}:{1}' -f $Matches[1].ToUpper(), $Matches[2].ToUpper()
    if (-not $out.ContainsKey($id) -or -not $out[$id]) { $out[$id] = Get-KeyboardName ([string]$d.DeviceID) }
  }
  return $out
}
# The name the device gives itself (e.g. "Barcode Scanner"), from it or the USB device above it. Looked up once.
function Get-KeyboardName([string]$iid) {
  if ($SC.Names.ContainsKey($iid)) { return $SC.Names[$iid] }
  $name = ''; $at = $iid
  try {
    for ($i = 0; $i -lt 3 -and -not $name -and $at; $i++) {
      $p = @(Get-PnpDeviceProperty -InstanceId $at -KeyName 'DEVPKEY_Device_BusReportedDeviceDesc', 'DEVPKEY_Device_Parent' -ErrorAction Stop)
      $name = [string](($p | Where-Object { $_.KeyName -eq 'DEVPKEY_Device_BusReportedDeviceDesc' }).Data)
      $at = [string](($p | Where-Object { $_.KeyName -eq 'DEVPKEY_Device_Parent' }).Data)
      if ($at -notmatch '^USB\\') { $at = '' }
    }
  } catch { }
  $name = (($name -replace '[^A-Za-z0-9 ._()+-]', ' ') -replace '\s+', ' ').Trim()
  if ($name.Length -gt 40) { $name = $name.Substring(0, 40) }
  $SC.Names[$iid] = $name
  return $name
}
function Update-Keyboards {
  $SC.Next = (Get-Date).AddSeconds(20)
  try { $seen = Get-Keyboards; $SC.Bad = $false } catch { $SC.Bad = $true; return }
  $SC.List = (@($seen.Keys | Sort-Object | Select-Object -First 10 | ForEach-Object { '{0}~{1}' -f $_, $seen[$_] }) -join '|')
}
function Test-ResetTask {
  $SC.NextTask = (Get-Date).AddMinutes(5)
  & schtasks.exe /query /tn $SC.Task 2>&1 | Out-Null
  $SC.HasTask = ($LASTEXITCODE -eq 0)
  return $SC.HasTask
}
function Read-Scanner($info, $ask) {
  if ($info) { $SC.State = [string]$info.state }
  if ($S.Server -or -not $ask -or -not $ask.id) { return }
  if ($ask.id -eq $SC.Done -or ($SC.Run -and $SC.Run.Id -eq $ask.id)) { return }
  Start-ScannerReset ([string]$ask.id) ([string]$ask.target)
}
# Staff pressed Reset scanner: hand the scanner's id to the task, start it, and wait for its answer.
function Start-ScannerReset([string]$id, [string]$target) {
  $SC.Done = $id; $S.NextPoll = Get-Date
  Add-Log 'Staff asked to reset the card scanner'
  if ($target -notmatch '^([0-9A-F]{4}:[0-9A-F]{4}|ALL)$') { $target = 'ALL' }
  if (-not (Test-ResetTask)) { $SC.Said = "$id.none"; Add-Log 'Scanner reset is not set up on this PC'; return }
  $before = $null
  try { if ([IO.File]::Exists($SC.Result)) { $before = [IO.File]::GetLastWriteTimeUtc($SC.Result) } } catch { }
  try { [void][IO.Directory]::CreateDirectory((Split-Path $SC.Ask)); [IO.File]::WriteAllText($SC.Ask, $target) } catch { }
  & schtasks.exe /run /tn $SC.Task 2>&1 | Out-Null
  if ($LASTEXITCODE -ne 0) { $SC.Said = "$id.deny"; Add-Log 'Windows would not start the scanner reset'; return }
  $SC.Run = @{ Id = $id; Until = (Get-Date).AddSeconds(40); Before = $before }
  $SC.Said = "$id.run"
}
function Step-ScannerReset {
  $r = $SC.Run; $stamp = $null
  try { if ([IO.File]::Exists($SC.Result)) { $stamp = [IO.File]::GetLastWriteTimeUtc($SC.Result) } } catch { }
  if ($stamp -and $stamp -ne $r.Before) {
    $txt = ''; try { $txt = [IO.File]::ReadAllText($SC.Result).Trim() } catch { }
    Complete-ScannerReset $(if ($txt -match '^ok') { 'ok' } elseif ($txt -match '^missing') { 'missing' } else { 'fail' })
  }
  elseif ((Get-Date) -gt $r.Until) { Complete-ScannerReset 'fail' }
}
function Complete-ScannerReset([string]$how) {
  $SC.Said = '{0}.{1}' -f $SC.Run.Id, $how; $SC.Run = $null
  $S.NextPoll = Get-Date; $SC.Next = (Get-Date).AddSeconds(3)       # tell Nova, and look at the keyboards again soon
  Add-Log $(if ($how -eq 'ok') { 'Card scanner reset' } elseif ($how -eq 'missing') { 'Scanner reset: no scanner plugged in' } else { 'Scanner reset did not work' })
}

# The next shutdown after $now, or the one happening right now. A shutdown missed by 30 minutes
# (the PC was asleep) is left for the next day.
function Get-NextOff([DateTime]$now) {
  if ($S.Server -or -not $S.On) { return $null }
  foreach ($d in -1..7) {
    $day = $now.Date.AddDays($d)
    $mins = [int]$S.Week[[int]$day.DayOfWeek]
    if ($mins -ge 0) { $t = $day.AddMinutes($mins); if (($t - $now).TotalMinutes -gt -30) { return $t } }
  }
  return $null
}
# Decide what to do right now: idle, skip (staff kept it on tonight), hold (a student is checking
# in), count (last minute) or off. A time that had already passed when we first heard about it
# (PC turned back on at night, or the setting changed to an earlier time) never turns the PC off.
function Step-Power([DateTime]$now) {
  $t = Get-NextOff $now
  $out = @{ State = 'idle'; Left = 0.0; At = $t }
  if ($null -eq $t) { $S.Armed = $null; $S.Ends = $null; return $out }
  if ($now -lt $t) { $S.Armed = $t }
  if ($S.Skip -eq $t.ToString('yyyy-MM-dd')) { $S.Ends = $null; $out.State = 'skip'; return $out }
  $secs = ($t - $now).TotalSeconds
  if ($S.Armed -ne $t -or $secs -gt $S.Warn) { $S.Ends = $null; return $out }
  if ($S.Busy -and $secs -gt -600) { $S.Ends = $null; $out.State = 'hold'; return $out }
  if ($null -eq $S.Ends -or $S.EndsFor -ne $t) {
    $S.EndsFor = $t; $S.Ends = $now.AddSeconds($S.Warn)
    if ($S.Ends -lt $t) { $S.Ends = $t }
  }
  $out.Left = [Math]::Max(0.0, ($S.Ends - $now).TotalSeconds)
  $out.State = $(if ($out.Left -le 0) { 'off' } else { 'count' })
  return $out
}

# ------------------------------------------------------------------ the window
$Pal = @{ Gold = '207;185;145'; Bright = '240;222;178'; Text = '236;232;222'; Dim = '126;135;166'; Line = '58;70;110'; Green = '52;211;153'; Red = '232;119;107'; Amber = '251;191;36'; Deep = '30;38;64' }
$Box = @{ H = [string][char]0x2500; V = [string][char]0x2502; TL = [string][char]0x250C; TR = [string][char]0x2510; BL = [string][char]0x2514; BR = [string][char]0x2518; L = [string][char]0x251C; R = [string][char]0x2524 }
$Full = [string][char]0x2588; $Shade = [string][char]0x2591; $Dot = [string][char]0x25CF; $Check = [string][char]0x221A
$Logo = @(
  '##     ##  ####   ##   ##  #####   ##  ##  ######  ######   #####   ##### '
  '##     ## ##  ##  ###  ##  ##  ##  ##  ##    ##    ##      ##      ##     '
  '##     ## ##  ##  #### ##  #####    ####     ##    ####    ## ###  ## ### '
  '##     ## ##  ##  ## ####  ##  ##    ##      ##    ##      ##  ##  ##  ## '
  '###### ##  ####   ##  ###  #####     ##      ##    ######   #####   ##### '
)
$Digits = @{
  '0' = ' ##### ', '##   ##', '##   ##', '##   ##', ' ##### '; '1' = '  ##   ', '####   ', '  ##   ', '  ##   ', '###### '
  '2' = '###### ', '     ##', ' ##### ', '##     ', '#######'; '3' = '###### ', '     ##', '  #### ', '     ##', '###### '
  '4' = '##   ##', '##   ##', '#######', '     ##', '     ##'; '5' = '#######', '##     ', '###### ', '     ##', '###### '
  '6' = ' ##### ', '##     ', '###### ', '##   ##', ' ##### '; '7' = '#######', '    ## ', '   ##  ', '  ##   ', '  ##   '
  '8' = ' ##### ', '##   ##', ' ##### ', '##   ##', ' ##### '; '9' = ' ##### ', '##   ##', ' ######', '     ##', ' ##### '
}
$W = 78

function Paint([string]$color, [string]$text) { "$E[38;2;$($Pal[$color])m$text$E[0m" }
function Get-Width([string]$txt) { ([regex]::Replace($txt, "$E\[[0-9;?]*[A-Za-z]", '')).Length }
function Fit([string]$txt, [int]$n) { $txt + (' ' * [Math]::Max(0, $n - (Get-Width $txt))) }
function Middle([string]$txt, [int]$n) { (' ' * [Math]::Max(0, [int][Math]::Floor(($n - (Get-Width $txt)) / 2))) + $txt }
function Row([string]$txt = '') { (Paint Line $Box.V) + (Fit $txt ($W - 2)) + (Paint Line $Box.V) }
function Two([string]$a, [string]$b) { Row ((Fit ('   ' + $a) 39) + $b) }
function Pair([string]$name, [string]$color, [string]$value) { (Paint Dim (Fit $name 15)) + (Paint $color "$Dot ") + (Paint Text $value) }
function Rule([string]$l, [string]$r, [string]$title, [string]$right = '', [string]$color = 'Gold') {
  $mid = $W - 2 - 1 - (Get-Width $title) - 2 - $(if ($right) { (Get-Width $right) + 3 } else { 0 })
  (Paint Line ($l + $Box.H)) + ' ' + "$E[1m" + (Paint $color $title) + ' ' + (Paint Line ($Box.H * $mid)) + $(if ($right) { " $right " + (Paint Line $Box.H) }) + (Paint Line $r)
}
function Show-Span([TimeSpan]$t) {
  if ($t.TotalDays -ge 1) { return '{0}d {1}h' -f [int][Math]::Floor($t.TotalDays), $t.Hours }
  if ($t.TotalHours -ge 1) { return '{0}h {1:00}m' -f $t.Hours, $t.Minutes }
  if ($t.TotalMinutes -ge 1) { return '{0}m {1:00}s' -f $t.Minutes, $t.Seconds }
  return '{0}s' -f [Math]::Max(0, $t.Seconds)
}
function Show-Time([DateTime]$t) { $t.ToString('h:mm tt', [Globalization.CultureInfo]::InvariantCulture) }

# The gold LIONBYTEGG logo, with a band of light that sweeps across it.
function Get-Logo([int]$lit = 5) {
  $sweep = ($S.Tick * 4) % 260 - 20
  for ($r = 0; $r -lt 5; $r++) {
    if ($r -ge $lit) { ''; continue }
    $line = ''
    for ($c = 0; $c -lt $Logo[$r].Length; $c += 2) {
      $bit = $Logo[$r].Substring($c, [Math]::Min(2, $Logo[$r].Length - $c))
      if ($bit.Trim() -eq '') { $line += $bit; continue }
      $g = [Math]::Max(0.0, 1.0 - [Math]::Abs($c + $r * 2 - $sweep) / 9.0)
      $tone = 1.08 - $r * 0.07
      $rgb = @(207, 185, 145) | ForEach-Object { [int][Math]::Min(255, $_ * $tone + (255 - $_ * $tone) * $g * 0.85) }
      $line += "$E[38;2;$($rgb -join ';')m" + $bit.Replace('#', $Full)
    }
    Middle ($line + "$E[0m") $W
  }
}
function Get-Big([string]$text, [string]$color) {
  for ($r = 0; $r -lt 5; $r++) {
    $parts = foreach ($ch in $text.ToCharArray()) { $Digits[[string]$ch][$r].Replace('#', $Full) }
    Paint $color ($parts -join '  ')
  }
}
function Get-TimerRows($p, [DateTime]$now) {
  if ($S.Server) { Row; Row ('   ' + (Paint Text 'This PC runs Nova, so it is never turned off.')); Row; return }
  if (-not $p.At) { Row; Row ('   ' + (Paint Text 'This kiosk stays on.')); Row ('   ' + (Paint Dim 'Set a time in Nova: Settings > Arena > Kiosks')); Row; return }
  $at = Show-Time $p.At; $span = $p.At - $now; $today = $p.At.Date -eq $now.Date
  if ($p.State -eq 'skip') { Row; Row ('   ' + (Paint Green 'Staying on tonight.')); Row ('   ' + (Paint Dim "Staff turned off tonight's $at shutdown.")); Row; return }
  if ($p.State -eq 'hold') { Row; Row ('   ' + (Paint Amber 'Waiting for a student to finish checking in.')); Row ('   ' + (Paint Dim 'The PC turns off right after.')); Row; return }
  if ($p.State -eq 'count') {
    $n = [string][int][Math]::Ceiling($p.Left); $col = $(if ($p.Left -le 10) { 'Red' } else { 'Amber' })
    Row; foreach ($l in (Get-Big $n $col)) { Row (Middle $l ($W - 2)) }
    Row; Row (Middle (Paint Text 'seconds until this PC turns off') ($W - 2)); return
  }
  if ($span.TotalSeconds -le 0) { Row; Row ('   ' + (Paint Text 'Staying on until the next shutdown.')); Row; return }
  $when = $(if ($today) { $at } else { '{0} {1}' -f $p.At.DayOfWeek, $at })
  $col = $(if ($span.TotalMinutes -le 15) { 'Amber' } else { 'Bright' })
  $left = '   ' + (Paint Text 'Turns off ') + "$E[1m" + (Paint $col $when); $right = (Paint Dim 'in ') + (Paint $col (Show-Span $span))
  Row; Row ((Fit $left ($W - 5 - (Get-Width $right))) + $right)
  $width = $W - 8; $from = $p.At.AddHours(-12); if ($S.Started.Add($S.Offset) -gt $from) { $from = $S.Started.Add($S.Offset) }
  $part = 0.0; $all = ($p.At - $from).TotalSeconds; if ($all -gt 0) { $part = [Math]::Min(1.0, [Math]::Max(0.0, ($now - $from).TotalSeconds / $all)) }
  $fill = [int][Math]::Round($width * $part)
  Row ('   ' + (Paint $(if ($col -eq 'Amber') { 'Amber' } else { 'Gold' }) ($Full * $fill)) + (Paint Line ($Shade * ($width - $fill)))); Row
}
function Get-Rows($p, [DateTime]$now, [int]$h) {
  if ($h -ge 29) { ''; Get-Logo; ''; Middle (Paint Dim 'K I O S K   W A T C H D O G') $W; '' }
  $live = $(if ($p.State -eq 'count') { (Paint Amber "$Dot TURNING OFF") } elseif ($S.Screen) { (Paint Green "$Dot LIVE") } else { (Paint Red "$Dot STARTING") })
  Rule $Box.TL $Box.TR ([string]$K.Label).ToUpper() $live 'Bright'
  Row
  Two (Pair 'Kiosk screen' $(if ($S.Screen) { 'Green' } else { 'Red' }) $(if ($S.Screen) { 'Running' } else { 'Opening' })) (Pair 'Windows key' 'Green' 'Blocked')
  Two (Pair 'Nova' $(if ($S.Nova) { 'Green' } else { 'Red' }) $(if ($S.Nova) { 'Connected' } else { 'No answer' })) (Pair 'Desktop' 'Green' 'Hidden')
  Two (Pair 'Time' 'Gold' (Show-Time $now)) (Pair 'Running for' 'Gold' (Show-Span ((Get-Date) - $S.Started)))
  $look = switch ($SC.State) { 'ok' { 'Green', 'Connected' } 'guess' { 'Green', 'Connected' } 'missing' { 'Red', 'Not found' } 'unknown' { 'Amber', 'Pick it in Nova' } default { 'Dim', $(if ($SC.Bad) { "Can't check" } else { 'Checking' }) } }
  $rset = $(if ($SC.Run) { 'Amber', 'Resetting' } elseif ($SC.HasTask) { 'Green', 'Ready' } elseif ($SC.HasTask -eq $false) { 'Amber', 'Not set up' } else { 'Dim', 'Checking' })
  Two (Pair 'Card scanner' $look[0] $look[1]) (Pair 'Scanner reset' $rset[0] $rset[1])
  Row
  Rule $Box.L $Box.R 'SHUTDOWN TIMER'
  Get-TimerRows $p $now
  if ($p.State -ne 'count' -or $h -ge 34) {
    Rule $Box.L $Box.R 'LATEST'
    for ($i = 0; $i -lt 5; $i++) {
      if ($i -lt $S.Log.Count) { Row ('   ' + (Paint Dim (Fit (Show-Time $S.Log[$i].At) 11)) + (Paint $(if ($i -eq 0) { 'Text' } else { 'Dim' }) $S.Log[$i].Text)) } else { Row }
    }
  }
  Paint Line ($Box.BL + $Box.H * ($W - 2) + $Box.BR)
  Middle (Paint Dim 'Leave this window open. Restart the PC to get the desktop back.') $W
}
function Get-BootRows([int]$lit) {
  ''; ''; ''; ''; Get-Logo $lit; ''; Middle (Paint Dim 'K I O S K   W A T C H D O G') $W; ''; ''
  Rule $Box.TL $Box.TR ([string]$K.Label).ToUpper() (Paint Amber "$Dot STARTING") 'Bright'
  Row
  for ($i = 0; $i -lt $S.Boot.Count; $i++) {
    if ($i -lt $S.BootAt) { Row ('   ' + (Paint Green "$Check  ") + (Paint Text $S.Boot[$i])) }
    elseif ($i -eq $S.BootAt) { Row ('   ' + (Paint Bright "$([char]0x25BA)  ") + "$E[1m" + (Paint Bright $S.Boot[$i])) }
    else { Row ('   ' + (Paint Line "$([char]0x00B7)  ") + (Paint Dim $S.Boot[$i])) }
  }
  Row
  $width = $W - 8; $fill = [int]($width * $S.BootAt / [Math]::Max(1, $S.Boot.Count))
  Row ('   ' + (Paint Gold ($Full * $fill)) + (Paint Line ($Shade * ($width - $fill)))); Row
  Paint Line ($Box.BL + $Box.H * ($W - 2) + $Box.BR)
}
function Get-LogoRows([int]$lit) { Get-Logo $lit; ''; Middle (Paint Text 'S   E   R   V   I   C   E   S') $W }
function Get-ByeRows([string]$big = 'G O O D   N I G H T', [string]$small = 'This PC is turning off.') {
  ''; ''; ''; ''; ''; Get-Logo; ''; ''; ''; Middle ("$E[1m" + (Paint Bright $big)) $W; ''; Middle (Paint Dim $small) $W
}
function Get-OrderRows([string]$what, [double]$left) {
  ''; ''; Get-Logo; ''; ''; ''
  foreach ($l in (Get-Big ([string][int][Math]::Ceiling($left)) 'Amber')) { Middle $l $W }
  ''; ''; Middle ("$E[1m" + (Paint Bright $(if ($what -eq 'restart') { 'R E S T A R T I N G' } else { 'S H U T T I N G   D O W N' }))) $W; ''; Middle (Paint Dim 'Staff sent this from Nova.') $W
}
function Show-Rows($rows) {
  $cw = 100; $ch = 30
  try { $cw = [Console]::WindowWidth; $ch = [Console]::WindowHeight } catch { }
  $pad = ' ' * [Math]::Max(0, [int][Math]::Floor(($cw - $W) / 2))
  $rows = @($rows); if ($rows.Count -ge $ch) { $rows = $rows[0..($ch - 2)] }
  $sb = New-Object Text.StringBuilder
  [void]$sb.Append("$E[?25l$E[H")
  for ($i = [int][Math]::Floor(($ch - $rows.Count) / 2) - 2; $i -gt 0; $i--) { [void]$sb.Append("$E[K`n") }
  foreach ($r in $rows) { [void]$sb.Append($pad).Append($r).Append("$E[K`n") }
  [void]$sb.Append("$E[J")
  try { [Console]::Out.Write($sb.ToString()) } catch { }
  $S.Tick++
}
function Get-Height { try { [Console]::WindowHeight } catch { 30 } }
# Colors and symbols on; clicking the window no longer freezes the watchdog; the window fills the whole screen.
function Initialize-Window {
  try {
    Add-Type -Namespace LbgKiosk -Name Con -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern IntPtr GetStdHandle(int n);
[DllImport("kernel32.dll")] public static extern bool GetConsoleMode(IntPtr h, out uint m);
[DllImport("kernel32.dll")] public static extern bool SetConsoleMode(IntPtr h, uint m);
[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
[DllImport("kernel32.dll")] public static extern bool SetConsoleDisplayMode(IntPtr h, uint mode, out uint size);
[DllImport("kernel32.dll")] public static extern bool SetCurrentConsoleFontEx(IntPtr h, bool max, ref FontInfo f);
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
[DllImport("user32.dll")] public static extern int GetSystemMetrics(int n);
[StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] public struct FontInfo { public uint Size; public uint Index; public short W; public short H; public int Family; public int Weight; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string Face; }
'@
    $m = [uint32]0
    $o = [LbgKiosk.Con]::GetStdHandle(-11); if ([LbgKiosk.Con]::GetConsoleMode($o, [ref]$m)) { [void][LbgKiosk.Con]::SetConsoleMode($o, [uint32]($m -bor 4)) }
    $i = [LbgKiosk.Con]::GetStdHandle(-10); if ([LbgKiosk.Con]::GetConsoleMode($i, [ref]$m)) { [void][LbgKiosk.Con]::SetConsoleMode($i, [uint32](($m -band (-bnot 0x40)) -bor 0x80)) }
  } catch { }
  try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false } catch { }
  try { Set-FullScreen $o } catch { }
  try { [Console]::BackgroundColor = 'Black'; [Console]::Clear() } catch { }
  try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }
}
function Set-FullScreen($out) {
  $f = New-Object LbgKiosk.Con+FontInfo
  $f.Size = [uint32][Runtime.InteropServices.Marshal]::SizeOf($f); $f.Face = 'Consolas'; $f.Family = 54; $f.Weight = 400
  $f.H = [int16][Math]::Max(14, [Math]::Min([LbgKiosk.Con]::GetSystemMetrics(1) / 36, [LbgKiosk.Con]::GetSystemMetrics(0) / 45))      # about 90 letters across on any screen
  [void][LbgKiosk.Con]::SetCurrentConsoleFontEx($out, $false, [ref]$f)
  $size = [uint32]0
  if (-not [LbgKiosk.Con]::SetConsoleDisplayMode($out, 1, [ref]$size)) { [void][LbgKiosk.Con]::ShowWindow([LbgKiosk.Con]::GetConsoleWindow(), 3) }
}

# ------------------------------------------------------------------ start up, then watch forever
$ShowCode = ''
$ShowCode = @'
// LionByteGG Nova - the kiosk start-up screen. Nova puts this file inside every kiosk launcher (.bat).
//   1) the gold LIONBYTEGG SERVICES logo
//   2) the real start-up steps, each ticked off when it has really happened
//   3) "Starting Kiosk Verification Protocol", then a fade into the kiosk page (which runs that check)
// It only draws. The watchdog (kiosk_watchdog.ps1) does the real work and carries on without it if
// anything here fails. Keep it plain ASCII and C# 5 (Windows PowerShell's compiler), and never start
// a line with a colon or a quote.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

namespace LbgKiosk {

public class Show : FrameworkElement {
  // ------------------------------------------------------------------ what the watchdog uses
  class Step { public string Name; public string Text = ""; public int Mood; public double At = -1; }
  static List<Step> Steps = new List<Step>();
  static string Label = "KIOSK";
  static double Asked = -1;                        // when the watchdog asked for the verification screen
  static volatile bool Reveal;
  public static volatile bool Ready, Closed, Broken;
  public static string Problem = "";
  static Stopwatch Clock = new Stopwatch();
  static Show Me;
  const double LIMIT = 75;                         // it always ends by itself after this long

  // Start it. Comes back once it is on the screen (or after 6 seconds without it).
  public static bool Open(string label, string[] names) {
    Setup(label, names);
    Thread th = new Thread(Run);
    th.SetApartmentState(ApartmentState.STA); th.IsBackground = true; th.Start();
    Wait(delegate { return Ready; }, 6000);
    return Ready && !Broken;
  }
  public static void Setup(string label, string[] names) {
    Label = label; Steps = new List<Step>();
    foreach (string n in names) Steps.Add(new Step { Name = n });
    Clock.Restart();
  }
  // mood: 0 = good, 1 = heads-up
  public static void Done(int i, string text, int mood) { if (i < Steps.Count) { Steps[i].Text = text; Steps[i].Mood = mood; Steps[i].At = Clock.Elapsed.TotalSeconds; } }
  public static void Verify() { Asked = Clock.Elapsed.TotalSeconds; }
  public static void Finish(int ms) { Reveal = true; Wait(delegate { return false; }, ms); if (!Closed) Kill(); }
  public static void Kill() { Show m = Me; if (m != null) try { m.Dispatcher.BeginInvoke(new Action(m.Shut)); } catch { } }
  public static void Front(IntPtr h) { try { SetForegroundWindow(h); } catch { } }
  static void Wait(Func<bool> ok, int ms) { for (int i = 0; i < ms / 20 && !ok() && !Closed && !Broken; i++) Thread.Sleep(20); }

  // ------------------------------------------------------------------ the timing (in seconds)
  const double FIRST = 1.15, EACH = 0.5, VERIFY = 2.3, FADE = 0.75;
  static double RowStart(int i) { return i == 0 ? FIRST : RowEnd(i - 1); }
  static double RowEnd(int i) {
    double e = FIRST;
    for (int k = 0; k <= i; k++) { if (Steps[k].At < 0) return 1e9; e = Math.Max(e + EACH, Steps[k].At); }
    return e;
  }
  static double VerifyAt() { if (Asked < 0) return 1e9; return Steps.Count == 0 ? Asked : Math.Max(RowEnd(Steps.Count - 1) + 0.55, Asked); }

  // ------------------------------------------------------------------ the window
  public static bool Quiet;  public static int Frames;      // tests only: play it off the screen and count the frames
  Window win; double fadeAt = -1; bool ending;

  static void Run() {
    IntPtr con = IntPtr.Zero;
    try {
      con = GetConsoleWindow();
      Dispatcher.CurrentDispatcher.UnhandledException += delegate(object o, DispatcherUnhandledExceptionEventArgs e) {
        e.Handled = true; Problem = e.Exception.Message; Broken = true; if (Me != null) Me.Shut();
      };
      Show s = new Show(); Me = s;
      Window w = new Window();
      s.win = w;
      w.Title = "LionByteGG Services"; w.WindowStyle = WindowStyle.None; w.ResizeMode = ResizeMode.NoResize;
      w.WindowState = WindowState.Maximized; w.Topmost = true; w.ShowInTaskbar = false; w.Cursor = Cursors.None;
      w.Background = Brushes.Black; w.Content = s; w.UseLayoutRounding = true;
      w.Closing += delegate(object o, System.ComponentModel.CancelEventArgs e) { if (!s.ending) e.Cancel = true; };
      w.PreviewKeyDown += delegate(object o, KeyEventArgs e) { e.Handled = true; };
      w.ContentRendered += delegate { if (con != IntPtr.Zero && !Quiet) ShowWindow(con, 0); Ready = true; };
      CompositionTarget.Rendering += s.Tick;
      Clock.Restart();
      if (Quiet) { w.WindowState = WindowState.Normal; w.Topmost = false; w.ShowActivated = false; w.Left = -6000; w.Top = 0; w.Width = 1080; w.Height = 1920; }
      w.Show(); if (!Quiet) w.Activate();
      Dispatcher.Run();
    } catch (Exception e) { Problem = e.Message; Broken = true; }
    // the terminal comes back (behind the kiosk) no matter what happened above
    try { if (con != IntPtr.Zero && !Quiet) { ShowWindow(con, 8); SetWindowPos(con, (IntPtr)1, 0, 0, 0, 0, 0x13); } } catch { }
    Closed = true;
  }
  void Shut() {
    if (ending) return;
    ending = true;
    CompositionTarget.Rendering -= Tick;
    try { win.Close(); } catch { }
    Dispatcher.CurrentDispatcher.BeginInvokeShutdown(DispatcherPriority.Normal);
  }
  void Tick(object o, EventArgs a) {
    double t = Clock.Elapsed.TotalSeconds;
    if (t > LIMIT) { Shut(); return; }
    if (fadeAt < 0 && Reveal && t > VerifyAt() + VERIFY) fadeAt = t;
    if (fadeAt >= 0) { if (t - fadeAt > FADE) { Shut(); return; } See(1 - Ease((t - fadeAt) / FADE)); }
    InvalidateVisual(); Frames++;
  }
  // The end: the whole window fades away, and the kiosk is underneath. WPF won't let a window like this be
  // see-through (it takes the setting straight back off), so we listen in after it and put it on again.
  static Proc mine; static IntPtr old;
  static IntPtr Listen(IntPtr h, uint m, IntPtr w, IntPtr l) {
    IntPtr r = CallWindowProc(old, h, m, w, l);
    if (m == 0x7C && (int)w.ToInt64() == -20) Marshal.WriteInt32(l, 4, Marshal.ReadInt32(l, 4) | 0x80000);
    return r;
  }
  void See(double much) {
    try {
      IntPtr h = new WindowInteropHelper(win).Handle;
      if (mine == null) { mine = Listen; old = SetWindowProc(h, -4, Marshal.GetFunctionPointerForDelegate(mine)); SetWindowLong(h, -20, GetWindowLong(h, -20) | 0x80000); }
      SetLayeredWindowAttributes(h, 0, (byte)(255 * Cl(much)), 2);
    } catch { }
  }

  // ------------------------------------------------------------------ for testing: one frame to a picture file
  public static void Picture(string file, int w, int h, double t) {
    Show s = new Show(); s.sizeW = w; s.sizeH = h; s.testT = t;
    DrawingVisual v = new DrawingVisual();
    using (DrawingContext c = v.RenderOpen()) s.Paint(c);
    RenderTargetBitmap b = new RenderTargetBitmap(w, h, 96, 96, PixelFormats.Pbgra32); b.Render(v);
    PngBitmapEncoder e = new PngBitmapEncoder(); e.Frames.Add(BitmapFrame.Create(b));
    using (System.IO.FileStream f = System.IO.File.Create(file)) e.Save(f);
  }
  public static void TestAsk(double at) { Asked = at; }
  public static void TestDone(int i, string text, int mood, double at) { Done(i, text, mood); Steps[i].At = at; }
  double sizeW, sizeH, testT = -1;

  // ------------------------------------------------------------------ little helpers
  static Color C(string h) { return (Color)ColorConverter.ConvertFromString(h); }
  // The dark blues, gold and green are the kiosk page's own colors, so the fade between the two can't be seen.
  static readonly Color Navy2 = C("#131D3D"), Navy = C("#0E1730"), Void2 = C("#0B0E17"), Void = C("#05060A"), Ink = C("#F3F1EA"), Dim = C("#8f95ab"),
    Gold = C("#CFB991"), GoldHi = C("#E8D5A8"), LogoLo = C("#a9772a"), LogoMid = C("#e8c26a"), LogoHi = C("#fbe3a1"), Green = C("#34D399"), Amber = C("#fbbf24"), White = C("#ffffff");
  static Dictionary<uint, SolidColorBrush> brushes = new Dictionary<uint, SolidColorBrush>();
  static Brush B(Color c, double a) {
    byte al = (byte)(255 * Cl(a));
    uint k = ((uint)al << 24) | ((uint)c.R << 16) | ((uint)c.G << 8) | c.B;
    lock (brushes) {
      SolidColorBrush b;
      if (!brushes.TryGetValue(k, out b)) { if (brushes.Count > 6000) brushes.Clear(); b = new SolidColorBrush(Color.FromArgb(al, c.R, c.G, c.B)); b.Freeze(); brushes[k] = b; }
      return b;
    }
  }
  static Color Mix(Color a, Color b, double t) {
    t = Math.Round(Cl(t) * 24) / 24;
    return Color.FromRgb((byte)(a.R + (b.R - a.R) * t), (byte)(a.G + (b.G - a.G) * t), (byte)(a.B + (b.B - a.B) * t));
  }
  static double Cl(double x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  static double Out(double x) { x = Cl(x); return 1 - Math.Pow(1 - x, 3); }
  static double Ease(double x) { x = Cl(x); return x * x * (3 - 2 * x); }
  static Pen P(Color c, double a, double w) { Pen p = new Pen(B(c, a), w); p.StartLineCap = p.EndLineCap = PenLineCap.Round; p.LineJoin = PenLineJoin.Round; p.Freeze(); return p; }

  static GlyphTypeface Face(string fam, FontWeight w) {
    foreach (string f in new string[] { fam, "Consolas", "Segoe UI", "Arial" }) {
      GlyphTypeface g; if (new Typeface(new FontFamily(f), FontStyles.Normal, w, FontStretches.Normal).TryGetGlyphTypeface(out g)) return g;
    }
    return null;
  }
  static readonly GlyphTypeface MonoB = Face("Consolas", FontWeights.Bold), Ui = Face("Segoe UI", FontWeights.Normal), UiM = Face("Segoe UI", FontWeights.SemiBold), UiB = Face("Segoe UI", FontWeights.Bold);
  static double Wide(string s, double size, GlyphTypeface f, double gap) {
    double w = 0; foreach (char ch in s) { ushort g; if (!f.CharacterToGlyphMap.TryGetValue(ch, out g)) g = f.CharacterToGlyphMap[' ']; w += f.AdvanceWidths[g] * size + gap; }
    return s.Length > 0 ? w - gap : 0;
  }
  // Text. align: 0 = from x, 1 = centered on x, 2 = ends at x. y is the top of the line.
  static double T(DrawingContext dc, string s, double x, double y, double size, Brush b, GlyphTypeface f, int align, double gap = 0) {
    if (string.IsNullOrEmpty(s)) return 0;
    ushort[] ids = new ushort[s.Length]; double[] adv = new double[s.Length]; double w = 0;
    for (int i = 0; i < s.Length; i++) {
      ushort g; if (!f.CharacterToGlyphMap.TryGetValue(s[i], out g)) g = f.CharacterToGlyphMap[' '];
      ids[i] = g; adv[i] = f.AdvanceWidths[g] * size + gap; w += adv[i];
    }
    w -= gap;
    if (align == 1) x -= w / 2; else if (align == 2) x -= w;
    dc.DrawGlyphRun(b, new GlyphRun(f, 0, false, size, ids, new Point(x, y + f.Baseline * size), adv, null, null, null, null, null, null));
    return w;
  }
  static void Glow(DrawingContext dc, double cx, double cy, double rx, double ry, Color c, double a) {
    RadialGradientBrush g = new RadialGradientBrush(Color.FromArgb((byte)(255 * Cl(a)), c.R, c.G, c.B), Color.FromArgb(0, c.R, c.G, c.B)); g.Freeze();
    dc.DrawEllipse(g, null, new Point(cx, cy), rx, ry);
  }
  static Brush Fade(Color c, double a, bool left, bool right) {      // a line that fades out at the ends
    LinearGradientBrush g = new LinearGradientBrush(); g.StartPoint = new Point(0, 0); g.EndPoint = new Point(1, 0); Color on = Color.FromArgb((byte)(255 * Cl(a)), c.R, c.G, c.B), off = Color.FromArgb(0, c.R, c.G, c.B);
    g.GradientStops.Add(new GradientStop(left ? off : on, 0)); g.GradientStops.Add(new GradientStop(on, 0.5)); g.GradientStops.Add(new GradientStop(right ? off : on, 1)); g.Freeze(); return g;
  }
  static void Arc(DrawingContext dc, double cx, double cy, double r, double from, double sweep, Pen p) {
    double a = from * Math.PI / 180, b = (from + sweep) * Math.PI / 180; StreamGeometry g = new StreamGeometry();
    using (StreamGeometryContext s = g.Open()) { s.BeginFigure(new Point(cx + r * Math.Cos(a), cy + r * Math.Sin(a)), false, false); s.ArcTo(new Point(cx + r * Math.Cos(b), cy + r * Math.Sin(b)), new Size(r, r), 0, sweep > 180, SweepDirection.Clockwise, true, false); }
    g.Freeze(); dc.DrawGeometry(null, p, g);
  }
  // A check mark that draws itself. p: 0..1
  static void Tick2(DrawingContext dc, double cx, double cy, double size, double p, Pen pen) {
    Point a = new Point(cx - size * 0.48, cy + size * 0.02), b = new Point(cx - size * 0.14, cy + size * 0.36), c = new Point(cx + size * 0.50, cy - size * 0.34);
    double one = Cl(p / 0.35), two = Cl((p - 0.35) / 0.65);
    if (one > 0) dc.DrawLine(pen, a, a + (b - a) * one);
    if (two > 0) dc.DrawLine(pen, b, b + (c - b) * two);
  }

  // ------------------------------------------------------------------ the picture
  double W, H, S, now;
  static Brush back1, back2; static Size backFor;
  protected override void OnRender(DrawingContext dc) { if (ActualWidth > 10) Paint(dc); }
  void Paint(DrawingContext dc) {
    W = testT >= 0 ? sizeW : ActualWidth; H = testT >= 0 ? sizeH : ActualHeight; S = Math.Min(W, H) / 1080.0;
    now = testT >= 0 ? testT : Clock.Elapsed.TotalSeconds;
    Rect all = new Rect(0, 0, W, H);
    dc.PushClip(new RectangleGeometry(all));
    Back(dc, all); Start(dc, now);
    double dark = 1 - Ease(now / 0.5); if (dark > 0) dc.DrawRectangle(B(Colors.Black, dark), null, all);
    dc.Pop();
  }
  void Back(DrawingContext dc, Rect all) {              // the same background as the kiosk page's verification screen
    if (back1 == null || backFor != all.Size) {
      double dx = Math.Sin(160 * Math.PI / 180), dy = -Math.Cos(160 * Math.PI / 180), len = Math.Abs(W * dx) + Math.Abs(H * dy);
      LinearGradientBrush g = new LinearGradientBrush(); g.MappingMode = BrushMappingMode.Absolute;
      g.StartPoint = new Point(W / 2 - dx * len / 2, H / 2 - dy * len / 2); g.EndPoint = new Point(W / 2 + dx * len / 2, H / 2 + dy * len / 2);
      g.GradientStops.Add(new GradientStop(Navy, 0)); g.GradientStops.Add(new GradientStop(Void2, 0.45)); g.GradientStops.Add(new GradientStop(Void, 1)); g.Freeze();
      RadialGradientBrush r = new RadialGradientBrush(); r.MappingMode = BrushMappingMode.Absolute; r.Center = r.GradientOrigin = new Point(W / 2, -H * 0.1); r.RadiusX = W * 1.2; r.RadiusY = H * 0.8;
      r.GradientStops.Add(new GradientStop(Navy2, 0)); r.GradientStops.Add(new GradientStop(Color.FromArgb(0, Navy2.R, Navy2.G, Navy2.B), 0.55)); r.Freeze();
      back1 = g; back2 = r; backFor = all.Size;
    }
    dc.DrawRectangle(back1, null, all); dc.DrawRectangle(back2, null, all);
  }

  static readonly string[] Art = {
    "##7     ##7 ######7 ###7   ##7######7 ##7   ##7########7#######7 ######7  ######7 ",
    "##|     ##|##r---##7####7  ##|##r--##7L##7 ##rJL--##r--J##r----J##r----J ##r----J ",
    "##|     ##|##|   ##|##r##7 ##|######rJ L####rJ    ##|   #####7  ##|  ###7##|  ###7",
    "##|     ##|##|   ##|##|L##7##|##r--##7  L##rJ     ##|   ##r--J  ##|   ##|##|   ##|",
    "#######7##|L######rJ##| L####|######rJ   ##|      ##|   #######7L######rJL######rJ",
    "L------JL-J L-----J L-J  L---JL-----J    L-J      L-J   L------J L-----J  L-----J " };
  // The gold logo: fades in from left to right, then a band of light crosses it now and then.
  void Logo(DrawingContext dc, double x, double y, double cw, double t) {
    double ch = cw * 2; int n = Art[0].Length;
    double beam = t > 0.75 ? -16 + ((t - 0.75) % 2.6) * 78 : -99;
    for (int r = 0; r < 6; r++) for (int c = 0; c < n; c++) {
      char k = Art[r][c]; if (k == ' ') continue;
      double a = Ease((t - 0.15 - 0.45 * c / n) / 0.4); if (a <= 0) continue; a = Math.Round(a * 20) / 20;
      double px = x + c * cw, py = y + r * ch;
      Color col = Mix(r < 2 ? Mix(LogoMid, LogoHi, 1 - r * 0.45) : LogoMid, LogoLo, (r - 1.5) / 5.0);
      double d = Math.Abs(c + r * 1.6 - beam); if (d < 12) col = Mix(col, White, (1 - d / 12) * 0.9);
      if (k == '#') { double l = Math.Round(px), u = Math.Round(py); dc.DrawRectangle(B(col, a), null, new Rect(l, u, Math.Round(px + cw) - l, Math.Round(py + ch) - u)); continue; }
      Pen pn = P(Mix(col, Void2, 0.62), a, Math.Max(1, cw * 0.12)); double e = 0.3 * cw, bb = 0.7 * cw, ya = py + ch * 0.36, yb = py + ch * 0.62, xe = px + cw, ye = py + ch;
      if (k == '-') { dc.DrawLine(pn, new Point(px, ya), new Point(xe, ya)); dc.DrawLine(pn, new Point(px, yb), new Point(xe, yb)); }
      else if (k == '|') { dc.DrawLine(pn, new Point(px + e, py), new Point(px + e, ye)); dc.DrawLine(pn, new Point(px + bb, py), new Point(px + bb, ye)); }
      else {
        bool lf = k == '7' || k == 'J', dn = k == '7' || k == 'r';          // which way the corner opens
        double ox = lf ? px : xe, oy = dn ? ye : py, outX = lf ? px + bb : px + e, inX = lf ? px + e : px + bb, outY = dn ? ya : yb, inY = dn ? yb : ya;
        dc.DrawLine(pn, new Point(ox, outY), new Point(outX, outY)); dc.DrawLine(pn, new Point(outX, outY), new Point(outX, oy));
        dc.DrawLine(pn, new Point(ox, inY), new Point(inX, inY)); dc.DrawLine(pn, new Point(inX, inY), new Point(inX, oy));
      }
    }
  }

  void Start(DrawingContext dc, double t) {
    bool tall = H > W;
    double lw = tall ? W * 0.88 : Math.Min(W * 0.62, 1080 * S), cw = lw / Art[0].Length, lh = cw * 12, cx = W / 2;
    double rowH = (tall ? 92 : 76) * S, gap = (tall ? 16 : 12) * S, colW = Math.Min(W * 0.84, (tall ? 860 : 820) * S), list = Steps.Count * (rowH + gap) - gap;
    double head = lh + (tall ? 170 : 150) * S, toList = (tall ? 74 : 44) * S, total = head + toList + list + (tall ? 120 : 96) * S, y = Math.Max(24 * S, (H - total) / 2 - (tall ? 20 * S : 0));
    // ---- the logo ----
    Glow(dc, cx, y + lh * 0.55, lw * 0.75, lh * 2.1, LogoLo, 0.26 * Ease((t - 0.4) / 0.9));
    Logo(dc, cx - lw / 2 + cw / 2, y, cw, t);
    double p = Ease((t - 0.65) / 0.5), sz = (tall ? 44 : 40) * S, sp = 22 * S, sw = Wide("SERVICES", sz, MonoB, sp), sy = y + lh + 24 * S;
    if (p > 0) {
      T(dc, "SERVICES", cx - sw / 2, sy, sz, B(Ink, p), MonoB, 0, sp);
      double ln = Out((t - 0.75) / 0.7) * (lw / 2 - sw / 2 - 28 * S);
      if (ln > 2) for (int d = -1; d <= 1; d += 2) { double a = cx + d * (sw / 2 + 28 * S); dc.DrawRectangle(Fade(LogoMid, 0.9, d < 0, d > 0), null, new Rect(d < 0 ? a - ln : a, sy + sz * 0.56, ln, 2 * S)); }
    }
    double q = Ease((t - 0.85) / 0.5), v = t - VerifyAt();
    string name = Label.ToUpper(); double ns = 23 * S, ng = 5 * S, room = colW / Math.Max(1, Wide(name, ns, MonoB, ng)); if (room < 1) { ns *= room; ng *= room; }
    T(dc, name, cx, sy + (tall ? 78 : 66) * S, ns, B(Gold, q), MonoB, 1, ng);

    double x = cx - colW / 2, ly = y + head + toList;
    if (v < 0.4) {                                   // the checklist
      double away = 1 - Ease(v / 0.35);
      dc.PushOpacity(away);
      for (int i = 0; i < Steps.Count; i++) Line(dc, i, t, new Rect(x, ly + i * (rowH + gap), colW, rowH));
      // ---- progress ----
      double frac = 0; for (int i = 0; i < Steps.Count; i++) { double s0 = RowStart(i), e0 = RowEnd(i); frac += t >= e0 ? 1 : t > s0 ? 0.8 * (1 - Math.Exp(-(t - s0) * 1.6)) : 0; }
      frac /= Math.Max(1, Steps.Count);
      double by = ly + list + (tall ? 52 : 34) * S, bh = 6 * S, in2 = Ease((t - 1.1) / 0.4);
      dc.DrawRoundedRectangle(B(White, 0.07 * in2), null, new Rect(x, by, colW, bh), bh / 2, bh / 2);
      if (frac > 0.004) {
        LinearGradientBrush g = new LinearGradientBrush(LogoLo, LogoHi, 0); g.Freeze();
        dc.DrawRoundedRectangle(g, null, new Rect(x, by, Math.Max(bh, colW * frac), bh), bh / 2, bh / 2); Glow(dc, x + colW * frac, by + bh / 2, 34 * S, 16 * S, LogoHi, frac < 1 ? 0.5 : 0);
      }
      string say = frac >= 1 ? "This PC is locked down" : "Locking this PC down"; T(dc, say, cx, by + 26 * S, 24 * S, B(frac >= 1 ? Green : Dim, in2), Ui, 1);
      dc.Pop();
    }
    if (v > 0.2) Check(dc, v - 0.2, cx, ly + list * 0.5, colW, tall);
  }
  // One line of the checklist, in the same style as the kiosk page's own.
  void Line(DrawingContext dc, int i, double t, Rect r) {
    Step st = Steps[i]; double come = Ease((t - 0.75 - i * 0.08) / 0.45); if (come <= 0) return;
    bool ok = t >= RowEnd(i), run = !ok && t >= RowStart(i); Color tone = st.Mood == 0 ? Green : Amber; double since = t - RowEnd(i), bright = ok ? 1 : run ? 0.42 + 0.58 * Ease((t - RowStart(i)) / 0.2) : 0.42;
    r.Offset(0, (1 - come) * 18 * S);
    dc.PushOpacity(come * bright);
    double rad = 16 * S, mid = r.Y + r.Height / 2, ix = r.X + r.Height * 0.52, ir = r.Height * 0.25, big = r.Height * 0.31;
    Color edge = ok ? tone : run ? Gold : White;
    dc.DrawRoundedRectangle(B(ok ? tone : run ? Gold : White, ok ? 0.045 + 0.14 * Math.Max(0, 1 - since / 0.5) : run ? 0.05 : 0.018), P(edge, ok ? 0.34 : run ? 0.34 : 0.10, 1.4 * S), r, rad, rad);
    dc.DrawEllipse(B(ok ? tone : White, ok ? 0.16 : 0.04), P(ok ? tone : White, ok ? 0.5 : 0.14, 1.4 * S), new Point(ix, mid), ir, ir);
    if (ok && st.Mood == 0) Tick2(dc, ix, mid, ir * 1.0, since / 0.25, P(tone, 1, 3.2 * S));
    else if (ok) T(dc, "!", ix, mid - ir * 0.98, ir * 1.45, B(tone, 1), UiB, 1);
    else if (run) Arc(dc, ix, mid, ir * 0.56, t * 420, 250, P(GoldHi, 1, 2.6 * S));
    double size = big * 0.98; T(dc, st.Name, ix + ir + 22 * S, mid - size * 0.68, size, B(Ink, 1), UiM, 0);
    if (ok) T(dc, st.Text.ToUpper(), r.Right - 28 * S, mid - 12 * S, 20 * S, B(tone, Cl(since / 0.2)), MonoB, 2, 2 * S);
    dc.Pop();
  }
  static Geometry shield;
  static Geometry Shield() { if (shield == null) { shield = Geometry.Parse("M12,22 C12,22 20,18 20,12 L20,5 L12,2 L4,5 L4,12 C4,18 12,22 12,22 Z"); shield.Freeze(); } return shield; }
  // "Starting Kiosk Verification Protocol": the kiosk page takes over from here.
  void Check(DrawingContext dc, double v, double cx, double cy, double colW, bool tall) {
    double come = Ease(v / 0.45), tile = (tall ? 168 : 140) * S, rise = (1 - Out(v / 0.6)) * 26 * S, ty = cy - tile * 0.5 - (tall ? 96 : 70) * S + rise;
    dc.PushOpacity(come);
    for (int i = 0; i < 2; i++) { double w = (v * 0.55 + i * 0.5) % 1; double grow = tile + w * 84 * S; dc.DrawRoundedRectangle(null, P(Gold, 0.34 * (1 - w) * Ease(w / 0.15), 2 * S), new Rect(cx - grow / 2, ty + tile / 2 - grow / 2, grow, grow), grow * 0.26, grow * 0.26); }
    Glow(dc, cx, ty + tile / 2, tile * 1.5, tile * 1.5, Gold, 0.20);
    Rect box = new Rect(cx - tile / 2, ty, tile, tile); double rad = tile * 0.26;
    dc.DrawRoundedRectangle(B(Void2, 0.85), P(Gold, 0.4, 1.6 * S), box, rad, rad); dc.DrawRoundedRectangle(B(Gold, 0.07), null, box, rad, rad);
    double k = tile * 0.47 / 24; Pen line = new Pen(B(GoldHi, 1), 1.7); line.LineJoin = PenLineJoin.Round; line.Freeze();
    dc.PushTransform(new TranslateTransform(cx - 12 * k, ty + tile / 2 - 12 * k)); dc.PushTransform(new ScaleTransform(k, k));
    dc.DrawGeometry(null, line, Shield()); Tick2(dc, 12, 12, 7, (v - 0.25) / 0.4, P(GoldHi, 1, 1.7));
    dc.Pop(); dc.Pop();
    double wy = ty + tile + (tall ? 54 : 40) * S, size = 42 * S; string one = "Starting Kiosk Verification Protocol", two = "The kiosk is checking that this PC is locked down."; double room = colW / Wide(one, size, UiB, 0); if (room < 1) size *= room;
    T(dc, one, cx, wy, size, B(Ink, 1), UiB, 1); T(dc, two, cx, wy + size * 1.6, 25 * S, B(Dim, 1), Ui, 1);
    double bw = colW * 0.5, bh = 6 * S, bx = cx - bw / 2, by = wy + size * 1.6 + 78 * S, hp = (v * 0.8) % 1.5 - 0.5, l = Math.Max(0, hp), rgt = Math.Min(1, hp + 0.5);
    dc.DrawRoundedRectangle(B(White, 0.08), null, new Rect(bx, by, bw, bh), bh / 2, bh / 2);
    if (rgt > l) dc.DrawRoundedRectangle(Fade(LogoHi, 1, true, true), null, new Rect(bx + l * bw, by, (rgt - l) * bw, bh), bh / 2, bh / 2);
    dc.Pop();
  }

  // ------------------------------------------------------------------ Windows calls
  [DllImport("kernel32.dll")] static extern IntPtr GetConsoleWindow();
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int n);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int ht, uint f);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  delegate IntPtr Proc(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] static extern IntPtr SetWindowProc(IntPtr h, int n, IntPtr v);
  [DllImport("user32.dll", EntryPoint = "CallWindowProcW")] static extern IntPtr CallWindowProc(IntPtr p, IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int n);
  [DllImport("user32.dll")] static extern int SetWindowLong(IntPtr h, int n, int v);
  [DllImport("user32.dll")] static extern bool SetLayeredWindowAttributes(IntPtr h, uint key, byte alpha, uint flags);
}
}
'@
# The start-up screen: the gold logo and the steps below, ticked off as they really happen. Skipped when
# the watchdog is only restarting. If it can't run on this PC, start-up carries on without it.
function Open-Show($names) {
  if ($env:KIOSK_RESTARTED -or -not $ShowCode) { return $false }
  try {
    Add-Type -IgnoreWarnings -TypeDefinition $ShowCode -ReferencedAssemblies PresentationCore, PresentationFramework, WindowsBase, System.Xaml -ErrorAction Stop
    return [bool][LbgKiosk.Show]::Open([string]$K.Label, [string[]]$names)
  } catch { return $false }
}
function Get-ScreenWindow {
  foreach ($p in @(Get-Process -Name $K.Exe -ErrorAction SilentlyContinue)) { if ($p.MainWindowHandle -ne [IntPtr]::Zero) { return $p.MainWindowHandle } }
  return [IntPtr]::Zero
}
function Start-Kiosk {
  Initialize-Window
  # name on the start-up screen, name in the terminal, what to do (gives back: what it says when done, 0 = good / 1 = heads-up)
  $steps = @(
    @('Windows key', 'Locking the Windows key', { Set-KeyPolicy; Start-KeyBlock; $S.NextKeys = (Get-Date).AddSeconds(30); @{ Text = 'Locked'; Mood = 0 } }),
    @('Windows desktop', 'Hiding the Windows desktop', { Stop-Desktop; if (Test-Desktop) { @{ Text = 'Still open'; Mood = 1 } } else { @{ Text = 'Hidden'; Mood = 0 } } }),
    @('Nova', 'Connecting to Nova', { Read-Plan; Update-Keyboards; [void](Test-ResetTask); Sync-Nova 'idle' 0; $S.NextPoll = (Get-Date).AddSeconds(10); if ($S.Nova) { @{ Text = 'Connected'; Mood = 0 } } else { @{ Text = 'No answer'; Mood = 1 } } }),
    @('Shutdown timer', 'Checking the shutdown timer', {
      $n = (Get-Date) + $S.Offset; $p = Step-Power $n
      if (-not $p.At) { Add-Log 'No shutdown time set'; @{ Text = 'Off'; Mood = 0 } }
      else {
        Add-Log ('Turns off {0} at {1}' -f $p.At.DayOfWeek, (Show-Time $p.At))
        @{ Text = $(if ($p.At.Date -eq $n.Date) { Show-Time $p.At } else { '{0} {1}' -f ([string]$p.At.DayOfWeek).Substring(0, 3), (Show-Time $p.At) }); Mood = 0 }
      } }),
    @('Kiosk', 'Opening the kiosk', { if (-not $env:KIOSK_RESTARTED -or -not (Test-Screen)) { Start-Screen }; $S.Screen = $true; Add-Log 'Kiosk is live'; @{ Text = 'Opening'; Mood = 0 } })
  )
  $S.Boot = @($steps | ForEach-Object { $_[1] })
  for ($i = 1; $i -le 5; $i++) { Show-Rows (Get-LogoRows $i); Start-Sleep -Milliseconds 60 }
  $show = Open-Show @($steps | ForEach-Object { $_[0] })
  for ($i = 0; $i -lt $steps.Count; $i++) {
    $S.BootAt = $i; Show-Rows (Get-BootRows 5); Start-Sleep -Milliseconds 300
    $said = $null
    try { $said = @(& $steps[$i][2])[-1] } catch { Add-Log "Start-up step failed: $($steps[$i][1])" }
    if ($show) { try { if ($said) { [LbgKiosk.Show]::Done($i, $said.Text, $said.Mood) } else { [LbgKiosk.Show]::Done($i, 'Problem', 1) } } catch { } }
  }
  $S.Screen = $true
  if ($show) {                                        # let the kiosk load underneath, then fade into it
    try {
      [LbgKiosk.Show]::Verify()
      for ($i = 0; $i -lt 32 -and (Get-ScreenWindow) -eq [IntPtr]::Zero; $i++) { Start-Sleep -Milliseconds 250 }
      Start-Sleep -Milliseconds 1200
      [LbgKiosk.Show]::Front((Get-ScreenWindow))
      [LbgKiosk.Show]::Finish(12000)
      [LbgKiosk.Show]::Front((Get-ScreenWindow))
      if ([LbgKiosk.Show]::Broken) { Add-Log 'The start-up screen had a problem' }
    } catch { }
  }
  $S.BootAt = $S.Boot.Count; Show-Rows (Get-BootRows 5); Start-Sleep -Milliseconds 500
  $S.NextLook = (Get-Date).AddSeconds(8)
}
function Step-Watchdog {
  $t = Get-Date
  if ($t -ge $S.NextLook) { Watch-Kiosk; $S.NextLook = (Get-Date).AddSeconds(3) }
  if ($t -ge $S.NextKeys) { Start-KeyBlock; $S.NextKeys = (Get-Date).AddSeconds(30) }
  if ($SC.Run) { Step-ScannerReset }
  elseif ($t -ge $SC.Next) { Update-Keyboards }
  elseif ($t -ge $SC.NextTask) { [void](Test-ResetTask) }
  if ($S.Order) { Step-Order; return }
  $now = (Get-Date) + $S.Offset
  $p = Step-Power $now
  if ($p.State -ne 'off' -and ((Get-Date) -ge $S.NextPoll -or $p.State -ne $S.Sent)) {      # Stop-Kiosk reports 'off' itself
    Sync-Nova $p.State $p.Left
    $now = (Get-Date) + $S.Offset
    $p = Step-Power $now
    $soon = $p.At -and [Math]::Abs(($p.At - $now).TotalSeconds) -lt 130
    $S.NextPoll = (Get-Date).AddSeconds($(if ($soon -or $p.State -in 'hold', 'count') { 2 } else { 5 }))
    if ($S.Order) { Step-Order; return }
  }
  if ($p.State -eq 'off') { Stop-Kiosk; return }
  Show-Rows (Get-Rows $p $now (Get-Height))
}
# A Restart / Shut down from Nova: count down where the student can see it, then do it.
function Step-Order {
  $left = ($S.Order.Ends - (Get-Date)).TotalSeconds
  if ($left -le 0) { Complete-Order; return }
  if ((Get-Date) -ge $S.NextPoll -or $S.Sent -ne 'order') {
    Sync-Nova 'order' $left
    $S.NextPoll = (Get-Date).AddSeconds(1.5)
    if (-not $S.Order) { return }
  }
  Show-Rows (Get-OrderRows $S.Order.Do $left)
}
function Complete-Order {
  Sync-Nova 'order' 0                                  # one last look: staff may have just called it off
  if (-not $S.Order -or $S.Server) { $S.Order = $null; return }
  $what = $S.Order.Do; $S.LastOrder = $S.Order.Id; $S.Order = $null
  try { [IO.File]::WriteAllText($K.DoneFile, $S.LastOrder) } catch { }
  Sync-Nova 'going' 0
  Add-Log $(if ($what -eq 'restart') { 'Restarting' } else { 'Shutting down' })
  for ($i = 0; $i -lt 12; $i++) { Show-Rows $(if ($what -eq 'restart') { Get-ByeRows 'B E   R I G H T   B A C K' 'This PC is restarting.' } else { Get-ByeRows 'S E E   Y A' }); Start-Sleep -Milliseconds 300 }
  $code = Stop-ThisPC $(if ($what -eq 'restart') { '/r' } else { '/s' })
  Start-Sleep -Seconds 60
  Add-Log "Windows would not $(if ($what -eq 'restart') { 'restart' } else { 'shut down' }) (code $code)"
  Sync-Nova 'failed' 0
  $S.NextPoll = (Get-Date).AddSeconds(60)
}
function Stop-Kiosk {
  # One last look: staff may have just said "keep it on", or a student may have just started.
  Sync-Nova 'count' 0
  $p = Step-Power ((Get-Date) + $S.Offset)
  if ($p.State -ne 'off' -or $S.Server) { return }
  Sync-Nova 'off' 0
  Add-Log 'Turning off for the night'
  for ($i = 0; $i -lt 16; $i++) { Show-Rows (Get-ByeRows); Start-Sleep -Milliseconds 300 }
  $code = Stop-ThisPC
  Start-Sleep -Seconds 60
  # Still here a minute later: Windows refused. Say so, and carry on as a kiosk.
  Add-Log "Windows would not turn off (code $code)"
  Sync-Nova 'failed' 0
  $S.Armed = $null; $S.Ends = $null; $S.NextPoll = (Get-Date).AddSeconds(60)
}

# LionByteGG Nova - the kiosk set-up window. Nova adds this file to the watchdog inside every downloaded
# launcher (.bat). It is what people see when they run the file they downloaded:
#   "Are you sure?"  No = close, nothing is changed.
#                    Yes = put the launcher in this PC's Startup folder, set up Reset scanner (Windows asks for
#                          admin permission once), then restart the PC after 10 seconds.
# From then on the launcher runs from the Startup folder, where this window is skipped.
# Keep it plain ASCII, and never start a line with a colon.
$Z = @{ Win = $null; Stage = 'ask'; Step = 0; Next = [DateTime]::MaxValue; Ends = $null; Preview = $false; File = ''; Skin = ''
        Admin = $null; AdminUntil = $null; AdminAsked = $false; ScanWarn = $false }
$Z.Skin = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
  Title="LionByteGG Kiosk Setup" Width="700" SizeToContent="Height" WindowStyle="None" AllowsTransparency="True" Background="Transparent"
  ResizeMode="NoResize" WindowStartupLocation="CenterScreen" Topmost="True" FontFamily="Segoe UI" UseLayoutRounding="True" SnapsToDevicePixels="True" Opacity="0">
 <Window.Resources>
  <LinearGradientBrush x:Key="GoldFill" StartPoint="0,0" EndPoint="0,1"><GradientStop Color="#FBE3A1" Offset="0"/><GradientStop Color="#E0B862" Offset="0.5"/><GradientStop Color="#B4863A" Offset="1"/></LinearGradientBrush>
  <LinearGradientBrush x:Key="Fade" StartPoint="0,0" EndPoint="1,0"><GradientStop Color="#00E8C26A" Offset="0"/><GradientStop Color="#E8C26A" Offset="0.5"/><GradientStop Color="#00E8C26A" Offset="1"/></LinearGradientBrush>
  <Style x:Key="Btn" TargetType="Button">
   <Setter Property="Height" Value="54"/><Setter Property="FontSize" Value="16"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Cursor" Value="Hand"/><Setter Property="Padding" Value="26,0"/>
   <Setter Property="Background" Value="#10FFFFFF"/><Setter Property="BorderBrush" Value="#33FFFFFF"/><Setter Property="Foreground" Value="#E7E5DE"/><Setter Property="FocusVisualStyle" Value="{x:Null}"/>
   <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button">
    <Border x:Name="Box" CornerRadius="13" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" BorderThickness="1.4" Padding="{TemplateBinding Padding}"><Grid><ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/></Grid></Border>
    <ControlTemplate.Triggers>
     <Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="Box" Property="BorderBrush" Value="#CFB991"/></Trigger>
     <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="Box" Property="BorderBrush" Value="#FBE3A1"/><Setter TargetName="Box" Property="Opacity" Value="0.9"/></Trigger>
     <Trigger Property="IsPressed" Value="True"><Setter TargetName="Box" Property="Opacity" Value="0.7"/></Trigger>
    </ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter>
  </Style>
  <Style x:Key="BtnGold" TargetType="Button" BasedOn="{StaticResource Btn}"><Setter Property="Background" Value="{StaticResource GoldFill}"/><Setter Property="BorderBrush" Value="#00000000"/><Setter Property="Foreground" Value="#1B1706"/></Style>
  <Style x:Key="Head" TargetType="TextBlock"><Setter Property="FontSize" Value="25"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Foreground" Value="#F6F4EE"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/></Style>
  <Style x:Key="Say" TargetType="TextBlock"><Setter Property="FontSize" Value="16.5"/><Setter Property="Foreground" Value="#AEB4C8"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="LineHeight" Value="25"/><Setter Property="Margin" Value="0,12,0,0"/></Style>
  <Style x:Key="Item" TargetType="TextBlock"><Setter Property="FontSize" Value="15.5"/><Setter Property="Foreground" Value="#DEDCD4"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="VerticalAlignment" Value="Center"/></Style>
  <Style x:Key="Dot" TargetType="Ellipse"><Setter Property="Width" Value="7"/><Setter Property="Height" Value="7"/><Setter Property="Fill" Value="#E8C26A"/><Setter Property="Margin" Value="2,9,15,0"/><Setter Property="VerticalAlignment" Value="Top"/></Style>
 </Window.Resources>
 <Window.Triggers><EventTrigger RoutedEvent="Window.Loaded"><BeginStoryboard><Storyboard>
  <DoubleAnimation Storyboard.TargetProperty="Opacity" From="0" To="1" Duration="0:0:0.28"/>
  <DoubleAnimation Storyboard.TargetName="Lift" Storyboard.TargetProperty="Y" From="22" To="0" Duration="0:0:0.45"><DoubleAnimation.EasingFunction><CubicEase EasingMode="EaseOut"/></DoubleAnimation.EasingFunction></DoubleAnimation>
  <DoubleAnimation Storyboard.TargetName="Shine" Storyboard.TargetProperty="X" From="-1" To="1.4" Duration="0:0:3.2" RepeatBehavior="Forever"/>
 </Storyboard></BeginStoryboard></EventTrigger></Window.Triggers>
 <Grid Margin="36"><Grid.RenderTransform><TranslateTransform x:Name="Lift"/></Grid.RenderTransform>
  <Border CornerRadius="22" Background="#0B0E17"><Border.Effect><DropShadowEffect BlurRadius="34" ShadowDepth="6" Opacity="0.75" Color="Black"/></Border.Effect></Border>
  <Border CornerRadius="22" BorderBrush="#59CFB991" BorderThickness="1.4">
   <Border.Background><LinearGradientBrush StartPoint="0.3,0" EndPoint="0.7,1"><GradientStop Color="#16214A" Offset="0"/><GradientStop Color="#0E1226" Offset="0.4"/><GradientStop Color="#07080D" Offset="1"/></LinearGradientBrush></Border.Background>
   <Grid ClipToBounds="True">
    <Rectangle Height="2" VerticalAlignment="Top" Margin="70,0" Fill="{StaticResource Fade}"/>
    <Ellipse Width="430" Height="270" VerticalAlignment="Top" Margin="0,-60,0,0" IsHitTestVisible="False"><Ellipse.Fill><RadialGradientBrush><GradientStop Color="#30E8C26A" Offset="0"/><GradientStop Color="#00E8C26A" Offset="1"/></RadialGradientBrush></Ellipse.Fill></Ellipse>
    <StackPanel Margin="46,36,46,40">
     <Viewbox Height="92" HorizontalAlignment="Center"><Canvas Width="590" Height="660"><Canvas.RenderTransform><TranslateTransform X="295" Y="328"/></Canvas.RenderTransform>
      <Path Data="M0,-318 L-275,67 L275,67 Z" Stroke="#E8C26A" StrokeThickness="14" StrokeLineJoin="Round"/>
      <Path Data="M0,-193 L-275,192 L275,192 Z" Stroke="#E8C26A" StrokeThickness="14" StrokeLineJoin="Round"/>
      <Path Data="M0,-71 L-280,318 L280,318 Z" Fill="{StaticResource GoldFill}"/>
     </Canvas></Viewbox>
     <TextBlock HorizontalAlignment="Center" Margin="0,18,0,0" FontSize="30" FontWeight="Black" Text="L&#x200A;I&#x200A;O&#x200A;N&#x200A;B&#x200A;Y&#x200A;T&#x200A;E&#x200A;G&#x200A;G">
      <TextBlock.Foreground><LinearGradientBrush StartPoint="0,0" EndPoint="1,0.15"><LinearGradientBrush.RelativeTransform><TranslateTransform x:Name="Shine"/></LinearGradientBrush.RelativeTransform>
       <GradientStop Color="#E8C26A" Offset="0.3"/><GradientStop Color="#FFFDF4" Offset="0.5"/><GradientStop Color="#E8C26A" Offset="0.7"/></LinearGradientBrush></TextBlock.Foreground></TextBlock>
     <StackPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,4,0,0">
      <Rectangle Width="60" Height="1" Fill="#66CFB991"/><TextBlock Margin="16,0" FontSize="12.5" FontWeight="SemiBold" Foreground="#CFB991" Text="K&#x2009;I&#x2009;O&#x2009;S&#x2009;K &#x2009; S&#x2009;E&#x2009;T&#x2009;U&#x2009;P"/><Rectangle Width="60" Height="1" Fill="#66CFB991"/>
     </StackPanel>

     <Grid Margin="0,30,0,0" MinHeight="420">
      <StackPanel x:Name="PageAsk">
       <TextBlock Style="{StaticResource Head}" Text="Are you sure you want to run this program?"/>
       <TextBlock Style="{StaticResource Say}" Foreground="#E8D5A8" Text="Installing this program will completely turn this machine into a kiosk."/>
       <Border Margin="0,24,0,0" Padding="22,18" CornerRadius="15" Background="#0AFFFFFF" BorderBrush="#1FFFFFFF" BorderThickness="1"><StackPanel>
        <StackPanel Orientation="Horizontal" Margin="0,0,0,12"><TextBlock FontSize="15.5" Foreground="#8F95AB" Text="This PC will become  "/><TextBlock x:Name="Kiosk" FontSize="15.5" FontWeight="SemiBold" Foreground="#E8D5A8"/></StackPanel>
        <DockPanel><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The kiosk opens every time this PC turns on."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The desktop, taskbar and Windows key are locked."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="Windows asks for admin permission once, so staff can reset the card scanner from Nova."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="This PC restarts when setup is done, so save your work first."/></DockPanel>
       </StackPanel></Border>
       <Grid Margin="0,26,0,0"><Grid.ColumnDefinitions><ColumnDefinition Width="2*"/><ColumnDefinition Width="16"/><ColumnDefinition Width="3*"/></Grid.ColumnDefinitions>
        <Button x:Name="BtnNo" Grid.Column="0" Style="{StaticResource Btn}" IsCancel="True" Content="No, cancel"/>
        <Button x:Name="BtnYes" Grid.Column="2" Style="{StaticResource BtnGold}" Content="Yes, set up this kiosk"/>
       </Grid>
      </StackPanel>

      <StackPanel x:Name="PageWork" Visibility="Collapsed">
       <TextBlock Style="{StaticResource Head}" Text="Setting up this kiosk"/>
       <TextBlock Style="{StaticResource Say}" Text="This only takes a few seconds."/>
       <StackPanel Margin="0,26,0,0">@@ROWS@@</StackPanel>
      </StackPanel>

      <StackPanel x:Name="PageCount" Visibility="Collapsed">
       <Grid Width="148" Height="148" HorizontalAlignment="Center">
        <Ellipse Stroke="#1FFFFFFF" StrokeThickness="7"/><Path x:Name="Ring" Stroke="{StaticResource GoldFill}" StrokeThickness="7" StrokeStartLineCap="Round" StrokeEndLineCap="Round"/>
        <TextBlock x:Name="Left" FontSize="58" FontWeight="Bold" Foreground="#FBE3A1" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-6,0,0" Text="10"/>
       </Grid>
       <TextBlock x:Name="CountHead" Style="{StaticResource Head}" Margin="0,24,0,0" FontSize="21"/>
       <TextBlock x:Name="CountSay" Style="{StaticResource Say}"/>
       <Button x:Name="BtnNow" Style="{StaticResource Btn}" Margin="0,24,0,0" HorizontalAlignment="Center" Content="Restart now"/>
      </StackPanel>

      <StackPanel x:Name="PageOops" Visibility="Collapsed" VerticalAlignment="Center">
       <Grid Width="84" Height="84" HorizontalAlignment="Center"><Ellipse Fill="#22FBBF24" Stroke="#88FBBF24" StrokeThickness="2"/><TextBlock Text="!" FontSize="44" FontWeight="Bold" Foreground="#FBBF24" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-5,0,0"/></Grid>
       <TextBlock x:Name="OopsHead" Style="{StaticResource Head}" Margin="0,22,0,0" Text="Setup didn't finish"/>
       <TextBlock x:Name="Why" Style="{StaticResource Say}"/>
       <StackPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,28,0,0"><Button x:Name="BtnShut" Style="{StaticResource Btn}" Width="150" Content="Close"/><Button x:Name="BtnAgain" Style="{StaticResource BtnGold}" Margin="14,0,0,0" Width="180" Content="Try again"/></StackPanel>
      </StackPanel>
     </Grid>
    </StackPanel>
   </Grid>
  </Border>
 </Grid>
</Window>
'@
$Z.Row = @'
<Border x:Name="Line{0}" Margin="0,0,0,11" Padding="18,15" CornerRadius="14" Background="#08FFFFFF" BorderBrush="#1FFFFFFF" BorderThickness="1.2" Opacity="0.45"><DockPanel>
 <Grid Width="30" Height="30" Margin="0,0,16,0"><Ellipse x:Name="Disc{0}" Fill="#10FFFFFF" Stroke="#24FFFFFF" StrokeThickness="1.2"/>
  <Ellipse x:Name="Spin{0}" Width="16" Height="16" Stroke="#E8D5A8" StrokeThickness="2.2" StrokeDashArray="14 8" RenderTransformOrigin="0.5,0.5" Visibility="Hidden"><Ellipse.RenderTransform><RotateTransform x:Name="Turn{0}"/></Ellipse.RenderTransform>
   <Ellipse.Triggers><EventTrigger RoutedEvent="Ellipse.Loaded"><BeginStoryboard><Storyboard><DoubleAnimation Storyboard.TargetName="Turn{0}" Storyboard.TargetProperty="Angle" From="0" To="360" Duration="0:0:0.8" RepeatBehavior="Forever"/></Storyboard></BeginStoryboard></EventTrigger></Ellipse.Triggers></Ellipse>
  <Path x:Name="Yep{0}" Data="M8,15.5 L13,20.5 L22.5,10" Stroke="#34D399" StrokeThickness="2.8" StrokeStartLineCap="Round" StrokeEndLineCap="Round" StrokeLineJoin="Round" Visibility="Hidden"/>
  <TextBlock x:Name="Hey{0}" Text="!" FontSize="18" FontWeight="Bold" Foreground="#FBBF24" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-2,0,0" Visibility="Hidden"/></Grid>
 <StackPanel VerticalAlignment="Center"><TextBlock FontSize="17" FontWeight="SemiBold" Foreground="#F3F1EA" Text="{1}"/>
  <TextBlock x:Name="Note{0}" FontSize="13.5" Foreground="#E8C987" TextWrapping="Wrap" Margin="0,3,0,0" Visibility="Collapsed"/></StackPanel></DockPanel></Border>
'@

# ------------------------------------------------------------------ Reset scanner
# The card scanner is a plain USB keyboard to Windows. To turn it off and on again from Nova, the kiosk's
# watchdog starts a Windows task that runs as Windows itself (SYSTEM): a normal account can't restart
# devices. Making that task needs admin permission, so setup asks Windows for it once (the UAC prompt).
# $Z.ResetCode is the task's script, saved in C:\Program Files\LionByteGG (only admins can change it).
# $Z.AdminCode is what runs with that permission. Both keep to plain ASCII.
$Z.ResetCode = @'
# LionByteGG kiosk - card scanner reset. Runs as Windows itself (SYSTEM) from the task "LionByteGG Scanner Reset",
# which the kiosk's watchdog starts when staff press Reset scanner in Nova. It turns the scanner's USB device off
# and on again, like unplugging it. Which one: C:\ProgramData\LionByteGG\scanner-ask.txt holds its vendor:product
# id, or ALL (every USB keyboard). Nothing else from that file is used. The answer goes in scanner-result.txt here.
$ErrorActionPreference = 'Continue'
$out = Join-Path $PSScriptRoot 'scanner-result.txt'
function Save-Result([string]$t) { try { [IO.File]::WriteAllText($out, $t + ' ' + (Get-Date).ToString('s')) } catch { } }
$want = 'ALL'
try {
  $f = [IO.File]::OpenRead((Join-Path $env:ProgramData 'LionByteGG\scanner-ask.txt'))
  try { $b = New-Object byte[] 32; $n = $f.Read($b, 0, 32) } finally { $f.Close() }
  $t = [Text.Encoding]::ASCII.GetString($b, 0, $n).Trim().ToUpper()
  if ($t -match '^[0-9A-F]{4}:[0-9A-F]{4}$') { $want = $t }
} catch { }
$ids = @{}
foreach ($d in @(Get-PnpDevice -Class Keyboard -PresentOnly -ErrorAction SilentlyContinue)) {
  if ([string]$d.InstanceId -match '^HID\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})') {
    $v = ('{0}:{1}' -f $Matches[1], $Matches[2]).ToUpper()
    if ($want -eq 'ALL' -or $want -eq $v) { $ids[$v] = $true }
  }
}
if ($ids.Count -eq 0) { Save-Result 'missing'; exit 0 }
$all = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue)
$ok = 0; $bad = 0
foreach ($v in @($ids.Keys)) {
  $vp = 'VID_{0}&PID_{1}' -f $v.Substring(0, 4), $v.Substring(5, 4)
  $usb = @($all | Where-Object { [string]$_.InstanceId -like "USB\$vp\*" })                  # the USB device itself
  if (-not $usb) { $usb = @($all | Where-Object { [string]$_.InstanceId -like "USB\$vp&*" }) }   # or its parts
  if (-not $usb) { $usb = @($all | Where-Object { [string]$_.InstanceId -like "HID\$vp*" }) }
  foreach ($u in $usb) {
    $id = [string]$u.InstanceId
    & pnputil.exe /restart-device "$id" 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) { $ok++; continue }
    try { Disable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction Stop; Start-Sleep -Seconds 2; Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction Stop; $ok++ }
    catch { $bad++; try { Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction SilentlyContinue } catch { } }
  }
}
Save-Result $(if ($ok -gt 0 -and $bad -eq 0) { "ok $ok" } else { "fail $ok/$($ok + $bad)" })
'@
$Z.AdminCode = @'
$ErrorActionPreference = 'Stop'
try {
  $dir = Join-Path $env:ProgramFiles 'LionByteGG'
  [void][IO.Directory]::CreateDirectory($dir)
  $file = Join-Path $dir 'scanner-reset.ps1'
  if ([IO.File]::Exists($file)) { [IO.File]::Delete($file) }
  [IO.File]::WriteAllText($file, [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('@@CODE@@')))
  $ask = Join-Path $env:ProgramData 'LionByteGG'
  [void][IO.Directory]::CreateDirectory($ask)
  & icacls.exe $ask /grant '*S-1-5-32-545:(OI)(CI)M' 2>&1 | Out-Null
  $xml = @"
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
 <RegistrationInfo><Author>LionByteGG Nova</Author><Description>LionByteGG kiosk: turns the card scanner off and on again when staff press Reset scanner in Nova.</Description></RegistrationInfo>
 <Principals><Principal id="Author"><UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel></Principal></Principals>
 <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><AllowHardTerminate>true</AllowHardTerminate><StartWhenAvailable>false</StartWhenAvailable><AllowStartOnDemand>true</AllowStartOnDemand><Enabled>true</Enabled><Hidden>false</Hidden><ExecutionTimeLimit>PT2M</ExecutionTimeLimit><Priority>5</Priority></Settings>
 <Actions Context="Author"><Exec><Command>powershell.exe</Command><Arguments>-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "$file"</Arguments></Exec></Actions>
</Task>
"@
  $svc = New-Object -ComObject Schedule.Service
  $svc.Connect()
  $def = $svc.NewTask(0)
  $def.XmlText = $xml
  $sddl = 'D:(A;;FA;;;SY)(A;;FA;;;BA)(A;;GRGX;;;AU)'
  $task = $svc.GetFolder('\').RegisterTaskDefinition('LionByteGG Scanner Reset', $def, 6, 'SYSTEM', $null, 5, $sddl)
  try { $task.SetSecurityDescriptor($sddl, 0) } catch { }
  exit 0
} catch { exit 1 }
'@

# ------------------------------------------------------------------ the real work
# Both give back '' when all is well, or the reason it didn't work.
function Test-SetupPC {
  if ($Z.Preview) { return '' }
  $mine = "This PC runs Nova, so it can't be turned into a kiosk. Run this file on the kiosk PC instead."
  if ($S.Server -or (Test-NovaHere)) { return $mine }
  if (-not $K.Browser) { return 'Google Chrome is not on this PC. Install it, then try again.' }
  $ans = Get-Reply 'setup' 0
  if (-not $ans -or -not $ans.success) { return "Nova didn't answer. Check that this PC is on the arena network, then try again." }
  if ($ans.server) { return $mine }
  return ''
}
function Test-NovaHere {
  try {
    $to = ([Uri]$K.Base).Host
    $here = @([Net.Dns]::GetHostAddresses([Net.Dns]::GetHostName()) | ForEach-Object { $_.IPAddressToString }) + @('127.0.0.1', '::1')
    foreach ($ip in [Net.Dns]::GetHostAddresses($to)) { if ($here -contains $ip.IPAddressToString) { return $true } }
  } catch { }
  return $false
}
function Get-StartupFolder { [Environment]::GetFolderPath('Startup') }
# Reset scanner: ask Windows for admin permission (its UAC prompt) and make the task. Gives back the
# process doing it, or $null when permission wasn't given.
function Start-ScannerSetup {
  $code = $Z.AdminCode.Replace('@@CODE@@', [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Z.ResetCode)))
  $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
  try { return Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -PassThru -ArgumentList '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-EncodedCommand', $enc }
  catch { return $null }
}
function Test-ScannerTask { & schtasks.exe /query /tn 'LionByteGG Scanner Reset' 2>&1 | Out-Null; return ($LASTEXITCODE -eq 0) }
# One step of it for the window: '' while Windows is still asking or working, then 'done' or 'warn'.
# It never stops setup: without it the kiosk works, only Reset scanner doesn't.
function Step-ScannerSetup {
  if ($Z.Preview) { return 'done' }
  if (-not $Z.AdminAsked) {
    $Z.AdminAsked = $true
    $Z.Admin = Start-ScannerSetup                          # the UAC prompt is up until someone answers it
    $Z.AdminUntil = (Get-Date).AddSeconds(45)
    if (-not $Z.Admin) { return 'warn' }
    return ''
  }
  if (-not $Z.Admin.HasExited -and (Get-Date) -lt $Z.AdminUntil) { return '' }
  if (Test-ScannerTask) { return 'done' }
  return 'warn'
}
function Install-Kiosk {
  if ($Z.Preview) { return '' }
  try {
    $dir = Get-StartupFolder
    if (-not $dir -or (Split-Path $dir -Leaf) -ne 'Startup') { return "Windows didn't say where its Startup folder is. Press the Windows key and R, type shell:startup, and put this file in there yourself." }
    [void][IO.Directory]::CreateDirectory($dir)
    $name = ([string]$K.Label -replace '[^A-Za-z0-9 _-]', '').Trim() -replace ' +', '-'
    if (-not $name) { $name = 'Kiosk' }
    $Z.File = Join-Path $dir "Launch-$name.bat"
    $me = [IO.File]::ReadAllBytes($env:KIOSK_SELF)
    [IO.File]::WriteAllBytes($Z.File, $me)
    if ((New-Object IO.FileInfo $Z.File).Length -ne $me.Length) { return "The file didn't copy all the way. Check that this PC's drive isn't full, then try again." }
  } catch { return "Windows wouldn't save the file: " + $_.Exception.GetBaseException().Message }
  Remove-OldLaunchers $dir $Z.File
  if (-not [IO.File]::Exists($Z.File)) { return "The file didn't stay in the Startup folder. An antivirus may have removed it." }
  return ''
}
# Any other kiosk launcher (or shortcut to one) in the Startup folder goes, or two would start at once.
function Remove-OldLaunchers([string]$dir, [string]$keep) {
  $link = $null
  foreach ($f in @(Get-ChildItem -LiteralPath $dir -File -Force -ErrorAction SilentlyContinue)) {
    try {
      if ($f.Name -eq (Split-Path $keep -Leaf)) { continue }        # by name: Windows can spell the same folder two ways
      $look = $f.FullName
      if ($f.Extension -eq '.lnk') { if (-not $link) { $link = New-Object -ComObject WScript.Shell }; $look = $link.CreateShortcut($f.FullName).TargetPath }
      if ($look -notmatch '\.(bat|cmd)$' -or -not [IO.File]::Exists($look)) { continue }
      if ([IO.File]::ReadAllText($look).Contains('LionByteGG Nova - ' + 'Kiosk Lockdown')) { Remove-Item -LiteralPath $f.FullName -Force -ErrorAction Stop }
    } catch { }
  }
}

# ------------------------------------------------------------------ the window
function Get-Part([string]$n) { $Z.Win.FindName($n) }
function Show-Page([string]$n) { foreach ($pg in 'Ask', 'Work', 'Count', 'Oops') { (Get-Part "Page$pg").Visibility = $(if ($pg -eq $n) { 'Visible' } else { 'Collapsed' }) } }
function Show-Line([int]$i, [string]$how, [string]$note = '') {       # 'wait', 'run', 'done' or 'warn' (done, with a heads-up)
  $line = Get-Part "Line$i"; if (-not $line) { return }
  $line.Opacity = $(if ($how -eq 'wait') { 0.45 } else { 1 })
  $line.BorderBrush = $(if ($how -eq 'done') { '#5534D399' } elseif ($how -eq 'warn') { '#77FBBF24' } elseif ($how -eq 'run') { '#77CFB991' } else { '#1FFFFFFF' })
  (Get-Part "Disc$i").Fill = $(if ($how -eq 'done') { '#2834D399' } elseif ($how -eq 'warn') { '#22FBBF24' } else { '#10FFFFFF' })
  (Get-Part "Spin$i").Visibility = $(if ($how -eq 'run') { 'Visible' } else { 'Hidden' })
  (Get-Part "Yep$i").Visibility = $(if ($how -eq 'done') { 'Visible' } else { 'Hidden' })
  (Get-Part "Hey$i").Visibility = $(if ($how -eq 'warn') { 'Visible' } else { 'Hidden' })
  $say = Get-Part "Note$i"; $say.Text = $note; $say.Visibility = $(if ($note) { 'Visible' } else { 'Collapsed' })
}
function Show-Oops([string]$why, [bool]$again = $true, [string]$head = "Setup didn't finish") {
  $Z.Stage = 'oops'; (Get-Part 'Why').Text = $why; (Get-Part 'OopsHead').Text = $head
  (Get-Part 'BtnAgain').Visibility = $(if ($again) { 'Visible' } else { 'Collapsed' })
  Show-Page 'Oops'; [void](Get-Part 'BtnShut').Focus()
}
function Start-Work {
  $Z.Stage = 'work'; $Z.Step = 0; $Z.Next = (Get-Date).AddSeconds(0.9); $Z.AdminAsked = $false; $Z.Admin = $null; $Z.ScanWarn = $false
  Show-Line 0 'run'; Show-Line 1 'wait'; Show-Line 2 'wait'; Show-Line 3 'wait'; Show-Page 'Work'
}
function Step-Setup {
  $t = Get-Date
  if ($Z.Stage -eq 'work' -and $t -ge $Z.Next) {
    if ($Z.Step -eq 2) {
      $how = Step-ScannerSetup
      if (-not $how) { return }
      $Z.ScanWarn = ($how -eq 'warn')
      Show-Line 2 $how $(if ($Z.ScanWarn) { "Skipped: Windows didn't get the admin OK. The kiosk works; only Reset scanner won't. Run this file again to add it." } else { '' })
    } else {
      $why = $(if ($Z.Step -eq 0) { Test-SetupPC } elseif ($Z.Step -eq 1) { Install-Kiosk } else { '' })
      if ($why) { Show-Oops $why ($why -notlike 'This PC runs Nova*'); return }
      Show-Line $Z.Step 'done'
    }
    $Z.Step++; $Z.Next = (Get-Date).AddSeconds($(if ($Z.ScanWarn -and $Z.Step -eq 3) { 3.5 } else { 0.9 }))
    if ($Z.Step -le 3) { Show-Line $Z.Step 'run' }
    if ($Z.Step -eq 4) { $Z.Stage = 'finish' }
  }
  elseif ($Z.Stage -eq 'finish' -and $t -ge $Z.Next) { $Z.Stage = 'count'; $Z.Ends = $t.AddSeconds(10); Show-Page 'Count' }
  if ($Z.Stage -eq 'count') {
    $left = ($Z.Ends - (Get-Date)).TotalSeconds; $n = [int][Math]::Max(0, [Math]::Ceiling($left))
    (Get-Part 'Left').Text = [string]$n
    (Get-Part 'CountHead').Text = 'This PC will restart in {0} second{1} to finalize the setup.' -f $n, $(if ($n -eq 1) { '' } else { 's' })
    Show-Ring ([Math]::Max(0.0, $left / 10))
    if ($left -le 0) { Complete-Setup }
  }
}
function Show-Ring([double]$part) {
  $r = 70.5; $mid = 74; $a = [Math]::PI * 2 * [Math]::Min(0.9999, $part)
  $inv = [Globalization.CultureInfo]::InvariantCulture
  $ring = [string]::Format($inv, 'M{0},{1} A{2},{2} 0 {3} 1 {4:0.###},{5:0.###}', $mid, ($mid - $r), $r, $(if ($part -gt 0.5) { 1 } else { 0 }), ($mid + $r * [Math]::Sin($a)), ($mid - $r * [Math]::Cos($a)))
  (Get-Part 'Ring').Data = [Windows.Media.Geometry]::Parse($ring)
}
function Complete-Setup {
  $Z.Stage = 'gone'
  if ($Z.Preview) { Show-Oops 'Nothing was installed and this PC is not restarting.' $false 'That was the preview'; return }
  (Get-Part 'BtnNow').Visibility = 'Hidden'; (Get-Part 'CountHead').Text = 'Restarting this PC...'; (Get-Part 'CountSay').Text = ''
  $Z.Win.Dispatcher.Invoke([Action] { }, 'ApplicationIdle')          # draw that before Windows starts closing things
  $code = Stop-ThisPC '/r'
  if ($code -ne 0) { Show-Oops "The kiosk is installed, but Windows wouldn't restart. Restart this PC yourself to finish." $false 'Almost done' }
}
function Show-Setup {
  Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
  $rows = ''; $i = 0
  foreach ($say in 'Checking this PC', 'Adding the kiosk to Windows startup', 'Setting up Reset scanner', 'Getting ready to restart') { $rows += $Z.Row.Replace('{0}', [string]$i).Replace('{1}', $say); $i++ }
  $Z.Win = [Windows.Markup.XamlReader]::Parse($Z.Skin.Replace('@@ROWS@@', $rows))
  $area = [Windows.SystemParameters]::WorkArea        # a small screen gets a smaller window
  $fit = [Math]::Min(1.0, [Math]::Min(($area.Height - 30) / 776, ($area.Width - 8) / 700))
  if ($fit -lt 1) { $Z.Win.Content.LayoutTransform = New-Object Windows.Media.ScaleTransform $fit, $fit; $Z.Win.Width = 700 * $fit }
  (Get-Part 'Kiosk').Text = [string]$K.Label
  (Get-Part 'CountSay').Text = 'When it turns back on, it will open as ' + [string]$K.Label + '.'
  (Get-Part 'BtnNo').Add_Click({ $Z.Win.Close() })
  (Get-Part 'BtnShut').Add_Click({ $Z.Win.Close() })
  (Get-Part 'BtnYes').Add_Click({ Start-Work })
  (Get-Part 'BtnAgain').Add_Click({ Start-Work })
  (Get-Part 'BtnNow').Add_Click({ if ($Z.Stage -eq 'count') { $Z.Ends = Get-Date } })
  $Z.Win.Add_MouseLeftButtonDown({ try { $Z.Win.DragMove() } catch { } })
  $Z.Win.Add_Closing({ param($o, $a) if ($Z.Stage -notin 'ask', 'oops', 'gone') { $a.Cancel = $true } })
  $Z.Win.Add_ContentRendered({ [void]$Z.Win.Activate(); [void](Get-Part 'BtnNo').Focus() })
  $clock = New-Object Windows.Threading.DispatcherTimer
  $clock.Interval = [TimeSpan]::FromMilliseconds(40)
  $clock.Add_Tick({ try { Step-Setup } catch { Show-Oops $_.Exception.Message } })
  $clock.Start()
  try { [void]$Z.Win.ShowDialog() } finally { $clock.Stop() }
}
# The same thing with plain Windows boxes, for a PC that can't show the window above.
function Show-SetupPlain {
  Add-Type -AssemblyName System.Windows.Forms
  $ask = [Windows.Forms.MessageBox]; $title = 'LionByteGG Kiosk Setup'
  $ok = $ask::Show("Are you sure you want to run this program?`n`nInstalling this program will completely turn this machine into a kiosk.", $title, 'YesNo', 'Warning', 'Button2')
  if ("$ok" -ne 'Yes') { return }
  $why = Test-SetupPC; if (-not $why) { $why = Install-Kiosk }
  if ($why) { [void]$ask::Show($why, $title, 'OK', 'Warning'); return }
  if (-not $Z.Preview) {                                 # Reset scanner: Windows asks for admin permission once
    $p = Start-ScannerSetup
    if ($p) { try { [void]$p.WaitForExit(45000) } catch { } }
    if (-not (Test-ScannerTask)) { [void]$ask::Show("The kiosk is set up, but Reset scanner isn't: Windows didn't get the admin OK. Run this file again to add it.", $title, 'OK', 'Information') }
  }
  [void]$ask::Show("Setup is done. Click OK and this PC will restart in 10 seconds to finalize the setup.", $title, 'OK', 'Information')
  if (-not $Z.Preview) { Start-Sleep -Seconds 10; [void](Stop-ThisPC '/r') }
}
function Start-Setup {
  try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }
  try { Show-Setup } catch { if ($Z.Stage -eq 'ask') { Show-SetupPlain } }
}
# --- main ---
if ($env:KIOSK_SETUP) { Start-Setup; exit 0 }
Start-Kiosk
while ($true) {
  try { Step-Watchdog } catch { Add-Log ('Problem: ' + $_.Exception.Message) }
  Start-Sleep -Milliseconds 400
}
