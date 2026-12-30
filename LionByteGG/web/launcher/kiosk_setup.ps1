# LionByteGG Nova - the kiosk set-up window. Nova adds this file to the watchdog inside every downloaded
# launcher (.bat). It is what people see when they run the file they downloaded:
#   "Are you sure?"  No = close, nothing is changed.
#                    Yes = put the launcher in this PC's Startup folder, set up Reset scanner (Windows asks for
#                          admin permission once), then restart the PC after 10 seconds.
# From then on the launcher runs from the Startup folder, where this window is skipped.
# Keep it plain ASCII, and never start a line with a colon.
$Z = @{ Win = $null; Stage = 'ask'; Step = 0; Next = [DateTime]::MaxValue; Ends = $null; Preview = $false; File = ''; Skin = ''
        Admin = $null; AdminUntil = $null; AdminAsked = $false; ScanWarn = $false }
$Z.Skin = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
  Title="LionByteGG Kiosk Setup" Width="700" SizeToContent="Height" WindowStyle="None" AllowsTransparency="True" Background="Transparent"
  ResizeMode="NoResize" WindowStartupLocation="CenterScreen" Topmost="True" FontFamily="Segoe UI" UseLayoutRounding="True" SnapsToDevicePixels="True" Opacity="0">
 <Window.Resources>
  <LinearGradientBrush x:Key="GoldFill" StartPoint="0,0" EndPoint="0,1"><GradientStop Color="#FBE3A1" Offset="0"/><GradientStop Color="#E0B862" Offset="0.5"/><GradientStop Color="#B4863A" Offset="1"/></LinearGradientBrush>
  <LinearGradientBrush x:Key="Fade" StartPoint="0,0" EndPoint="1,0"><GradientStop Color="#00E8C26A" Offset="0"/><GradientStop Color="#E8C26A" Offset="0.5"/><GradientStop Color="#00E8C26A" Offset="1"/></LinearGradientBrush>
  <Style x:Key="Btn" TargetType="Button">
   <Setter Property="Height" Value="54"/><Setter Property="FontSize" Value="16"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Cursor" Value="Hand"/><Setter Property="Padding" Value="26,0"/>
   <Setter Property="Background" Value="#10FFFFFF"/><Setter Property="BorderBrush" Value="#33FFFFFF"/><Setter Property="Foreground" Value="#E7E5DE"/><Setter Property="FocusVisualStyle" Value="{x:Null}"/>
   <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button">
    <Border x:Name="Box" CornerRadius="13" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" BorderThickness="1.4" Padding="{TemplateBinding Padding}"><Grid><ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/></Grid></Border>
    <ControlTemplate.Triggers>
     <Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="Box" Property="BorderBrush" Value="#CFB991"/></Trigger>
     <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="Box" Property="BorderBrush" Value="#FBE3A1"/><Setter TargetName="Box" Property="Opacity" Value="0.9"/></Trigger>
     <Trigger Property="IsPressed" Value="True"><Setter TargetName="Box" Property="Opacity" Value="0.7"/></Trigger>
    </ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter>
  </Style>
  <Style x:Key="BtnGold" TargetType="Button" BasedOn="{StaticResource Btn}"><Setter Property="Background" Value="{StaticResource GoldFill}"/><Setter Property="BorderBrush" Value="#00000000"/><Setter Property="Foreground" Value="#1B1706"/></Style>
  <Style x:Key="Head" TargetType="TextBlock"><Setter Property="FontSize" Value="25"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Foreground" Value="#F6F4EE"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/></Style>
  <Style x:Key="Say" TargetType="TextBlock"><Setter Property="FontSize" Value="16.5"/><Setter Property="Foreground" Value="#AEB4C8"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="LineHeight" Value="25"/><Setter Property="Margin" Value="0,12,0,0"/></Style>
  <Style x:Key="Item" TargetType="TextBlock"><Setter Property="FontSize" Value="15.5"/><Setter Property="Foreground" Value="#DEDCD4"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="VerticalAlignment" Value="Center"/></Style>
  <Style x:Key="Dot" TargetType="Ellipse"><Setter Property="Width" Value="7"/><Setter Property="Height" Value="7"/><Setter Property="Fill" Value="#E8C26A"/><Setter Property="Margin" Value="2,9,15,0"/><Setter Property="VerticalAlignment" Value="Top"/></Style>
 </Window.Resources>
 <Window.Triggers><EventTrigger RoutedEvent="Window.Loaded"><BeginStoryboard><Storyboard>
  <DoubleAnimation Storyboard.TargetProperty="Opacity" From="0" To="1" Duration="0:0:0.28"/>
  <DoubleAnimation Storyboard.TargetName="Lift" Storyboard.TargetProperty="Y" From="22" To="0" Duration="0:0:0.45"><DoubleAnimation.EasingFunction><CubicEase EasingMode="EaseOut"/></DoubleAnimation.EasingFunction></DoubleAnimation>
  <DoubleAnimation Storyboard.TargetName="Shine" Storyboard.TargetProperty="X" From="-1" To="1.4" Duration="0:0:3.2" RepeatBehavior="Forever"/>
 </Storyboard></BeginStoryboard></EventTrigger></Window.Triggers>
 <Grid Margin="36"><Grid.RenderTransform><TranslateTransform x:Name="Lift"/></Grid.RenderTransform>
  <Border CornerRadius="22" Background="#0B0E17"><Border.Effect><DropShadowEffect BlurRadius="34" ShadowDepth="6" Opacity="0.75" Color="Black"/></Border.Effect></Border>
  <Border CornerRadius="22" BorderBrush="#59CFB991" BorderThickness="1.4">
   <Border.Background><LinearGradientBrush StartPoint="0.3,0" EndPoint="0.7,1"><GradientStop Color="#16214A" Offset="0"/><GradientStop Color="#0E1226" Offset="0.4"/><GradientStop Color="#07080D" Offset="1"/></LinearGradientBrush></Border.Background>
   <Grid ClipToBounds="True">
    <Rectangle Height="2" VerticalAlignment="Top" Margin="70,0" Fill="{StaticResource Fade}"/>
    <Ellipse Width="430" Height="270" VerticalAlignment="Top" Margin="0,-60,0,0" IsHitTestVisible="False"><Ellipse.Fill><RadialGradientBrush><GradientStop Color="#30E8C26A" Offset="0"/><GradientStop Color="#00E8C26A" Offset="1"/></RadialGradientBrush></Ellipse.Fill></Ellipse>
    <StackPanel Margin="46,36,46,40">
     <Viewbox Height="92" HorizontalAlignment="Center"><Canvas Width="590" Height="660"><Canvas.RenderTransform><TranslateTransform X="295" Y="328"/></Canvas.RenderTransform>
      <Path Data="M0,-318 L-275,67 L275,67 Z" Stroke="#E8C26A" StrokeThickness="14" StrokeLineJoin="Round"/>
      <Path Data="M0,-193 L-275,192 L275,192 Z" Stroke="#E8C26A" StrokeThickness="14" StrokeLineJoin="Round"/>
      <Path Data="M0,-71 L-280,318 L280,318 Z" Fill="{StaticResource GoldFill}"/>
     </Canvas></Viewbox>
     <TextBlock HorizontalAlignment="Center" Margin="0,18,0,0" FontSize="30" FontWeight="Black" Text="L&#x200A;I&#x200A;O&#x200A;N&#x200A;B&#x200A;Y&#x200A;T&#x200A;E&#x200A;G&#x200A;G">
      <TextBlock.Foreground><LinearGradientBrush StartPoint="0,0" EndPoint="1,0.15"><LinearGradientBrush.RelativeTransform><TranslateTransform x:Name="Shine"/></LinearGradientBrush.RelativeTransform>
       <GradientStop Color="#E8C26A" Offset="0.3"/><GradientStop Color="#FFFDF4" Offset="0.5"/><GradientStop Color="#E8C26A" Offset="0.7"/></LinearGradientBrush></TextBlock.Foreground></TextBlock>
     <StackPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,4,0,0">
      <Rectangle Width="60" Height="1" Fill="#66CFB991"/><TextBlock Margin="16,0" FontSize="12.5" FontWeight="SemiBold" Foreground="#CFB991" Text="K&#x2009;I&#x2009;O&#x2009;S&#x2009;K &#x2009; S&#x2009;E&#x2009;T&#x2009;U&#x2009;P"/><Rectangle Width="60" Height="1" Fill="#66CFB991"/>
     </StackPanel>

     <Grid Margin="0,30,0,0" MinHeight="420">
      <StackPanel x:Name="PageAsk">
       <TextBlock Style="{StaticResource Head}" Text="Are you sure you want to run this program?"/>
       <TextBlock Style="{StaticResource Say}" Foreground="#E8D5A8" Text="Installing this program will completely turn this machine into a kiosk."/>
       <Border Margin="0,24,0,0" Padding="22,18" CornerRadius="15" Background="#0AFFFFFF" BorderBrush="#1FFFFFFF" BorderThickness="1"><StackPanel>
        <StackPanel Orientation="Horizontal" Margin="0,0,0,12"><TextBlock FontSize="15.5" Foreground="#8F95AB" Text="This PC will become  "/><TextBlock x:Name="Kiosk" FontSize="15.5" FontWeight="SemiBold" Foreground="#E8D5A8"/></StackPanel>
        <DockPanel><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The kiosk opens every time this PC turns on."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The desktop, taskbar and Windows key are locked."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="Windows asks for admin permission once, so staff can reset the card scanner from Nova."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="This PC restarts when setup is done, so save your work first."/></DockPanel>
       </StackPanel></Border>
       <Grid Margin="0,26,0,0"><Grid.ColumnDefinitions><ColumnDefinition Width="2*"/><ColumnDefinition Width="16"/><ColumnDefinition Width="3*"/></Grid.ColumnDefinitions>
        <Button x:Name="BtnNo" Grid.Column="0" Style="{StaticResource Btn}" IsCancel="True" Content="No, cancel"/>
        <Button x:Name="BtnYes" Grid.Column="2" Style="{StaticResource BtnGold}" Content="Yes, set up this kiosk"/>
       </Grid>
      </StackPanel>

      <StackPanel x:Name="PageWork" Visibility="Collapsed">
       <TextBlock Style="{StaticResource Head}" Text="Setting up this kiosk"/>
       <TextBlock Style="{StaticResource Say}" Text="This only takes a few seconds."/>
       <StackPanel Margin="0,26,0,0">@@ROWS@@</StackPanel>
      </StackPanel>

      <StackPanel x:Name="PageCount" Visibility="Collapsed">
       <Grid Width="148" Height="148" HorizontalAlignment="Center">
        <Ellipse Stroke="#1FFFFFFF" StrokeThickness="7"/><Path x:Name="Ring" Stroke="{StaticResource GoldFill}" StrokeThickness="7" StrokeStartLineCap="Round" StrokeEndLineCap="Round"/>
        <TextBlock x:Name="Left" FontSize="58" FontWeight="Bold" Foreground="#FBE3A1" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-6,0,0" Text="10"/>
       </Grid>
       <TextBlock x:Name="CountHead" Style="{StaticResource Head}" Margin="0,24,0,0" FontSize="21"/>
       <TextBlock x:Name="CountSay" Style="{StaticResource Say}"/>
       <Button x:Name="BtnNow" Style="{StaticResource Btn}" Margin="0,24,0,0" HorizontalAlignment="Center" Content="Restart now"/>
      </StackPanel>

      <StackPanel x:Name="PageOops" Visibility="Collapsed" VerticalAlignment="Center">
       <Grid Width="84" Height="84" HorizontalAlignment="Center"><Ellipse Fill="#22FBBF24" Stroke="#88FBBF24" StrokeThickness="2"/><TextBlock Text="!" FontSize="44" FontWeight="Bold" Foreground="#FBBF24" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-5,0,0"/></Grid>
       <TextBlock x:Name="OopsHead" Style="{StaticResource Head}" Margin="0,22,0,0" Text="Setup didn't finish"/>
       <TextBlock x:Name="Why" Style="{StaticResource Say}"/>
       <StackPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,28,0,0"><Button x:Name="BtnShut" Style="{StaticResource Btn}" Width="150" Content="Close"/><Button x:Name="BtnAgain" Style="{StaticResource BtnGold}" Margin="14,0,0,0" Width="180" Content="Try again"/></StackPanel>
      </StackPanel>
     </Grid>
    </StackPanel>
   </Grid>
  </Border>
 </Grid>
</Window>
'@
$Z.Row = @'
<Border x:Name="Line{0}" Margin="0,0,0,11" Padding="18,15" CornerRadius="14" Background="#08FFFFFF" BorderBrush="#1FFFFFFF" BorderThickness="1.2" Opacity="0.45"><DockPanel>
 <Grid Width="30" Height="30" Margin="0,0,16,0"><Ellipse x:Name="Disc{0}" Fill="#10FFFFFF" Stroke="#24FFFFFF" StrokeThickness="1.2"/>
  <Ellipse x:Name="Spin{0}" Width="16" Height="16" Stroke="#E8D5A8" StrokeThickness="2.2" StrokeDashArray="14 8" RenderTransformOrigin="0.5,0.5" Visibility="Hidden"><Ellipse.RenderTransform><RotateTransform x:Name="Turn{0}"/></Ellipse.RenderTransform>
   <Ellipse.Triggers><EventTrigger RoutedEvent="Ellipse.Loaded"><BeginStoryboard><Storyboard><DoubleAnimation Storyboard.TargetName="Turn{0}" Storyboard.TargetProperty="Angle" From="0" To="360" Duration="0:0:0.8" RepeatBehavior="Forever"/></Storyboard></BeginStoryboard></EventTrigger></Ellipse.Triggers></Ellipse>
  <Path x:Name="Yep{0}" Data="M8,15.5 L13,20.5 L22.5,10" Stroke="#34D399" StrokeThickness="2.8" StrokeStartLineCap="Round" StrokeEndLineCap="Round" StrokeLineJoin="Round" Visibility="Hidden"/>
  <TextBlock x:Name="Hey{0}" Text="!" FontSize="18" FontWeight="Bold" Foreground="#FBBF24" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-2,0,0" Visibility="Hidden"/></Grid>
 <StackPanel VerticalAlignment="Center"><TextBlock FontSize="17" FontWeight="SemiBold" Foreground="#F3F1EA" Text="{1}"/>
  <TextBlock x:Name="Note{0}" FontSize="13.5" Foreground="#E8C987" TextWrapping="Wrap" Margin="0,3,0,0" Visibility="Collapsed"/></StackPanel></DockPanel></Border>
'@

# ------------------------------------------------------------------ Reset scanner
# The card scanner is a plain USB keyboard to Windows. To turn it off and on again from Nova, the kiosk's
# watchdog starts a Windows task that runs as Windows itself (SYSTEM): a normal account can't restart
# devices. Making that task needs admin permission, so setup asks Windows for it once (the UAC prompt).
# $Z.ResetCode is the task's script, saved in C:\Program Files\LionByteGG (only admins can change it).
# $Z.AdminCode is what runs with that permission. Both keep to plain ASCII.
$Z.ResetCode = @'
# LionByteGG kiosk - card scanner reset. Runs as Windows itself (SYSTEM) from the task "LionByteGG Scanner Reset",
# which the kiosk's watchdog starts when staff press Reset scanner in Nova. It turns the scanner's USB device off
# and on again, like unplugging it. Which one: C:\ProgramData\LionByteGG\scanner-ask.txt holds its vendor:product
# id, or ALL (every USB keyboard). Nothing else from that file is used. The answer goes in scanner-result.txt here.
$ErrorActionPreference = 'Continue'
$out = Join-Path $PSScriptRoot 'scanner-result.txt'
function Save-Result([string]$t) { try { [IO.File]::WriteAllText($out, $t + ' ' + (Get-Date).ToString('s')) } catch { } }
$want = 'ALL'
try {
  $f = [IO.File]::OpenRead((Join-Path $env:ProgramData 'LionByteGG\scanner-ask.txt'))
  try { $b = New-Object byte[] 32; $n = $f.Read($b, 0, 32) } finally { $f.Close() }
  $t = [Text.Encoding]::ASCII.GetString($b, 0, $n).Trim().ToUpper()
  if ($t -match '^[0-9A-F]{4}:[0-9A-F]{4}$') { $want = $t }
} catch { }
$ids = @{}
foreach ($d in @(Get-PnpDevice -Class Keyboard -PresentOnly -ErrorAction SilentlyContinue)) {
  if ([string]$d.InstanceId -match '^HID\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})') {
    $v = ('{0}:{1}' -f $Matches[1], $Matches[2]).ToUpper()
    if ($want -eq 'ALL' -or $want -eq $v) { $ids[$v] = $true }
  }
}
if ($ids.Count -eq 0) { Save-Result 'missing'; exit 0 }
$all = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue)
$ok = 0; $bad = 0
foreach ($v in @($ids.Keys)) {
  $vp = 'VID_{0}&PID_{1}' -f $v.Substring(0, 4), $v.Substring(5, 4)
  $usb = @($all | Where-Object { [string]$_.InstanceId -like "USB\$vp\*" })                  # the USB device itself
  if (-not $usb) { $usb = @($all | Where-Object { [string]$_.InstanceId -like "USB\$vp&*" }) }   # or its parts
  if (-not $usb) { $usb = @($all | Where-Object { [string]$_.InstanceId -like "HID\$vp*" }) }
  foreach ($u in $usb) {
    $id = [string]$u.InstanceId
    & pnputil.exe /restart-device "$id" 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) { $ok++; continue }
    try { Disable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction Stop; Start-Sleep -Seconds 2; Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction Stop; $ok++ }
    catch { $bad++; try { Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction SilentlyContinue } catch { } }
  }
}
Save-Result $(if ($ok -gt 0 -and $bad -eq 0) { "ok $ok" } else { "fail $ok/$($ok + $bad)" })
'@
$Z.AdminCode = @'
$ErrorActionPreference = 'Stop'
try {
  $dir = Join-Path $env:ProgramFiles 'LionByteGG'
  [void][IO.Directory]::CreateDirectory($dir)
  $file = Join-Path $dir 'scanner-reset.ps1'
  if ([IO.File]::Exists($file)) { [IO.File]::Delete($file) }
  [IO.File]::WriteAllText($file, [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('@@CODE@@')))
  $ask = Join-Path $env:ProgramData 'LionByteGG'
  [void][IO.Directory]::CreateDirectory($ask)
  & icacls.exe $ask /grant '*S-1-5-32-545:(OI)(CI)M' 2>&1 | Out-Null
  $xml = @"
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
 <RegistrationInfo><Author>LionByteGG Nova</Author><Description>LionByteGG kiosk: turns the card scanner off and on again when staff press Reset scanner in Nova.</Description></RegistrationInfo>
 <Principals><Principal id="Author"><UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel></Principal></Principals>
 <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><AllowHardTerminate>true</AllowHardTerminate><StartWhenAvailable>false</StartWhenAvailable><AllowStartOnDemand>true</AllowStartOnDemand><Enabled>true</Enabled><Hidden>false</Hidden><ExecutionTimeLimit>PT2M</ExecutionTimeLimit><Priority>5</Priority></Settings>
 <Actions Context="Author"><Exec><Command>powershell.exe</Command><Arguments>-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "$file"</Arguments></Exec></Actions>
</Task>
"@
  $svc = New-Object -ComObject Schedule.Service
  $svc.Connect()
  $def = $svc.NewTask(0)
  $def.XmlText = $xml
  $sddl = 'D:(A;;FA;;;SY)(A;;FA;;;BA)(A;;GRGX;;;AU)'
  $task = $svc.GetFolder('\').RegisterTaskDefinition('LionByteGG Scanner Reset', $def, 6, 'SYSTEM', $null, 5, $sddl)
  try { $task.SetSecurityDescriptor($sddl, 0) } catch { }
  exit 0
} catch { exit 1 }
'@

# ------------------------------------------------------------------ the real work
# Both give back '' when all is well, or the reason it didn't work.
function Test-SetupPC {
  if ($Z.Preview) { return '' }
  $mine = "This PC runs Nova, so it can't be turned into a kiosk. Run this file on the kiosk PC instead."
  if ($S.Server -or (Test-NovaHere)) { return $mine }
  if (-not $K.Browser) { return 'Google Chrome is not on this PC. Install it, then try again.' }
  $ans = Get-Reply 'setup' 0
  if (-not $ans -or -not $ans.success) { return "Nova didn't answer. Check that this PC is on the arena network, then try again." }
  if ($ans.server) { return $mine }
  return ''
}
function Test-NovaHere {
  try {
    $to = ([Uri]$K.Base).Host
    $here = @([Net.Dns]::GetHostAddresses([Net.Dns]::GetHostName()) | ForEach-Object { $_.IPAddressToString }) + @('127.0.0.1', '::1')
    foreach ($ip in [Net.Dns]::GetHostAddresses($to)) { if ($here -contains $ip.IPAddressToString) { return $true } }
  } catch { }
  return $false
}
function Get-StartupFolder { [Environment]::GetFolderPath('Startup') }
# Reset scanner: ask Windows for admin permission (its UAC prompt) and make the task. Gives back the
# process doing it, or $null when permission wasn't given.
function Start-ScannerSetup {
  $code = $Z.AdminCode.Replace('@@CODE@@', [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Z.ResetCode)))
  $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
  try { return Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -PassThru -ArgumentList '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-EncodedCommand', $enc }
  catch { return $null }
}
function Test-ScannerTask { & schtasks.exe /query /tn 'LionByteGG Scanner Reset' 2>&1 | Out-Null; return ($LASTEXITCODE -eq 0) }
# One step of it for the window: '' while Windows is still asking or working, then 'done' or 'warn'.
# It never stops setup: without it the kiosk works, only Reset scanner doesn't.
function Step-ScannerSetup {
  if ($Z.Preview) { return 'done' }
  if (-not $Z.AdminAsked) {
    $Z.AdminAsked = $true
    $Z.Admin = Start-ScannerSetup                          # the UAC prompt is up until someone answers it
    $Z.AdminUntil = (Get-Date).AddSeconds(45)
    if (-not $Z.Admin) { return 'warn' }
    return ''
  }
  if (-not $Z.Admin.HasExited -and (Get-Date) -lt $Z.AdminUntil) { return '' }
  if (Test-ScannerTask) { return 'done' }
  return 'warn'
}
function Install-Kiosk {
  if ($Z.Preview) { return '' }
  try {
    $dir = Get-StartupFolder
    if (-not $dir -or (Split-Path $dir -Leaf) -ne 'Startup') { return "Windows didn't say where its Startup folder is. Press the Windows key and R, type shell:startup, and put this file in there yourself." }
    [void][IO.Directory]::CreateDirectory($dir)
    $name = ([string]$K.Label -replace '[^A-Za-z0-9 _-]', '').Trim() -replace ' +', '-'
    if (-not $name) { $name = 'Kiosk' }
    $Z.File = Join-Path $dir "Launch-$name.bat"
    $me = [IO.File]::ReadAllBytes($env:KIOSK_SELF)
    [IO.File]::WriteAllBytes($Z.File, $me)
    if ((New-Object IO.FileInfo $Z.File).Length -ne $me.Length) { return "The file didn't copy all the way. Check that this PC's drive isn't full, then try again." }
  } catch { return "Windows wouldn't save the file: " + $_.Exception.GetBaseException().Message }
  Remove-OldLaunchers $dir $Z.File
  if (-not [IO.File]::Exists($Z.File)) { return "The file didn't stay in the Startup folder. An antivirus may have removed it." }
  return ''
}
# Any other kiosk launcher (or shortcut to one) in the Startup folder goes, or two would start at once.
function Remove-OldLaunchers([string]$dir, [string]$keep) {
  $link = $null
  foreach ($f in @(Get-ChildItem -LiteralPath $dir -File -Force -ErrorAction SilentlyContinue)) {
    try {
      if ($f.Name -eq (Split-Path $keep -Leaf)) { continue }        # by name: Windows can spell the same folder two ways
      $look = $f.FullName
      if ($f.Extension -eq '.lnk') { if (-not $link) { $link = New-Object -ComObject WScript.Shell }; $look = $link.CreateShortcut($f.FullName).TargetPath }
      if ($look -notmatch '\.(bat|cmd)$' -or -not [IO.File]::Exists($look)) { continue }
      if ([IO.File]::ReadAllText($look).Contains('LionByteGG Nova - ' + 'Kiosk Lockdown')) { Remove-Item -LiteralPath $f.FullName -Force -ErrorAction Stop }
    } catch { }
  }
}

# ------------------------------------------------------------------ the window
function Get-Part([string]$n) { $Z.Win.FindName($n) }
function Show-Page([string]$n) { foreach ($pg in 'Ask', 'Work', 'Count', 'Oops') { (Get-Part "Page$pg").Visibility = $(if ($pg -eq $n) { 'Visible' } else { 'Collapsed' }) } }
function Show-Line([int]$i, [string]$how, [string]$note = '') {       # 'wait', 'run', 'done' or 'warn' (done, with a heads-up)
  $line = Get-Part "Line$i"; if (-not $line) { return }
  $line.Opacity = $(if ($how -eq 'wait') { 0.45 } else { 1 })
  $line.BorderBrush = $(if ($how -eq 'done') { '#5534D399' } elseif ($how -eq 'warn') { '#77FBBF24' } elseif ($how -eq 'run') { '#77CFB991' } else { '#1FFFFFFF' })
  (Get-Part "Disc$i").Fill = $(if ($how -eq 'done') { '#2834D399' } elseif ($how -eq 'warn') { '#22FBBF24' } else { '#10FFFFFF' })
  (Get-Part "Spin$i").Visibility = $(if ($how -eq 'run') { 'Visible' } else { 'Hidden' })
  (Get-Part "Yep$i").Visibility = $(if ($how -eq 'done') { 'Visible' } else { 'Hidden' })
  (Get-Part "Hey$i").Visibility = $(if ($how -eq 'warn') { 'Visible' } else { 'Hidden' })
  $say = Get-Part "Note$i"; $say.Text = $note; $say.Visibility = $(if ($note) { 'Visible' } else { 'Collapsed' })
}
function Show-Oops([string]$why, [bool]$again = $true, [string]$head = "Setup didn't finish") {
  $Z.Stage = 'oops'; (Get-Part 'Why').Text = $why; (Get-Part 'OopsHead').Text = $head
  (Get-Part 'BtnAgain').Visibility = $(if ($again) { 'Visible' } else { 'Collapsed' })
  Show-Page 'Oops'; [void](Get-Part 'BtnShut').Focus()
}
function Start-Work {
  $Z.Stage = 'work'; $Z.Step = 0; $Z.Next = (Get-Date).AddSeconds(0.9); $Z.AdminAsked = $false; $Z.Admin = $null; $Z.ScanWarn = $false
  Show-Line 0 'run'; Show-Line 1 'wait'; Show-Line 2 'wait'; Show-Line 3 'wait'; Show-Page 'Work'
}
function Step-Setup {
  $t = Get-Date
  if ($Z.Stage -eq 'work' -and $t -ge $Z.Next) {
    if ($Z.Step -eq 2) {
      $how = Step-ScannerSetup
      if (-not $how) { return }
      $Z.ScanWarn = ($how -eq 'warn')
      Show-Line 2 $how $(if ($Z.ScanWarn) { "Skipped: Windows didn't get the admin OK. The kiosk works; only Reset scanner won't. Run this file again to add it." } else { '' })
    } else {
      $why = $(if ($Z.Step -eq 0) { Test-SetupPC } elseif ($Z.Step -eq 1) { Install-Kiosk } else { '' })
      if ($why) { Show-Oops $why ($why -notlike 'This PC runs Nova*'); return }
      Show-Line $Z.Step 'done'
    }
    $Z.Step++; $Z.Next = (Get-Date).AddSeconds($(if ($Z.ScanWarn -and $Z.Step -eq 3) { 3.5 } else { 0.9 }))
    if ($Z.Step -le 3) { Show-Line $Z.Step 'run' }
    if ($Z.Step -eq 4) { $Z.Stage = 'finish' }
  }
  elseif ($Z.Stage -eq 'finish' -and $t -ge $Z.Next) { $Z.Stage = 'count'; $Z.Ends = $t.AddSeconds(10); Show-Page 'Count' }
  if ($Z.Stage -eq 'count') {
    $left = ($Z.Ends - (Get-Date)).TotalSeconds; $n = [int][Math]::Max(0, [Math]::Ceiling($left))
    (Get-Part 'Left').Text = [string]$n
    (Get-Part 'CountHead').Text = 'This PC will restart in {0} second{1} to finalize the setup.' -f $n, $(if ($n -eq 1) { '' } else { 's' })
    Show-Ring ([Math]::Max(0.0, $left / 10))
    if ($left -le 0) { Complete-Setup }
  }
}
function Show-Ring([double]$part) {
  $r = 70.5; $mid = 74; $a = [Math]::PI * 2 * [Math]::Min(0.9999, $part)
  $inv = [Globalization.CultureInfo]::InvariantCulture
  $ring = [string]::Format($inv, 'M{0},{1} A{2},{2} 0 {3} 1 {4:0.###},{5:0.###}', $mid, ($mid - $r), $r, $(if ($part -gt 0.5) { 1 } else { 0 }), ($mid + $r * [Math]::Sin($a)), ($mid - $r * [Math]::Cos($a)))
  (Get-Part 'Ring').Data = [Windows.Media.Geometry]::Parse($ring)
}
function Complete-Setup {
  $Z.Stage = 'gone'
  if ($Z.Preview) { Show-Oops 'Nothing was installed and this PC is not restarting.' $false 'That was the preview'; return }
  (Get-Part 'BtnNow').Visibility = 'Hidden'; (Get-Part 'CountHead').Text = 'Restarting this PC...'; (Get-Part 'CountSay').Text = ''
  $Z.Win.Dispatcher.Invoke([Action] { }, 'ApplicationIdle')          # draw that before Windows starts closing things
  $code = Stop-ThisPC '/r'
  if ($code -ne 0) { Show-Oops "The kiosk is installed, but Windows wouldn't restart. Restart this PC yourself to finish." $false 'Almost done' }
}
function Show-Setup {
  Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
  $rows = ''; $i = 0
  foreach ($say in 'Checking this PC', 'Adding the kiosk to Windows startup', 'Setting up Reset scanner', 'Getting ready to restart') { $rows += $Z.Row.Replace('{0}', [string]$i).Replace('{1}', $say); $i++ }
  $Z.Win = [Windows.Markup.XamlReader]::Parse($Z.Skin.Replace('@@ROWS@@', $rows))
  $area = [Windows.SystemParameters]::WorkArea        # a small screen gets a smaller window
  $fit = [Math]::Min(1.0, [Math]::Min(($area.Height - 30) / 776, ($area.Width - 8) / 700))
  if ($fit -lt 1) { $Z.Win.Content.LayoutTransform = New-Object Windows.Media.ScaleTransform $fit, $fit; $Z.Win.Width = 700 * $fit }
  (Get-Part 'Kiosk').Text = [string]$K.Label
  (Get-Part 'CountSay').Text = 'When it turns back on, it will open as ' + [string]$K.Label + '.'
  (Get-Part 'BtnNo').Add_Click({ $Z.Win.Close() })
  (Get-Part 'BtnShut').Add_Click({ $Z.Win.Close() })
  (Get-Part 'BtnYes').Add_Click({ Start-Work })
  (Get-Part 'BtnAgain').Add_Click({ Start-Work })
  (Get-Part 'BtnNow').Add_Click({ if ($Z.Stage -eq 'count') { $Z.Ends = Get-Date } })
  $Z.Win.Add_MouseLeftButtonDown({ try { $Z.Win.DragMove() } catch { } })
  $Z.Win.Add_Closing({ param($o, $a) if ($Z.Stage -notin 'ask', 'oops', 'gone') { $a.Cancel = $true } })
  $Z.Win.Add_ContentRendered({ [void]$Z.Win.Activate(); [void](Get-Part 'BtnNo').Focus() })
  $clock = New-Object Windows.Threading.DispatcherTimer
  $clock.Interval = [TimeSpan]::FromMilliseconds(40)
  $clock.Add_Tick({ try { Step-Setup } catch { Show-Oops $_.Exception.Message } })
  $clock.Start()
  try { [void]$Z.Win.ShowDialog() } finally { $clock.Stop() }
}
# The same thing with plain Windows boxes, for a PC that can't show the window above.
function Show-SetupPlain {
  Add-Type -AssemblyName System.Windows.Forms
  $ask = [Windows.Forms.MessageBox]; $title = 'LionByteGG Kiosk Setup'
  $ok = $ask::Show("Are you sure you want to run this program?`n`nInstalling this program will completely turn this machine into a kiosk.", $title, 'YesNo', 'Warning', 'Button2')
  if ("$ok" -ne 'Yes') { return }
  $why = Test-SetupPC; if (-not $why) { $why = Install-Kiosk }
  if ($why) { [void]$ask::Show($why, $title, 'OK', 'Warning'); return }
  if (-not $Z.Preview) {                                 # Reset scanner: Windows asks for admin permission once
    $p = Start-ScannerSetup
    if ($p) { try { [void]$p.WaitForExit(45000) } catch { } }
    if (-not (Test-ScannerTask)) { [void]$ask::Show("The kiosk is set up, but Reset scanner isn't: Windows didn't get the admin OK. Run this file again to add it.", $title, 'OK', 'Information') }
  }
  [void]$ask::Show("Setup is done. Click OK and this PC will restart in 10 seconds to finalize the setup.", $title, 'OK', 'Information')
  if (-not $Z.Preview) { Start-Sleep -Seconds 10; [void](Stop-ThisPC '/r') }
}
function Start-Setup {
  try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }
  try { Show-Setup } catch { if ($Z.Stage -eq 'ask') { Show-SetupPlain } }
}
