# Shows the kiosk start-up screen on this PC, or with -Setup the set-up window, and nothing else: nothing is
# installed, locked, closed or turned off. Run it with "Preview Kiosk Startup.bat" or "Preview Kiosk Setup.bat".
# The real thing is kiosk_watchdog.ps1.
param([string]$Label = 'PC Room Kiosk 1', [switch]$Setup)
if ($Setup) {
  $K = @{ Label = $Label }; $S = @{ Server = $false }
  function Stop-ThisPC { 0 }          # the preview never restarts anything
  function Get-Reply { $null }
  . ([scriptblock]::Create([IO.File]::ReadAllText((Join-Path $PSScriptRoot 'kiosk_setup.ps1'))))
  function Install-Kiosk { '' }       # or installs anything
  $Z.Preview = $true
  Start-Setup
  exit 0
}
$code = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'kiosk_show.cs'))
Add-Type -IgnoreWarnings -TypeDefinition $code -ReferencedAssemblies PresentationCore, PresentationFramework, WindowsBase, System.Xaml
$names = [string[]]@('Windows key', 'Windows desktop', 'Nova', 'Shutdown timer', 'Kiosk')
$says = @('Locked', 'Hidden', 'Connected', '8:00 PM', 'Opening')
if (-not [LbgKiosk.Show]::Open($Label, $names)) { 'The start-up screen could not open: ' + [LbgKiosk.Show]::Problem; Start-Sleep -Seconds 8; exit 1 }
for ($i = 0; $i -lt 5; $i++) { Start-Sleep -Milliseconds 300; [LbgKiosk.Show]::Done($i, $says[$i], 0) }
[LbgKiosk.Show]::Verify()
Start-Sleep -Seconds 2
[LbgKiosk.Show]::Finish(12000)
