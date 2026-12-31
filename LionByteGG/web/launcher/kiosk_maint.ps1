# LionByteGG Nova - Maintenance Mode. Nova adds this file to the watchdog inside every kiosk launcher (.bat).
# Staff press Pause watchdog in the kiosk's Admin Panel. The watchdog then closes the kiosk screen, opens the
# Windows desktop, takes the Ctrl+Alt+Del and Windows key locks off, and shows this window:
#   Start watchdog    lock it all again and open the kiosk (it also does this by itself after an hour)
#   Restart kiosk     restart the PC; it comes back as the kiosk
#   Shut down kiosk   turn the PC off
#   Uninstall kiosk   after a warning: take the launcher out of the Startup folder, put back every setting
#                     kiosk setup changed (kiosk_setup.ps1 wrote down how each one was), and restart the PC
# Keep it plain ASCII, and never start a line with a colon.
$Maint = @{ On = $false; Win = $null; Minutes = 60; Most = 240; Until = $null; Stage = 'menu'; Pick = ''; Result = ''; Preview = $false
        NextSync = [DateTime]::MinValue; Step = 0; Next = [DateTime]::MaxValue; Ends = $null; Admin = $null; AdminAsked = $false
        AdminUntil = $null; Warned = $false; ArmUntil = $null; Note = ''; Skin = ''; Bad = 0 }
$Maint.Steps = @('Telling Nova', 'Taking the kiosk out of Windows startup', 'Unlocking Ctrl+Alt+Del and the Windows key',
             'Putting the screen, mouse and Windows settings back', 'Removing the card scanner reset (admin)', 'Clearing the kiosk files', 'Getting ready to restart')
$Maint.Skin = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
  Title="LionByteGG Maintenance Mode" Width="780" SizeToContent="Height" WindowStyle="None" AllowsTransparency="True" Background="Transparent"
  ResizeMode="NoResize" WindowStartupLocation="CenterScreen" Topmost="True" ShowInTaskbar="True" FontFamily="Segoe UI" UseLayoutRounding="True" SnapsToDevicePixels="True" Opacity="0">
 <Window.Resources>
  <LinearGradientBrush x:Key="GoldFill" StartPoint="0,0" EndPoint="0,1"><GradientStop Color="#FBE3A1" Offset="0"/><GradientStop Color="#E0B862" Offset="0.5"/><GradientStop Color="#B4863A" Offset="1"/></LinearGradientBrush>
  <LinearGradientBrush x:Key="AmberFill" StartPoint="0,0" EndPoint="0,1"><GradientStop Color="#FFE7A3" Offset="0"/><GradientStop Color="#F5B83D" Offset="0.55"/><GradientStop Color="#C9861A" Offset="1"/></LinearGradientBrush>
  <LinearGradientBrush x:Key="RedFill" StartPoint="0,0" EndPoint="0,1"><GradientStop Color="#F29A8F" Offset="0"/><GradientStop Color="#E0614F" Offset="0.55"/><GradientStop Color="#B8412F" Offset="1"/></LinearGradientBrush>
  <LinearGradientBrush x:Key="Hazard" MappingMode="Absolute" StartPoint="0,0" EndPoint="15,15" SpreadMethod="Repeat">
   <LinearGradientBrush.Transform><TranslateTransform x:Name="Stripes"/></LinearGradientBrush.Transform>
   <GradientStop Color="#F5B83D" Offset="0"/><GradientStop Color="#F5B83D" Offset="0.5"/><GradientStop Color="#17130A" Offset="0.5"/><GradientStop Color="#17130A" Offset="1"/></LinearGradientBrush>
  <Style x:Key="Btn" TargetType="Button">
   <Setter Property="Height" Value="54"/><Setter Property="FontSize" Value="16"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Cursor" Value="Hand"/><Setter Property="Padding" Value="26,0"/>
   <Setter Property="Background" Value="#10FFFFFF"/><Setter Property="BorderBrush" Value="#33FFFFFF"/><Setter Property="Foreground" Value="#E7E5DE"/><Setter Property="FocusVisualStyle" Value="{x:Null}"/>
   <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button">
    <Border x:Name="Box" CornerRadius="13" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" BorderThickness="1.4" Padding="{TemplateBinding Padding}"><Grid><ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/></Grid></Border>
    <ControlTemplate.Triggers>
     <Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="Box" Property="BorderBrush" Value="#CFB991"/></Trigger>
     <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="Box" Property="BorderBrush" Value="#FBE3A1"/><Setter TargetName="Box" Property="Opacity" Value="0.9"/></Trigger>
     <Trigger Property="IsPressed" Value="True"><Setter TargetName="Box" Property="Opacity" Value="0.7"/></Trigger>
     <Trigger Property="IsEnabled" Value="False"><Setter TargetName="Box" Property="Opacity" Value="0.45"/></Trigger>
    </ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter>
  </Style>
  <Style x:Key="BtnGold" TargetType="Button" BasedOn="{StaticResource Btn}"><Setter Property="Background" Value="{StaticResource GoldFill}"/><Setter Property="BorderBrush" Value="#00000000"/><Setter Property="Foreground" Value="#1B1706"/></Style>
  <Style x:Key="BtnRed" TargetType="Button" BasedOn="{StaticResource Btn}"><Setter Property="Background" Value="{StaticResource RedFill}"/><Setter Property="BorderBrush" Value="#00000000"/><Setter Property="Foreground" Value="#FFFFFF"/></Style>
  <Style x:Key="Tile" TargetType="Button">
   <Setter Property="Cursor" Value="Hand"/><Setter Property="FocusVisualStyle" Value="{x:Null}"/><Setter Property="Background" Value="#0CFFFFFF"/><Setter Property="BorderBrush" Value="#22FFFFFF"/>
   <Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button">
    <Border x:Name="Box" CornerRadius="16" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" BorderThickness="1.3" Padding="16,20,16,18"><ContentPresenter HorizontalAlignment="Center"/></Border>
    <ControlTemplate.Triggers>
     <Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="Box" Property="BorderBrush" Value="#CFB991"/></Trigger>
     <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="Box" Property="BorderBrush" Value="#99CFB991"/><Setter TargetName="Box" Property="Background" Value="#16FFFFFF"/></Trigger>
     <Trigger Property="IsPressed" Value="True"><Setter TargetName="Box" Property="Opacity" Value="0.7"/></Trigger>
    </ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter>
  </Style>
  <Style x:Key="Head" TargetType="TextBlock"><Setter Property="FontSize" Value="25"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Foreground" Value="#F6F4EE"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/></Style>
  <Style x:Key="Say" TargetType="TextBlock"><Setter Property="FontSize" Value="16.5"/><Setter Property="Foreground" Value="#AEB4C8"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="LineHeight" Value="25"/><Setter Property="Margin" Value="0,12,0,0"/></Style>
  <Style x:Key="Item" TargetType="TextBlock"><Setter Property="FontSize" Value="15.5"/><Setter Property="Foreground" Value="#DEDCD4"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="VerticalAlignment" Value="Center"/></Style>
  <Style x:Key="Dot" TargetType="Ellipse"><Setter Property="Width" Value="7"/><Setter Property="Height" Value="7"/><Setter Property="Fill" Value="#E8776B"/><Setter Property="Margin" Value="2,9,15,0"/><Setter Property="VerticalAlignment" Value="Top"/></Style>
  <Style x:Key="Ic" TargetType="Path"><Setter Property="StrokeThickness" Value="1.9"/><Setter Property="StrokeStartLineCap" Value="Round"/><Setter Property="StrokeEndLineCap" Value="Round"/><Setter Property="StrokeLineJoin" Value="Round"/></Style>
  <Style x:Key="TileHead" TargetType="TextBlock"><Setter Property="FontSize" Value="16.5"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Foreground" Value="#F3F1EA"/><Setter Property="HorizontalAlignment" Value="Center"/><Setter Property="Margin" Value="0,14,0,0"/></Style>
  <Style x:Key="TileSay" TargetType="TextBlock"><Setter Property="FontSize" Value="13"/><Setter Property="Foreground" Value="#8F95AB"/><Setter Property="TextAlignment" Value="Center"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="Margin" Value="0,4,0,0"/></Style>
 </Window.Resources>
 <Window.Triggers><EventTrigger RoutedEvent="Window.Loaded"><BeginStoryboard><Storyboard>
  <DoubleAnimation Storyboard.TargetProperty="Opacity" From="0" To="1" Duration="0:0:0.28"/>
  <DoubleAnimation Storyboard.TargetName="Lift" Storyboard.TargetProperty="Y" From="22" To="0" Duration="0:0:0.45"><DoubleAnimation.EasingFunction><CubicEase EasingMode="EaseOut"/></DoubleAnimation.EasingFunction></DoubleAnimation>
  <DoubleAnimation Storyboard.TargetName="Shine" Storyboard.TargetProperty="X" From="-1" To="1.4" Duration="0:0:3.2" RepeatBehavior="Forever"/>
  <DoubleAnimation Storyboard.TargetName="Stripes" Storyboard.TargetProperty="X" From="0" To="30" Duration="0:0:1.6" RepeatBehavior="Forever"/>
  <DoubleAnimation Storyboard.TargetName="PulseSize" Storyboard.TargetProperty="ScaleX" From="1" To="1.32" Duration="0:0:2.2" RepeatBehavior="Forever"/>
  <DoubleAnimation Storyboard.TargetName="PulseSize" Storyboard.TargetProperty="ScaleY" From="1" To="1.32" Duration="0:0:2.2" RepeatBehavior="Forever"/>
  <DoubleAnimation Storyboard.TargetName="Pulse" Storyboard.TargetProperty="Opacity" From="0.75" To="0" Duration="0:0:2.2" RepeatBehavior="Forever"/>
  <DoubleAnimation Storyboard.TargetName="Blink" Storyboard.TargetProperty="Opacity" From="1" To="0.25" Duration="0:0:0.9" AutoReverse="True" RepeatBehavior="Forever"/>
  <DoubleAnimation Storyboard.TargetName="BusyTurn" Storyboard.TargetProperty="Angle" From="0" To="360" Duration="0:0:1" RepeatBehavior="Forever"/>
 </Storyboard></BeginStoryboard></EventTrigger></Window.Triggers>
 <Grid Margin="36"><Grid.RenderTransform><TranslateTransform x:Name="Lift"/></Grid.RenderTransform>
  <Border CornerRadius="22" Background="#0B0E17"><Border.Effect><DropShadowEffect BlurRadius="34" ShadowDepth="6" Opacity="0.75" Color="Black"/></Border.Effect></Border>
  <Border CornerRadius="22" BorderBrush="#66F5B83D" BorderThickness="1.4">
   <Border.Background><LinearGradientBrush StartPoint="0.3,0" EndPoint="0.7,1"><GradientStop Color="#1E1D33" Offset="0"/><GradientStop Color="#0F1226" Offset="0.4"/><GradientStop Color="#07080D" Offset="1"/></LinearGradientBrush></Border.Background>
   <Grid>
    <Border x:Name="Band" Height="8" VerticalAlignment="Top" CornerRadius="21,21,0,0" Background="{StaticResource Hazard}" Opacity="0.92"/>
    <Ellipse Width="460" Height="280" VerticalAlignment="Top" Margin="0,-70,0,0" IsHitTestVisible="False"><Ellipse.Fill><RadialGradientBrush><GradientStop Color="#2EF5B83D" Offset="0"/><GradientStop Color="#00F5B83D" Offset="1"/></RadialGradientBrush></Ellipse.Fill></Ellipse>
    <StackPanel Margin="44,30,44,34">
     <DockPanel>
      <Button x:Name="BtnMin" DockPanel.Dock="Right" Width="38" Height="38" Padding="0" Style="{StaticResource Btn}" ToolTip="Minimize (it stays open)">
       <Path Data="M5,12 L19,12" Stroke="#C9CEDD" StrokeThickness="2" StrokeStartLineCap="Round" StrokeEndLineCap="Round" Width="24" Height="24"/></Button>
      <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
       <Viewbox Height="24"><Canvas Width="590" Height="660"><Canvas.RenderTransform><TranslateTransform X="295" Y="328"/></Canvas.RenderTransform>
        <Path Data="M0,-318 L-275,67 L275,67 Z" Stroke="#E8C26A" StrokeThickness="22" StrokeLineJoin="Round"/>
        <Path Data="M0,-193 L-275,192 L275,192 Z" Stroke="#E8C26A" StrokeThickness="22" StrokeLineJoin="Round"/>
        <Path Data="M0,-71 L-280,318 L280,318 Z" Fill="{StaticResource GoldFill}"/>
       </Canvas></Viewbox>
       <TextBlock Margin="12,0,0,0" VerticalAlignment="Center" FontSize="13" FontWeight="Bold" Foreground="#E8C26A" Text="L&#x2009;I&#x2009;O&#x2009;N&#x2009;B&#x2009;Y&#x2009;T&#x2009;E&#x2009;G&#x2009;G"/>
       <TextBlock x:Name="Kiosk" Margin="12,0,0,0" VerticalAlignment="Center" FontSize="13" Foreground="#8F95AB"/>
      </StackPanel>
     </DockPanel>

     <Grid Margin="0,14,0,0">
      <StackPanel x:Name="PageMenu">
       <Grid Width="116" Height="116" HorizontalAlignment="Center">
        <Ellipse x:Name="Pulse" Stroke="#F5B83D" StrokeThickness="2" RenderTransformOrigin="0.5,0.5"><Ellipse.RenderTransform><ScaleTransform x:Name="PulseSize"/></Ellipse.RenderTransform></Ellipse>
        <Ellipse Fill="#1FF5B83D" Stroke="#99F5B83D" StrokeThickness="2"/>
        <Viewbox Width="54" Height="54"><Path Style="{StaticResource Ic}" Width="24" Height="24" Stroke="{StaticResource AmberFill}" StrokeThickness="1.7"
          Data="M14.7,6.3 A1,1 0 0 0 14.7,7.7 L16.3,9.3 A1,1 0 0 0 17.7,9.3 L21.47,5.53 A6,6 0 0 1 13.53,13.47 L6.62,20.38 A2.12,2.12 0 0 1 3.62,17.38 L10.53,10.47 A6,6 0 0 1 18.47,2.53 L14.71,6.29 Z"/></Viewbox>
       </Grid>
       <Border HorizontalAlignment="Center" Margin="0,20,0,0" Padding="14,5" CornerRadius="20" Background="#1FF5B83D" BorderBrush="#66F5B83D" BorderThickness="1">
        <StackPanel Orientation="Horizontal"><Ellipse x:Name="Blink" Width="8" Height="8" Fill="#F5B83D" VerticalAlignment="Center"/>
         <TextBlock Margin="9,0,0,0" FontSize="12.5" FontWeight="Bold" Foreground="#F5C866" Text="W&#x2009;A&#x2009;T&#x2009;C&#x2009;H&#x2009;D&#x2009;O&#x2009;G &#x2009; P&#x2009;A&#x2009;U&#x2009;S&#x2009;E&#x2009;D"/></StackPanel></Border>
       <TextBlock HorizontalAlignment="Center" Margin="0,16,0,0" FontSize="19" Foreground="#C9CEDD" Text="You are now in"/>
       <TextBlock HorizontalAlignment="Center" Margin="0,2,0,0" FontSize="44" FontWeight="Black" Text="MAINTENANCE MODE">
        <TextBlock.Foreground><LinearGradientBrush StartPoint="0,0" EndPoint="1,0.15"><LinearGradientBrush.RelativeTransform><TranslateTransform x:Name="Shine"/></LinearGradientBrush.RelativeTransform>
         <GradientStop Color="#F5B83D" Offset="0.3"/><GradientStop Color="#FFF6DA" Offset="0.5"/><GradientStop Color="#F5B83D" Offset="0.7"/></LinearGradientBrush></TextBlock.Foreground></TextBlock>
       <TextBlock x:Name="MenuSay" Style="{StaticResource Say}" Margin="10,10,10,0"/>

       <Border x:Name="ClockBox" Margin="0,24,0,0" Padding="20,15" CornerRadius="15" Background="#0AFFFFFF" BorderBrush="#1FFFFFFF" BorderThickness="1.2">
        <Grid><Grid.ColumnDefinitions><ColumnDefinition Width="Auto"/><ColumnDefinition Width="*"/><ColumnDefinition Width="Auto"/></Grid.ColumnDefinitions>
         <Grid Width="44" Height="44" Margin="0,0,16,0" VerticalAlignment="Center"><Ellipse Fill="#14FFFFFF"/>
          <Viewbox Width="24" Height="24"><Path x:Name="ClockIc" Style="{StaticResource Ic}" Width="24" Height="24" Stroke="#E8C26A" Data="M12,3 A9,9 0 1 1 11.99,3 Z M12,7.5 L12,12 L15,14"/></Viewbox></Grid>
         <StackPanel Grid.Column="1" VerticalAlignment="Center">
          <TextBlock x:Name="ClockSay" FontSize="13.5" Foreground="#8F95AB" Text="The watchdog starts again by itself in"/>
          <TextBlock x:Name="Clock" FontSize="25" FontWeight="SemiBold" Foreground="#F3F1EA" Text="60:00"/>
          <Grid Height="4" Margin="0,7,6,0"><Border CornerRadius="2" Background="#1AFFFFFF"/><Border x:Name="ClockBar" CornerRadius="2" Background="{StaticResource GoldFill}" HorizontalAlignment="Left" Width="0"/></Grid>
         </StackPanel>
         <Button x:Name="BtnMore" Grid.Column="2" Style="{StaticResource Btn}" Height="44" Padding="18,0" FontSize="14.5" VerticalAlignment="Center" Content="+30 min"/>
        </Grid></Border>

       <Button x:Name="BtnGo" Style="{StaticResource BtnGold}" Height="70" Margin="0,18,0,0">
        <StackPanel Orientation="Horizontal">
         <Viewbox Width="30" Height="30" VerticalAlignment="Center"><Path Style="{StaticResource Ic}" Width="24" Height="24" Stroke="#1B1706" StrokeThickness="2.1" Data="M12,21.5 C12,21.5 19.5,18 19.5,12 L19.5,5.5 L12,2.5 L4.5,5.5 L4.5,12 C4.5,18 12,21.5 12,21.5 Z M8.8,12 L11,14.2 L15.4,9.8"/></Viewbox>
         <StackPanel Margin="14,0,0,0" VerticalAlignment="Center"><TextBlock FontSize="18.5" FontWeight="Bold" Foreground="#1B1706" Text="Start watchdog"/>
          <TextBlock FontSize="13" FontWeight="Normal" Foreground="#4A3B14" Text="Lock this PC again and open the kiosk"/></StackPanel>
        </StackPanel></Button>

       <Grid Margin="0,14,0,0"><Grid.ColumnDefinitions><ColumnDefinition/><ColumnDefinition Width="14"/><ColumnDefinition/><ColumnDefinition Width="14"/><ColumnDefinition/></Grid.ColumnDefinitions>
        <Button x:Name="BtnRestart" Grid.Column="0" Style="{StaticResource Tile}"><StackPanel>
         <Grid Width="48" Height="48"><Ellipse Fill="#17E8C26A" Stroke="#44E8C26A"/><Viewbox Width="24" Height="24"><Path Style="{StaticResource Ic}" Width="24" Height="24" Stroke="#E8C26A" Data="M21,12 A9,9 0 1 1 18.36,5.64 M21,3 L21,9 L15,9"/></Viewbox></Grid>
         <TextBlock Style="{StaticResource TileHead}" Text="Restart kiosk"/><TextBlock Style="{StaticResource TileSay}" Text="Comes back as the kiosk"/></StackPanel></Button>
        <Button x:Name="BtnShutdown" Grid.Column="2" Style="{StaticResource Tile}"><StackPanel>
         <Grid Width="48" Height="48"><Ellipse Fill="#17E8C26A" Stroke="#44E8C26A"/><Viewbox Width="24" Height="24"><Path Style="{StaticResource Ic}" Width="24" Height="24" Stroke="#E8C26A" Data="M12,2.5 L12,11.5 M18.36,6.64 A9,9 0 1 1 5.64,6.64"/></Viewbox></Grid>
         <TextBlock Style="{StaticResource TileHead}" Text="Shut down kiosk"/><TextBlock Style="{StaticResource TileSay}" Text="Turns this PC off"/></StackPanel></Button>
        <Button x:Name="BtnRemove" Grid.Column="4" Style="{StaticResource Tile}" Background="#10E8776B" BorderBrush="#40E8776B"><StackPanel>
         <Grid Width="48" Height="48"><Ellipse Fill="#1FE8776B" Stroke="#55E8776B"/><Viewbox Width="24" Height="24"><Path Style="{StaticResource Ic}" Width="24" Height="24" Stroke="#F08D80" Data="M3.5,6 L20.5,6 M8.5,6 L8.5,4 A2,2 0 0 1 10.5,2 L13.5,2 A2,2 0 0 1 15.5,4 L15.5,6 M18.5,6 L17.6,20 A2,2 0 0 1 15.6,22 L8.4,22 A2,2 0 0 1 6.4,20 L5.5,6 M10,11 L10,17 M14,11 L14,17"/></Viewbox></Grid>
         <TextBlock Style="{StaticResource TileHead}" Foreground="#F5B5AC" Text="Uninstall kiosk"/><TextBlock Style="{StaticResource TileSay}" Text="Back to a normal PC"/></StackPanel></Button>
       </Grid>

       <DockPanel Margin="2,22,2,0">
        <StackPanel Orientation="Horizontal" VerticalAlignment="Center"><Ellipse x:Name="NovaDot" Width="8" Height="8" Fill="#34D399"/><TextBlock x:Name="NovaSay" Margin="8,0,0,0" FontSize="13" Foreground="#8F95AB" Text="Connected to Nova"/></StackPanel>
        <TextBlock HorizontalAlignment="Right" VerticalAlignment="Center" FontSize="12.5" Foreground="#6F7690" Text="Ctrl+Alt+Del, Task Manager and the Windows key work while this is open."/>
       </DockPanel>
      </StackPanel>

      <StackPanel x:Name="PageSure" Visibility="Collapsed" Margin="0,24,0,8">
       <Grid Width="96" Height="96" HorizontalAlignment="Center"><Ellipse x:Name="SureRing" Fill="#1FE8C26A" Stroke="#88E8C26A" StrokeThickness="2"/>
        <Viewbox Width="44" Height="44"><Path x:Name="SureIc" Style="{StaticResource Ic}" Width="24" Height="24" Stroke="#E8C26A" StrokeThickness="1.8"/></Viewbox></Grid>
       <TextBlock x:Name="SureHead" Style="{StaticResource Head}" Margin="0,24,0,0"/>
       <TextBlock x:Name="SureSay" Style="{StaticResource Say}"/>
       <Grid Margin="0,32,0,0"><Grid.ColumnDefinitions><ColumnDefinition Width="2*"/><ColumnDefinition Width="16"/><ColumnDefinition Width="3*"/></Grid.ColumnDefinitions>
        <Button x:Name="BtnSureNo" Grid.Column="0" Style="{StaticResource Btn}" Content="Cancel"/>
        <Button x:Name="BtnSureYes" Grid.Column="2" Style="{StaticResource BtnGold}"/>
       </Grid>
      </StackPanel>

      <StackPanel x:Name="PageGone" Visibility="Collapsed" Margin="0,18,0,4">
       <Grid Width="96" Height="96" HorizontalAlignment="Center"><Ellipse Fill="#22E8776B" Stroke="#99E8776B" StrokeThickness="2"/>
        <Viewbox Width="46" Height="46"><Path Style="{StaticResource Ic}" Width="24" Height="24" Stroke="#F08D80" StrokeThickness="1.8" Data="M10.29,3.86 L1.82,18 A2,2 0 0 0 3.54,21 L20.46,21 A2,2 0 0 0 22.18,18 L13.71,3.86 A2,2 0 0 0 10.29,3.86 Z M12,9 L12,13 M12,17 L12.01,17"/></Viewbox></Grid>
       <TextBlock Style="{StaticResource Head}" Margin="0,22,0,0" Text="Uninstall the kiosk from this PC?"/>
       <TextBlock x:Name="GoneSay" Style="{StaticResource Say}" Foreground="#F5C2BA"/>
       <Border Margin="0,22,0,0" Padding="22,18" CornerRadius="15" Background="#0AFFFFFF" BorderBrush="#1FFFFFFF" BorderThickness="1"><StackPanel>
        <DockPanel><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The kiosk stops opening when this PC turns on (it leaves the Startup folder)."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="Ctrl+Alt+Del, the Windows key and the desktop are unlocked for good."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The screen, mouse and Windows settings go back to how they were before setup."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="The card scanner reset is removed. Windows asks for admin permission once."/></DockPanel>
        <DockPanel Margin="0,9,0,0"><Ellipse Style="{StaticResource Dot}"/><TextBlock Style="{StaticResource Item}" Text="This PC restarts when it's done, so save any work first."/></DockPanel>
       </StackPanel></Border>
       <Border Margin="0,12,0,0" Padding="18,12" CornerRadius="12" Background="#14F5B83D" BorderBrush="#44F5B83D" BorderThickness="1">
        <TextBlock FontSize="14" Foreground="#F5D28A" TextWrapping="Wrap" TextAlignment="Center" Text="To make it a kiosk again later, download its launcher from Nova and run it."/></Border>
       <Grid Margin="0,24,0,0"><Grid.ColumnDefinitions><ColumnDefinition Width="2*"/><ColumnDefinition Width="16"/><ColumnDefinition Width="3*"/></Grid.ColumnDefinitions>
        <Button x:Name="BtnGoneNo" Grid.Column="0" Style="{StaticResource Btn}" Content="Keep the kiosk"/>
        <Button x:Name="BtnGoneYes" Grid.Column="2" Style="{StaticResource BtnRed}" Content="Uninstall and restart"/>
       </Grid>
      </StackPanel>

      <StackPanel x:Name="PageWork" Visibility="Collapsed" Margin="0,18,0,0">
       <TextBlock Style="{StaticResource Head}" Text="Uninstalling the kiosk"/>
       <TextBlock Style="{StaticResource Say}" Text="Leave this PC on. This only takes a moment."/>
       <StackPanel Margin="0,24,0,0">@@ROWS@@</StackPanel>
      </StackPanel>

      <StackPanel x:Name="PageCount" Visibility="Collapsed" Margin="0,30,0,10">
       <Grid Width="148" Height="148" HorizontalAlignment="Center">
        <Ellipse Stroke="#1FFFFFFF" StrokeThickness="7"/><Path x:Name="Ring" Stroke="{StaticResource GoldFill}" StrokeThickness="7" StrokeStartLineCap="Round" StrokeEndLineCap="Round"/>
        <TextBlock x:Name="Left" FontSize="58" FontWeight="Bold" Foreground="#FBE3A1" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-6,0,0" Text="10"/>
       </Grid>
       <TextBlock x:Name="CountHead" Style="{StaticResource Head}" Margin="0,24,0,0" FontSize="21"/>
       <TextBlock x:Name="CountSay" Style="{StaticResource Say}"/>
       <Button x:Name="BtnNow" Style="{StaticResource Btn}" Margin="0,24,0,0" HorizontalAlignment="Center" Content="Restart now"/>
      </StackPanel>

      <StackPanel x:Name="PageBusy" Visibility="Collapsed" Margin="0,40,0,16">
       <Grid Width="96" Height="96" HorizontalAlignment="Center">
        <Ellipse Stroke="#1FFFFFFF" StrokeThickness="5"/>
        <Ellipse x:Name="BusySpin" Stroke="{StaticResource GoldFill}" StrokeThickness="5" StrokeDashArray="9 30" StrokeDashCap="Round" RenderTransformOrigin="0.5,0.5"><Ellipse.RenderTransform><RotateTransform x:Name="BusyTurn"/></Ellipse.RenderTransform></Ellipse>
        <TextBlock x:Name="BusyMark" Visibility="Collapsed" Text="!" FontSize="44" FontWeight="Bold" Foreground="#FBBF24" HorizontalAlignment="Center" VerticalAlignment="Center" Margin="0,-5,0,0"/>
       </Grid>
       <TextBlock x:Name="BusyHead" Style="{StaticResource Head}" Margin="0,26,0,0"/>
       <TextBlock x:Name="BusySay" Style="{StaticResource Say}"/>
       <Button x:Name="BtnBack" Style="{StaticResource Btn}" Margin="0,26,0,0" HorizontalAlignment="Center" Width="200" Content="Back" Visibility="Collapsed"/>
      </StackPanel>
     </Grid>
    </StackPanel>
   </Grid>
  </Border>
 </Grid>
</Window>
'@

# What runs with admin permission to uninstall (the one UAC prompt): put back what kiosk setup changed for
# the whole PC (kiosk-restore-admin.json, written by setup's admin part), and remove the card scanner reset.
$Maint.UndoCode = @'
$ErrorActionPreference = 'Continue'
$bad = 0
$lm = [Microsoft.Win32.Registry]::LocalMachine
$file = Join-Path $env:ProgramData 'LionByteGG\kiosk-restore-admin.json'
$list = @(); $acls = @()
try { if ([IO.File]::Exists($file)) { $j = ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($file)); foreach ($e in $j) { $list += $e } } } catch { $bad++ }
[array]::Reverse($list)
foreach ($e in $list) {
  try {
    if ($e.k -eq 'svc') {
      $key = $lm.OpenSubKey('SYSTEM\CurrentControlSet\Services\' + [string]$e.name, $true)
      if ($key) { try { $key.SetValue('Start', [int]$e.start, [Microsoft.Win32.RegistryValueKind]::DWord); if ($null -ne $e.delayed) { $key.SetValue('DelayedAutostart', [int]$e.delayed, [Microsoft.Win32.RegistryValueKind]::DWord) } } finally { $key.Close() } }
    } elseif ($e.k -eq 'reg') {
      if ($e.had) { $key = $lm.CreateSubKey([string]$e.key); try { $key.SetValue([string]$e.name, $(if ([string]$e.kind -eq 'DWord') { [int]$e.value } else { [string]$e.value }), [Microsoft.Win32.RegistryValueKind][string]$e.kind) } finally { $key.Close() } }
      else { $key = $lm.OpenSubKey([string]$e.key, $true); if ($key) { try { $key.DeleteValue([string]$e.name, $false) } finally { $key.Close() } } }
    } elseif ($e.k -eq 'power') {
      & powercfg.exe /setacvalueindex SCHEME_CURRENT ([string]$e.sub) ([string]$e.set) ([string][int64]$e.ac) 2>&1 | Out-Null
      & powercfg.exe /setdcvalueindex SCHEME_CURRENT ([string]$e.sub) ([string]$e.set) ([string][int64]$e.dc) 2>&1 | Out-Null
    } elseif ($e.k -eq 'acl') { $acls += $e }
  } catch { $bad++ }
}
# -- policy keys
# Ctrl+Alt+Del and the Windows key: clear the kiosk's values (in case the account couldn't), then take back the
# permission setup gave the account to change them. Only what was added goes: it can still read them.
foreach ($e in $acls) {
  try {
    $who = New-Object System.Security.Principal.SecurityIdentifier([string]$e.sid)
    foreach ($s in @('System', 'Explorer')) {
      $path = [string]$e.sid + '\Software\Microsoft\Windows\CurrentVersion\Policies\' + $s
      $key = [Microsoft.Win32.Registry]::Users.OpenSubKey($path, $true)
      if (-not $key) { continue }
      try { foreach ($n in @('DisableTaskMgr', 'DisableLockWorkstation', 'DisableChangePassword', 'NoLogoff', 'NoClose', 'NoWinKeys')) { $key.DeleteValue($n, $false) } } finally { $key.Close() }
      $key = [Microsoft.Win32.Registry]::Users.OpenSubKey($path, [Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree, [System.Security.AccessControl.RegistryRights]'ReadKey, ChangePermissions')
      try {
        $acl = $key.GetAccessControl([System.Security.AccessControl.AccessControlSections]::Access)
        [void]$acl.RemoveAccessRule((New-Object System.Security.AccessControl.RegistryAccessRule($who, [System.Security.AccessControl.RegistryRights]'SetValue, CreateSubKey', 'Allow')))
        $key.SetAccessControl($acl)
      } finally { $key.Close() }
    }
  } catch { $bad++ }
}
# -- end policy keys
& powercfg.exe /setactive SCHEME_CURRENT 2>&1 | Out-Null
& schtasks.exe /delete /tn 'LionByteGG Scanner Reset' /f 2>&1 | Out-Null
foreach ($d in @((Join-Path $env:ProgramFiles 'LionByteGG'), (Join-Path $env:ProgramData 'LionByteGG'))) {
  try { if ([IO.Directory]::Exists($d)) { Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction Stop } } catch { $bad++ }
}
exit $bad
'@

# ------------------------------------------------------------------ going in and out
function Enter-Maintenance {
  $id = [string]$S.Order.Id; $S.Order = $null; $S.LastOrder = $id
  try { [IO.File]::WriteAllText($K.DoneFile, $id) } catch { }
  $Maint.On = $true; $Maint.Until = (Get-Date).AddMinutes($Maint.Minutes); $Maint.Stage = 'menu'; $Maint.Result = ''; $Maint.Warned = $false
  Add-Log 'Maintenance Mode: the watchdog is paused'
  Show-Rows (Get-ByeRows 'M A I N T E N A N C E   M O D E' 'Opening the Windows desktop...')
  $S.Timeout = 1500                                      # the window waits for Nova's answers: keep them short
  Sync-Nova 'maint' ($Maint.Minutes * 60)
  Stop-KeyBlock
  [void](Set-Lockdown $false -WinKey)
  Stop-Screen
  Start-Desktop
  Set-Console 'hide'
  $how = ''
  try { $how = Show-Maint } catch { $how = '' }
  if (-not $how) { $how = Show-MaintPlain }              # the window couldn't open: the same thing in this console
  $Maint.On = $false; $S.Timeout = 4000
  if ($how -eq 'gone') { Wait-Gone }
  Resume-Kiosk
}
# Start watchdog (or the hour is up): everything locked again, the kiosk back on the screen.
function Resume-Kiosk {
  Add-Log 'Watchdog started again'
  if (-not $S.Server) { [void](Set-Lockdown $true) }
  Set-KeyPolicy; Start-KeyBlock; $S.NextKeys = (Get-Date).AddSeconds(30)
  Stop-Screen -Every
  Stop-Desktop
  Set-Console 'full'
  Start-Screen; $S.Screen = $true
  Sync-Nova 'idle' 0
  $S.NextPoll = (Get-Date).AddSeconds(5); $S.NextLook = (Get-Date).AddSeconds(6)
}
# Uninstalled: this PC is not a kiosk any more, so never lock it again, even if the restart didn't happen.
function Wait-Gone {
  Set-Console 'window'
  while ($true) {
    Show-Rows (Get-ByeRows 'K I O S K   U N I N S T A L L E D' 'This PC is a normal PC again. Restart it to finish. You can close this window.')
    Start-Sleep -Seconds 2
  }
}
function Set-Console([string]$how) {               # hide | window | full
  try {
    $w = [LbgKiosk.Con]::GetConsoleWindow(); $o = [LbgKiosk.Con]::GetStdHandle(-11); $n = [uint32]0
    if ($how -eq 'full') { [void][LbgKiosk.Con]::ShowWindow($w, 9); Set-FullScreen $o; try { [Console]::Clear() } catch { }; return }
    [void][LbgKiosk.Con]::SetConsoleDisplayMode($o, 2, [ref]$n)
    [void][LbgKiosk.Con]::ShowWindow($w, $(if ($how -eq 'hide') { 0 } else { 9 }))
  } catch { }
}
function Get-MaintLeft { [Math]::Max(0.0, ($Maint.Until - (Get-Date)).TotalSeconds) }
function Add-MaintTime { $Maint.Until = $Maint.Until.AddMinutes(30); $most = (Get-Date).AddMinutes($Maint.Most); if ($Maint.Until -gt $most) { $Maint.Until = $most }; $Maint.Warned = $false; $Maint.NextSync = Get-Date }
# Tell Nova we're still in Maintenance Mode, and do what it says: Restart / Shut down from Settings
# happen straight away (nobody is using the kiosk).
function Sync-Maint {
  $Maint.NextSync = (Get-Date).AddSeconds(5)
  if ($Maint.Preview) { return }
  Sync-Nova 'maint' (Get-MaintLeft)
  if (-not $S.Nova) { $Maint.NextSync = (Get-Date).AddSeconds(10) }
  if ($S.Order) {
    $o = $S.Order; $S.Order = $null; $S.LastOrder = $o.Id
    try { [IO.File]::WriteAllText($K.DoneFile, $o.Id) } catch { }
    if ($o.Do -in 'restart', 'shutdown' -and $Maint.Stage -in 'menu', 'sure', 'gone') { Start-Power $o.Do }
  }
}

# ------------------------------------------------------------------ uninstall
# Each part gives back @{ How = 'done' | 'warn' | '' (still working); Note = what to say under it }.
function Step-Uninstall([int]$i) {
  if ($i -eq 0) {
    if ($Maint.Preview) { return @{ How = 'done' } }
    Sync-Nova 'uninstalled' 0
    if ($S.Nova) { return @{ How = 'done' } }
    return @{ How = 'warn'; Note = "Nova didn't answer. The kiosk still shows in Nova's Settings; remove it there if you don't need it." }
  }
  if ($i -eq 1) {
    $n = Remove-Launchers
    if ($n -gt 0) { return @{ How = 'done' } }
    return @{ How = 'warn'; Note = 'It was not in the Startup folder.' }
  }
  if ($i -eq 2) {
    if (-not $Maint.Preview -and -not (Set-Lockdown $false -WinKey)) { return @{ How = 'warn'; Note = 'Some of it stayed. Ask an admin to check this account.' } }
    return @{ How = 'done' }
  }
  if ($i -eq 3) {
    $r = Restore-UserSettings
    if ($r.Bad -gt 0) { return @{ How = 'warn'; Note = '{0} of {1} went back. Check the screen and mouse in Settings.' -f $r.Ok, ($r.Ok + $r.Bad) } }
    if ($r.Ok -eq 0) { return @{ How = 'done'; Note = 'Nothing to put back.' } }
    return @{ How = 'done' }
  }
  if ($i -eq 4) { return Step-AdminUndo }
  if ($i -eq 5) { Clear-KioskFiles; return @{ How = 'done' } }
  return @{ How = 'done' }
}
# Every kiosk launcher in the Startup folder, and shortcuts to one. Gives back how many went.
function Remove-Launchers {
  $dir = [Environment]::GetFolderPath('Startup'); $n = 0; $link = $null
  if (-not $dir -or -not [IO.Directory]::Exists($dir)) { return 0 }
  foreach ($f in @(Get-ChildItem -LiteralPath $dir -File -Force -ErrorAction SilentlyContinue)) {
    try {
      $look = $f.FullName
      if ($f.Extension -eq '.lnk') { if (-not $link) { $link = New-Object -ComObject WScript.Shell }; $look = $link.CreateShortcut($f.FullName).TargetPath }
      if ($look -notmatch '\.(bat|cmd)$' -or -not [IO.File]::Exists($look)) { continue }
      if (-not [IO.File]::ReadAllText($look).Contains('LionByteGG Nova - ' + 'Kiosk Lockdown')) { continue }
      if (-not $Maint.Preview) { Remove-Item -LiteralPath $f.FullName -Force -ErrorAction Stop }
      $n++
    } catch { }
  }
  return $n
}
# Setup wrote down how every setting it changed for this account was (kiosk-restore.json): put each back.
function Restore-UserSettings {
  $out = @{ Ok = 0; Bad = 0 }
  if (-not [IO.File]::Exists($Restore.File)) { return $out }
  $list = @(); try { $j = ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($Restore.File)); foreach ($e in $j) { $list += $e } } catch { $out.Bad = 1; return $out }   # (a variable: PowerShell 5.1 hands a JSON list over as one object)
  [array]::Reverse($list)
  foreach ($e in $list) {
    try {
      if ($e.k -eq 'reg') { Restore-Value $e }
      elseif ($e.k -eq 'display' -and -not $Maint.Preview -and -not $Restore.Prefix) { Initialize-Native; $c = [LbgSetup.Native]::SetTurn([int]$e.o); if ($c -ne 0 -and $c -ne 1) { throw "display $c" } }
      $out.Ok++
    } catch { $out.Bad++ }
  }
  if ($out.Bad -eq 0 -and -not $Maint.Preview) { try { [IO.File]::Delete($Restore.File) } catch { } }
  return $out
}
function Restore-Value($e) {
  if ($Maint.Preview) { return }
  $path = $Restore.Prefix + [string]$e.key
  if ($e.had) {
    $key = $Restore.Root.CreateSubKey($path)
    $v = $(if ([string]$e.kind -eq 'DWord') { [int]$e.value } elseif ([string]$e.kind -eq 'QWord') { [int64]$e.value } else { [string]$e.value })
    try { $key.SetValue([string]$e.name, $v, [Microsoft.Win32.RegistryValueKind][string]$e.kind) } finally { $key.Close() }
  } else {
    $key = $Restore.Root.OpenSubKey($path, $true)
    if ($key) { try { $key.DeleteValue([string]$e.name, $false) } finally { $key.Close() } }
  }
}
function Step-AdminUndo {
  if ($Maint.Preview) { return @{ How = 'done' } }
  $here = (Test-Path -LiteralPath (Join-Path $env:ProgramFiles 'LionByteGG')) -or (Test-Path -LiteralPath (Join-Path $env:ProgramData 'LionByteGG')) -or (Test-ResetTask)
  if (-not $Maint.AdminAsked) {
    if (-not $here) { return @{ How = 'done'; Note = 'Nothing to remove.' } }
    $Maint.AdminAsked = $true; $Maint.AdminUntil = (Get-Date).AddSeconds(60)
    $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($Maint.UndoCode))
    try { $Maint.Admin = Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -PassThru -ArgumentList '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-EncodedCommand', $enc } catch { $Maint.Admin = $null }
    if (-not $Maint.Admin) { return @{ How = 'warn'; Note = "Skipped: Windows didn't get the admin OK. The PC works normally; the scanner task and a few Windows settings stay." } }
    return @{ How = '' }
  }
  if (-not $Maint.Admin.HasExited -and (Get-Date) -lt $Maint.AdminUntil) { return @{ How = '' } }
  if (-not $here) { return @{ How = 'done' } }
  return @{ How = 'warn'; Note = 'Some of it stayed. The PC works normally.' }
}
function Clear-KioskFiles {
  if ($Maint.Preview) { return }
  foreach ($f in @($K.PlanFile, $K.DoneFile)) { try { if ($f -and [IO.File]::Exists($f)) { [IO.File]::Delete($f) } } catch { } }
  for ($i = 0; $i -lt 3; $i++) {                                         # the kiosk browser's own folder
    try { if ($K.Profile -and [IO.Directory]::Exists($K.Profile)) { Remove-Item -LiteralPath $K.Profile -Recurse -Force -ErrorAction Stop }; break } catch { Start-Sleep -Milliseconds 700 }
  }
  try { $top = Split-Path $Restore.File; if ([IO.Directory]::Exists($top) -and -not @(Get-ChildItem -LiteralPath $top -Force).Count) { [IO.Directory]::Delete($top) } } catch { }
}

# ------------------------------------------------------------------ the window
function Get-MPart([string]$n) { $Maint.Win.FindName($n) }
function Show-MPage([string]$n) {
  foreach ($pg in 'Menu', 'Sure', 'Gone', 'Work', 'Count', 'Busy') { (Get-MPart "Page$pg").Visibility = $(if ($pg -eq $n) { 'Visible' } else { 'Collapsed' }) }
  $Maint.Stage = $n.ToLower()
}
function Show-Sure([string]$what) {
  $Maint.Pick = $what
  $re = $what -eq 'restart'
  (Get-MPart 'SureIc').Data = [Windows.Media.Geometry]::Parse($(if ($re) { 'M21,12 A9,9 0 1 1 18.36,5.64 M21,3 L21,9 L15,9' } else { 'M12,2.5 L12,11.5 M18.36,6.64 A9,9 0 1 1 5.64,6.64' }))
  (Get-MPart 'SureHead').Text = $(if ($re) { 'Restart this kiosk PC?' } else { 'Shut down this kiosk PC?' })
  (Get-MPart 'SureSay').Text = $(if ($re) { 'It restarts straight away and comes back as ' + [string]$K.Label + ', locked as usual. Save anything you have open first.' }
    else { 'It turns off straight away. Someone has to press its power button to turn it back on. Save anything you have open first.' })
  $yes = Get-MPart 'BtnSureYes'
  $yes.Content = $(if ($re) { 'Restart' } else { 'Shut down' })
  $yes.Style = $Maint.Win.FindResource($(if ($re) { 'BtnGold' } else { 'BtnRed' }))
  Show-MPage 'Sure'; [void](Get-MPart 'BtnSureNo').Focus()
}
function Show-Gone {
  Show-MPage 'Gone'
  $Maint.ArmUntil = (Get-Date).AddSeconds(3)                 # the red button wakes up after 3 seconds: no slips
  (Get-MPart 'BtnGoneYes').IsEnabled = $false
  [void](Get-MPart 'BtnGoneNo').Focus()
}
# Restart / Shut down, from the buttons or from Nova.
function Start-Power([string]$what) {
  $re = $what -eq 'restart'
  Show-MPage 'Busy'
  (Get-MPart 'BusySpin').Visibility = 'Visible'; (Get-MPart 'BusyMark').Visibility = 'Collapsed'; (Get-MPart 'BtnBack').Visibility = 'Collapsed'
  (Get-MPart 'BusyHead').Text = $(if ($re) { 'Restarting this PC...' } else { 'Shutting down this PC...' })
  (Get-MPart 'BusySay').Text = $(if ($re) { 'It comes back as ' + [string]$K.Label + '.' } else { 'Press its power button to turn it back on.' })
  $Maint.Win.Dispatcher.Invoke([Action] { }, 'ApplicationIdle')
  if ($Maint.Preview) { $code = 0 }
  else {
    Add-Log $(if ($re) { 'Restarting (Maintenance Mode)' } else { 'Shutting down (Maintenance Mode)' })
    Sync-Nova 'going' 0
    $code = Stop-ThisPC $(if ($re) { '/r' } else { '/s' })
  }
  if ($code -ne 0) {
    (Get-MPart 'BusySpin').Visibility = 'Collapsed'; (Get-MPart 'BusyMark').Visibility = 'Visible'; (Get-MPart 'BtnBack').Visibility = 'Visible'
    (Get-MPart 'BusyHead').Text = $(if ($re) { "Windows wouldn't restart" } else { "Windows wouldn't shut down" })
    (Get-MPart 'BusySay').Text = "Windows said no (code $code). Close anything that's asking to save, then try again."
    if (-not $Maint.Preview) { Sync-Nova 'maint' (Get-MaintLeft) }
  }
}
function Start-Uninstall {
  Show-MPage 'Work'
  $Maint.Step = 0; $Maint.Next = (Get-Date).AddSeconds(0.7); $Maint.AdminAsked = $false; $Maint.Admin = $null; $Maint.Bad = 0
  for ($i = 0; $i -lt $Maint.Steps.Count; $i++) { Set-Row $Maint.Win $i $(if ($i -eq 0) { 'run' } else { 'wait' }) }
  if (-not $Maint.Preview) { Add-Log 'Uninstalling the kiosk' }
}
function Step-Maint {
  $t = Get-Date
  if ($Maint.Stage -in 'menu', 'sure', 'gone') {
    $left = Get-MaintLeft
    if ($left -le 0) { $Maint.Result = 'resume'; $Maint.Win.Close(); return }
    $mm = [int][Math]::Floor($left / 60); $ss = [int][Math]::Floor($left % 60)
    (Get-MPart 'Clock').Text = '{0}:{1:00}' -f $mm, $ss
    $all = [Math]::Max(60.0, ($Maint.Until - $Maint.From).TotalSeconds)
    (Get-MPart 'ClockBar').Width = [Math]::Max(0.0, ((Get-MPart 'ClockBox').ActualWidth - 140) * [Math]::Min(1.0, $left / $all))
    $soon = $left -le 60
    if ($soon -ne $Maint.Warned) {
      $Maint.Warned = $soon
      (Get-MPart 'ClockBox').BorderBrush = $(if ($soon) { '#AAF5B83D' } else { '#1FFFFFFF' })
      (Get-MPart 'ClockSay').Text = $(if ($soon) { 'Locking again in a moment. Need longer? Press +30 min.' } else { 'The watchdog starts again by itself in' })
      (Get-MPart 'Clock').Foreground = $(if ($soon) { '#F5B83D' } else { '#F3F1EA' })
      if ($soon) { $Maint.Win.WindowState = 'Normal'; $Maint.Win.Topmost = $true; [void]$Maint.Win.Activate() }
    }
    if ($Maint.Stage -eq 'gone' -and $Maint.ArmUntil) {
      $wait = [int][Math]::Ceiling(($Maint.ArmUntil - $t).TotalSeconds); $yes = Get-MPart 'BtnGoneYes'
      if ($wait -le 0) { $Maint.ArmUntil = $null; $yes.IsEnabled = $true; $yes.Content = 'Uninstall and restart' } else { $yes.Content = "Uninstall and restart ($wait)" }
    }
    if ($t -ge $Maint.NextSync) {
      Sync-Maint
      $dot = $(if ($Maint.Preview -or $S.Nova) { '#34D399' } else { '#FBBF24' })
      (Get-MPart 'NovaDot').Fill = $dot
      (Get-MPart 'NovaSay').Text = $(if ($Maint.Preview -or $S.Nova) { 'Connected to Nova' } else { "Nova isn't answering. The buttons here still work." })
    }
    if ($SC.Run) { Step-ScannerReset }
    return
  }
  if ($Maint.Stage -eq 'work' -and $t -ge $Maint.Next) {
    $r = Step-Uninstall $Maint.Step
    if (-not $r.How) { return }
    if ($r.How -eq 'warn') { $Maint.Bad++ }
    Set-Row $Maint.Win $Maint.Step $r.How ([string]$r.Note)
    $Maint.Step++; $Maint.Next = (Get-Date).AddSeconds($(if ($r.How -eq 'warn') { 2.5 } else { 0.7 }))
    if ($Maint.Step -lt $Maint.Steps.Count) { Set-Row $Maint.Win $Maint.Step 'run' }
    else {
      $Maint.Stage = 'count'; $Maint.Ends = (Get-Date).AddSeconds(10.9)
      Show-MPage 'Count'
      (Get-MPart 'CountSay').Text = $(if ($Maint.Bad) { 'A few things stayed (see the notes). It works as a normal PC.' } else { 'When it turns back on, it is a normal Windows PC.' })
      if (-not $Maint.Preview) { Add-Log 'Kiosk uninstalled' }
    }
    return
  }
  if ($Maint.Stage -eq 'count') {
    $left = ($Maint.Ends - (Get-Date)).TotalSeconds; $n = [int][Math]::Max(0, [Math]::Ceiling($left - 0.9))
    (Get-MPart 'Left').Text = [string]$n
    (Get-MPart 'CountHead').Text = 'The kiosk is uninstalled. This PC restarts in {0} second{1}.' -f $n, $(if ($n -eq 1) { '' } else { 's' })
    Set-Ring $Maint.Win ([Math]::Max(0.0, ($left - 0.9) / 10))
    if ($left -le 0.9) {
      $Maint.Stage = 'done'; $Maint.Result = 'gone'
      (Get-MPart 'BtnNow').Visibility = 'Hidden'; (Get-MPart 'CountHead').Text = 'Restarting this PC...'; (Get-MPart 'CountSay').Text = ''
      $Maint.Win.Dispatcher.Invoke([Action] { }, 'ApplicationIdle')
      $code = $(if ($Maint.Preview) { 0 } else { Stop-ThisPC '/r' })
      if ($code -ne 0) { (Get-MPart 'CountHead').Text = 'Uninstalled. Restart this PC yourself to finish.'; (Get-MPart 'CountSay').Text = "Windows wouldn't restart it (code $code). You can close this window." }
    }
  }
}
function New-MaintWindow {
  Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase
  $rows = ''; $i = 0
  foreach ($say in $Maint.Steps) { $rows += $Z.Row.Replace('{0}', [string]$i).Replace('{1}', $say); $i++ }
  $Maint.Win = [Windows.Markup.XamlReader]::Parse($Maint.Skin.Replace('@@ROWS@@', $rows))
  Set-WindowFit $Maint.Win 780 1010
  $Maint.From = Get-Date; if (-not $Maint.Until) { $Maint.Until = $Maint.From.AddMinutes($Maint.Minutes) }
  $name = [string]$K.Label
  (Get-MPart 'Kiosk').Text = '/  ' + $name
  (Get-MPart 'MenuSay').Text = $name + " is unlocked. The kiosk screen is closed and the Windows desktop is open, so students can't check in here right now."
  (Get-MPart 'GoneSay').Text = 'This turns ' + $name + ' back into a normal Windows PC.'
  (Get-MPart 'BtnMin').Add_Click({ $Maint.Win.Topmost = $false; $Maint.Win.WindowState = 'Minimized' })
  (Get-MPart 'BtnMore').Add_Click({ Add-MaintTime; $Maint.From = Get-Date })
  (Get-MPart 'BtnGo').Add_Click({ $Maint.Result = 'resume'; $Maint.Win.Close() })
  (Get-MPart 'BtnRestart').Add_Click({ Show-Sure 'restart' })
  (Get-MPart 'BtnShutdown').Add_Click({ Show-Sure 'shutdown' })
  (Get-MPart 'BtnRemove').Add_Click({ Show-Gone })
  (Get-MPart 'BtnSureNo').Add_Click({ Show-MPage 'Menu' })
  (Get-MPart 'BtnGoneNo').Add_Click({ Show-MPage 'Menu' })
  (Get-MPart 'BtnBack').Add_Click({ Show-MPage 'Menu' })
  (Get-MPart 'BtnSureYes').Add_Click({ Start-Power $Maint.Pick })
  (Get-MPart 'BtnGoneYes').Add_Click({ if (-not $Maint.ArmUntil) { Start-Uninstall } })
  (Get-MPart 'BtnNow').Add_Click({ if ($Maint.Stage -eq 'count') { $Maint.Ends = Get-Date } })
  $Maint.Win.Add_MouseLeftButtonDown({ try { $Maint.Win.DragMove() } catch { } })
  $Maint.Win.Add_KeyDown({ param($o, $a) if ($a.Key -eq 'Escape' -and $Maint.Stage -in 'sure', 'gone') { Show-MPage 'Menu'; $a.Handled = $true } })
  $Maint.Win.Add_Closing({ param($o, $a) if (-not $Maint.Result) { $a.Cancel = $true } })     # only the buttons close it
  $Maint.Win.Add_ContentRendered({ [void]$Maint.Win.Activate(); [void](Get-MPart 'BtnGo').Focus(); $Maint.Win.Topmost = $false })
}
# Gives back 'resume' (Start watchdog, or the time ran out) or 'gone' (uninstalled), or '' if it couldn't open.
function Show-Maint {
  New-MaintWindow
  $Maint.NextSync = (Get-Date).AddSeconds(5)
  $clock = New-Object Windows.Threading.DispatcherTimer
  $clock.Interval = [TimeSpan]::FromMilliseconds(200)
  $clock.Add_Tick({ try { Step-Maint } catch { Add-Log ('Maintenance window: ' + $_.Exception.Message) } })
  $clock.Start()
  try { [void]$Maint.Win.ShowDialog() } finally { $clock.Stop() }
  if (-not $Maint.Result) { $Maint.Result = 'resume' }
  return $Maint.Result
}
# The same thing in this console window, for a PC that can't show the window above.
function Show-MaintPlain {
  Set-Console 'window'
  $Maint.Stage = 'menu'; $sure = ''
  while ($true) {
    $left = Get-MaintLeft
    if ($left -le 0) { return 'resume' }
    if ((Get-Date) -ge $Maint.NextSync) { Sync-Nova 'maint' $left; $Maint.NextSync = (Get-Date).AddSeconds(5); if ($S.Order) { $o = $S.Order; $S.Order = $null; $S.LastOrder = $o.Id; if ($o.Do -in 'restart', 'shutdown') { [void](Stop-ThisPC $(if ($o.Do -eq 'restart') { '/r' } else { '/s' })) } } }
    $rows = @(''; ''; (Middle ("$E[1m" + (Paint Amber 'M A I N T E N A N C E   M O D E')) $W); ''; (Middle (Paint Dim ('The watchdog is paused. It starts again by itself in ' + (Show-Span ([TimeSpan]::FromSeconds($left)))) + '.') $W); '')
    if ($sure) { $rows += @((Middle (Paint Bright "$sure  Press Y for yes, N for no.") $W)) }
    else { $rows += @((Middle (Paint Text '1  Start watchdog      2  Restart kiosk      3  Shut down kiosk      4  Uninstall kiosk') $W); ''; (Middle (Paint Dim 'Press 5 for 30 more minutes.') $W)) }
    Show-Rows $rows
    $key = $null
    try { if ([Console]::KeyAvailable) { $key = [string][Console]::ReadKey($true).KeyChar } } catch { }
    if ($sure -and $key -match '^[yY]$') {
      if ($sure -like 'Uninstall*') {
        for ($i = 0; $i -lt $Maint.Steps.Count; $i++) { do { $r = Step-Uninstall $i; if (-not $r.How) { Start-Sleep -Milliseconds 300 } } while (-not $r.How) }
        [void](Stop-ThisPC '/r'); return 'gone'
      }
      [void](Stop-ThisPC $(if ($sure -like 'Restart*') { '/r' } else { '/s' })); $sure = ''
    }
    elseif ($sure -and $key) { $sure = '' }
    elseif ($key -eq '1') { return 'resume' }
    elseif ($key -eq '2') { $sure = 'Restart this kiosk PC now?' }
    elseif ($key -eq '3') { $sure = 'Shut down this kiosk PC now?' }
    elseif ($key -eq '4') { $sure = 'Uninstall the kiosk and restart? This PC goes back to normal.' }
    elseif ($key -eq '5') { Add-MaintTime }
    Start-Sleep -Milliseconds 250
  }
}
