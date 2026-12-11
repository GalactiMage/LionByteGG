@echo off
REM Plays the kiosk start-up screen on this PC (about 8 seconds). Nothing is locked or turned off.
title LionByteGG kiosk start-up preview
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0web\launcher\preview_show.ps1"
