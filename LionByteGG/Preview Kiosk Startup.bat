@echo off
REM Plays the kiosk start-up animation on this PC (about 15 seconds). Nothing is locked or turned off.
title LionByteGG kiosk start-up preview
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0web\launcher\preview_show.ps1"
