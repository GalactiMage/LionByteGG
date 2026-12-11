@echo off
setlocal EnableExtensions EnableDelayedExpansion
REM ==========================================================================
REM  LionByteGG Nova - Kiosk Lockdown + Watchdog
REM  1) Blocks the Windows key   2) Kills Windows Explorer (taskbar/Start)
REM  3) Opens the kiosk in Chrome --kiosk (true locked fullscreen)
REM  4) Stays open as a WATCHDOG: re-kills Explorer, relaunches the browser
REM     and keeps the Windows-key blocker alive for the whole session.
REM  5) Turns this PC off at the time set in Nova (Settings - Arena - Kiosks).
REM  Put this file in the Startup folder (Win+R, shell:startup). Nothing else goes in there.
REM  Reboot the PC to get the normal desktop back.
REM ==========================================================================

REM ---- Open in a window of our own that can go full screen (Windows Terminal can't be told to) ----
if defined KIOSK_WINDOW goto in_window
set "KIOSK_WINDOW=1"
start "" /max "%SystemRoot%\System32\conhost.exe" "%ComSpec%" /c call "%~f0" %* && exit /b 0
:in_window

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

REM ---- Chrome's folder lives in AppData. It used to be made next to this file, and Windows opens
REM      everything in the Startup folder, so File Explorer popped up every time the PC started. ----
if not exist "%LOCALAPPDATA%\LionByteGG\" mkdir "%LOCALAPPDATA%\LionByteGG" >nul 2>&1
if exist "%~dp0.kiosk-profile\" if not exist "%PROFILE%\" move "%~dp0.kiosk-profile" "%PROFILE%" >nul 2>&1
if exist "%~dp0.kiosk-profile\" if exist "%PROFILE%\Local State" rd /s /q "%~dp0.kiosk-profile" >nul 2>&1
if exist "%~dp0.kiosk-profile-power-*.json" del /q "%~dp0.kiosk-profile-power-*.json" >nul 2>&1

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
#  - plays the start-up show (kiosk_show.cs, also added by Nova) the first time it runs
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
  $u = '{0}/api/arena/kiosk/{1}/launcher?v=3&pc={2}&state={3}&left={4}' -f $K.Base, $K.Id, [Uri]::EscapeDataString([string]$K.Pc), $state, [int][Math]::Ceiling($left)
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
  if ($h -ge 28) { ''; Get-Logo; ''; Middle (Paint Dim 'K I O S K   W A T C H D O G') $W; '' }
  $live = $(if ($p.State -eq 'count') { (Paint Amber "$Dot TURNING OFF") } elseif ($S.Screen) { (Paint Green "$Dot LIVE") } else { (Paint Red "$Dot STARTING") })
  Rule $Box.TL $Box.TR ([string]$K.Label).ToUpper() $live 'Bright'
  Row
  Two (Pair 'Kiosk screen' $(if ($S.Screen) { 'Green' } else { 'Red' }) $(if ($S.Screen) { 'Running' } else { 'Opening' })) (Pair 'Windows key' 'Green' 'Blocked')
  Two (Pair 'Nova' $(if ($S.Nova) { 'Green' } else { 'Red' }) $(if ($S.Nova) { 'Connected' } else { 'No answer' })) (Pair 'Desktop' 'Green' 'Hidden')
  Two (Pair 'Time' 'Gold' (Show-Time $now)) (Pair 'Running for' 'Gold' (Show-Span ((Get-Date) - $S.Started)))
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
// LionByteGG Nova - the kiosk start-up show. Nova puts this file inside every kiosk launcher (.bat).
//   1) BOOT      full-screen "LIONBYTEGG SERVICES" terminal, showing the real start-up steps
//   2) TAKEOVER  the real Windows desktop gets overrun by LionByteGG windows
//   3) EMBLEM    the LionByteGG logo, then "PC ROOM KIOSK 1 / ONLINE" while Chrome opens underneath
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
  static string Label = "KIOSK", Host = "nova", Pc = "PC";
  static double Asked = -1;                        // when the watchdog asked for the takeover
  static volatile bool Reveal;
  public static volatile bool Ready, Grabbed, Closed, Broken;
  public static string Problem = "";
  static Stopwatch Clock = new Stopwatch();
  static Show Me;
  const double LIMIT = 75;                         // the show always ends by itself after this long

  // Start the show. Comes back once it is on the screen (or after 6 seconds without it).
  public static bool Open(string label, string host, string pc, string[] names) {
    Setup(label, host, pc, names);
    Thread th = new Thread(Run);
    th.SetApartmentState(ApartmentState.STA); th.IsBackground = true; th.Start();
    Wait(delegate { return Ready; }, 6000);
    return Ready && !Broken;
  }
  public static void Setup(string label, string host, string pc, string[] names) {
    Label = label; Host = host; Pc = pc; Steps = new List<Step>();
    foreach (string n in names) Steps.Add(new Step { Name = n });
    Clock.Restart();
  }
  // mood: 0 = good, 1 = heads-up
  public static void Done(int i, string text, int mood) { if (i < Steps.Count) { Steps[i].Text = text; Steps[i].Mood = mood; Steps[i].At = Clock.Elapsed.TotalSeconds; } }
  public static bool Takeover(int ms) { Asked = Clock.Elapsed.TotalSeconds; Wait(delegate { return Grabbed; }, ms); return Grabbed; }
  public static void Finish(int ms) { Reveal = true; Wait(delegate { return false; }, ms); if (!Closed) Kill(); }
  public static void Kill() { Show m = Me; if (m != null) try { m.Dispatcher.BeginInvoke(new Action(m.Shut)); } catch { } }
  public static void Front(IntPtr h) { try { SetForegroundWindow(h); } catch { } }
  static void Wait(Func<bool> ok, int ms) { for (int i = 0; i < ms / 20 && !ok() && !Closed && !Broken; i++) Thread.Sleep(20); }

  // ------------------------------------------------------------------ the window
  public static bool Quiet;  public static int Frames;      // tests only: play it off the screen and count the frames
  Window win; DispatcherTimer grab; int stage; double stageAt; bool ending;
  BitmapSource bootPic, deskPic;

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
      w.Background = B(Bg, 1); w.Content = s; w.UseLayoutRounding = true;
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
    if (stage == 0 && t >= HackTime()) { bootPic = Snap(this, ActualWidth, ActualHeight); stage = 1; stageAt = t; }
    else if (stage == 1 && t - stageAt > 0.34) { stage = 2; Grab(); }
    else if (stage == 3 && Reveal && t - stageAt > 6.6) { stage = 4; stageAt = t; }
    else if (stage == 4) { if (t - stageAt > 0.6) { Shut(); return; } Blinds((t - stageAt) / 0.6); }
    InvalidateVisual(); Frames++;
  }

  // Step out of the way for a blink, and take a picture of the desktop for the takeover to mess up.
  void Grab() {
    try { win.Hide(); } catch { }
    grab = new DispatcherTimer(); grab.Interval = TimeSpan.FromMilliseconds(220);
    grab.Tick += delegate {
      grab.Stop();
      try {
        int w = GetSystemMetrics(0), h = GetSystemMetrics(1);
        if (!Quiet) using (System.Drawing.Bitmap b = new System.Drawing.Bitmap(w, h)) {
          using (System.Drawing.Graphics g = System.Drawing.Graphics.FromImage(b)) g.CopyFromScreen(0, 0, 0, 0, b.Size);
          IntPtr hb = b.GetHbitmap();
          try { deskPic = Imaging.CreateBitmapSourceFromHBitmap(hb, IntPtr.Zero, Int32Rect.Empty, BitmapSizeOptions.FromEmptyOptions()); deskPic.Freeze(); } finally { DeleteObject(hb); }
        }
      } catch { }
      stage = 3; stageAt = Clock.Elapsed.TotalSeconds; bootPic = null;
      InvalidateVisual();
      try { win.Show(); if (!Quiet) win.Activate(); } catch { }
      Grabbed = true;
    };
    grab.Start();
  }
  // The end: the picture breaks into strips that slide off, and the kiosk is underneath.
  void Blinds(double p) {
    try {
      IntPtr h = new WindowInteropHelper(win).Handle; RECT r; GetWindowRect(h, out r);
      int w = r.R - r.L, ht = r.B - r.T, n = 14;
      IntPtr all = CreateRectRgn(0, 0, 0, 0);
      for (int i = 0; i < n; i++) {
        double q = In((p - R(i, 5) * 0.45) / 0.55);
        int keep = (int)(w * (1 - q)); if (keep <= 0) continue;
        int x = i % 2 == 0 ? 0 : w - keep;
        IntPtr one = CreateRectRgn(x, ht * i / n, x + keep, ht * (i + 1) / n);
        CombineRgn(all, all, one, 2); DeleteObject(one);
      }
      SetWindowRgn(h, all, true);
    } catch { }
  }
  static BitmapSource Snap(Visual v, double w, double h) {
    try { RenderTargetBitmap b = new RenderTargetBitmap((int)w, (int)h, 96, 96, PixelFormats.Pbgra32); b.Render(v); b.Freeze(); return b; } catch { return null; }
  }

  // ------------------------------------------------------------------ for testing: one frame to a picture file
  public static void Picture(string file, int w, int h, int stage, double t, string desk) {
    Show s = new Show(); s.stage = stage; s.sizeW = w; s.sizeH = h; s.testT = t;
    if (desk != null) { BitmapImage d = new BitmapImage(); d.BeginInit(); d.CacheOption = BitmapCacheOption.OnLoad; d.UriSource = new Uri(desk); d.EndInit(); s.deskPic = d; }
    if (stage == 1) { Show b = new Show(); b.sizeW = w; b.sizeH = h; b.testT = 6.4; DrawingVisual bv = new DrawingVisual(); using (DrawingContext c = bv.RenderOpen()) b.Paint(c); s.bootPic = Snap(bv, w, h); }
    DrawingVisual v = new DrawingVisual();
    using (DrawingContext c = v.RenderOpen()) s.Paint(c);
    PngBitmapEncoder e = new PngBitmapEncoder(); e.Frames.Add(BitmapFrame.Create(Snap(v, w, h)));
    using (System.IO.FileStream f = System.IO.File.Create(file)) e.Save(f);
  }
  public static void TestAsk(double at) { Asked = at; }
  public static void TestDone(int i, string text, int mood, double at) { Done(i, text, mood); Steps[i].At = at; }
  double sizeW, sizeH, testT = -1;

  // ------------------------------------------------------------------ little helpers
  static Color C(string h) { return (Color)ColorConverter.ConvertFromString(h); }
  static readonly Color Bg = C("#07080d"), Panel = C("#0e0f16"), Edge = C("#2a2a36"), Ink = C("#ececf1"), Dim = C("#9a9aa6"), Mute = C("#5f5f6b"),
    Gold = C("#e8c26a"), GoldHi = C("#fbe3a1"), GoldLo = C("#b8862f"), Green = C("#4ade80"), Amber = C("#fbbf24"), Cyan = C("#19e3ff"), Pink = C("#ff2e63"), White = C("#ffffff");
  static Dictionary<uint, SolidColorBrush> brushes = new Dictionary<uint, SolidColorBrush>();
  static Brush B(Color c, double a) {
    byte al = (byte)(255 * Math.Max(0, Math.Min(1, a)));
    uint k = ((uint)al << 24) | ((uint)c.R << 16) | ((uint)c.G << 8) | c.B;
    lock (brushes) {
      SolidColorBrush b;
      if (!brushes.TryGetValue(k, out b)) { if (brushes.Count > 6000) brushes.Clear(); b = new SolidColorBrush(Color.FromArgb(al, c.R, c.G, c.B)); b.Freeze(); brushes[k] = b; }
      return b;
    }
  }
  static Color Mix(Color a, Color b, double t) {
    t = Math.Round(Math.Max(0, Math.Min(1, t)) * 24) / 24;
    return Color.FromRgb((byte)(a.R + (b.R - a.R) * t), (byte)(a.G + (b.G - a.G) * t), (byte)(a.B + (b.B - a.B) * t));
  }
  static double Cl(double x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  static double Out(double x) { x = Cl(x); return 1 - Math.Pow(1 - x, 3); }
  static double In(double x) { x = Cl(x); return x * x * x; }
  static double Pop1(double x) { x = Cl(x); double k = x - 1; return 1 + 2.4 * k * k * k + 1.4 * k * k; }      // overshoots a little, then settles
  static double R(int a, int b) {
    unchecked { uint h = (uint)(a * 374761393 + b * 668265263 + 1274126177); h = (h ^ (h >> 13)) * 1274126177; h ^= h >> 16; h *= 2246822519; h ^= h >> 13; return (h & 0xFFFFFF) / 16777216.0; }
  }
  static Pen P(Color c, double a, double w) { Pen p = new Pen(B(c, a), w); p.Freeze(); return p; }

  static GlyphTypeface Face(string fam, FontWeight w) {
    foreach (string f in new string[] { fam, "Consolas", "Segoe UI", "Arial" }) {
      GlyphTypeface g; if (new Typeface(new FontFamily(f), FontStyles.Normal, w, FontStretches.Normal).TryGetGlyphTypeface(out g)) return g;
    }
    return null;
  }
  static readonly GlyphTypeface Mono = Face("Consolas", FontWeights.Normal), MonoB = Face("Consolas", FontWeights.Bold), Ui = Face("Segoe UI", FontWeights.Normal), UiB = Face("Segoe UI", FontWeights.SemiBold), Big = Face("Segoe UI", FontWeights.Black);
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
  const string NOISE = "#%&*+=<>/\\|01XZ";
  // Letters that scramble, then lock in one by one. p: 0..1
  static string Decode(string s, double p, double t) {
    char[] r = new char[s.Length]; int k = (int)(t * 24);
    for (int i = 0; i < s.Length; i++) {
      double at = 0.1 + 0.75 * i / Math.Max(1, s.Length) + 0.15 * R(i, 3);
      r[i] = s[i] == ' ' || p >= at ? s[i] : p >= at - 0.4 ? NOISE[(int)(R(i, k) * NOISE.Length)] : ' ';
    }
    return new string(r);
  }

  double W, H, S, now;
  protected override void OnRender(DrawingContext dc) { if (ActualWidth > 10) Paint(dc); }
  void Paint(DrawingContext dc) {
    W = testT >= 0 ? sizeW : ActualWidth; H = testT >= 0 ? sizeH : ActualHeight; S = Math.Min(W, H) / 1080.0;
    now = testT >= 0 ? testT : Clock.Elapsed.TotalSeconds;
    double q = testT >= 0 ? testT : now - stageAt;
    if (stage == 4 && testT < 0) q += 6.6;
    dc.PushClip(new RectangleGeometry(new Rect(0, 0, W, H)));
    if (stage == 0) Boot(dc, now);
    else if (stage == 1) Tear(dc, q);
    else if (stage == 2) dc.DrawRectangle(Brushes.Black, null, new Rect(0, 0, W, H));
    else Hack(dc, q);
    dc.Pop();
  }

  // ------------------------------------------------------------------ 1) BOOT
  static readonly string[] Art = {
    "##7     ##7 ######7 ###7   ##7######7 ##7   ##7########7#######7 ######7  ######7 ",
    "##|     ##|##r---##7####7  ##|##r--##7L##7 ##rJL--##r--J##r----J##r----J ##r----J ",
    "##|     ##|##|   ##|##r##7 ##|######rJ L####rJ    ##|   #####7  ##|  ###7##|  ###7",
    "##|     ##|##|   ##|##|L##7##|##r--##7  L##rJ     ##|   ##r--J  ##|   ##|##|   ##|",
    "#######7##|L######rJ##| L####|######rJ   ##|      ##|   #######7L######rJL######rJ",
    "L------JL-J L-----J L-J  L---JL-----J    L-J      L-J   L------J L-----J  L-----J " };
  double Row0(int i) { return i == 0 ? 2.0 : RowEnd(i - 1); }                          // when step i starts on screen
  double RowEnd(int i) {
    double e = 2.0;
    for (int k = 0; k <= i; k++) { if (Steps[k].At < 0) return 1e9; e = Math.Max(e + 0.42, Steps[k].At); }
    return e;
  }
  double TypeTime() { if (Asked < 0 || Steps.Count == 0) return 1e9; return Math.Max(RowEnd(Steps.Count - 1) + 0.4, Asked); }
  double HackTime() { return TypeTime() + 1.25; }
  const string CMD = "takeover --everything";

  void Rain(DrawingContext dc, double t, double alpha, Color head, Color body) {
    double sz = 20 * S, dx = sz * 0.95, dy = sz * 1.15; int cols = (int)(W / dx) + 1, rows = (int)(H / dy) + 1;
    List<ushort>[] ids = new List<ushort>[5]; List<Point>[] pts = new List<Point>[5];
    for (int i = 0; i < 5; i++) { ids[i] = new List<ushort>(); pts[i] = new List<Point>(); }
    const string L = "LIONBYTEGG0123456789<>/=+*#";
    for (int c = 0; c < cols; c++) {
      int trail = 8 + (int)(R(c, 1) * 16); double v = 7 + R(c, 2) * 17; double span = rows + trail + 14 * R(c, 4);
      double hd = (t * v + R(c, 3) * span * 2) % span;
      for (int k = 0; k < trail; k++) {
        int r = (int)hd - k; if (r < 0 || r >= rows) continue;
        ushort g; char ch = L[(int)(R(c * 131 + r, (int)(t * 5 + R(c, r) * 9)) * L.Length)];
        if (!Mono.CharacterToGlyphMap.TryGetValue(ch, out g)) continue;
        int b = k == 0 ? 0 : 1 + Math.Min(3, k * 4 / trail);
        ids[b].Add(g); pts[b].Add(new Point(c * dx, -(r * dy + sz)));
      }
    }
    double[] al = { 0.9, 0.5, 0.32, 0.18, 0.08 };
    for (int b = 0; b < 5; b++) {
      if (ids[b].Count == 0) continue;
      dc.DrawGlyphRun(B(b == 0 ? head : body, al[b] * alpha), new GlyphRun(Mono, 0, false, sz, ids[b], new Point(0, 0), new double[ids[b].Count], pts[b], null, null, null, null, null));
    }
  }
  static Brush scan;
  void Screen(DrawingContext dc, double vig) {      // scan lines + darker corners, like an old monitor
    if (scan == null) {
      DrawingBrush d = new DrawingBrush(new GeometryDrawing(B(Colors.Black, 0.13), null, new RectangleGeometry(new Rect(0, 0, 4, 1.4))));
      d.TileMode = TileMode.Tile; d.Viewport = new Rect(0, 0, 4, 4); d.ViewportUnits = BrushMappingMode.Absolute; d.Viewbox = new Rect(0, 0, 4, 4); d.ViewboxUnits = BrushMappingMode.Absolute; d.Freeze(); scan = d;
    }
    dc.DrawRectangle(scan, null, new Rect(0, 0, W, H));
    RadialGradientBrush g = new RadialGradientBrush(Color.FromArgb(0, 0, 0, 0), Color.FromArgb((byte)(255 * vig), 0, 0, 0)); g.RadiusX = 0.85; g.RadiusY = 0.85; g.Freeze();
    dc.DrawRectangle(g, null, new Rect(0, 0, W, H));
  }
  void Shade(DrawingContext dc, double cx, double cy, double rx, double ry, Color c, double a) {
    RadialGradientBrush g = new RadialGradientBrush(); g.GradientStops.Add(new GradientStop(Color.FromArgb((byte)(255 * Cl(a)), c.R, c.G, c.B), 0)); g.GradientStops.Add(new GradientStop(Color.FromArgb(0, c.R, c.G, c.B), 1)); g.Freeze();
    dc.DrawEllipse(g, null, new Point(cx, cy), rx, ry);
  }

  void Logo(DrawingContext dc, double x, double y, double cw, double t) {
    double ch = cw * 2; int n = Art[0].Length;
    double beam = t > 1.75 ? -14 + ((t - 1.75) % 3.2) * (n + 28) : -99;
    for (int r = 0; r < 6; r++) for (int c = 0; c < n; c++) {
      char k = Art[r][c]; if (k == ' ') continue;
      double lk = 0.55 + (double)c / n * 0.9 + R(c, r) * 0.2;
      double px = x + c * cw, py = y + r * ch;
      if (t < lk - 0.35) continue;
      if (t < lk) { T(dc, NOISE[(int)(R(c * 7 + r, (int)(t * 30)) * NOISE.Length)].ToString(), px, py, cw * 1.8, B(Mix(GoldLo, Gold, R(c, r)), 0.55), Mono, 0); continue; }
      Color col = Mix(Mix(GoldLo, Gold, 0.5 + 0.5 * Math.Sin((double)c / n * 5 - 0.6)), GoldHi, Math.Max(0, 0.55 - r * 0.12));
      double since = t - lk; if (since < 0.18) col = Mix(White, col, since / 0.18);
      double d = Math.Abs(c + r * 1.6 - beam); if (d < 8) col = Mix(col, White, (1 - d / 8) * 0.85);
      if (k == '#') { dc.DrawRectangle(B(col, 1), null, new Rect(px, py, cw + 0.6, ch + 0.6)); continue; }
      Pen pn = P(Mix(col, Bg, 0.55), 1, Math.Max(1, cw * 0.14)); double a = 0.3 * cw, bb = 0.7 * cw, ya = py + ch * 0.36, yb = py + ch * 0.62, xe = px + cw, ye = py + ch;
      if (k == '-') { dc.DrawLine(pn, new Point(px, ya), new Point(xe, ya)); dc.DrawLine(pn, new Point(px, yb), new Point(xe, yb)); }
      else if (k == '|') { dc.DrawLine(pn, new Point(px + a, py), new Point(px + a, ye)); dc.DrawLine(pn, new Point(px + bb, py), new Point(px + bb, ye)); }
      else {
        bool lf = k == '7' || k == 'J', dn = k == '7' || k == 'r';          // which way the corner opens
        double ox = lf ? px : xe, oy = dn ? ye : py, outX = lf ? px + bb : px + a, inX = lf ? px + a : px + bb, outY = dn ? ya : yb, inY = dn ? yb : ya;
        dc.DrawLine(pn, new Point(ox, outY), new Point(outX, outY)); dc.DrawLine(pn, new Point(outX, outY), new Point(outX, oy));
        dc.DrawLine(pn, new Point(ox, inY), new Point(inX, inY)); dc.DrawLine(pn, new Point(inX, inY), new Point(inX, oy));
      }
    }
  }
  static Brush Fade(Color c, double a, bool left, bool right) {      // a bright band that fades out at the ends
    LinearGradientBrush g = new LinearGradientBrush(); g.StartPoint = new Point(0, 0); g.EndPoint = new Point(1, 0); Color on = Color.FromArgb((byte)(255 * Cl(a)), c.R, c.G, c.B), off = Color.FromArgb(0, c.R, c.G, c.B);
    g.GradientStops.Add(new GradientStop(left ? off : on, 0)); g.GradientStops.Add(new GradientStop(on, 0.5)); g.GradientStops.Add(new GradientStop(right ? off : on, 1)); g.Freeze(); return g;
  }
  void Card(DrawingContext dc, Rect r, string title, string right, Color dot, double a, double t) {
    double rad = 14 * S;
    dc.DrawRoundedRectangle(B(Colors.Black, 0.35 * a), null, new Rect(r.X + 6 * S, r.Y + 10 * S, r.Width, r.Height), rad, rad);
    dc.DrawRoundedRectangle(B(Panel, 0.94 * a), P(Edge, a, 1.4 * S), r, rad, rad);
    double my = r.Y + 25 * S;
    Color[] dots = { C("#ff5f57"), C("#febc2e"), C("#28c840") };
    for (int i = 0; i < 3; i++) dc.DrawEllipse(B(dots[i], a), null, new Point(r.X + (26 + i * 22) * S, my), 6.5 * S, 6.5 * S);
    T(dc, title, r.X + 100 * S, my - 10 * S, 17 * S, B(Dim, a), Mono, 0);
    if (right != null) {
      double w = T(dc, right, r.Right - 22 * S, my - 9 * S, 16 * S, B(dot, a), MonoB, 2);
      dc.DrawEllipse(B(dot, a * (0.6 + 0.4 * Math.Sin(t * 5))), null, new Point(r.Right - 22 * S - w - 15 * S, my + 1 * S), 5 * S, 5 * S);
    }
    dc.DrawLine(P(Edge, a, 1.2 * S), new Point(r.X, r.Y + 50 * S), new Point(r.Right, r.Y + 50 * S));
    double lx = r.X + ((t * 0.28) % 1.3 - 0.15) * r.Width, lw = r.Width * 0.22;      // a light that runs along the top edge
    dc.PushClip(new RectangleGeometry(r, rad, rad)); dc.DrawRectangle(Fade(GoldHi, 0.85 * a, true, true), null, new Rect(lx - lw / 2, r.Y, lw, 2.4 * S)); dc.Pop();
  }

  void Boot(DrawingContext dc, double t) {
    dc.DrawRectangle(B(Bg, 1), null, new Rect(0, 0, W, H));
    if (t < 0.4) {                                    // the screen switches on
      double lh = Math.Max(2, H * In(t / 0.4)), open = Out(t / 0.4); dc.PushClip(new RectangleGeometry(new Rect(W / 2 - W / 2 * open, H / 2 - lh / 2, W * open, lh)));
      dc.DrawRectangle(B(White, 0.85 * (1 - t / 0.4)), null, new Rect(0, 0, W, H));
    } else dc.PushClip(new RectangleGeometry(new Rect(0, 0, W, H)));
    bool wide = W > H * 1.2;
    double full = wide ? Math.Min(W * 0.9, 1640 * S) : W * 0.89, gap = 26 * S, x0 = (W - full) / 2;
    double cw = Math.Min(full / Art[0].Length, 15.5 * S), lw = cw * Art[0].Length, lh2 = cw * 12;
    double head = lh2 + 148 * S, cardH = 50 * S + Steps.Count * 58 * S + 158 * S, logH = wide ? cardH : Math.Max(0, Math.Min(H * 0.27, H - head - cardH - gap - 190 * S));
    double total = head + cardH + (wide ? 0 : gap + logH), y = Math.Max(30 * S, (H - total) / 2 - (wide ? 0 : 14 * S));
    Rain(dc, t + 20, 0.95 * Cl(t / 0.8), GoldHi, Mix(Gold, C("#4a5aa8"), 0.35));
    Shade(dc, W / 2, y + lh2 * 0.6, lw * 0.95, lh2 * 2.6, Bg, 0.97);
    Shade(dc, W / 2, y + lh2 * 0.5, lw * 0.7, lh2 * 1.5, GoldLo, 0.24 * Cl(t - 0.7));
    Logo(dc, W / 2 - lw / 2 + cw / 2, y, cw, t);
    // ---- SERVICES ----
    double sy = y + lh2 + 22 * S, p = Cl((t - 1.3) / 0.6);
    if (p > 0) {
      string sv = Decode("SERVICES", p * 1.2, t); double sz = 46 * S, g2 = 22 * S, sw = Wide("SERVICES", sz, MonoB, g2);
      T(dc, sv, W / 2 - sw / 2, sy, sz, B(Ink, p), MonoB, 0, g2);
      double e = Out((t - 1.5) / 0.7) * (lw / 2 - sw / 2 - 26 * S);
      if (e > 2) for (int d = -1; d <= 1; d += 2) { double a = W / 2 + d * (sw / 2 + 26 * S); dc.DrawRectangle(Fade(Gold, 1, d < 0, d > 0), null, new Rect(d < 0 ? a - e : a, sy + 26 * S, e, 2.2 * S)); }
      string tag = "PNW ESPORTS   /   " + Label.ToUpper(); int n = (int)(tag.Length * Cl((t - 1.6) / 0.6));
      double tw = Wide(tag, 20 * S, Mono, 3 * S); T(dc, tag.Substring(0, n), W / 2 - tw / 2, sy + 66 * S, 20 * S, B(Dim, 1), Mono, 0, 3 * S);
    }
    // ---- the service list ----
    double ca = Cl((t - 1.55) / 0.35), slide = (1 - Out((t - 1.55) / 0.45)) * 40 * S, cy = y + head;
    double cardW = wide ? full * 0.6 : full; Rect card = new Rect(x0, cy + slide, cardW, cardH);
    int done = 0; for (int i = 0; i < Steps.Count; i++) if (t >= RowEnd(i)) done++;
    bool all = done == Steps.Count;
    if (ca > 0) {
      Card(dc, card, "lionbytegg-services", all ? "ONLINE" : "STARTING", all ? Green : Amber, ca, t);
      Color[] tones = { C("#a78bfa"), C("#60a5fa"), C("#e8c26a"), C("#22d3ee"), C("#4ade80"), C("#fb923c") };
      for (int i = 0; i < Steps.Count; i++) {
        Step st = Steps[i]; double ry = card.Y + 64 * S + i * 58 * S, mid = ry + 27 * S, lx = card.X + 34 * S, rx = card.Right - 30 * S;
        bool ok = t >= RowEnd(i), run = !ok && t >= Row0(i); Color tone = tones[i % tones.Length], okc = st.Mood == 0 ? Green : Amber;
        double flash = ok ? Math.Max(0, 1 - (t - RowEnd(i)) / 0.5) : 0;
        if (flash > 0) dc.DrawRoundedRectangle(B(okc, 0.16 * flash), null, new Rect(card.X + 12 * S, ry + 2 * S, card.Width - 24 * S, 50 * S), 8 * S, 8 * S);
        double glow = run ? 0.45 + 0.55 * Math.Abs(Math.Sin(t * 5)) : ok ? 1 : 0.25;
        if (ok || run) dc.DrawEllipse(B(tone, 0.22 * glow), null, new Point(lx, mid), 13 * S, 13 * S);
        dc.DrawEllipse(B(ok || run ? tone : Mute, ca * glow), null, new Point(lx, mid), 6.5 * S, 6.5 * S);
        double nw = T(dc, st.Name, lx + 28 * S, mid - 14 * S, 24 * S, B(ok || run ? Ink : Mute, ca), MonoB, 0), right = rx;
        if (ok) {
          right -= T(dc, st.Mood == 0 ? "[ OK ]" : "[ !! ]", rx, mid - 13 * S, 22 * S, B(okc, 1), MonoB, 2) + 20 * S;
          string txt = st.Text.ToUpper(); txt = txt.Substring(0, (int)Math.Min(txt.Length, (t - RowEnd(i)) * 60));
          right -= T(dc, txt, right, mid - 12 * S, 20 * S, B(Dim, 1), Mono, 2) + 18 * S;
        } else if (run) {
          double bw = 8 * S; int cells = 14;
          for (int k = 0; k < cells; k++) { double wave = Math.Max(0, 1 - Math.Abs((t * 22 + i * 3) % (cells + 6) - 3 - k) / 4); dc.DrawRectangle(B(Mix(C("#23232d"), tone, wave), ca), null, new Rect(rx - (cells - k) * (bw + 3 * S), mid - 8 * S, bw, 16 * S)); }
          right -= cells * (bw + 3 * S) + 18 * S;
        }
        if (ok || run) { Pen dotted = new Pen(B(Edge, 1), 2 * S); dotted.DashStyle = new DashStyle(new double[] { 1, 4 }, 0); double a0 = lx + 28 * S + nw + 16 * S; if (right > a0) dc.DrawLine(dotted, new Point(a0, mid + 4 * S), new Point(right, mid + 4 * S)); }
      }
      // ---- progress + prompt ----
      double by = card.Y + 64 * S + Steps.Count * 58 * S + 18 * S, bx = card.X + 28 * S, bw2 = card.Width - 150 * S, frac = 0;
      for (int i = 0; i < Steps.Count; i++) { double s0 = Row0(i), e0 = RowEnd(i); frac += t >= e0 ? 1 : t > s0 ? 0.85 * (1 - Math.Exp(-(t - s0) * 2)) : 0; }
      frac /= Math.Max(1, Steps.Count); int nb = 48; double bwid = bw2 / nb;
      for (int k = 0; k < nb; k++) {
        bool on = k < frac * nb - 0.001; Color bc = all ? Mix(Green, GoldHi, 0.5 + 0.5 * Math.Sin(t * 5 - k * 0.25)) : Mix(Gold, Green, (double)k / nb);
        dc.DrawRectangle(B(on ? bc : C("#1b1b24"), ca), null, new Rect(bx + k * bwid, by, bwid - 2.5 * S, 20 * S));
      }
      T(dc, ((int)Math.Round(frac * 100)) + "%", card.Right - 30 * S, by - 4 * S, 24 * S, B(all ? Green : Gold, ca), MonoB, 2);
      double py = by + 50 * S; dc.DrawLine(P(Edge, ca, 1.2 * S), new Point(card.X, py - 10 * S), new Point(card.Right, py - 10 * S));
      double px = card.X + 28 * S; px += T(dc, "admin", px, py + 8 * S, 22 * S, B(Gold, ca), MonoB, 0); px += T(dc, "@lionbytegg", px, py + 8 * S, 22 * S, B(Dim, ca), Mono, 0);
      px += T(dc, " ~ ", px, py + 8 * S, 22 * S, B(C("#60a5fa"), ca), Mono, 0); px += T(dc, "> ", px, py + 8 * S, 22 * S, B(Green, ca), MonoB, 0);
      double tt = TypeTime(); int tn = (int)(CMD.Length * Cl((t - tt) / 0.8)); if (t > tt) px += T(dc, CMD.Substring(0, tn), px, py + 8 * S, 22 * S, B(t > tt + 0.9 ? Pink : Ink, 1), MonoB, 0);
      if (t > tt && t < tt + 0.85 || (int)(t * 2.4) % 2 == 0) dc.DrawRectangle(B(Gold, ca), null, new Rect(px + 2 * S, py + 9 * S, 12 * S, 24 * S));
    }
    // ---- the live log ----
    if (logH > 140 * S && t > 1.8) {
      double a = Cl((t - 1.8) / 0.4); Rect lr = wide ? new Rect(x0 + cardW + gap, cy + slide, full - cardW - gap, cardH) : new Rect(x0, cy + cardH + gap + slide, full, logH);
      Card(dc, lr, "live log", Pc, Dim, a, t + 1.3);
      double lh3 = 26 * S, sz = 16.5 * S; int fit = (int)((lr.Height - 70 * S) / lh3), n = (int)((t - 1.9) * 11); if (n < 0) n = 0;
      dc.PushClip(new RectangleGeometry(new Rect(lr.X, lr.Y + 52 * S, lr.Width - 14 * S, lr.Height - 60 * S)));
      for (int k = 0; k < fit; k++) {
        int id = n - fit + k; if (n < fit) id = k; if (id >= n || id < 0) continue;
        double ly = lr.Y + 64 * S + k * lh3; bool isNew = id == n - 1; string[] ln = LogLine(id);
        double lx = lr.X + 26 * S; lx += T(dc, ln[0], lx, ly, sz, B(Mute, a), Mono, 0); T(dc, ln[1], lx, ly, sz, B(isNew ? Ink : ln[2] == "g" ? Gold : ln[2] == "c" ? C("#7dd3fc") : Dim, a * (isNew ? 1 : 0.85)), Mono, 0);
      }
      dc.Pop();
    }
    Corners(dc, Gold, 0.5 * Cl((t - 1) / 0.5));
    Screen(dc, 0.32);
    dc.Pop();
  }
  static readonly string[] Talk = { "lionbytegg services starting", "loading gold #CFB991", "dialing {H}", "{H} says hi", "reading kiosk settings", "hooking keyboard", "mounting /dev/lion", "warming up the arena map", "checking the shutdown clock", "polishing the trophies", "watchdog is awake", "counting gaming PCs", "handing the screen to {L}", "asking Windows nicely", "Windows said no", "asking again, louder" };
  string[] LogLine(int id) {
    string at = "[" + (0.31 + id * 0.087).ToString("00.000") + "]  ";
    if (id % 3 == 0) return new string[] { at, Talk[(id / 3) % Talk.Length].Replace("{H}", Host).Replace("{L}", Label), id % 2 == 0 ? "g" : "c" };
    const string hx = "LIONBYTEGG SERVICES "; string h = "0x" + (0x7F00 + id * 8).ToString("X4") + "  ", tx = "";
    for (int i = 0; i < 8; i++) { char ch = hx[(id * 8 + i) % hx.Length]; h += ((int)ch).ToString("X2") + " "; tx += ch; }
    return new string[] { at, h + "  " + tx, "d" };
  }
  void Corners(DrawingContext dc, Color c, double a) {
    Pen p = P(c, a, 3 * S); double m = 22 * S, l = 46 * S;
    for (int i = 0; i < 4; i++) { double x = i % 2 == 0 ? m : W - m, y = i < 2 ? m : H - m, sx = i % 2 == 0 ? 1 : -1, sy = i < 2 ? 1 : -1; dc.DrawLine(p, new Point(x, y), new Point(x + l * sx, y)); dc.DrawLine(p, new Point(x, y), new Point(x, y + l * sy)); }
  }

  // ------------------------------------------------------------------ 2) TAKEOVER
  void Slices(DrawingContext dc, ImageSource pic, double t, double amt, int n) {     // the picture, cut up and pushed sideways
    Rect all = new Rect(0, 0, W, H);
    if (pic != null) dc.DrawImage(pic, all); else dc.DrawRectangle(B(Bg, 1), null, all);
    int k = (int)(t * 18);
    for (int i = 0; i < n; i++) {
      double y = R(i, k) * H, h = (8 + R(i, k + 1) * 90) * S, dx = (R(i, k + 2) - 0.5) * 2 * amt * W; Rect r = new Rect(0, y, W, h);
      dc.PushClip(new RectangleGeometry(r));
      dc.DrawRectangle(B(i % 2 == 0 ? Pink : Cyan, 0.9), null, r);
      if (pic != null) dc.DrawImage(pic, new Rect(dx, 0, W, H));
      dc.DrawRectangle(B(i % 2 == 0 ? Pink : Cyan, 0.16 + 0.2 * R(i, k + 3)), null, r);
      dc.Pop();
    }
  }
  void Tear(DrawingContext dc, double q) {
    Slices(dc, bootPic, q + 3, 0.05 + 0.3 * q / 0.34, 8 + (int)(q * 60));
    if (q > 0.22) dc.DrawRectangle(B(Pink, 0.35 * R((int)(q * 60), 1)), null, new Rect(0, 0, W, H));
    Screen(dc, 0.4);
  }
  class Win { public double At; public Rect Box; public int Kind, Seed; }
  List<Win> wins;
  void MakeWins() {
    wins = new List<Win>(); List<Point> used = new List<Point>(); int N = 40; double f = W < H ? 1.12 : 1.0;
    Rect first = new Rect(W / 2 - 330 * S, H / 2 - 190 * S, 660 * S, 360 * S);
    wins.Add(new Win { At = 0.35, Box = first, Kind = 9, Seed = 1 }); used.Add(new Point(W / 2, H / 2));
    for (int i = 0; i < N; i++) {
      int kind = new int[] { 0, 1, 2, 0, 3, 1, 4, 0, 2, 1 }[i % 10];
      double w = (kind == 2 ? 250 : kind == 4 ? 420 : 400 + R(i, 11) * 120) * S * f, h = (kind == 2 ? 270 : kind == 1 ? 190 : kind == 3 ? 165 : kind == 4 ? 150 : 230 + R(i, 12) * 90) * S * f;
      Point best = new Point(); double far = -1;
      for (int c = 0; c < 9; c++) {
        Point q = new Point(w * 0.35 + R(i * 17 + c, 13) * (W - w * 0.7), h * 0.35 + R(i * 17 + c, 14) * (H - h * 0.7)); double d = 1e9;
        foreach (Point u in used) d = Math.Min(d, (u - q).Length);
        if (d > far) { far = d; best = q; }
      }
      used.Add(best);
      wins.Add(new Win { At = 0.95 + 2.3 * Math.Pow((i + 1.0) / N, 0.62), Box = new Rect(best.X - w / 2, best.Y - h / 2, w, h), Kind = kind, Seed = i + 2 });
    }
    for (int c = 0; c < 3; c++) {       // a dragged error box leaves a trail
      double w = 400 * S * f, h = 180 * S * f, sx = new double[] { 0.04, 0.50, 0.18 }[c] * W, sy = new double[] { 0.10, 0.52, 0.66 }[c] * H, dx = (c == 1 ? -1 : 1) * 24 * S, t0 = 1.5 + c * 0.45;
      if (c == 1) sx += 0.12 * W;
      for (int i = 0; i < 10; i++) wins.Add(new Win { At = t0 + i * 0.042, Box = new Rect(sx + i * dx, sy + i * 24 * S, w, h), Kind = 1, Seed = 200 + c });
    }
    wins.Sort(delegate(Win a, Win b) { return a.At.CompareTo(b.At); });
  }
  const double BANG = 3.5;
  void Hack(DrawingContext dc, double t) {
    if (t >= BANG + 0.22) Emblem(dc, t - BANG - 0.22);
    else {
      if (wins == null) MakeWins();
      double heat = Cl((t - 0.4) / 2.6), burst = R((int)(t * 9), 7) < 0.25 + heat * 0.6 ? 1 : 0, shake = heat * heat * 9 * S;
      dc.PushTransform(new TranslateTransform((R((int)(t * 40), 1) - 0.5) * shake, (R((int)(t * 40), 2) - 0.5) * shake));
      Slices(dc, deskPic, t, (0.012 + 0.07 * heat) * burst, t < 0.12 ? 10 : (int)(burst * (3 + heat * 9)));
      dc.DrawRectangle(B(C("#14040c"), 0.62 * heat), null, new Rect(-20, -20, W + 40, H + 40));
      dc.DrawRectangle(B(Pink, 0.10 * heat * R((int)(t * 12), 5)), null, new Rect(-20, -20, W + 40, H + 40));
      if (heat > 0.3) Rain(dc, t * 1.6, 0.4 * heat, White, Pink);
      double sink = In((t - BANG + 0.22) / 0.4);
      foreach (Win w in wins) {
        double age = t - w.At; if (age < 0) continue;
        double z = age < 0.16 ? 0.55 + 0.45 * Pop1(age / 0.16) : 1, jx = 0;
        if (R(w.Seed, (int)(t * 14)) < 0.10 * heat) jx = (R(w.Seed, (int)(t * 50)) - 0.5) * 34 * S;
        Point c = new Point(w.Box.X + w.Box.Width / 2, w.Box.Y + w.Box.Height / 2); z *= 1 - sink * 0.96;
        dc.PushTransform(new TranslateTransform(jx + (W / 2 - c.X) * sink, (H / 2 - c.Y) * sink)); dc.PushTransform(new ScaleTransform(z, z, c.X, c.Y)); if (age < 0.1) dc.PushOpacity(0.35 + age * 6.5);
        DrawWin(dc, w, age, t);
        if (age < 0.1) dc.Pop();
        dc.Pop(); dc.Pop();
      }
      dc.Pop();
      Screen(dc, 0.2 + 0.2 * heat);
    }
    double fl = 1 - Math.Abs(t - BANG - 0.2) / 0.22; if (fl > 0) dc.DrawRectangle(B(White, Math.Pow(fl, 0.7)), null, new Rect(0, 0, W, H));
  }
  static readonly string[] Code = { "swap explorer.exe -> lionbytegg", "bypass taskbar ............ done", "override start_menu ....... done", "delete /windows/boredom", "unlock /arena/pcs", "disable alt+f4 ............ done", "new admin: LIONBYTEGG", "upload kiosk.core ......... done", "wallpaper.jpg = lion.gold", "trace route: BLOCKED", "firewall: what firewall", "decode 4C 49 4F 4E 42 59 54 45", "more windows more windows", "goodbye taskbar", "screen.owner = LIONBYTEGG", "gg = true; wp = true;" };
  static readonly string[][] Oops = { new string[] { "explorer.exe", "explorer.exe has been replaced", "by LionByteGG." }, new string[] { "Start menu", "Start menu not found.", "LionByteGG has it now." }, new string[] { "Windows", "Windows is no longer in charge", "of this PC." }, new string[] { "Taskbar", "Your taskbar belongs to", "LionByteGG now." }, new string[] { "Security", "Access granted to: EVERYTHING", "Signed in as LIONBYTEGG." }, new string[] { "LionByteGG", "You can't close this one.", "Nice try though." } };
  void DrawWin(DrawingContext dc, Win w, double age, double t) {
    Rect r = w.Box; double bar = 34 * S; int sd = w.Seed; bool lite = w.Kind == 1;
    dc.DrawRectangle(B(Colors.Black, 0.45), null, new Rect(r.X + 7 * S, r.Y + 9 * S, r.Width, r.Height));
    Color edge = lite ? C("#b9b9c2") : w.Kind == 4 ? White : sd % 3 == 0 ? Cyan : sd % 3 == 1 ? Pink : Gold;
    dc.DrawRectangle(B(lite ? C("#f4f4f7") : w.Kind == 4 ? Pink : C("#0a0a10"), 1), P(edge, lite ? 1 : 0.85, 1.6 * S), r);
    if (w.Kind == 4) { Alert(dc, r, t, sd); return; }
    dc.DrawRectangle(B(lite ? White : C("#17171f"), 1), null, new Rect(r.X + 1, r.Y + 1, r.Width - 2, bar));
    string[] om = Oops[sd % Oops.Length];
    string ti = lite ? om[0] : w.Kind == 2 ? "lion.exe" : w.Kind == 3 ? "Installing" : w.Kind == 9 ? "LIONBYTEGG SERVICES" : "C:\\LIONBYTEGG\\takeover.exe";
    Tri(dc, r.X + 19 * S, r.Y + 17 * S, 20 * S, lite ? C("#222226") : edge, 1);
    T(dc, ti, r.X + 36 * S, r.Y + 8 * S, 14.5 * S, B(lite ? C("#222226") : Ink, 1), lite ? Ui : Mono, 0);
    Pen bp = P(lite ? C("#444450") : Dim, 1, 1.3 * S); double bx = r.Right - 20 * S, by = r.Y + 17 * S, u = 5 * S;
    dc.DrawLine(bp, new Point(bx - u, by - u), new Point(bx + u, by + u)); dc.DrawLine(bp, new Point(bx - u, by + u), new Point(bx + u, by - u));
    if (r.Width > 280 * S) { dc.DrawRectangle(null, bp, new Rect(bx - 34 * S - u, by - u, 2 * u, 2 * u)); dc.DrawLine(bp, new Point(bx - 68 * S - u, by), new Point(bx - 68 * S + u, by)); }
    dc.PushClip(new RectangleGeometry(new Rect(r.X, r.Y + bar, r.Width, r.Height - bar)));
    double x = r.X + 18 * S, y = r.Y + bar + 14 * S;
    if (w.Kind == 0) {
      double ls = 21 * S; int fit = (int)((r.Height - bar - 18 * S) / ls), n = 2 + (int)(age * 22);
      for (int k = 0; k < fit; k++) { int id = n < fit ? k : n - fit + k; if (id >= n) break; string s = Code[(id * 5 + sd * 3) % Code.Length]; T(dc, "> " + s, x, y + k * ls, 15 * S, B(id == n - 1 ? White : id % 4 == 0 ? Gold : edge == Gold ? Green : edge, 0.95), Mono, 0); }
    } else if (w.Kind == 1) {
      double cx = r.X + 48 * S, cy2 = r.Y + bar + 48 * S; dc.DrawEllipse(B(C("#d92d3f"), 1), null, new Point(cx, cy2), 22 * S, 22 * S); Pen wp = P(White, 1, 4 * S); double v = 8 * S;
      dc.DrawLine(wp, new Point(cx - v, cy2 - v), new Point(cx + v, cy2 + v)); dc.DrawLine(wp, new Point(cx - v, cy2 + v), new Point(cx + v, cy2 - v));
      T(dc, om[1], r.X + 88 * S, cy2 - 22 * S, 17 * S, B(C("#1c1c22"), 1), UiB, 0); T(dc, om[2], r.X + 88 * S, cy2 + 3 * S, 16 * S, B(C("#55555f"), 1), Ui, 0);
      Rect ok = new Rect(r.Right - 112 * S, r.Bottom - 46 * S, 94 * S, 32 * S); dc.DrawRectangle(B(C("#e7e7ec"), 1), null, new Rect(r.X, r.Bottom - 60 * S, r.Width, 60 * S)); dc.DrawRoundedRectangle(B(C("#0f6cbd"), 1), null, ok, 4 * S, 4 * S); T(dc, "OK", ok.X + ok.Width / 2, ok.Y + 6 * S, 15 * S, B(White, 1), UiB, 1);
    } else if (w.Kind == 2) {
      double cx = r.X + r.Width / 2, cy2 = r.Y + bar + (r.Height - bar) * 0.46, z = r.Width * 0.56 * (1 + 0.06 * Math.Abs(Math.Sin(t * 9 + sd))), g = (3 + 7 * R(sd, (int)(t * 16))) * S;
      Tri(dc, cx - g, cy2, z, Cyan, 0.8); Tri(dc, cx + g, cy2, z, Pink, 0.8); Tri(dc, cx, cy2, z, White, 1);
      T(dc, "LIONBYTEGG", cx, r.Bottom - 32 * S, 16 * S, B(White, 1), MonoB, 1, 3 * S);
    } else if (w.Kind == 3) {
      double pc = Cl(age / (1.1 + R(sd, 4))); T(dc, pc >= 1 ? "Done. This PC is ours." : "Installing " + Label + "...", x, y, 17 * S, B(Ink, 1), Mono, 0);
      Rect b = new Rect(x, y + 38 * S, r.Width - 36 * S, 22 * S); dc.DrawRectangle(B(C("#22222c"), 1), null, b); dc.DrawRectangle(B(pc >= 1 ? Green : Gold, 1), null, new Rect(b.X, b.Y, b.Width * pc, b.Height));
      T(dc, (int)(pc * 100) + "%", b.Right, b.Bottom + 10 * S, 16 * S, B(Dim, 1), MonoB, 2); T(dc, "C:\\WINDOWS  ->  LIONBYTEGG", x, b.Bottom + 10 * S, 15 * S, B(Mute, 1), Mono, 0);
    } else if (w.Kind == 9) {
      string[] ls = { "> connecting to C:\\WINDOWS", "> password: ************", "> ACCESS GRANTED", "> releasing the lions..." }; double q = age * 42;
      for (int k = 0; k < ls.Length; k++) { int n = (int)Math.Min(ls[k].Length, q); q -= ls[k].Length; if (n <= 0) break; T(dc, ls[k].Substring(0, n), x + 8 * S, y + 10 * S + k * 44 * S, 25 * S, B(k == 2 ? Green : k == 3 ? Pink : Ink, 1), MonoB, 0); }
    }
    dc.Pop();
  }
  void Alert(DrawingContext dc, Rect r, double t, int sd) {
    bool on = (int)(t * 8 + sd) % 2 == 0; dc.PushClip(new RectangleGeometry(r));
    double o = (t * 60) % 40 * S, b = 22 * S; Brush st = B(Colors.Black, 0.9);
    for (double x = r.X - 60 * S + o; x < r.Right + 40 * S; x += 40 * S) for (int i = 0; i < 2; i++) {
      double y = i == 0 ? r.Y : r.Bottom - b;
      StreamGeometry g = new StreamGeometry(); using (StreamGeometryContext c = g.Open()) { c.BeginFigure(new Point(x, y + b), true, true); c.LineTo(new Point(x + b, y), false, false); c.LineTo(new Point(x + b + 20 * S, y), false, false); c.LineTo(new Point(x + 20 * S, y + b), false, false); } g.Freeze(); dc.DrawGeometry(st, null, g);
    }
    double sz = r.Height * 0.3; T(dc, "TAKEN OVER", r.X + r.Width / 2, r.Y + r.Height / 2 - sz * 0.68, sz, B(on ? White : Colors.Black, 1), Big, 1); dc.Pop();
  }
  // The LionByteGG logo: two outlined triangles and a solid one.
  void Tri(DrawingContext dc, double cx, double cy, double size, Color c, double a) {
    double k = size / 640.0; Brush b = B(c, a); Pen p = new Pen(b, Math.Max(1, 10 * k)); p.LineJoin = PenLineJoin.Round; p.Freeze();
    dc.PushTransform(new TranslateTransform(cx, cy));
    for (int i = 0; i < 2; i++) { double ya = (-318 + i * 125) * k, yb = (67 + i * 125) * k; dc.DrawGeometry(null, p, G(0, ya, -275 * k, yb, 275 * k, yb)); }
    dc.DrawGeometry(b, null, G(0, -71 * k, -280 * k, 318 * k, 280 * k, 318 * k)); dc.Pop();
  }
  static Geometry G(double x1, double y1, double x2, double y2, double x3, double y3) {
    StreamGeometry g = new StreamGeometry(); using (StreamGeometryContext c = g.Open()) { c.BeginFigure(new Point(x1, y1), true, true); c.LineTo(new Point(x2, y2), true, true); c.LineTo(new Point(x3, y3), true, true); } g.Freeze(); return g;
  }

  // ------------------------------------------------------------------ 3) EMBLEM
  const double TURN = 1.75;        // when it turns from "taken over" (pink/blue) to "kiosk online" (gold)
  void Emblem(DrawingContext dc, double e) {
    DrawingGroup pic = new DrawingGroup(); using (DrawingContext d = pic.Open()) EmblemPic(d, e);
    dc.DrawDrawing(pic);
    double near = Math.Abs(e - TURN), wild = e < 0.5 ? 1 : near < 0.16 ? 1 : e < TURN && R((int)(e * 7), 9) < 0.35 ? 0.6 : 0; int k = (int)(e * 20);
    for (int i = 0; i < (int)(wild * 7); i++) {
      double y = H * 0.2 + R(i, k) * H * 0.6, h = (10 + R(i, k + 1) * 60) * S, dx = (R(i, k + 2) - 0.5) * 130 * S * wild; Rect r = new Rect(0, y, W, h);
      dc.PushClip(new RectangleGeometry(r)); dc.PushTransform(new TranslateTransform(dx, 0)); dc.DrawDrawing(pic); dc.Pop(); dc.DrawRectangle(B(i % 2 == 0 ? Cyan : Pink, e < TURN ? 0.14 : 0.04), null, r); dc.Pop();
    }
    Screen(dc, 0.34);
    double fl = e > TURN ? 1 - (e - TURN) / 0.3 : 0; if (fl > 0) dc.DrawRectangle(B(GoldHi, 0.8 * fl), null, new Rect(0, 0, W, H));
  }
  void EmblemPic(DrawingContext dc, double e) {
    bool gold = e >= TURN; Color dark = gold ? Bg : C("#12040c"); double g = e - TURN, cx = W / 2, cy = H * (W > H ? 0.39 : 0.40), z = Math.Min(W, H) * (W > H ? 0.42 : 0.50);
    dc.DrawRectangle(B(dark, 1), null, new Rect(-W, -H, W * 3, H * 3));
    // rows of LIONBYTEGG sliding past
    dc.PushTransform(new RotateTransform(-9, cx, H / 2)); double rh = 104 * S, sz = 92 * S; string word = "LIONBYTEGG  ";
    double ww = Wide(word, sz, Big, 0); int rows = (int)(H * 1.5 / rh);
    for (int i = 0; i < rows; i++) {
      double off = (e * (60 + 50 * R(i, 1)) * S + R(i, 2) * ww) % ww, x0 = i % 2 == 0 ? -W * 0.3 - off : -W * 0.3 - ww + off; Color c = gold ? Gold : i % 3 == 0 ? Cyan : Pink; double a = (gold ? 0.07 : 0.17) * (i % 2 == 0 ? 1 : 0.6);
      for (double x = x0; x < W * 1.3; x += ww) T(dc, word, x, -H * 0.25 + i * rh, sz, B(c, a), Big, 0);
    }
    dc.Pop();
    Shade(dc, cx, cy, z * 1.25, z * 1.25, dark, 0.95); Shade(dc, cx, cy, z * 1.0, z * 1.0, gold ? GoldLo : Pink, gold ? 0.40 : 0.36);
    if (gold) for (int i = 0; i < 3; i++) { double q = (g - i * 0.12) / 0.9; if (q > 0 && q < 1) dc.DrawEllipse(null, P(Gold, 0.7 * (1 - q), (6 - 5 * q) * S), new Point(cx, cy), Out(q) * W, Out(q) * W); }
    // turning rings
    double rr = z * 0.74; Pen rp = new Pen(B(gold ? Gold : White, 0.5), 3 * S); rp.DashStyle = new DashStyle(new double[] { 1, 5 }, 0); dc.PushTransform(new RotateTransform(e * 24, cx, cy)); dc.DrawEllipse(null, rp, new Point(cx, cy), rr, rr); dc.Pop();
    for (int i = 0; i < 3; i++) Arc(dc, cx, cy, rr + (14 + i * 14) * S, e * (40 + i * 22) * (i % 2 == 0 ? 1 : -1) + i * 120, 62 - i * 12, gold ? (i == 1 ? GoldHi : Gold) : i == 0 ? Pink : i == 1 ? Cyan : White, (5 - i) * S);
    double beat = Math.Abs(Math.Sin(e * 8.5)), bump = gold ? 1 + 0.14 * Math.Max(0, 1 - g / 0.3) + 0.008 * Math.Sin(e * 3) : (0.6 + 0.4 * Pop1(e / 0.25)) * (1 + 0.045 * beat);
    double sp = gold ? 14 * S * Math.Max(0, 1 - g / 0.25) : (5 + 16 * R((int)(e * 16), 4)) * S, zz = z * 0.82 * bump, ty = cy - z * 0.07 - (gold ? 0 : 8 * S * beat);
    if (sp > 0.5) { Tri(dc, cx - sp, ty, zz, Cyan, 0.85); Tri(dc, cx + sp, ty, zz, Pink, 0.85); }
    Tri(dc, cx, ty, zz, gold ? Gold : White, 1);
    // the words
    string big = gold ? Label.ToUpper() : "SYSTEM TAKEN OVER"; double ws = 100 * S, wide = Wide(big, ws, Big, 2 * S), room = W * 0.88; if (wide > room) ws *= room / wide;
    double wy = cy + z * 0.74 + (W > H ? 62 : 120) * S; string shown = Decode(big, gold ? g / 0.35 : (e - 0.15) / 0.5, e);
    double gx = gold ? 0 : (2 + 6 * R((int)(e * 18), 6)) * S; if (gx > 0) { T(dc, shown, cx - gx, wy, ws, B(Cyan, 0.8), Big, 1, 2 * S); T(dc, shown, cx + gx, wy, ws, B(Pink, 0.8), Big, 1, 2 * S); }
    T(dc, shown, cx, wy, ws, B(White, 1), Big, 1, 2 * S);
    double sy = wy + ws * 1.42, sa = gold ? Cl((g - 0.15) / 0.3) : Cl((e - 0.5) / 0.2); string sub = gold ? "ONLINE" : "BY LIONBYTEGG SERVICES"; double ss = 30 * S;
    if (!gold) T(dc, sub, cx, sy, ss, B(Pink, sa), MonoB, 1, 8 * S);
    else {
      double sw = Wide(sub, ss, MonoB, 8 * S); dc.DrawEllipse(B(Green, sa * (0.6 + 0.4 * Math.Sin(e * 6))), null, new Point(cx - sw / 2 - 12 * S, sy + ss * 0.6), 9 * S, 9 * S); T(dc, sub, cx + 14 * S, sy, ss, B(Green, sa), MonoB, 1, 8 * S);
      double bw = Math.Min(W * 0.5, 460 * S), bx = cx - bw / 2, by = sy + 74 * S; dc.DrawRoundedRectangle(B(C("#22222c"), sa), null, new Rect(bx, by, bw, 5 * S), 2, 2);
      double hp = (g * 0.9) % 1.4 - 0.4, l = Math.Max(0, hp), rgt = Math.Min(1, hp + 0.4); if (rgt > l) dc.DrawRoundedRectangle(B(Gold, sa), null, new Rect(bx + l * bw, by, (rgt - l) * bw, 5 * S), 2, 2);
      T(dc, "LIONBYTEGG SERVICES", cx, by + 26 * S, 19 * S, B(Dim, sa), Mono, 1, 5 * S);
    }
    Color cc = gold ? Gold : Pink; Corners(dc, cc, 0.8);
    T(dc, "LBG//" + ((int)(R((int)(e * 10), 8) * 0xFFFF)).ToString("X4"), 44 * S, 40 * S, 18 * S, B(cc, 0.8), Mono, 0); T(dc, Pc, W - 44 * S, 40 * S, 18 * S, B(cc, 0.8), Mono, 2);
  }
  void Arc(DrawingContext dc, double cx, double cy, double r, double from, double sweep, Color c, double w) {
    double a = from * Math.PI / 180, b = (from + sweep) * Math.PI / 180; StreamGeometry g = new StreamGeometry();
    using (StreamGeometryContext s = g.Open()) for (int i = 0; i < 2; i++) { double q = i * Math.PI; s.BeginFigure(new Point(cx + r * Math.Cos(a + q), cy + r * Math.Sin(a + q)), false, false); s.ArcTo(new Point(cx + r * Math.Cos(b + q), cy + r * Math.Sin(b + q)), new Size(r, r), 0, false, SweepDirection.Clockwise, true, false); }
    g.Freeze(); dc.DrawGeometry(null, P(c, 0.9, w), g);
  }

  // ------------------------------------------------------------------ Windows calls
  struct RECT { public int L, T, R, B; }
  [DllImport("kernel32.dll")] static extern IntPtr GetConsoleWindow();
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int n);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int ht, uint f);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] static extern int SetWindowRgn(IntPtr h, IntPtr rgn, bool redraw);
  [DllImport("user32.dll")] static extern int GetSystemMetrics(int n);
  [DllImport("gdi32.dll")] static extern IntPtr CreateRectRgn(int l, int t, int r, int b);
  [DllImport("gdi32.dll")] static extern int CombineRgn(IntPtr d, IntPtr a, IntPtr b, int mode);
  [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr o);
}
}
'@
# The start-up show: a full-screen window that plays while the steps below really happen. Skipped when
# the watchdog is only restarting. If it can't run on this PC, start-up carries on without it.
function Open-Show($names) {
  if ($env:KIOSK_RESTARTED -or -not $ShowCode) { return $false }
  try {
    Add-Type -IgnoreWarnings -TypeDefinition $ShowCode -ReferencedAssemblies PresentationCore, PresentationFramework, WindowsBase, System.Xaml, System.Drawing -ErrorAction Stop
    return [bool][LbgKiosk.Show]::Open([string]$K.Label, ($K.Base -replace '^https?://', ''), [string]$K.Pc, [string[]]$names)
  } catch { return $false }
}
function Get-ScreenWindow {
  foreach ($p in @(Get-Process -Name $K.Exe -ErrorAction SilentlyContinue)) { if ($p.MainWindowHandle -ne [IntPtr]::Zero) { return $p.MainWindowHandle } }
  return [IntPtr]::Zero
}
function Start-Kiosk {
  Initialize-Window
  # name in the show, name in the terminal, what to do (gives back: what it says when done, 0 = good / 1 = heads-up)
  $steps = @(
    @('WINDOWS KEY', 'Blocking the Windows key', { Set-KeyPolicy; Start-KeyBlock; $S.NextKeys = (Get-Date).AddSeconds(30); @{ Text = 'Blocked'; Mood = 0 } }),
    @('NOVA', 'Connecting to Nova', { Read-Plan; Sync-Nova 'idle' 0; $S.NextPoll = (Get-Date).AddSeconds(10); if ($S.Nova) { @{ Text = 'Connected'; Mood = 0 } } else { @{ Text = 'No answer yet'; Mood = 1 } } }),
    @('SHUTDOWN TIMER', 'Checking the shutdown timer', { $p = Step-Power ((Get-Date) + $S.Offset); if ($p.At) { Add-Log ('Turns off {0} at {1}' -f $p.At.DayOfWeek, (Show-Time $p.At)); @{ Text = (Show-Time $p.At); Mood = 0 } } else { Add-Log 'No shutdown time set'; @{ Text = 'Off'; Mood = 0 } } }),
    @('WATCHDOG', 'Waking up the watchdog', { @{ Text = 'Armed'; Mood = 0 } }),
    @('KIOSK', 'Getting the kiosk ready', { @{ Text = 'Ready'; Mood = 0 } })
  )
  $S.Boot = @($steps | ForEach-Object { $_[1] }) + @('Hiding the Windows desktop', 'Opening the kiosk')
  for ($i = 1; $i -le 5; $i++) { Show-Rows (Get-BootRows $i); Start-Sleep -Milliseconds 60 }
  $show = Open-Show @($steps | ForEach-Object { $_[0] })
  for ($i = 0; $i -lt $steps.Count; $i++) {
    $S.BootAt = $i; Show-Rows (Get-BootRows 5); Start-Sleep -Milliseconds 300
    $said = $null
    try { $said = @(& $steps[$i][2])[-1] } catch { Add-Log "Start-up step failed: $($steps[$i][1])" }
    if ($show) { try { if ($said) { [LbgKiosk.Show]::Done($i, $said.Text, $said.Mood) } else { [LbgKiosk.Show]::Done($i, 'Skipped', 1) } } catch { } }
  }
  # The takeover wants the real desktop on screen for a moment, so the desktop goes away after that.
  if ($show) { try { [void][LbgKiosk.Show]::Takeover(10000) } catch { } }
  $S.BootAt = $steps.Count; Show-Rows (Get-BootRows 5)
  try { Stop-Desktop } catch { Add-Log 'Start-up step failed: hiding the desktop' }
  $S.BootAt = $steps.Count + 1; Show-Rows (Get-BootRows 5)
  try { if (-not $env:KIOSK_RESTARTED -or -not (Test-Screen)) { Start-Screen }; Add-Log 'Kiosk is live' } catch { Add-Log 'Start-up step failed: opening the kiosk' }
  $S.Screen = $true
  if ($show) {                                        # let the kiosk load underneath, then step aside
    try {
      for ($i = 0; $i -lt 32 -and (Get-ScreenWindow) -eq [IntPtr]::Zero; $i++) { Start-Sleep -Milliseconds 250 }
      Start-Sleep -Milliseconds 1500
      [LbgKiosk.Show]::Front((Get-ScreenWindow))
      [LbgKiosk.Show]::Finish(12000)
      [LbgKiosk.Show]::Front((Get-ScreenWindow))
      if ([LbgKiosk.Show]::Broken) { Add-Log 'The start-up show had a problem' }
    } catch { }
  }
  $S.BootAt = $S.Boot.Count; Show-Rows (Get-BootRows 5); Start-Sleep -Milliseconds 500
  $S.NextLook = (Get-Date).AddSeconds(8)
}
function Step-Watchdog {
  $t = Get-Date
  if ($t -ge $S.NextLook) { Watch-Kiosk; $S.NextLook = (Get-Date).AddSeconds(3) }
  if ($t -ge $S.NextKeys) { Start-KeyBlock; $S.NextKeys = (Get-Date).AddSeconds(30) }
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

# --- main ---
Start-Kiosk
while ($true) {
  try { Step-Watchdog } catch { Add-Log ('Problem: ' + $_.Exception.Message) }
  Start-Sleep -Milliseconds 400
}
