@echo off
REM Shows the kiosk Maintenance Mode window (what Pause watchdog opens) on this PC. It is only a preview:
REM nothing is unlocked, restarted, shut down or uninstalled.
title LionByteGG Maintenance Mode preview
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0web\launcher\preview_show.ps1" -Maint
