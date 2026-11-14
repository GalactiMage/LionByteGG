@echo off
REM ==================================================================
REM  run_forever.bat  -  keeps one LionByte service running.
REM  Usage:  call run_forever.bat <command and arguments>
REM          e.g.  call "%~dp0run_forever.bat" python main.py
REM
REM  If the service crashes or exits, it is restarted after 5 seconds.
REM  Exit code 99 means "stopped on purpose" and is never restarted.
REM  It is NOT restarted when Nova's "Stop Server" button was used:
REM  that writes data\.services_stopped, which this script honors.
REM  ("Start LionServices.bat" clears that flag on every start.)
REM ==================================================================
setlocal
set "STOPFLAG=%~dp0data\.services_stopped"
REM Tells the bots their own restart command should just exit (this loop restarts them).
set "LIONBYTE_SUPERVISED=1"

:loop
echo.
echo [%date% %time%] Starting: %*
%*
set "CODE=%errorlevel%"
if "%CODE%"=="99" (
    echo [%date% %time%] Stopped on purpose ^(exit code 99^) - not restarting.
    exit /b 0
)
if exist "%STOPFLAG%" (
    echo [%date% %time%] Stopped from Nova - not restarting.
    exit /b 0
)
echo [%date% %time%] Exited with code %CODE%. Restarting in 5 seconds (Ctrl+C to cancel)...
timeout /t 5 /nobreak >nul
goto loop
