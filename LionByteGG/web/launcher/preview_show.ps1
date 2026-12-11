# Plays the kiosk start-up show on this PC, and nothing else: nothing is locked, closed or turned off.
# Run it with "Preview Kiosk Startup.bat". The real thing is kiosk_watchdog.ps1.
param([string]$Label = 'PC Room Kiosk 1')
$code = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'kiosk_show.cs'))
Add-Type -IgnoreWarnings -TypeDefinition $code -ReferencedAssemblies PresentationCore, PresentationFramework, WindowsBase, System.Xaml, System.Drawing
$names = [string[]]@('WINDOWS KEY', 'NOVA', 'SHUTDOWN TIMER', 'WATCHDOG', 'KIOSK')
$says = @('Blocked', 'Connected', '8:00 PM', 'Armed', 'Ready')
if (-not [LbgKiosk.Show]::Open($Label, 'nova', $env:COMPUTERNAME, $names)) { 'The show could not start: ' + [LbgKiosk.Show]::Problem; Start-Sleep -Seconds 8; exit 1 }
for ($i = 0; $i -lt 5; $i++) { Start-Sleep -Milliseconds 300; [LbgKiosk.Show]::Done($i, $says[$i], 0) }
[void][LbgKiosk.Show]::Takeover(10000)
Start-Sleep -Seconds 3
[LbgKiosk.Show]::Finish(12000)
