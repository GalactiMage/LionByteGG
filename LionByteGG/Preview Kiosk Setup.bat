@echo off
REM Shows the kiosk set-up window on this PC. It is only a preview: nothing is installed and nothing restarts.
title LionByteGG kiosk set-up preview
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0web\launcher\preview_show.ps1" -Setup
