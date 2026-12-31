#KIOSK-WATCHDOG#
# LionByteGG Nova - kiosk watchdog. Nova adds this file to the end of every kiosk launcher (.bat).
#  - keeps the kiosk locked: no Windows key, no desktop, kiosk screen always open
#  - turns the PC off at the time set in Nova (Settings > Arena > Kiosks), even if Nova is down
#  - restarts or turns off the PC when staff press the buttons in Nova's Settings
#  - tells Nova which USB keyboards it can see (the card scanner is one), and resets the scanner when staff ask
#  - takes every way out off the Ctrl+Alt+Del screen (no Task Manager, Lock, Sign out...), so only Cancel is left
#  - shows the start-up screen (kiosk_show.cs, also added by Nova) the first time it runs
#  - pauses when staff press Pause watchdog in the kiosk's Admin Panel: Maintenance Mode (kiosk_maint.ps1), with
#    the Windows desktop open and buttons to start the watchdog again, restart, shut down or uninstall the kiosk
#  - or, in a launcher someone just downloaded, asks before turning the PC into a kiosk (kiosk_setup.ps1)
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
  Log = New-Object System.Collections.ArrayList; Tick = 0; Boot = @(); BootAt = 0; Timeout = 4000
}

# Ctrl+Alt+Del. Windows always shows its own screen for it: no program can stop that (only the Keyboard
# Filter in Windows Enterprise / Education can). What we can do is take every way out off that screen, so
# only Cancel is left: no Task Manager (Ctrl+Shift+Esc too), Lock, Sign out, Change a password or power
# button. "Switch user" is a whole-PC setting, set once by kiosk setup. These are this Windows account's own
# policies, so no admin is needed, and they are put back every 30 seconds if anything took them off.
# Off in Maintenance Mode and Uninstall. Never on the Nova server. If Nova can't be reached for 10 minutes
# they come off by themselves, so staff are never locked out of a broken kiosk, and go back on when Nova
# answers. Tests point Root / Base somewhere harmless.
$Lock = @{
  Root = [Microsoft.Win32.Registry]::CurrentUser; Base = 'Software\Microsoft\Windows\CurrentVersion\Policies'
  Keys = @(@('System', 'DisableTaskMgr'), @('System', 'DisableLockWorkstation'), @('System', 'DisableChangePassword'), @('Explorer', 'NoLogoff'), @('Explorer', 'NoClose'))
  On = $null; LostAt = $null; Relaxed = $false
}

# The card scanner. To Windows it is just a USB keyboard ("HID Keyboard Device", no driver), so every
# 20 seconds we list the USB keyboards (vendor:product id and the name the device gives itself) and
# send that to Nova, which works out which one is the scanner. Reset scanner runs a Windows task that
# was made when this kiosk was set up (kiosk_setup.ps1): only Windows itself (SYSTEM) may restart a device.
$SC = @{
  Task = 'LionByteGG Scanner Reset'; Ask = (Join-Path $env:ProgramData 'LionByteGG\scanner-ask.txt')
  Result = (Join-Path $env:ProgramFiles 'LionByteGG\scanner-result.txt')
  Names = @{}; List = ''; Bad = $false; Next = [DateTime]::MinValue; HasTask = $null; NextTask = [DateTime]::MinValue
  Run = $null; Said = ''; Done = ''; State = ''; Name = ''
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
# Is the key blocker (Windows key, Alt+Tab, Alt+F4, Alt+Esc, Ctrl+Esc) running? It holds this name while it is.
function Test-KeyBlock { try { $x = [Threading.Mutex]::OpenExisting('Local\LionByteGGKioskKeys2'); $x.Dispose(); return $true } catch { return $false } }
function Set-KeyPolicy { & reg.exe add 'HKCU\Software\Microsoft\Windows\CurrentVersion\Policies\Explorer' /v NoWinKeys /t REG_DWORD /d 1 /f 2>&1 | Out-Null }
# In Maintenance Mode the Windows-key blocker goes too. It has no window: find it by what it runs.
function Stop-KeyBlock {
  if (-not $env:WINKEY_PS) { return }
  $bit = $env:WINKEY_PS.Substring(0, [Math]::Min(96, $env:WINKEY_PS.Length))
  foreach ($p in @(Get-CimInstance -ClassName Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue)) {
    if ($p.ProcessId -ne $PID -and ([string]$p.CommandLine).Contains($bit)) { try { Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop } catch { } }
  }
}
# Ctrl+Alt+Del on (only Cancel left) or off. With -WinKey, the Windows key policy goes with it.
function Set-Lockdown([bool]$on, [switch]$WinKey) {
  $ok = $true
  $all = @($Lock.Keys); if ($WinKey) { $all += , @('Explorer', 'NoWinKeys') }
  foreach ($k in $all) {
    try {
      $path = $Lock.Base + '\' + $k[0]
      $key = $(if ($on) { $Lock.Root.CreateSubKey($path) } else { $Lock.Root.OpenSubKey($path, $true) })
      if (-not $key) { continue }
      try { if ($on) { $key.SetValue($k[1], 1, [Microsoft.Win32.RegistryValueKind]::DWord) } else { $key.DeleteValue($k[1], $false) } } finally { $key.Close() }
    } catch { $ok = $false }
  }
  $Lock.On = $on
  return $ok
}
function Test-Lockdown {
  foreach ($k in $Lock.Keys) {
    try {
      $key = $Lock.Root.OpenSubKey($Lock.Base + '\' + $k[0]); if (-not $key) { return $false }
      try { if ([int]$key.GetValue($k[1], 0) -ne 1) { return $false } } finally { $key.Close() }
    } catch { return $false }
  }
  return $true
}
# Every 30 seconds: put it back if anything took it off, or open it up while Nova is gone (see $Lock above).
function Update-Lockdown {
  if ($S.Server) { return }
  $lost = $S.Nova -eq $false -and $Lock.LostAt -and ((Get-Date) - $Lock.LostAt).TotalMinutes -ge 10
  if ($lost) {
    if (-not $Lock.Relaxed) { [void](Set-Lockdown $false); $Lock.Relaxed = $true; Add-Log 'No Nova for 10 minutes: Ctrl+Alt+Del opened up' }
    return
  }
  if ($Lock.Relaxed) { $Lock.Relaxed = $false; Add-Log 'Nova is back: Ctrl+Alt+Del locked again' }
  [void](Set-Lockdown $true)
}
function Test-Desktop { [bool](Get-Process -Name explorer -ErrorAction SilentlyContinue) }
function Test-Screen { [bool](Get-Process -Name $K.Exe -ErrorAction SilentlyContinue) }
function Stop-Desktop {
  for ($i = 0; $i -lt 5; $i++) {
    & taskkill.exe /F /IM explorer.exe 2>&1 | Out-Null
    Start-Sleep -Seconds 1
    if (-not (Test-Desktop)) { return }
  }
}
# The kiosk's own browser closes (Maintenance Mode). -Every closes every copy of that browser, so one that
# staff opened in Maintenance Mode doesn't stay open behind the kiosk.
function Stop-Screen([switch]$Every) {
  foreach ($p in @(Get-CimInstance -ClassName Win32_Process -Filter ("Name='{0}.exe'" -f $K.Exe) -ErrorAction SilentlyContinue)) {
    if ($Every -or ([string]$p.CommandLine).IndexOf([string]$K.Profile, [StringComparison]::OrdinalIgnoreCase) -ge 0) { & taskkill.exe /F /T /PID $p.ProcessId 2>&1 | Out-Null }
  }
  for ($i = 0; $i -lt 10 -and $Every -and (Test-Screen); $i++) { Start-Sleep -Milliseconds 300 }
}
function Start-Desktop { if (-not (Test-Desktop)) { try { Start-Process -FilePath (Join-Path $env:SystemRoot 'explorer.exe') } catch { } } }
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
  $u = '{0}/api/arena/kiosk/{1}/launcher?v=5&pc={2}&state={3}&left={4}' -f $K.Base, $K.Id, [Uri]::EscapeDataString([string]$K.Pc), $state, [int][Math]::Ceiling($left)
  if ($state -ne 'setup') {
    $u += '&kb={0}&kbx={1}&rs={2}&sc={3}' -f [Uri]::EscapeDataString($SC.List), $(if ($SC.Bad) { 1 } else { 0 }), $(if ($null -eq $SC.HasTask) { '' } elseif ($SC.HasTask) { 1 } else { 0 }), [Uri]::EscapeDataString($SC.Said)
  }
  $resp = $null
  try {
    $r = [Net.HttpWebRequest][Net.WebRequest]::Create($u)
    $r.Timeout = $S.Timeout; $r.ReadWriteTimeout = $S.Timeout; $r.Proxy = $null; $r.UserAgent = 'LionByteGG-Kiosk'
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
  if ($up) { $Lock.LostAt = $null } elseif (-not $Lock.LostAt) { $Lock.LostAt = Get-Date }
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
  Read-Scanner $d.scanner $d.reset
}
# Staff pressed Restart or Shut down in Nova's Settings (or called it off), or Pause watchdog in the
# kiosk's Admin Panel: Maintenance Mode, straight away (whoever pressed it is standing at the kiosk).
function Read-Order($ask) {
  if ($S.Server -or -not $ask -or -not $ask.id -or $ask.do -notin 'restart', 'shutdown', 'maintenance') {
    if ($S.Order -and $S.Order.Do -ne 'maintenance') { $S.Order = $null; Add-Log 'Staff called it off' }
    return
  }
  if ($ask.id -eq $S.LastOrder -or ($S.Order -and $S.Order.Id -eq $ask.id)) { return }
  if ($ask.do -eq 'maintenance') {
    if ($Maint.On) { $S.LastOrder = [string]$ask.id; return }           # already in it
    $S.Order = @{ Id = [string]$ask.id; Do = 'maintenance'; Ends = Get-Date }
    Add-Log 'Staff paused the watchdog'
    return
  }
  $wait = [int]$ask.wait; if ($wait -lt 3 -or $wait -gt 60) { $wait = 15 }
  $S.Order = @{ Id = [string]$ask.id; Do = [string]$ask.do; Ends = (Get-Date).AddSeconds($wait) }
  Add-Log $(if ($ask.do -eq 'restart') { 'Staff asked for a restart' } else { 'Staff asked this PC to shut down' })
}
# ------------------------------------------------------------------ the card scanner
function Get-Keyboards {
  $out = @{}
  foreach ($d in @(Get-CimInstance -ClassName Win32_PnPEntity -Filter "PNPClass='Keyboard'" -ErrorAction Stop)) {
    if ($d.Present -eq $false -or $d.ConfigManagerErrorCode -eq 45) { continue }       # remembered, but not plugged in
    if ([string]$d.DeviceID -notmatch '^HID\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})') { continue }  # USB keyboards only
    $id = '{0}:{1}' -f $Matches[1].ToUpper(), $Matches[2].ToUpper()
    if (-not $out.ContainsKey($id) -or -not $out[$id]) { $out[$id] = Get-KeyboardName ([string]$d.DeviceID) }
  }
  return $out
}
# The name the device gives itself (e.g. "Barcode Scanner"), from it or the USB device above it. Looked up once.
function Get-KeyboardName([string]$iid) {
  if ($SC.Names.ContainsKey($iid)) { return $SC.Names[$iid] }
  $name = ''; $at = $iid
  try {
    for ($i = 0; $i -lt 3 -and -not $name -and $at; $i++) {
      $p = @(Get-PnpDeviceProperty -InstanceId $at -KeyName 'DEVPKEY_Device_BusReportedDeviceDesc', 'DEVPKEY_Device_Parent' -ErrorAction Stop)
      $name = [string](($p | Where-Object { $_.KeyName -eq 'DEVPKEY_Device_BusReportedDeviceDesc' }).Data)
      $at = [string](($p | Where-Object { $_.KeyName -eq 'DEVPKEY_Device_Parent' }).Data)
      if ($at -notmatch '^USB\\') { $at = '' }
    }
  } catch { }
  $name = (($name -replace '[^A-Za-z0-9 ._()+-]', ' ') -replace '\s+', ' ').Trim()
  if ($name.Length -gt 40) { $name = $name.Substring(0, 40) }
  $SC.Names[$iid] = $name
  return $name
}
function Update-Keyboards {
  $SC.Next = (Get-Date).AddSeconds(20)
  try { $seen = Get-Keyboards; $SC.Bad = $false } catch { $SC.Bad = $true; return }
  $SC.List = (@($seen.Keys | Sort-Object | Select-Object -First 10 | ForEach-Object { '{0}~{1}' -f $_, $seen[$_] }) -join '|')
}
function Test-ResetTask {
  $SC.NextTask = (Get-Date).AddMinutes(5)
  & schtasks.exe /query /tn $SC.Task 2>&1 | Out-Null
  $SC.HasTask = ($LASTEXITCODE -eq 0)
  return $SC.HasTask
}
function Read-Scanner($info, $ask) {
  if ($info) { $SC.State = [string]$info.state }
  if ($S.Server -or -not $ask -or -not $ask.id) { return }
  if ($ask.id -eq $SC.Done -or ($SC.Run -and $SC.Run.Id -eq $ask.id)) { return }
  Start-ScannerReset ([string]$ask.id) ([string]$ask.target)
}
# Staff pressed Reset scanner: hand the scanner's id to the task, start it, and wait for its answer.
function Start-ScannerReset([string]$id, [string]$target) {
  $SC.Done = $id; $S.NextPoll = Get-Date
  Add-Log 'Staff asked to reset the card scanner'
  if ($target -notmatch '^([0-9A-F]{4}:[0-9A-F]{4}|ALL)$') { $target = 'ALL' }
  if (-not (Test-ResetTask)) { $SC.Said = "$id.none"; Add-Log 'Scanner reset is not set up on this PC'; return }
  $before = $null
  try { if ([IO.File]::Exists($SC.Result)) { $before = [IO.File]::GetLastWriteTimeUtc($SC.Result) } } catch { }
  try { [void][IO.Directory]::CreateDirectory((Split-Path $SC.Ask)); [IO.File]::WriteAllText($SC.Ask, $target) } catch { }
  & schtasks.exe /run /tn $SC.Task 2>&1 | Out-Null
  if ($LASTEXITCODE -ne 0) { $SC.Said = "$id.deny"; Add-Log 'Windows would not start the scanner reset'; return }
  $SC.Run = @{ Id = $id; Until = (Get-Date).AddSeconds(40); Before = $before }
  $SC.Said = "$id.run"
}
function Step-ScannerReset {
  $r = $SC.Run; $stamp = $null
  try { if ([IO.File]::Exists($SC.Result)) { $stamp = [IO.File]::GetLastWriteTimeUtc($SC.Result) } } catch { }
  if ($stamp -and $stamp -ne $r.Before) {
    $txt = ''; try { $txt = [IO.File]::ReadAllText($SC.Result).Trim() } catch { }
    Complete-ScannerReset $(if ($txt -match '^ok') { 'ok' } elseif ($txt -match '^missing') { 'missing' } else { 'fail' })
  }
  elseif ((Get-Date) -gt $r.Until) { Complete-ScannerReset 'fail' }
}
function Complete-ScannerReset([string]$how) {
  $SC.Said = '{0}.{1}' -f $SC.Run.Id, $how; $SC.Run = $null
  $S.NextPoll = Get-Date; $SC.Next = (Get-Date).AddSeconds(3)       # tell Nova, and look at the keyboards again soon
  Add-Log $(if ($how -eq 'ok') { 'Card scanner reset' } elseif ($how -eq 'missing') { 'Scanner reset: no scanner plugged in' } else { 'Scanner reset did not work' })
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
  if ($h -ge 29) { ''; Get-Logo; ''; Middle (Paint Dim 'K I O S K   W A T C H D O G') $W; '' }
  $live = $(if ($p.State -eq 'count') { (Paint Amber "$Dot TURNING OFF") } elseif ($S.Screen) { (Paint Green "$Dot LIVE") } else { (Paint Red "$Dot STARTING") })
  Rule $Box.TL $Box.TR ([string]$K.Label).ToUpper() $live 'Bright'
  Row
  Two (Pair 'Kiosk screen' $(if ($S.Screen) { 'Green' } else { 'Red' }) $(if ($S.Screen) { 'Running' } else { 'Opening' })) (Pair 'Windows key' 'Green' 'Blocked')
  Two (Pair 'Nova' $(if ($S.Nova) { 'Green' } else { 'Red' }) $(if ($S.Nova) { 'Connected' } else { 'No answer' })) (Pair 'Desktop' 'Green' 'Hidden')
  Two (Pair 'Time' 'Gold' (Show-Time $now)) (Pair 'Running for' 'Gold' (Show-Span ((Get-Date) - $S.Started)))
  $look = switch ($SC.State) { 'ok' { 'Green', 'Connected' } 'guess' { 'Green', 'Connected' } 'missing' { 'Red', 'Not found' } 'unknown' { 'Amber', 'Pick it in Nova' } default { 'Dim', $(if ($SC.Bad) { "Can't check" } else { 'Checking' }) } }
  $rset = $(if ($SC.Run) { 'Amber', 'Resetting' } elseif ($SC.HasTask) { 'Green', 'Ready' } elseif ($SC.HasTask -eq $false) { 'Amber', 'Not set up' } else { 'Dim', 'Checking' })
  Two (Pair 'Card scanner' $look[0] $look[1]) (Pair 'Scanner reset' $rset[0] $rset[1])
  $cad = $(if ($S.Server) { 'Dim', 'Open (Nova PC)' } elseif ($Lock.Relaxed) { 'Amber', 'Open (no Nova)' } elseif ($Lock.On) { 'Green', 'Locked' } else { 'Amber', 'Not locked' })
  $alt = $(if ($S.Server) { 'Dim', 'Open (Nova PC)' } elseif ($Maint.On) { 'Amber', 'Open' } elseif (Test-KeyBlock) { 'Green', 'Blocked' } else { 'Amber', 'Not blocked' })
  Two (Pair 'Ctrl+Alt+Del' $cad[0] $cad[1]) (Pair 'Alt+Tab' $alt[0] $alt[1])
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
  Middle (Paint Dim 'Leave this window open. Staff: Pause watchdog in the Admin Panel.') $W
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
function Get-LogoRows([int]$lit) { Get-Logo $lit; ''; Middle (Paint Text 'S   E   R   V   I   C   E   S') $W }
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
#KIOSK-SHOW-CODE#
# The start-up screen: the gold logo and the steps below, ticked off as they really happen. Skipped when
# the watchdog is only restarting. If it can't run on this PC, start-up carries on without it.
function Open-Show($names) {
  if ($env:KIOSK_RESTARTED -or -not $ShowCode) { return $false }
  try {
    Add-Type -IgnoreWarnings -TypeDefinition $ShowCode -ReferencedAssemblies PresentationCore, PresentationFramework, WindowsBase, System.Xaml -ErrorAction Stop
    return [bool][LbgKiosk.Show]::Open([string]$K.Label, [string[]]$names)
  } catch { return $false }
}
function Get-ScreenWindow {
  foreach ($p in @(Get-Process -Name $K.Exe -ErrorAction SilentlyContinue)) { if ($p.MainWindowHandle -ne [IntPtr]::Zero) { return $p.MainWindowHandle } }
  return [IntPtr]::Zero
}
function Start-Kiosk {
  Initialize-Window
  # name on the start-up screen, name in the terminal, what to do (gives back: what it says when done, 0 = good / 1 = heads-up)
  $steps = @(
    @('Windows key', 'Locking the Windows key', { Set-KeyPolicy; Start-KeyBlock; $S.NextKeys = (Get-Date).AddSeconds(30); @{ Text = 'Locked'; Mood = 0 } }),
    @('Windows desktop', 'Hiding the Windows desktop', { Stop-Desktop; if (Test-Desktop) { @{ Text = 'Still open'; Mood = 1 } } else { @{ Text = 'Hidden'; Mood = 0 } } }),
    @('Nova', 'Connecting to Nova', { Read-Plan; Update-Keyboards; [void](Test-ResetTask); Sync-Nova 'idle' 0; $S.NextPoll = (Get-Date).AddSeconds(10); if ($S.Nova) { @{ Text = 'Connected'; Mood = 0 } } else { @{ Text = 'No answer'; Mood = 1 } } }),
    @('Ctrl+Alt+Del', 'Locking Ctrl+Alt+Del', {
      if ($S.Server) { Add-Log 'This PC runs Nova, so Ctrl+Alt+Del stays open'; return @{ Text = 'Open (Nova PC)'; Mood = 1 } }
      if ((Set-Lockdown $true) -and (Test-Lockdown)) { @{ Text = 'Locked'; Mood = 0 } } else { Add-Log 'Windows would not lock Ctrl+Alt+Del: run the kiosk setup again and click Yes on the Windows prompt'; @{ Text = 'Not locked'; Mood = 1 } } }),
    @('Card scanner', 'Starting the card scanner', {
      if ($SC.State -in 'ok', 'guess') { return @{ Text = 'Ready'; Mood = 0 } }
      if ($SC.State -eq 'missing') { Add-Log 'Card scanner not found: check its cable'; return @{ Text = 'Not found'; Mood = 1 } }
      if ($SC.State -eq 'unknown') { return @{ Text = 'Pick it in Nova'; Mood = 1 } }
      if ($SC.Bad) { return @{ Text = "Can't check"; Mood = 1 } }
      if ($S.Nova) { @{ Text = 'Ready'; Mood = 0 } } else { @{ Text = 'Waiting for Nova'; Mood = 1 } } }),
    @('Shutdown timer', 'Checking the shutdown timer', {
      $n = (Get-Date) + $S.Offset; $p = Step-Power $n
      if (-not $p.At) { Add-Log 'No shutdown time set'; @{ Text = 'Off'; Mood = 0 } }
      else {
        Add-Log ('Turns off {0} at {1}' -f $p.At.DayOfWeek, (Show-Time $p.At))
        @{ Text = $(if ($p.At.Date -eq $n.Date) { Show-Time $p.At } else { '{0} {1}' -f ([string]$p.At.DayOfWeek).Substring(0, 3), (Show-Time $p.At) }); Mood = 0 }
      } }),
    @('Kiosk', 'Opening the kiosk', { if (-not $env:KIOSK_RESTARTED -or -not (Test-Screen)) { Start-Screen }; $S.Screen = $true; Add-Log 'Kiosk is live'; @{ Text = 'Opening'; Mood = 0 } })
  )
  $S.Boot = @($steps | ForEach-Object { $_[1] })
  for ($i = 1; $i -le 5; $i++) { Show-Rows (Get-LogoRows $i); Start-Sleep -Milliseconds 60 }
  $show = Open-Show @($steps | ForEach-Object { $_[0] })
  for ($i = 0; $i -lt $steps.Count; $i++) {
    $S.BootAt = $i; Show-Rows (Get-BootRows 5); Start-Sleep -Milliseconds 300
    $said = $null
    try { $said = @(& $steps[$i][2])[-1] } catch { Add-Log "Start-up step failed: $($steps[$i][1])" }
    if ($show) { try { if ($said) { [LbgKiosk.Show]::Done($i, $said.Text, $said.Mood) } else { [LbgKiosk.Show]::Done($i, 'Problem', 1) } } catch { } }
  }
  $S.Screen = $true
  if ($show) {                                        # let the kiosk load underneath, then fade into it
    try {
      [LbgKiosk.Show]::Verify()
      for ($i = 0; $i -lt 32 -and (Get-ScreenWindow) -eq [IntPtr]::Zero; $i++) { Start-Sleep -Milliseconds 250 }
      Start-Sleep -Milliseconds 1200
      [LbgKiosk.Show]::Front((Get-ScreenWindow))
      [LbgKiosk.Show]::Finish(12000)
      [LbgKiosk.Show]::Front((Get-ScreenWindow))
      if ([LbgKiosk.Show]::Broken) { Add-Log 'The start-up screen had a problem' }
    } catch { }
  }
  $S.BootAt = $S.Boot.Count; Show-Rows (Get-BootRows 5); Start-Sleep -Milliseconds 500
  $S.NextLook = (Get-Date).AddSeconds(8)
}
function Step-Watchdog {
  $t = Get-Date
  if ($t -ge $S.NextLook) { Watch-Kiosk; $S.NextLook = (Get-Date).AddSeconds(3) }
  if ($t -ge $S.NextKeys) { Start-KeyBlock; Update-Lockdown; $S.NextKeys = (Get-Date).AddSeconds(30) }
  if ($SC.Run) { Step-ScannerReset }
  elseif ($t -ge $SC.Next) { Update-Keyboards }
  elseif ($t -ge $SC.NextTask) { [void](Test-ResetTask) }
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
# Pause watchdog goes straight into Maintenance Mode (kiosk_maint.ps1).
function Step-Order {
  if ($S.Order.Do -eq 'maintenance') { Enter-Maintenance; return }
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

#KIOSK-SETUP-CODE#
#KIOSK-MAINT-CODE#
# --- main ---
if ($env:KIOSK_SETUP) { Start-Setup; exit 0 }
Start-Kiosk
while ($true) {
  try { Step-Watchdog } catch { Add-Log ('Problem: ' + $_.Exception.Message) }
  Start-Sleep -Milliseconds 400
}
