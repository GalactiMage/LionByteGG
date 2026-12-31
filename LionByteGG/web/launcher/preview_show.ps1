# Shows the kiosk start-up screen on this PC, or with -Setup the set-up window, or with -Maint the Maintenance
# Mode window, and nothing else: nothing is installed, locked, changed, closed, uninstalled or turned off.
# Run it with "Preview Kiosk Startup.bat", "Preview Kiosk Setup.bat" or "Preview Maintenance Mode.bat".
# The real thing is kiosk_watchdog.ps1.
param([string]$Label = 'PC Room Kiosk 1', [switch]$Setup, [switch]$Maint)
if ($Setup -or $Maint) {
  $K = @{ Label = $Label; Profile = ''; PlanFile = ''; DoneFile = '' }; $S = @{ Server = $false; Nova = $true }
  function Stop-ThisPC { 0 }          # the preview never restarts anything
  function Get-Reply { $null }
  function Sync-Nova { }
  function Set-Lockdown { $true }     # or locks anything
  function Add-Log { }
  . ([scriptblock]::Create([IO.File]::ReadAllText((Join-Path $PSScriptRoot 'kiosk_setup.ps1'))))
  . ([scriptblock]::Create([IO.File]::ReadAllText((Join-Path $PSScriptRoot 'kiosk_maint.ps1'))))
  function Install-Kiosk { '' }       # or installs anything
  $Z.Preview = $true; $Maint.Preview = $true
  if ($Setup) { Start-Setup; exit 0 }
  $Maint.Until = (Get-Date).AddMinutes($Maint.Minutes)
  $how = Show-Maint
  Add-Type -AssemblyName System.Windows.Forms
  [void][Windows.Forms.MessageBox]::Show("That was the preview. You picked: $how. Nothing on this PC was changed.", 'LionByteGG Maintenance Mode preview')
  exit 0
}
$code = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'kiosk_show.cs'))
Add-Type -IgnoreWarnings -TypeDefinition $code -ReferencedAssemblies PresentationCore, PresentationFramework, WindowsBase, System.Xaml
$names = [string[]]@('Windows key', 'Windows desktop', 'Nova', 'Ctrl+Alt+Del', 'Card scanner', 'Shutdown timer', 'Kiosk')
$says = @('Locked', 'Hidden', 'Connected', 'Locked', 'Ready', '8:00 PM', 'Opening')
if (-not [LbgKiosk.Show]::Open($Label, $names)) { 'The start-up screen could not open: ' + [LbgKiosk.Show]::Problem; Start-Sleep -Seconds 8; exit 1 }
for ($i = 0; $i -lt $names.Count; $i++) { Start-Sleep -Milliseconds 300; [LbgKiosk.Show]::Done($i, $says[$i], 0) }
[LbgKiosk.Show]::Verify()
Start-Sleep -Seconds 2
[LbgKiosk.Show]::Finish(12000)
