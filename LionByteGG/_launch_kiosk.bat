@echo off
setlocal EnableExtensions EnableDelayedExpansion
REM ==========================================================================
REM  LionByteGG Nova - Kiosk Lockdown + Watchdog
REM  1) Blocks the Windows key   2) Kills Windows Explorer (taskbar/Start)
REM  3) Opens the kiosk in Chrome --kiosk (true locked fullscreen)
REM  4) Stays open as a WATCHDOG: re-kills Explorer, relaunches the browser
REM     and keeps the Windows-key blocker alive for the whole session.
REM  Reboot the PC to get the normal desktop back.
REM ==========================================================================

if "%KIOSK_SERVER%"=="" set "KIOSK_SERVER=127.0.0.1:5000"
set "KIOSK_PATH=%~1"
if "%KIOSK_PATH%"=="" set "KIOSK_PATH=1"
set "KIOSK_LABEL=Kiosk %KIOSK_PATH%"
if /i "%KIOSK_PATH%"=="demo" set "KIOSK_LABEL=Demo Kiosk"
set "KIOSK_KEY="
for /f "usebackq delims=" %%K in (`powershell -NoProfile -Command "(Get-Content -Raw '%~dp0data\arena_kiosk_config.json' | ConvertFrom-Json).kiosks.'kiosk-%KIOSK_PATH%'.launch_key"`) do set "KIOSK_KEY=%%K"
set "KIOSK_URL=http://%KIOSK_SERVER%/arena/kiosk/%KIOSK_PATH%?k=%KIOSK_KEY%"
set "KIOSK_DISPLAY=http://%KIOSK_SERVER%/arena/kiosk/%KIOSK_PATH%"
set "PROFILE=%~dp0.kiosk-profile-%KIOSK_PATH%"
set "WINKEY_PS=JABtAD0ATgBlAHcALQBPAGIAagBlAGMAdAAgAFMAeQBzAHQAZQBtAC4AVABoAHIAZQBhAGQAaQBuAGcALgBNAHUAdABlAHgAKAAkAGYAYQBsAHMAZQAsACcATABvAGMAYQBsAFwATABpAG8AbgBCAHkAdABlAEcARwBLAGkAbwBzAGsAVwBpAG4ASwBlAHkAJwApAAoAaQBmACgALQBuAG8AdAAgACQAbQAuAFcAYQBpAHQATwBuAGUAKAAwACkAKQB7AGUAeABpAHQAfQAKAEEAZABkAC0AVAB5AHAAZQAgAC0AVAB5AHAAZQBEAGUAZgBpAG4AaQB0AGkAbwBuACAAQAAnAAoAdQBzAGkAbgBnACAAUwB5AHMAdABlAG0AOwB1AHMAaQBuAGcAIABTAHkAcwB0AGUAbQAuAFIAdQBuAHQAaQBtAGUALgBJAG4AdABlAHIAbwBwAFMAZQByAHYAaQBjAGUAcwA7AAoAcAB1AGIAbABpAGMAIABzAHQAYQB0AGkAYwAgAGMAbABhAHMAcwAgAEwAYgBnAEsAZQB5AEIAbABvAGMAawB7AAoAIABwAHUAYgBsAGkAYwAgAGQAZQBsAGUAZwBhAHQAZQAgAEkAbgB0AFAAdAByACAAUAAoAGkAbgB0ACAAbgAsAEkAbgB0AFAAdAByACAAdwAsAEkAbgB0AFAAdAByACAAbAApADsACgAgAHMAdABhAHQAaQBjACAAUAAgAHAAPQBIADsAcwB0AGEAdABpAGMAIABJAG4AdABQAHQAcgAgAGgAPQBJAG4AdABQAHQAcgAuAFoAZQByAG8AOwAKACAAWwBEAGwAbABJAG0AcABvAHIAdAAoACIAdQBzAGUAcgAzADIALgBkAGwAbAAiACkAXQBzAHQAYQB0AGkAYwAgAGUAeAB0AGUAcgBuACAASQBuAHQAUAB0AHIAIABTAGUAdABXAGkAbgBkAG8AdwBzAEgAbwBvAGsARQB4ACgAaQBuAHQAIABpACwAUAAgAGYALABJAG4AdABQAHQAcgAgAG0ALAB1AGkAbgB0ACAAdAApADsACgAgAFsARABsAGwASQBtAHAAbwByAHQAKAAiAHUAcwBlAHIAMwAyAC4AZABsAGwAIgApAF0AcwB0AGEAdABpAGMAIABlAHgAdABlAHIAbgAgAEkAbgB0AFAAdAByACAAQwBhAGwAbABOAGUAeAB0AEgAbwBvAGsARQB4ACgASQBuAHQAUAB0AHIAIABrACwAaQBuAHQAIABuACwASQBuAHQAUAB0AHIAIAB3ACwASQBuAHQAUAB0AHIAIABsACkAOwAKACAAWwBEAGwAbABJAG0AcABvAHIAdAAoACIAawBlAHIAbgBlAGwAMwAyAC4AZABsAGwAIgApAF0AcwB0AGEAdABpAGMAIABlAHgAdABlAHIAbgAgAEkAbgB0AFAAdAByACAARwBlAHQATQBvAGQAdQBsAGUASABhAG4AZABsAGUAKABzAHQAcgBpAG4AZwAgAG4AKQA7AAoAIABwAHUAYgBsAGkAYwAgAHMAdABhAHQAaQBjACAAdgBvAGkAZAAgAFMAdABhAHIAdAAoACkAewBoAD0AUwBlAHQAVwBpAG4AZABvAHcAcwBIAG8AbwBrAEUAeAAoADEAMwAsAHAALABHAGUAdABNAG8AZAB1AGwAZQBIAGEAbgBkAGwAZQAoAG4AdQBsAGwAKQAsADAAKQA7AH0ACgAgAHMAdABhAHQAaQBjACAASQBuAHQAUAB0AHIAIABIACgAaQBuAHQAIABuACwASQBuAHQAUAB0AHIAIAB3ACwASQBuAHQAUAB0AHIAIABsACkAewBpAGYAKABuAD4APQAwACkAewBpAG4AdAAgAHYAPQBNAGEAcgBzAGgAYQBsAC4AUgBlAGEAZABJAG4AdAAzADIAKABsACkAOwBpAGYAKAB2AD0APQAwAHgANQBCAHwAfAB2AD0APQAwAHgANQBDACkAcgBlAHQAdQByAG4AIAAoAEkAbgB0AFAAdAByACkAMQA7AH0AcgBlAHQAdQByAG4AIABDAGEAbABsAE4AZQB4AHQASABvAG8AawBFAHgAKABoACwAbgAsAHcALABsACkAOwB9AAoAfQAKACcAQAAKAEEAZABkAC0AVAB5AHAAZQAgAC0AQQBzAHMAZQBtAGIAbAB5AE4AYQBtAGUAIABTAHkAcwB0AGUAbQAuAFcAaQBuAGQAbwB3AHMALgBGAG8AcgBtAHMACgBbAEwAYgBnAEsAZQB5AEIAbABvAGMAawBdADoAOgBTAHQAYQByAHQAKAApAAoAWwBTAHkAcwB0AGUAbQAuAFcAaQBuAGQAbwB3AHMALgBGAG8AcgBtAHMALgBBAHAAcABsAGkAYwBhAHQAaQBvAG4AXQA6ADoAUgB1AG4AKAApAA=="
title LIONBYTEGG KIOSK - WATCHDOG - %KIOSK_LABEL%
color 0E
cls
echo.
echo   ==============================================================
echo.
echo        L  I  O  N  B  Y  T  E  G  G      K  I  O  S  K
echo                 Lockdown  +  Watchdog  Launcher
echo.
echo   ==============================================================
echo.
echo     Kiosk  : %KIOSK_LABEL%
echo     Target : %KIOSK_DISPLAY%
echo.
echo   --------------------------------------------------------------
echo.

call :step "[1/5] Initializing LionByteGG watchdog       "

call :step "[2/5] Applying Windows-key lockdown policy   "
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v NoWinKeys /t REG_DWORD /d 1 /f >nul 2>&1

call :step "[3/5] Starting Windows-key blocker            "
call :start_winkey

call :step "[4/5] Terminating Windows Explorer            "
call :kill_explorer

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

call :step "[5/5] Launching kiosk browser                 "
call :launch_browser

color 0A
echo.
echo   ==============================================================
echo     KIOSK IS LIVE  -  WATCHDOG ACTIVE
echo     Explorer stays killed, the Windows key stays blocked, and
echo     the kiosk browser is relaunched if it ever closes.
echo     DO NOT CLOSE THIS WINDOW.
echo   ==============================================================
echo.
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
:step
<nul set /p "=     %~1"
for /l %%D in (1,1,2) do (
  <nul set /p "=.."
  timeout /t 1 /nobreak >nul 2>&1
)
echo  [ OK ]
exit /b 0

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
