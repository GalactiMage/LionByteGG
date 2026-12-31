# LionByteGG Nova - the kiosk set-up window. Nova adds this file to the watchdog inside every downloaded
# launcher (.bat). It is what people see when they run the file they downloaded:
#   "Are you sure?"  No = close, nothing is changed.
#                    Yes = a quick check that the keyboard and mouse work (and the card scanner, if it's plugged in),
#                          then: put the launcher in this PC's Startup folder, turn the screen to portrait (flipped),
#                          set an easy mouse speed, turn off the Windows extras a kiosk doesn't need, set up the card
#                          scanner reset, lock Ctrl+Alt+Del (Windows asks for admin permission once), and restart.
# Every setting it changes is written down first (how it was), so Uninstall kiosk in Maintenance Mode
# (kiosk_maint.ps1) can put it all back.
# From then on the launcher runs from the Startup folder, where this window is skipped.
# Keep it plain ASCII, and never start a line with a colon.
$Z = @{ Win = $null; Stage = 'ask'; Step = 0; Next = [DateTime]::MaxValue; Ends = $null; Preview = $false; File = ''; Skin = ''
        Admin = $null; AdminUntil = $null; AdminAsked = $false; AdminFrom = $null; Warned = 0; Refit = $null
        KeyOk = $false; MouseOk = $false; ScanOk = $false; Hits = 0; KeyLast = 0; Burst = 0; QuietUser = 0 }
$Z.Steps = @('Checking this PC', 'Adding the kiosk to Windows startup', 'Turning the screen to portrait (flipped)', 'Setting the mouse speed',
             'Turning off Windows extras', 'Setting up the card scanner', 'Locking Ctrl+Alt+Del', 'Getting ready to restart')
$Z.Skin = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
  Title="LionByteGG Kiosk Setup" Width="720" SizeToContent="Height" WindowStyle="None" AllowsTransparency="True" Background="Transparent"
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
     <Trigger Property="IsEnabled" Value="False"><Setter TargetName="Box" Property="Opacity" Value="0.4"/></Trigger>
    </ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter>
  </Style>
  <Style x:Key="BtnGold" TargetType="Button" BasedOn="{StaticResource Btn}"><Setter Property="Background" Value="{StaticResource GoldFill}"/><Setter Property="BorderBrush" Value="#00000000"/><Setter Property="Foreground" Value="#1B1706"/></Style>
  <Style x:Key="Head" TargetType="TextBlock"><Setter Property="FontSize" Value="25"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Foreground" Value="#F6F4EE"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/></Style>
  <Style x:Key="Say" TargetType="TextBlock"><Setter Property="FontSize" Value="16.5"/><Setter Property="Foreground" Value="#AEB4C8"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="LineHeight" Value="25"/><Setter Property="Margin" Value="0,12,0,0"/></Style>
  <Style x:Key="Item" TargetType="TextBlock"><Setter Property="FontSize" Value="15.5"/><Setter Property="Foreground" Value="#DEDCD4"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="VerticalAlignment" Value="Center"/></Style>
  <Style x:Key="Dot" TargetType="Ellipse"><Setter Property="Width" Value="7"/><Setter Property="Height" Value="7"/><Setter Property="Fill" Value="#E8C26A"/><Setter Property="Margin" Value="2,9,15,0"/><Setter Property="VerticalAlignment" Value="Top"/></Style>
  <Style x:Key="Ic" TargetType="Path"><Setter Property="StrokeThickness" Value="1.8"/><Setter Property="StrokeStartLineCap" Value="Round"/><Setter Property="StrokeEndLineCap" Value="Round"/><Setter Property="StrokeLineJoin" Value="Round"/></Style>
  <Style x:Key="Card" TargetType="Border"><Setter Property="CornerRadius" Value="16"/><Setter Property="Padding" Value="12,18,12,16"/><Setter Property="Background" Value="#0AFFFFFF"/><Setter Property="BorderBrush" Value="#1FFFFFFF"/><Setter Property="BorderThickness" Value="1.3"/></Style>
  <Style x:Key="CardHead" TargetType="TextBlock"><Setter Property="FontSize" Value="16.5"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Foreground" Value="#F3F1EA"/><Setter Property="HorizontalAlignment" Value="Center"/><Setter Property="Margin" Value="0,14,0,0"/></Style>
  <Style x:Key="CardSay" TargetType="TextBlock"><Setter Property="FontSize" Value="13.5"/><Setter Property="Foreground" Value="#E8D5A8"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="Margin" Value="0,4,0,0"/></Style>
  <Style x:Key="CardSmall" TargetType="TextBlock"><Setter Property="FontSize" Value="12"/><Setter Property="Foreground" Value="#7D8399"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="Margin" Value="0,6,0,0"/></Style>
 </Window.Resources>
 <Window.Triggers><EventTrigger RoutedEvent="Window.Loaded"><BeginStoryboard><Storyboard>
  <DoubleAnimation Storyboard.TargetProperty="Opacity" From="0" To="1" Duration="0:0:0.28"/>
  <DoubleAnimation Storyboard.TargetName="Lift" Storyboard.TargetProperty="Y" From="22" To="0" Duration="0:0:0.45"><DoubleAnimation.EasingFunction><CubicEase EasingMode="EaseOut"/></DoubleAnimation.EasingFunction></DoubleAnimation>
  <DoubleAnimation Storyboard.TargetName="Shine" Storyboard.TargetProperty="X" From="-1" To="1.4" Duration="0:0:3.2" RepeatBehavior="Forever"/>
  <DoubleAnimation Storyboard.TargetName="Glow" Storyboard.TargetProperty="Opacity" From="0.35" To="1" Duration="0:0:0.8" AutoReverse="True" RepeatBehavior="Forever"/>
 </Storyboard></BeginStoryboard></EventTrigger></Window.Triggers>
 <Grid Margin="36"><Grid.RenderTransform><TranslateTransform x:Name="Lift"/></Grid.RenderTransform>
  <Border CornerRadius="22" Background="#0B0E17"><Border.Effect><DropShadowEffect BlurRadius="34" ShadowDepth="6" Opacity="0.75" Color="Black"/></Border.Effect></Border>
  <Border CornerRadius="22" BorderBrush="#59CFB991" BorderThickness="1.4">
   <Border.Background><LinearGradientBrush StartPoint="0.3,0" EndPoint="0.7,1"><GradientStop Color="#16214A" Offset="0"/><GradientStop Color="#0E1226" Offset="0.4"/><GradientStop Color="#07080D" Offset="1"/></LinearGradientBrush></Border.Background>
   <Grid ClipToBounds="True">
    <Rectangle Height="2" VerticalAlignment="Top" Margin="70,0" Fill="{StaticResource Fade}"/>
    <Ellipse Width="430" Height="270" VerticalAlignment="Top" Margin="0,-60,0,0" IsHitTestVisible="False"><Ellipse.Fill><RadialGradientBrush><GradientStop Color="#30E8C26A" Offset="0"/><GradientStop Color="#00E8C26A" Offset="1"/></RadialGradientBrush></Ellipse.Fill></Ellipse>
    <StackPanel Margin="46,34,46,38">
     <Viewbox Height="84" HorizontalAlignment="Center"><Canvas Width="590" Height="660"><Canvas.RenderTransform><TranslateTransform X="295" Y="328"/></Canvas.RenderTransform>
      <Path Data="M0,-318 L-275,67 L275,67 Z" Stroke="#E8C26A" StrokeThickness="14" StrokeLineJoin="Round"/>
      <Path Data="M0,-193 L-275,192 L275,192 Z" Stroke="#E8C26A" StrokeThickness="14" StrokeLineJoin="Round"/>
      <Path Data="M0,-71 L-280,318 L280,318 Z" Fill="{StaticResource GoldFill}"/>
     </Canvas></Viewbox>
     <TextBlock HorizontalAlignment="Center" Margin="0,16,0,0" FontSize="30" FontWeight="Black" Text="L&#x200A;I&#x200A;O&#x200A;N&#x200A;B&#x200A;Y&#x200A;T&#x200A;E&#x200A;G&#x200A;G">
      <TextBlock.Foreground><LinearGradientBrush StartPoint="0,0" EndPoint="1,0.15"><LinearGradientBrush.RelativeTransform><TranslateTransform x:Name="Shine"/></LinearGradientBrush.RelativeTransform>
       <GradientStop Color="#E8C26A" Offset="0.3"/><GradientStop Color="#FFFDF4" Offset="0.5"/><GradientStop Color="#E8C26A" Offset="0.7"/></LinearGradientBrush></TextBlock.Foreground></TextBlock>
     <StackPanel Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,4,0,0">
      <Rectangle Width="60" Height="1" Fill="#66CFB991"/><TextBlock Margin="16,0" FontSize="12.5" FontWeight="SemiBold" Foreground="#CFB991" Text="K&#x2009;I&#x2009;O&#x2009;S&#x2009;K &#x2009; S&#x2009;E&#x2009;T&#x2009;U&#x2009;P"/><Rectangle Width="60" Height="1" Fill="#66CFB991"/>
     </StackPanel>
     <StackPanel x:Name="Dots" Orientation="Horizontal" HorizontalAlignment="Center" Margin="0,16,0,0">
      <Border x:Name="Pip0" Width="26" Height="5" CornerRadius="3" Margin="3,0" Background="#E8C26A"/><Border x:Name="Pip1" Width="26" Height="5" CornerRadius="3" Margin="3,0" Background="#24FFFFFF"/>
      <Border x:Name="Pip2" Width="26" Height="5" CornerRadius="3" Margin="3,0" Background="#24FFFFFF"/><Border x:Name="Pip3" Width="26" Height="5" CornerRadius="3" Margin="3,0" Background="#24FFFFFF"/>
     </StackPanel>

     <Grid Margin="0,24,0,0" MinHeight="420">
      <StackPanel x:Name="PageAsk">
       <TextBlock Style="{StaticResource Head}" Text="Are you sure you want to run this program?"/>
       <TextBlock Style="{StaticResource Say}" Foreground="#E8D5A8" Text="Installing this program will completely turn this machine into a kiosk."/>
       <Border Margin="0,22,0,0" Padding="22,18" CornerRadius="15" Background="#0AFFFFFF" BorderBrush="#1FFFFFFF" BorderThickness="1"><StackPanel>
        <StackPanel Orientation="Horizontal" Margin="0,0,0,12"><TextBlock FontSize="15.5" Foreground="#8F95AB" Text="This PC will become  "/><TextBlock x:Name="Kiosk" FontSize="15.5" FontWeight="SemiBold" Foreground="#E8D5A8"/></StackPanel>
        <DockPanel><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The kiosk opens every time this PC turns on."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The desktop, taskbar, Windows key and Ctrl+Alt+Del are locked."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The screen turns to portrait (flipped), the mouse gets an easy speed, and Windows pop-ups and extras are turned off."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="Windows asks for admin permission once, for the card scanner and the Windows extras."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="This PC restarts when setup is done, so save your work first."/></DockPanel>
       </StackPanel></Border>
       <TextBlock Margin="0,14,0,0" FontSize="13.5" Foreground="#7D8399" TextAlignment="Center" TextWrapping="Wrap" Text="Changed your mind later? Uninstall kiosk (in Maintenance Mode) puts every setting back the way it was."/>
       <Grid Margin="0,22,0,0"><Grid.ColumnDefinitions><ColumnDefinition Width="2*"/><ColumnDefinition Width="16"/><ColumnDefinition Width="3*"/></Grid.ColumnDefinitions>
        <Button x:Name="BtnNo" Grid.Column="0" Style="{StaticResource Btn}" IsCancel="True" Content="No, cancel"/>
        <Button x:Name="BtnYes" Grid.Column="2" Style="{StaticResource BtnGold}" Content="Yes, set up this kiosk"/>
       </Grid>
      </StackPanel>

      <StackPanel x:Name="PageTest" Visibility="Collapsed">
       <TextBlock Style="{StaticResource Head}" Text="First, a quick check"/>
       <TextBlock Style="{StaticResource Say}" Text="Press any key and click the gold dot, so we know the keyboard and mouse work. Nothing you type or scan here is saved."/>
       <Grid Margin="0,24,0,0"><Grid.ColumnDefinitions><ColumnDefinition/><ColumnDefinition Width="12"/><ColumnDefinition/><ColumnDefinition Width="12"/><ColumnDefinition/></Grid.ColumnDefinitions>
        <Border x:Name="CardKey" Grid.Column="0" Style="{StaticResource Card}"><StackPanel>
         <Grid Width="96" Height="64" HorizontalAlignment="Center"><Ellipse x:Name="KeyGlow" Width="64" Height="64" Fill="#14E8C26A" Stroke="#44E8C26A"/>
          <Viewbox Width="30" Height="30"><Path x:Name="KeyIc" Style="{StaticResource Ic}" Width="24" Height="24" Stroke="#E8C26A" Data="M3,6 L21,6 A1,1 0 0 1 22,7 L22,17 A1,1 0 0 1 21,18 L3,18 A1,1 0 0 1 2,17 L2,7 A1,1 0 0 1 3,6 Z M6,10 L6.01,10 M10,10 L10.01,10 M14,10 L14.01,10 M18,10 L18.01,10 M7,14 L17,14"/></Viewbox></Grid>
         <TextBlock Style="{StaticResource CardHead}" Text="Keyboard"/><TextBlock x:Name="KeySay" Style="{StaticResource CardSay}" Text="Press any key"/><TextBlock x:Name="KeyCount" Style="{StaticResource CardSmall}"/></StackPanel></Border>
        <Border x:Name="CardMouse" Grid.Column="2" Style="{StaticResource Card}"><StackPanel>
         <Canvas x:Name="Pad" Width="150" Height="64" HorizontalAlignment="Center" Background="Transparent" ClipToBounds="True">
          <Ellipse x:Name="Target" Width="30" Height="30" Canvas.Left="60" Canvas.Top="17" Fill="{StaticResource GoldFill}" Cursor="Hand"><Ellipse.Effect><DropShadowEffect x:Name="Glow" BlurRadius="18" ShadowDepth="0" Color="#E8C26A" Opacity="0.8"/></Ellipse.Effect></Ellipse>
          <Viewbox x:Name="MouseYep" Width="34" Height="34" Canvas.Left="58" Canvas.Top="15" Visibility="Collapsed"><Path Width="24" Height="24" Style="{StaticResource Ic}" Stroke="#34D399" StrokeThickness="2.6" Data="M5,12.5 L10,17.5 L19,7.5"/></Viewbox>
         </Canvas>
         <TextBlock Style="{StaticResource CardHead}" Text="Mouse"/><TextBlock x:Name="MouseSay" Style="{StaticResource CardSay}" Text="Click the gold dot 3 times"/><TextBlock x:Name="MouseCount" Style="{StaticResource CardSmall}"/></StackPanel></Border>
        <Border x:Name="CardScan" Grid.Column="4" Style="{StaticResource Card}"><StackPanel>
         <Grid Width="96" Height="64" HorizontalAlignment="Center"><Ellipse x:Name="ScanGlow" Width="64" Height="64" Fill="#0CFFFFFF" Stroke="#33FFFFFF"/>
          <Viewbox Width="30" Height="30"><Path x:Name="ScanIc" Style="{StaticResource Ic}" Width="24" Height="24" Stroke="#AEB4C8" Data="M4,7 L4,5 A1,1 0 0 1 5,4 L7,4 M17,4 L19,4 A1,1 0 0 1 20,5 L20,7 M20,17 L20,19 A1,1 0 0 1 19,20 L17,20 M7,20 L5,20 A1,1 0 0 1 4,19 L4,17 M7,9 L7,15 M10,9 L10,15 M13.5,9 L13.5,15 M17,9 L17,15"/></Viewbox></Grid>
         <TextBlock Style="{StaticResource CardHead}" Text="Card scanner"/><TextBlock x:Name="ScanSay" Style="{StaticResource CardSay}" Foreground="#AEB4C8" Text="Optional: scan any card"/><TextBlock Style="{StaticResource CardSmall}" Text="Not plugged in? That's OK"/></StackPanel></Border>
       </Grid>
       <TextBlock x:Name="TestSay" Margin="0,18,0,0" FontSize="14" Foreground="#7D8399" TextAlignment="Center" TextWrapping="Wrap" Text="Continue lights up when the keyboard and mouse both work."/>
       <Grid Margin="0,18,0,0"><Grid.ColumnDefinitions><ColumnDefinition Width="2*"/><ColumnDefinition Width="16"/><ColumnDefinition Width="3*"/></Grid.ColumnDefinitions>
        <Button x:Name="BtnSkip" Grid.Column="0" Style="{StaticResource Btn}" Content="Skip the check"/>
        <Button x:Name="BtnGo" Grid.Column="2" Style="{StaticResource BtnGold}" IsEnabled="False" Content="Continue"/>
       </Grid>
      </StackPanel>

      <StackPanel x:Name="PageWork" Visibility="Collapsed">
       <TextBlock Style="{StaticResource Head}" Text="Setting up this kiosk"/>
       <TextBlock Style="{StaticResource Say}" Text="This takes about half a minute. The screen turns on its side partway through: that's normal."/>
       <StackPanel Margin="0,22,0,0">@@ROWS@@</StackPanel>
      </StackPanel>

      <StackPanel x:Name="PageCount" Visibility="Collapsed">
       <Grid Width="148" Height="148" HorizontalAlignment="Center">
        <Ellipse Stroke="#1FFFFFFF" StrokeThickness="7"/><Path x:Name="Ring" Stroke="{StaticResource GoldFill}" StrokeThickness="7" StrokeStartLineCap="Round" StrokeEndLineCap="Round"/>
        <TextBlock x:Name="Left" FontSize="58" FontWeight="Bold" Foreground="#FBE3A1" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-6,0,0" Text="10"/>
       </Grid>
       <TextBlock x:Name="CountHead" Style="{StaticResource Head}" Margin="0,24,0,0" FontSize="21"/>
       <TextBlock x:Name="CountSay" Style="{StaticResource Say}"/>
       <TextBlock x:Name="CountNote" Style="{StaticResource Say}" FontSize="14.5" Foreground="#E8C987" Visibility="Collapsed"/>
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
# One row of a list of steps (this window and the Maintenance Mode window). {0} = its number, {1} = what it says.
$Z.Row = @'
<Border x:Name="Line{0}" Margin="0,0,0,8" Padding="16,11" CornerRadius="13" Background="#08FFFFFF" BorderBrush="#1FFFFFFF" BorderThickness="1.2" Opacity="0.45"><DockPanel>
 <Grid Width="28" Height="28" Margin="0,0,15,0" VerticalAlignment="Top"><Ellipse x:Name="Disc{0}" Fill="#10FFFFFF" Stroke="#24FFFFFF" StrokeThickness="1.2"/>
  <Ellipse x:Name="Spin{0}" Width="15" Height="15" Stroke="#E8D5A8" StrokeThickness="2.2" StrokeDashArray="14 8" RenderTransformOrigin="0.5,0.5" Visibility="Hidden"><Ellipse.RenderTransform><RotateTransform x:Name="Turn{0}"/></Ellipse.RenderTransform>
   <Ellipse.Triggers><EventTrigger RoutedEvent="Ellipse.Loaded"><BeginStoryboard><Storyboard><DoubleAnimation Storyboard.TargetName="Turn{0}" Storyboard.TargetProperty="Angle" From="0" To="360" Duration="0:0:0.8" RepeatBehavior="Forever"/></Storyboard></BeginStoryboard></EventTrigger></Ellipse.Triggers></Ellipse>
  <Path x:Name="Yep{0}" Data="M7.5,14.5 L12,19 L20.5,9.5" Stroke="#34D399" StrokeThickness="2.6" StrokeStartLineCap="Round" StrokeEndLineCap="Round" StrokeLineJoin="Round" Visibility="Hidden"/>
  <TextBlock x:Name="Hey{0}" Text="!" FontSize="17" FontWeight="Bold" Foreground="#FBBF24" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-2,0,0" Visibility="Hidden"/></Grid>
 <StackPanel VerticalAlignment="Center"><TextBlock FontSize="16" FontWeight="SemiBold" Foreground="#F3F1EA" Text="{1}"/>
  <TextBlock x:Name="Note{0}" FontSize="13" Foreground="#E8C987" TextWrapping="Wrap" Margin="0,2,0,0" Visibility="Collapsed"/></StackPanel></DockPanel></Border>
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
# What runs with admin permission (the one UAC prompt):
#  1. the card scanner reset task (above)
#  2. the Windows extras that are whole-PC settings: background services a kiosk never uses, "Switch user" on the
#     Ctrl+Alt+Del screen, edge swipes, Windows suggesting apps, restarting for updates while someone is signed in,
#     and the screen turning off or the PC sleeping. How each one was is written down first, in
#     C:\ProgramData\LionByteGG\kiosk-restore-admin.json, and only the first time, so running setup again never
#     loses the real "before". Uninstall kiosk puts them back from there.
#  3. permission for this Windows account to change its own Ctrl+Alt+Del and Windows key policies (below)
# What it did goes in setup-result.json next to it. @@DRY@@ = 1 (tests) changes nothing and lists what it would do.
$Z.AdminCode = @'
$ErrorActionPreference = 'Stop'
$dry = '@@DRY@@' -eq '1'
$res = @{ scanner = $false; svc = 0; reg = 0; power = 0; keys = 0; plan = @() }
$share = Join-Path $env:ProgramData 'LionByteGG'
if (-not $dry) {
  try { [void][IO.Directory]::CreateDirectory($share); & icacls.exe $share /grant '*S-1-5-32-545:(OI)(CI)M' 2>&1 | Out-Null } catch { }
  try {
    $dir = Join-Path $env:ProgramFiles 'LionByteGG'
    [void][IO.Directory]::CreateDirectory($dir)
    $file = Join-Path $dir 'scanner-reset.ps1'
    if ([IO.File]::Exists($file)) { [IO.File]::Delete($file) }
    [IO.File]::WriteAllText($file, [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('@@CODE@@')))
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
    $res.scanner = $true
  } catch { }
}
$keep = Join-Path $share 'kiosk-restore-admin.json'
$list = New-Object System.Collections.ArrayList; $seen = @{}
try { if ([IO.File]::Exists($keep)) { $j = ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($keep)); foreach ($e in $j) { [void]$list.Add($e); $seen[[string]$e.id] = $true } } } catch { }
function Write-Down($e) { if (-not $seen.ContainsKey($e.id)) { [void]$list.Add($e); $seen[$e.id] = $true } }
function Save-Down { if (-not $dry) { try { [IO.File]::WriteAllText($keep, (ConvertTo-Json -InputObject @($list) -Depth 3)) } catch { } } }
$lm = [Microsoft.Win32.Registry]::LocalMachine
# background services: telemetry, prefetch, search indexing, maps, location, demo mode, fax, error reports, Xbox, media sharing
foreach ($n in @('DiagTrack', 'dmwappushservice', 'SysMain', 'WSearch', 'MapsBroker', 'lfsvc', 'RetailDemo', 'Fax', 'WerSvc', 'XblAuthManager', 'XblGameSave', 'XboxNetApiSvc', 'WMPNetworkSvc')) {
  try {
    $key = $lm.OpenSubKey('SYSTEM\CurrentControlSet\Services\' + $n); if (-not $key) { continue }
    try { $start = $key.GetValue('Start'); $late = $key.GetValue('DelayedAutostart') } finally { $key.Close() }
    if ($null -eq $start -or [int]$start -eq 4) { continue }
    $res.plan += "service $n (start $start)"
    if ($dry) { continue }
    Write-Down @{ id = "svc|$n"; k = 'svc'; name = $n; start = [int]$start; delayed = $late }
    Save-Down
    Set-Service -Name $n -StartupType Disabled -ErrorAction Stop
    try { Stop-Service -Name $n -Force -ErrorAction Stop } catch { }
    $res.svc++
  } catch { }
}
foreach ($t in @(
    @('SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System', 'HideFastUserSwitching', 1),      # no "Switch user" on Ctrl+Alt+Del
    @('SOFTWARE\Policies\Microsoft\Windows\EdgeUI', 'AllowEdgeSwipe', 0),                            # no swiping in from the screen edges
    @('SOFTWARE\Policies\Microsoft\Windows\CloudContent', 'DisableWindowsConsumerFeatures', 1),       # Windows doesn't add suggested apps
    @('SOFTWARE\Policies\Microsoft\Windows\CloudContent', 'DisableSoftLanding', 1),                   # no Windows tips
    @('SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU', 'NoAutoRebootWithLoggedOnUsers', 1))) { # updates wait for the nightly shutdown
  try {
    $had = $false; $old = $null; $key = $lm.OpenSubKey($t[0])
    if ($key) { try { $old = $key.GetValue($t[1]); if ($null -ne $old) { $had = $true; if ([string]$key.GetValueKind($t[1]) -ne 'DWord') { continue } } } finally { $key.Close() } }
    if ($had -and [int]$old -eq [int]$t[2]) { continue }
    $res.plan += "setting $($t[1])"
    if ($dry) { continue }
    Write-Down @{ id = "reg|$($t[0])|$($t[1])"; k = 'reg'; key = $t[0]; name = $t[1]; had = $had; kind = 'DWord'; value = $(if ($had) { [int]$old } else { $null }) }
    Save-Down
    $key = $lm.CreateSubKey($t[0]); try { $key.SetValue($t[1], [int]$t[2], [Microsoft.Win32.RegistryValueKind]::DWord) } finally { $key.Close() }
    $res.reg++
  } catch { }
}
# the screen never turns off and the PC never sleeps (the kiosk turns itself off at night instead)
foreach ($p in @(@('SUB_VIDEO', 'VIDEOIDLE'), @('SUB_SLEEP', 'STANDBYIDLE'), @('SUB_SLEEP', 'HIBERNATEIDLE'))) {
  try {
    $txt = (& powercfg.exe /query SCHEME_CURRENT $p[0] $p[1] 2>&1 | Out-String)
    $hex = @([regex]::Matches($txt, '0x[0-9a-fA-F]{8}') | ForEach-Object { $_.Value })
    if ($hex.Count -lt 2) { continue }
    $ac = [Convert]::ToInt64($hex[$hex.Count - 2].Substring(2), 16); $dc = [Convert]::ToInt64($hex[$hex.Count - 1].Substring(2), 16)
    if ($ac -eq 0 -and $dc -eq 0) { continue }
    $res.plan += "power $($p[1]) ($ac/$dc)"
    if ($dry) { continue }
    Write-Down @{ id = "power|$($p[0])|$($p[1])"; k = 'power'; sub = $p[0]; set = $p[1]; ac = $ac; dc = $dc }
    Save-Down
    & powercfg.exe /setacvalueindex SCHEME_CURRENT $p[0] $p[1] 0 2>&1 | Out-Null
    & powercfg.exe /setdcvalueindex SCHEME_CURRENT $p[0] $p[1] 0 2>&1 | Out-Null
    $res.power++
  } catch { }
}
if ($res.power -gt 0) { & powercfg.exe /setactive SCHEME_CURRENT 2>&1 | Out-Null }
# -- policy keys
# Ctrl+Alt+Del and the Windows key are this Windows account's own policies, but Windows only lets the account
# READ those two keys, so the kiosk could never lock them by itself. Give the account (@@SID@@, sent in by the
# set-up window) permission to change just these two keys, so the kiosk can lock them, and open them again for
# Pause watchdog or when Nova is gone, without asking for admin. Uninstall kiosk takes back only what was added.
$sid = '@@SID@@'
if ($sid -match '^S-1-5-[0-9-]+$') {
  $res.plan += 'policy keys'
  if (-not $dry) {
    Write-Down @{ id = "acl|$sid"; k = 'acl'; sid = $sid }
    Save-Down
    $who = New-Object System.Security.Principal.SecurityIdentifier($sid)
    foreach ($s in @('System', 'Explorer')) {
      try {
        $path = $sid + '\Software\Microsoft\Windows\CurrentVersion\Policies\' + $s
        $key = [Microsoft.Win32.Registry]::Users.OpenSubKey($path); if (-not $key) { $key = [Microsoft.Win32.Registry]::Users.CreateSubKey($path) }; $key.Close()
        $key = [Microsoft.Win32.Registry]::Users.OpenSubKey($path, [Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree, [System.Security.AccessControl.RegistryRights]'ReadKey, ChangePermissions')
        try {
          $acl = $key.GetAccessControl([System.Security.AccessControl.AccessControlSections]::Access)
          $acl.AddAccessRule((New-Object System.Security.AccessControl.RegistryAccessRule($who, [System.Security.AccessControl.RegistryRights]'ReadKey, SetValue, CreateSubKey', 'Allow')))
          $key.SetAccessControl($acl)
        } finally { $key.Close() }
        $res.keys++
      } catch { }
    }
  }
}
# -- end policy keys
$out = ConvertTo-Json -InputObject $res -Compress
if ($dry) { $out } else { try { [IO.File]::WriteAllText((Join-Path $share 'setup-result.json'), $out) } catch { } }
exit 0
'@

# ------------------------------------------------------------------ remembering settings
# Every setting this window changes for this Windows account is written down first, how it was, in
# kiosk-restore.json (only the first time: running setup again never loses the real "before"). Uninstall
# kiosk (kiosk_maint.ps1) puts them back. Tests point Root / Prefix somewhere harmless.
$Restore = @{ File = (Join-Path $env:LOCALAPPDATA 'LionByteGG\kiosk-restore.json'); Root = [Microsoft.Win32.Registry]::CurrentUser; Prefix = ''; List = $null }
function Read-Restore {
  if ($null -ne $Restore.List) { return }
  $Restore.List = New-Object System.Collections.ArrayList
  try { if ([IO.File]::Exists($Restore.File)) { $j = ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($Restore.File)); foreach ($e in $j) { [void]$Restore.List.Add($e) } } } catch { }   # (a variable: PowerShell 5.1 hands a JSON list over as one object)
}
function Save-Restore {
  if ($Z.Preview) { return }
  Read-Restore
  try { [void][IO.Directory]::CreateDirectory((Split-Path $Restore.File)); [IO.File]::WriteAllText($Restore.File, (ConvertTo-Json -InputObject @($Restore.List) -Depth 3)) } catch { }
}
function Add-Restore($e) {
  Read-Restore
  foreach ($x in $Restore.List) { if ([string]$x.id -eq [string]$e.id) { return } }
  [void]$Restore.List.Add($e)
}
# One setting for this account: write down how it was, then change it. $true when it is set (or already was).
function Set-Tweak([string]$path, [string]$name, [string]$kind, $value) {
  $full = $Restore.Prefix + $path; $had = $false; $old = $null; $was = $kind
  $key = $Restore.Root.OpenSubKey($full)
  if ($key) { try { $old = $key.GetValue($name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames); if ($null -ne $old) { $had = $true; $was = [string]$key.GetValueKind($name) } } finally { $key.Close() } }
  if ($had -and $was -notin 'String', 'ExpandString', 'DWord', 'QWord') { return $false }
  if ($had -and [string]$old -eq [string]$value) { return $true }
  Add-Restore @{ id = "reg|$path|$name"; k = 'reg'; key = $path; name = $name; had = $had; kind = $was; value = $(if ($had) { [string]$old } else { $null }) }
  Save-Restore
  $key = $Restore.Root.CreateSubKey($full)
  try { $key.SetValue($name, $(if ($kind -eq 'DWord') { [int]$value } else { [string]$value }), [Microsoft.Win32.RegistryValueKind]$kind) } finally { $key.Close() }
  return $true
}
# The Windows extras this account can turn off by itself (the rest need admin: see $Z.AdminCode).
$Z.Quiet = @(
  @('Software\Microsoft\Windows\CurrentVersion\PushNotifications', 'ToastEnabled', 'DWord', 0),                          # pop-up notifications
  @('Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager', 'SoftLandingEnabled', 'DWord', 0),               # tips
  @('Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager', 'SubscribedContent-338389Enabled', 'DWord', 0),  # tips and suggestions
  @('Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager', 'SubscribedContent-310093Enabled', 'DWord', 0),  # "what's new" after updates
  @('Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager', 'SystemPaneSuggestionsEnabled', 'DWord', 0),     # suggested apps
  @('Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager', 'SilentInstalledAppsEnabled', 'DWord', 0),       # apps installing themselves
  @('Software\Microsoft\Windows\CurrentVersion\UserProfileEngagement', 'ScoobeSystemSettingEnabled', 'DWord', 0),        # "Let's finish setting up"
  @('System\GameConfigStore', 'GameDVR_Enabled', 'DWord', 0),                                                             # Game Bar recording
  @('Software\Microsoft\Windows\CurrentVersion\GameDVR', 'AppCaptureEnabled', 'DWord', 0),
  @('Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications', 'GlobalUserDisabled', 'DWord', 1),         # apps running in the background
  @('Software\Microsoft\Windows\Windows Error Reporting', 'DontShowUI', 'DWord', 1),                                     # "a program stopped working"
  @('Control Panel\Accessibility\StickyKeys', 'Flags', 'String', '506'),                                                  # Shift 5 times: no Sticky Keys box
  @('Control Panel\Accessibility\Keyboard Response', 'Flags', 'String', '122'),                                           # holding Shift: no Filter Keys box
  @('Control Panel\Accessibility\ToggleKeys', 'Flags', 'String', '58'),                                                   # holding Num Lock: no Toggle Keys box
  @('Control Panel\Desktop', 'ScreenSaveActive', 'String', '0')                                                           # no screen saver
)
# The mouse: Windows' pointer speed 10 of 20 (the middle) and no "Enhance pointer precision", so it moves
# the same every time. (A mouse's own DPI is set inside the mouse: no program can change it.)
$Z.Mouse = @(
  @('Control Panel\Mouse', 'MouseSensitivity', 'String', '10'), @('Control Panel\Mouse', 'MouseSpeed', 'String', '0'),
  @('Control Panel\Mouse', 'MouseThreshold1', 'String', '0'), @('Control Panel\Mouse', 'MouseThreshold2', 'String', '0')
)
# Turning the screen and setting the mouse, from Windows itself.
$Z.Native = @'
using System;
using System.Runtime.InteropServices;
namespace LbgSetup {
public static class Native {
  [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
  public struct Mode {
    [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string Name;
    public short SpecVersion, DriverVersion, Size, DriverExtra;
    public int Fields, X, Y, Orientation, FixedOutput;
    public short Color, Duplex, YResolution, TTOption, Collate;
    [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string FormName;
    public short LogPixels;
    public int BitsPerPel, Width, Height, DisplayFlags, Frequency, ICMMethod, ICMIntent, MediaType, DitherType, Reserved1, Reserved2, PanningWidth, PanningHeight;
  }
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool EnumDisplaySettings(string dev, int n, ref Mode m);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int ChangeDisplaySettingsEx(string dev, ref Mode m, IntPtr w, int flags, IntPtr p);
  [DllImport("user32.dll", EntryPoint = "SystemParametersInfo")] static extern bool SpiPtr(int a, int b, IntPtr c, int d);
  [DllImport("user32.dll", EntryPoint = "SystemParametersInfo")] static extern bool SpiInts(int a, int b, int[] c, int d);
  static bool Get(out Mode m) { m = new Mode(); m.Size = (short)Marshal.SizeOf(typeof(Mode)); return EnumDisplaySettings(null, -1, ref m); }
  // 0 = landscape, 1 = portrait, 2 = landscape (flipped), 3 = portrait (flipped); -1 = Windows didn't say
  public static int Turn() { Mode m; return Get(out m) ? m.Orientation : -1; }
  public static string Shape() { Mode m; return Get(out m) ? m.Width + "x" + m.Height : ""; }
  // 0 = done, 1 = done after a restart, anything else = Windows said no
  public static int SetTurn(int o) {
    Mode m; if (!Get(out m)) return -1;
    if (m.Orientation == o) return 0;
    if ((m.Orientation % 2) != (o % 2)) { int w = m.Width; m.Width = m.Height; m.Height = w; }
    m.Orientation = o; m.Fields = 0x80 | 0x80000 | 0x100000;
    return ChangeDisplaySettingsEx(null, ref m, IntPtr.Zero, 1, IntPtr.Zero);
  }
  public static bool Mouse(int speed) { bool a = SpiPtr(0x71, 0, (IntPtr)speed, 3); bool b = SpiInts(0x4, 0, new int[] { 0, 0, 0 }, 3); return a && b; }
}
}
'@
function Initialize-Native { if (-not ('LbgSetup.Native' -as [type])) { Add-Type -TypeDefinition $Z.Native -ErrorAction Stop } }

# ------------------------------------------------------------------ the real work
# Each step gives back @{ How = 'done' | 'warn' (done, with a heads-up) | 'fail' (stop) | '' (still working); Note }.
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
# Portrait (flipped): how the kiosk screens are mounted. The kiosk page itself needs portrait.
function Set-Portrait {
  $fix = 'Set it yourself: Settings > System > Display > Display orientation > Portrait (flipped).'
  if ($Z.Preview) { return @{ How = 'done'; Note = 'Preview: the screen was not turned.' } }
  try { Initialize-Native } catch { return @{ How = 'warn'; Note = "Windows wouldn't say how the screen is turned. $fix" } }
  $now = [LbgSetup.Native]::Turn()
  if ($now -lt 0) { return @{ How = 'warn'; Note = "Windows wouldn't say how the screen is turned. $fix" } }
  if ($now -eq 3) { return @{ How = 'done'; Note = 'It already was.' } }
  Add-Restore @{ id = 'display'; k = 'display'; o = $now }
  Save-Restore
  $code = [LbgSetup.Native]::SetTurn(3)
  if ($code -ne 0 -and $code -ne 1) { return @{ How = 'warn'; Note = "Windows wouldn't turn this screen (code $code). $fix" } }
  $Z.Refit = (Get-Date).AddMilliseconds(700)             # the screen changed shape: center the window on it again
  return @{ How = 'done'; Note = $(if ($code -eq 1) { 'Done when the PC restarts.' } else { '' }) }
}
function Set-MouseSpeed {
  if ($Z.Preview) { return @{ How = 'done'; Note = 'Pointer speed 10 of 20, no acceleration. (Preview: nothing changed.)' } }
  $bad = 0
  foreach ($t in $Z.Mouse) { try { if (-not (Set-Tweak $t[0] $t[1] $t[2] $t[3])) { $bad++ } } catch { $bad++ } }
  if (-not $Restore.Prefix) { try { Initialize-Native; if (-not [LbgSetup.Native]::Mouse(10)) { $bad++ } } catch { $bad++ } }   # right now, not just after the restart
  if ($bad) { return @{ How = 'warn'; Note = "Windows kept some of the old mouse settings. Set it in Settings > Bluetooth & devices > Mouse." } }
  return @{ How = 'done'; Note = 'Pointer speed 10 of 20, no acceleration.' }
}
# This account's extras straight away, then the whole-PC ones with admin permission (Windows' UAC prompt).
function Step-Quiet {
  if ($Z.Preview) { return @{ How = 'done'; Note = 'Pop-ups, tips, Game Bar, Sticky Keys, sleep and background services. (Preview: nothing changed.)' } }
  $no = "Only this account's pop-ups and tips: Windows didn't get the admin OK for the rest (background services, sleep)."
  if (-not $Z.AdminAsked) {
    $n = 0
    foreach ($t in $Z.Quiet) { try { if (Set-Tweak $t[0] $t[1] $t[2] $t[3]) { $n++ } } catch { } }
    $Z.QuietUser = $n
    $Z.AdminAsked = $true; $Z.AdminFrom = Get-Date
    $Z.Admin = Start-AdminSetup                            # the UAC prompt is up until someone answers it
    $Z.AdminUntil = (Get-Date).AddSeconds(60)
    if (-not $Z.Admin) { return @{ How = 'warn'; Note = $no } }
    return @{ How = '' }
  }
  if (-not $Z.Admin.HasExited -and (Get-Date) -lt $Z.AdminUntil) { return @{ How = '' } }
  $r = Read-AdminResult
  if (-not $r) { return @{ How = 'warn'; Note = $no } }
  $bits = @("$($Z.QuietUser) pop-ups and tips")
  if ([int]$r.svc -gt 0) { $bits += "$([int]$r.svc) background services" }
  return @{ How = 'done'; Note = ($bits -join ', ') + ' off. The screen never sleeps.' }
}
function Start-AdminSetup {
  $code = $Z.AdminCode.Replace('@@DRY@@', '0').Replace('@@CODE@@', [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Z.ResetCode)))
  $code = $code.Replace('@@SID@@', [Security.Principal.WindowsIdentity]::GetCurrent().User.Value)   # this account: see "policy keys"
  $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
  try { return Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -PassThru -ArgumentList '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-EncodedCommand', $enc }
  catch { return $null }
}
function Read-AdminResult {
  $f = Join-Path $env:ProgramData 'LionByteGG\setup-result.json'
  try { if ([IO.File]::Exists($f) -and [IO.File]::GetLastWriteTime($f) -ge $Z.AdminFrom.AddSeconds(-2)) { return ([IO.File]::ReadAllText($f) | ConvertFrom-Json) } } catch { }
  return $null
}
function Test-ScannerTask { & schtasks.exe /query /tn 'LionByteGG Scanner Reset' 2>&1 | Out-Null; return ($LASTEXITCODE -eq 0) }
function Step-SetupPart([int]$i) {
  if ($i -eq 0) { $why = Test-SetupPC; if ($why) { return @{ How = 'fail'; Note = $why } }; return @{ How = 'done' } }
  if ($i -eq 1) { $why = Install-Kiosk; if ($why) { return @{ How = 'fail'; Note = $why } }; return @{ How = 'done' } }
  if ($i -eq 2) { return Set-Portrait }
  if ($i -eq 3) { return Set-MouseSpeed }
  if ($i -eq 4) { return Step-Quiet }
  if ($i -eq 5) {
    if ($Z.Preview -or (Test-ScannerTask)) { return @{ How = 'done'; Note = 'Staff can reset it from the Admin Panel.' } }
    return @{ How = 'warn'; Note = "Skipped: Windows didn't get the admin OK. The kiosk works; only Reset scanner won't. Run this file again to add it." }
  }
  if ($i -eq 6) {
    if (-not $Z.Preview -and -not ((Set-Lockdown $true) -and (Test-Lockdown))) { return @{ How = 'warn'; Note = "Not locked: Windows didn't get the admin OK. Run this file again and click Yes on the Windows prompt." } }
    return @{ How = 'done'; Note = 'Only Cancel is left on its screen. Staff open it up with Pause watchdog.' }
  }
  return @{ How = 'done' }
}

# ------------------------------------------------------------------ the window
function Get-Part([string]$n) { $Z.Win.FindName($n) }
function Show-Page([string]$n) {
  foreach ($pg in 'Ask', 'Test', 'Work', 'Count', 'Oops') { (Get-Part "Page$pg").Visibility = $(if ($pg -eq $n) { 'Visible' } else { 'Collapsed' }) }
  $at = [Math]::Max(0, [array]::IndexOf(@('Ask', 'Test', 'Work', 'Count'), $n))
  if ($n -ne 'Oops') { for ($i = 0; $i -lt 4; $i++) { (Get-Part "Pip$i").Background = $(if ($i -le $at) { '#E8C26A' } else { '#24FFFFFF' }) } }
}
# A row in a list of steps: 'wait', 'run', 'done' or 'warn' (done, with a heads-up). Used by Maintenance Mode too.
function Set-Row($win, [int]$i, [string]$how, [string]$note = '') {
  $line = $win.FindName("Line$i"); if (-not $line) { return }
  $line.Opacity = $(if ($how -eq 'wait') { 0.45 } else { 1 })
  $line.BorderBrush = $(if ($how -eq 'done') { '#5534D399' } elseif ($how -eq 'warn') { '#77FBBF24' } elseif ($how -eq 'run') { '#77CFB991' } else { '#1FFFFFFF' })
  $win.FindName("Disc$i").Fill = $(if ($how -eq 'done') { '#2834D399' } elseif ($how -eq 'warn') { '#22FBBF24' } else { '#10FFFFFF' })
  $win.FindName("Spin$i").Visibility = $(if ($how -eq 'run') { 'Visible' } else { 'Hidden' })
  $win.FindName("Yep$i").Visibility = $(if ($how -eq 'done') { 'Visible' } else { 'Hidden' })
  $win.FindName("Hey$i").Visibility = $(if ($how -eq 'warn') { 'Visible' } else { 'Hidden' })
  $say = $win.FindName("Note$i"); $say.Text = $note; $say.Visibility = $(if ($note) { 'Visible' } else { 'Collapsed' })
  $say.Foreground = $(if ($how -eq 'warn') { '#FBCB5C' } else { '#9AA3BC' })
}
function Set-Ring($win, [double]$part) {
  $r = 70.5; $mid = 74; $a = [Math]::PI * 2 * [Math]::Min(0.9999, $part)
  $inv = [Globalization.CultureInfo]::InvariantCulture
  $ring = [string]::Format($inv, 'M{0},{1} A{2},{2} 0 {3} 1 {4:0.###},{5:0.###}', $mid, ($mid - $r), $r, $(if ($part -gt 0.5) { 1 } else { 0 }), ($mid + $r * [Math]::Sin($a)), ($mid - $r * [Math]::Cos($a)))
  $win.FindName('Ring').Data = [Windows.Media.Geometry]::Parse($ring)
}
# A small screen gets a smaller window; after the screen turns, the window moves back to the middle.
function Set-WindowFit($win, [double]$w, [double]$h, [switch]$Center) {
  $area = [Windows.SystemParameters]::WorkArea
  $fit = [Math]::Min(1.0, [Math]::Min(($area.Height - 20) / $h, ($area.Width - 8) / $w))
  $win.Content.LayoutTransform = $(if ($fit -lt 1) { New-Object Windows.Media.ScaleTransform $fit, $fit } else { $null })
  $win.Width = $w * $fit
  if ($Center) {
    $win.UpdateLayout()
    $win.Left = $area.Left + [Math]::Max(0, ($area.Width - $win.ActualWidth) / 2)
    $win.Top = $area.Top + [Math]::Max(0, ($area.Height - $win.ActualHeight) / 2)
  }
}
function Show-Oops([string]$why, [bool]$again = $true, [string]$head = "Setup didn't finish") {
  $Z.Stage = 'oops'; (Get-Part 'Why').Text = $why; (Get-Part 'OopsHead').Text = $head
  (Get-Part 'BtnAgain').Visibility = $(if ($again) { 'Visible' } else { 'Collapsed' })
  Show-Page 'Oops'; [void](Get-Part 'BtnShut').Focus()
}
# The keyboard / mouse / card scanner check. Only when keys were pressed and how fast is looked at, never which.
function Start-Test {
  $Z.Stage = 'test'; $Z.KeyOk = $false; $Z.MouseOk = $false; $Z.ScanOk = $false; $Z.Hits = 0; $Z.Burst = 0
  Show-Page 'Test'
  (Get-Part 'KeyCount').Text = Get-DeviceCount 'Keyboard' 'keyboard'
  (Get-Part 'MouseCount').Text = Get-DeviceCount 'Mouse' 'mouse'
  [void](Get-Part 'PageTest').Focus()
}
function Get-DeviceCount([string]$class, [string]$word) {
  try {
    $n = @(Get-CimInstance -ClassName Win32_PnPEntity -Filter "PNPClass='$class'" -ErrorAction Stop | Where-Object { $_.Present -ne $false -and $_.ConfigManagerErrorCode -ne 45 }).Count
    if ($n -eq 0) { return "No $word found" }
    return '{0} {1}{2} found' -f $n, $word, $(if ($n -eq 1) { '' } else { 's' })
  } catch { return '' }
}
function Set-Card([string]$card, [string]$glow, [string]$ic, [string]$say, [string]$text) {
  (Get-Part $card).BorderBrush = '#7734D399'; (Get-Part $card).Background = '#0F34D399'
  (Get-Part $glow).Fill = '#2234D399'; (Get-Part $glow).Stroke = '#8834D399'
  if ($ic) { (Get-Part $ic).Stroke = '#34D399' }
  (Get-Part $say).Text = $text; (Get-Part $say).Foreground = '#6EE7B7'
}
function Read-TestKey($a) {
  $a.Handled = $true                                     # keys (and the scanner's Enter) never press a button here
  $now = [Environment]::TickCount; $gap = $now - $Z.KeyLast; $Z.KeyLast = $now
  if ($gap -ge 0 -and $gap -lt 60) { $Z.Burst++ } else { $Z.Burst = 1 }
  if (-not $Z.KeyOk) { $Z.KeyOk = $true; Set-Card 'CardKey' 'KeyGlow' 'KeyIc' 'KeySay' 'Working' }
  if ($a.Key -eq 'Return' -and $Z.Burst -ge 6 -and -not $Z.ScanOk) { $Z.ScanOk = $true; Set-Card 'CardScan' 'ScanGlow' 'ScanIc' 'ScanSay' 'Working' }
  Update-Test
}
function Read-TestClick($a) {
  $a.Handled = $true
  if ($Z.MouseOk) { return }
  $Z.Hits++
  if ($Z.Hits -ge 3) {
    $Z.MouseOk = $true; (Get-Part 'Target').Visibility = 'Collapsed'; (Get-Part 'MouseYep').Visibility = 'Visible'
    Set-Card 'CardMouse' 'Target' '' 'MouseSay' 'Working'
  } else {
    $dot = Get-Part 'Target'; $x = [Windows.Controls.Canvas]::GetLeft($dot)
    $spots = @(8, 60, 112) | Where-Object { [Math]::Abs($_ - $x) -gt 20 }
    [Windows.Controls.Canvas]::SetLeft($dot, ($spots | Get-Random)); [Windows.Controls.Canvas]::SetTop($dot, (Get-Random -Minimum 4 -Maximum 30))
    (Get-Part 'MouseSay').Text = 'Click the gold dot {0} more time{1}' -f (3 - $Z.Hits), $(if ($Z.Hits -eq 2) { '' } else { 's' })
  }
  Update-Test
}
function Update-Test {
  $go = $Z.KeyOk -and $Z.MouseOk
  (Get-Part 'BtnGo').IsEnabled = $go
  (Get-Part 'TestSay').Text = $(if ($go) { 'The keyboard and mouse work. Press Continue.' } elseif ($Z.KeyOk) { 'The keyboard works. Now click the gold dot.' } elseif ($Z.MouseOk) { 'The mouse works. Now press any key.' } else { 'Continue lights up when the keyboard and mouse both work.' })
}
function Start-Work {
  $Z.Stage = 'work'; $Z.Step = 0; $Z.Next = (Get-Date).AddSeconds(0.9); $Z.AdminAsked = $false; $Z.Admin = $null; $Z.Warned = 0
  for ($i = 0; $i -lt $Z.Steps.Count; $i++) { Set-Row $Z.Win $i $(if ($i -eq 0) { 'run' } else { 'wait' }) }
  Show-Page 'Work'
}
function Step-Setup {
  $t = Get-Date
  if ($Z.Refit -and $t -ge $Z.Refit) { $Z.Refit = $null; Set-WindowFit $Z.Win 720 1040 -Center }
  if ($Z.Stage -eq 'work' -and $t -ge $Z.Next) {
    $r = Step-SetupPart $Z.Step
    if (-not $r.How) { return }
    if ($r.How -eq 'fail') { Show-Oops ([string]$r.Note) ([string]$r.Note -notlike 'This PC runs Nova*'); return }
    if ($r.How -eq 'warn') { $Z.Warned++ }
    Set-Row $Z.Win $Z.Step $r.How ([string]$r.Note)
    $Z.Step++; $Z.Next = (Get-Date).AddSeconds($(if ($r.How -eq 'warn') { 3.5 } else { 0.9 }))
    if ($Z.Step -lt $Z.Steps.Count) { Set-Row $Z.Win $Z.Step 'run' } else { $Z.Stage = 'finish' }
  }
  elseif ($Z.Stage -eq 'finish' -and $t -ge $Z.Next) {
    $Z.Stage = 'count'; $Z.Ends = $t.AddSeconds(10); Show-Page 'Count'
    if ($Z.Warned) { $n = Get-Part 'CountNote'; $n.Text = 'Some steps need a look: they are marked with ! . The kiosk works anyway.'; $n.Visibility = 'Visible' }
  }
  if ($Z.Stage -eq 'count') {
    $left = ($Z.Ends - (Get-Date)).TotalSeconds; $n = [int][Math]::Max(0, [Math]::Ceiling($left))
    (Get-Part 'Left').Text = [string]$n
    (Get-Part 'CountHead').Text = 'This PC will restart in {0} second{1} to finalize the setup.' -f $n, $(if ($n -eq 1) { '' } else { 's' })
    Set-Ring $Z.Win ([Math]::Max(0.0, $left / 10))
    if ($left -le 0) { Complete-Setup }
  }
}
function Complete-Setup {
  $Z.Stage = 'gone'
  if ($Z.Preview) { Show-Oops 'Nothing was installed or changed, and this PC is not restarting.' $false 'That was the preview'; return }
  (Get-Part 'BtnNow').Visibility = 'Hidden'; (Get-Part 'CountHead').Text = 'Restarting this PC...'; (Get-Part 'CountSay').Text = ''
  $Z.Win.Dispatcher.Invoke([Action] { }, 'ApplicationIdle')          # draw that before Windows starts closing things
  $code = Stop-ThisPC '/r'
  if ($code -ne 0) { Show-Oops "The kiosk is installed, but Windows wouldn't restart. Restart this PC yourself to finish." $false 'Almost done' }
}
function New-SetupWindow {
  Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
  $rows = ''; $i = 0
  foreach ($say in $Z.Steps) { $rows += $Z.Row.Replace('{0}', [string]$i).Replace('{1}', $say); $i++ }
  $Z.Win = [Windows.Markup.XamlReader]::Parse($Z.Skin.Replace('@@ROWS@@', $rows))
  Set-WindowFit $Z.Win 720 1040
  (Get-Part 'Kiosk').Text = [string]$K.Label
  (Get-Part 'CountSay').Text = 'When it turns back on, it will open as ' + [string]$K.Label + '.'
  (Get-Part 'BtnNo').Add_Click({ $Z.Win.Close() })
  (Get-Part 'BtnShut').Add_Click({ $Z.Win.Close() })
  (Get-Part 'BtnYes').Add_Click({ Start-Test })
  (Get-Part 'BtnSkip').Add_Click({ Start-Work })
  (Get-Part 'BtnGo').Add_Click({ if ($Z.KeyOk -and $Z.MouseOk) { Start-Work } })
  (Get-Part 'BtnAgain').Add_Click({ Start-Work })
  (Get-Part 'BtnNow').Add_Click({ if ($Z.Stage -eq 'count') { $Z.Ends = Get-Date } })
  (Get-Part 'Target').Add_MouseLeftButtonDown({ param($o, $a) if ($Z.Stage -eq 'test') { Read-TestClick $a } })
  $Z.Win.Add_PreviewKeyDown({ param($o, $a) if ($Z.Stage -eq 'test') { Read-TestKey $a } })
  $Z.Win.Add_MouseLeftButtonDown({ try { $Z.Win.DragMove() } catch { } })
  $Z.Win.Add_Closing({ param($o, $a) if ($Z.Stage -notin 'ask', 'oops', 'gone') { $a.Cancel = $true } })
  $Z.Win.Add_ContentRendered({ [void]$Z.Win.Activate(); [void](Get-Part 'BtnNo').Focus() })
}
function Show-Setup {
  New-SetupWindow
  $clock = New-Object Windows.Threading.DispatcherTimer
  $clock.Interval = [TimeSpan]::FromMilliseconds(40)
  $clock.Add_Tick({ try { Step-Setup } catch { Show-Oops $_.Exception.Message } })
  $clock.Start()
  try { [void]$Z.Win.ShowDialog() } finally { $clock.Stop() }
}
# The same thing with plain Windows boxes, for a PC that can't show the window above (no hardware check).
function Show-SetupPlain {
  Add-Type -AssemblyName System.Windows.Forms
  $ask = [Windows.Forms.MessageBox]; $title = 'LionByteGG Kiosk Setup'
  $ok = $ask::Show("Are you sure you want to run this program?`n`nInstalling this program will completely turn this machine into a kiosk: it locks the desktop, the Windows key and Ctrl+Alt+Del, turns the screen to portrait (flipped), sets the mouse speed and turns off Windows extras.", $title, 'YesNo', 'Warning', 'Button2')
  if ("$ok" -ne 'Yes') { return }
  $Z.AdminAsked = $false; $notes = @()
  for ($i = 0; $i -lt $Z.Steps.Count; $i++) {
    do { $r = Step-SetupPart $i; if (-not $r.How) { Start-Sleep -Milliseconds 300 } } while (-not $r.How)
    if ($r.How -eq 'fail') { [void]$ask::Show([string]$r.Note, $title, 'OK', 'Warning'); return }
    if ($r.How -eq 'warn') { $notes += ($Z.Steps[$i] + ': ' + [string]$r.Note) }
  }
  $more = $(if ($notes) { "`n`nHeads-up:`n" + ($notes -join "`n") } else { '' })
  [void]$ask::Show("Setup is done. Click OK and this PC will restart in 10 seconds to finalize the setup.$more", $title, 'OK', 'Information')
  if (-not $Z.Preview) { Start-Sleep -Seconds 10; [void](Stop-ThisPC '/r') }
}
function Start-Setup {
  try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }
  try { Show-Setup } catch { if ($Z.Stage -eq 'ask') { Show-SetupPlain } }
}
