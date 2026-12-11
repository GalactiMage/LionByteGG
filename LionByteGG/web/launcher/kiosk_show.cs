// LionByteGG Nova - the kiosk start-up screen. Nova puts this file inside every kiosk launcher (.bat).
//   1) the gold LIONBYTEGG SERVICES logo
//   2) the real start-up steps, each ticked off when it has really happened
//   3) "Starting Kiosk Verification Protocol", then a fade into the kiosk page (which runs that check)
// It only draws. The watchdog (kiosk_watchdog.ps1) does the real work and carries on without it if
// anything here fails. Keep it plain ASCII and C# 5 (Windows PowerShell's compiler), and never start
// a line with a colon or a quote.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

namespace LbgKiosk {

public class Show : FrameworkElement {
  // ------------------------------------------------------------------ what the watchdog uses
  class Step { public string Name; public string Text = ""; public int Mood; public double At = -1; }
  static List<Step> Steps = new List<Step>();
  static string Label = "KIOSK";
  static double Asked = -1;                        // when the watchdog asked for the verification screen
  static volatile bool Reveal;
  public static volatile bool Ready, Closed, Broken;
  public static string Problem = "";
  static Stopwatch Clock = new Stopwatch();
  static Show Me;
  const double LIMIT = 75;                         // it always ends by itself after this long

  // Start it. Comes back once it is on the screen (or after 6 seconds without it).
  public static bool Open(string label, string[] names) {
    Setup(label, names);
    Thread th = new Thread(Run);
    th.SetApartmentState(ApartmentState.STA); th.IsBackground = true; th.Start();
    Wait(delegate { return Ready; }, 6000);
    return Ready && !Broken;
  }
  public static void Setup(string label, string[] names) {
    Label = label; Steps = new List<Step>();
    foreach (string n in names) Steps.Add(new Step { Name = n });
    Clock.Restart();
  }
  // mood: 0 = good, 1 = heads-up
  public static void Done(int i, string text, int mood) { if (i < Steps.Count) { Steps[i].Text = text; Steps[i].Mood = mood; Steps[i].At = Clock.Elapsed.TotalSeconds; } }
  public static void Verify() { Asked = Clock.Elapsed.TotalSeconds; }
  public static void Finish(int ms) { Reveal = true; Wait(delegate { return false; }, ms); if (!Closed) Kill(); }
  public static void Kill() { Show m = Me; if (m != null) try { m.Dispatcher.BeginInvoke(new Action(m.Shut)); } catch { } }
  public static void Front(IntPtr h) { try { SetForegroundWindow(h); } catch { } }
  static void Wait(Func<bool> ok, int ms) { for (int i = 0; i < ms / 20 && !ok() && !Closed && !Broken; i++) Thread.Sleep(20); }

  // ------------------------------------------------------------------ the timing (in seconds)
  const double FIRST = 1.15, EACH = 0.5, VERIFY = 2.3, FADE = 0.75;
  static double RowStart(int i) { return i == 0 ? FIRST : RowEnd(i - 1); }
  static double RowEnd(int i) {
    double e = FIRST;
    for (int k = 0; k <= i; k++) { if (Steps[k].At < 0) return 1e9; e = Math.Max(e + EACH, Steps[k].At); }
    return e;
  }
  static double VerifyAt() { if (Asked < 0) return 1e9; return Steps.Count == 0 ? Asked : Math.Max(RowEnd(Steps.Count - 1) + 0.55, Asked); }

  // ------------------------------------------------------------------ the window
  public static bool Quiet;  public static int Frames;      // tests only: play it off the screen and count the frames
  Window win; double fadeAt = -1; bool ending;

  static void Run() {
    IntPtr con = IntPtr.Zero;
    try {
      con = GetConsoleWindow();
      Dispatcher.CurrentDispatcher.UnhandledException += delegate(object o, DispatcherUnhandledExceptionEventArgs e) {
        e.Handled = true; Problem = e.Exception.Message; Broken = true; if (Me != null) Me.Shut();
      };
      Show s = new Show(); Me = s;
      Window w = new Window();
      s.win = w;
      w.Title = "LionByteGG Services"; w.WindowStyle = WindowStyle.None; w.ResizeMode = ResizeMode.NoResize;
      w.WindowState = WindowState.Maximized; w.Topmost = true; w.ShowInTaskbar = false; w.Cursor = Cursors.None;
      w.Background = Brushes.Black; w.Content = s; w.UseLayoutRounding = true;
      w.Closing += delegate(object o, System.ComponentModel.CancelEventArgs e) { if (!s.ending) e.Cancel = true; };
      w.PreviewKeyDown += delegate(object o, KeyEventArgs e) { e.Handled = true; };
      w.ContentRendered += delegate { if (con != IntPtr.Zero && !Quiet) ShowWindow(con, 0); Ready = true; };
      CompositionTarget.Rendering += s.Tick;
      Clock.Restart();
      if (Quiet) { w.WindowState = WindowState.Normal; w.Topmost = false; w.ShowActivated = false; w.Left = -6000; w.Top = 0; w.Width = 1080; w.Height = 1920; }
      w.Show(); if (!Quiet) w.Activate();
      Dispatcher.Run();
    } catch (Exception e) { Problem = e.Message; Broken = true; }
    // the terminal comes back (behind the kiosk) no matter what happened above
    try { if (con != IntPtr.Zero && !Quiet) { ShowWindow(con, 8); SetWindowPos(con, (IntPtr)1, 0, 0, 0, 0, 0x13); } } catch { }
    Closed = true;
  }
  void Shut() {
    if (ending) return;
    ending = true;
    CompositionTarget.Rendering -= Tick;
    try { win.Close(); } catch { }
    Dispatcher.CurrentDispatcher.BeginInvokeShutdown(DispatcherPriority.Normal);
  }
  void Tick(object o, EventArgs a) {
    double t = Clock.Elapsed.TotalSeconds;
    if (t > LIMIT) { Shut(); return; }
    if (fadeAt < 0 && Reveal && t > VerifyAt() + VERIFY) fadeAt = t;
    if (fadeAt >= 0) { if (t - fadeAt > FADE) { Shut(); return; } See(1 - Ease((t - fadeAt) / FADE)); }
    InvalidateVisual(); Frames++;
  }
  // The end: the whole window fades away, and the kiosk is underneath. WPF won't let a window like this be
  // see-through (it takes the setting straight back off), so we listen in after it and put it on again.
  static Proc mine; static IntPtr old;
  static IntPtr Listen(IntPtr h, uint m, IntPtr w, IntPtr l) {
    IntPtr r = CallWindowProc(old, h, m, w, l);
    if (m == 0x7C && (int)w.ToInt64() == -20) Marshal.WriteInt32(l, 4, Marshal.ReadInt32(l, 4) | 0x80000);
    return r;
  }
  void See(double much) {
    try {
      IntPtr h = new WindowInteropHelper(win).Handle;
      if (mine == null) { mine = Listen; old = SetWindowProc(h, -4, Marshal.GetFunctionPointerForDelegate(mine)); SetWindowLong(h, -20, GetWindowLong(h, -20) | 0x80000); }
      SetLayeredWindowAttributes(h, 0, (byte)(255 * Cl(much)), 2);
    } catch { }
  }

  // ------------------------------------------------------------------ for testing: one frame to a picture file
  public static void Picture(string file, int w, int h, double t) {
    Show s = new Show(); s.sizeW = w; s.sizeH = h; s.testT = t;
    DrawingVisual v = new DrawingVisual();
    using (DrawingContext c = v.RenderOpen()) s.Paint(c);
    RenderTargetBitmap b = new RenderTargetBitmap(w, h, 96, 96, PixelFormats.Pbgra32); b.Render(v);
    PngBitmapEncoder e = new PngBitmapEncoder(); e.Frames.Add(BitmapFrame.Create(b));
    using (System.IO.FileStream f = System.IO.File.Create(file)) e.Save(f);
  }
  public static void TestAsk(double at) { Asked = at; }
  public static void TestDone(int i, string text, int mood, double at) { Done(i, text, mood); Steps[i].At = at; }
  double sizeW, sizeH, testT = -1;

  // ------------------------------------------------------------------ little helpers
  static Color C(string h) { return (Color)ColorConverter.ConvertFromString(h); }
  // The dark blues, gold and green are the kiosk page's own colors, so the fade between the two can't be seen.
  static readonly Color Navy2 = C("#131D3D"), Navy = C("#0E1730"), Void2 = C("#0B0E17"), Void = C("#05060A"), Ink = C("#F3F1EA"), Dim = C("#8f95ab"),
    Gold = C("#CFB991"), GoldHi = C("#E8D5A8"), LogoLo = C("#a9772a"), LogoMid = C("#e8c26a"), LogoHi = C("#fbe3a1"), Green = C("#34D399"), Amber = C("#fbbf24"), White = C("#ffffff");
  static Dictionary<uint, SolidColorBrush> brushes = new Dictionary<uint, SolidColorBrush>();
  static Brush B(Color c, double a) {
    byte al = (byte)(255 * Cl(a));
    uint k = ((uint)al << 24) | ((uint)c.R << 16) | ((uint)c.G << 8) | c.B;
    lock (brushes) {
      SolidColorBrush b;
      if (!brushes.TryGetValue(k, out b)) { if (brushes.Count > 6000) brushes.Clear(); b = new SolidColorBrush(Color.FromArgb(al, c.R, c.G, c.B)); b.Freeze(); brushes[k] = b; }
      return b;
    }
  }
  static Color Mix(Color a, Color b, double t) {
    t = Math.Round(Cl(t) * 24) / 24;
    return Color.FromRgb((byte)(a.R + (b.R - a.R) * t), (byte)(a.G + (b.G - a.G) * t), (byte)(a.B + (b.B - a.B) * t));
  }
  static double Cl(double x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  static double Out(double x) { x = Cl(x); return 1 - Math.Pow(1 - x, 3); }
  static double Ease(double x) { x = Cl(x); return x * x * (3 - 2 * x); }
  static Pen P(Color c, double a, double w) { Pen p = new Pen(B(c, a), w); p.StartLineCap = p.EndLineCap = PenLineCap.Round; p.LineJoin = PenLineJoin.Round; p.Freeze(); return p; }

  static GlyphTypeface Face(string fam, FontWeight w) {
    foreach (string f in new string[] { fam, "Consolas", "Segoe UI", "Arial" }) {
      GlyphTypeface g; if (new Typeface(new FontFamily(f), FontStyles.Normal, w, FontStretches.Normal).TryGetGlyphTypeface(out g)) return g;
    }
    return null;
  }
  static readonly GlyphTypeface MonoB = Face("Consolas", FontWeights.Bold), Ui = Face("Segoe UI", FontWeights.Normal), UiM = Face("Segoe UI", FontWeights.SemiBold), UiB = Face("Segoe UI", FontWeights.Bold);
  static double Wide(string s, double size, GlyphTypeface f, double gap) {
    double w = 0; foreach (char ch in s) { ushort g; if (!f.CharacterToGlyphMap.TryGetValue(ch, out g)) g = f.CharacterToGlyphMap[' ']; w += f.AdvanceWidths[g] * size + gap; }
    return s.Length > 0 ? w - gap : 0;
  }
  // Text. align: 0 = from x, 1 = centered on x, 2 = ends at x. y is the top of the line.
  static double T(DrawingContext dc, string s, double x, double y, double size, Brush b, GlyphTypeface f, int align, double gap = 0) {
    if (string.IsNullOrEmpty(s)) return 0;
    ushort[] ids = new ushort[s.Length]; double[] adv = new double[s.Length]; double w = 0;
    for (int i = 0; i < s.Length; i++) {
      ushort g; if (!f.CharacterToGlyphMap.TryGetValue(s[i], out g)) g = f.CharacterToGlyphMap[' '];
      ids[i] = g; adv[i] = f.AdvanceWidths[g] * size + gap; w += adv[i];
    }
    w -= gap;
    if (align == 1) x -= w / 2; else if (align == 2) x -= w;
    dc.DrawGlyphRun(b, new GlyphRun(f, 0, false, size, ids, new Point(x, y + f.Baseline * size), adv, null, null, null, null, null, null));
    return w;
  }
  static void Glow(DrawingContext dc, double cx, double cy, double rx, double ry, Color c, double a) {
    RadialGradientBrush g = new RadialGradientBrush(Color.FromArgb((byte)(255 * Cl(a)), c.R, c.G, c.B), Color.FromArgb(0, c.R, c.G, c.B)); g.Freeze();
    dc.DrawEllipse(g, null, new Point(cx, cy), rx, ry);
  }
  static Brush Fade(Color c, double a, bool left, bool right) {      // a line that fades out at the ends
    LinearGradientBrush g = new LinearGradientBrush(); g.StartPoint = new Point(0, 0); g.EndPoint = new Point(1, 0); Color on = Color.FromArgb((byte)(255 * Cl(a)), c.R, c.G, c.B), off = Color.FromArgb(0, c.R, c.G, c.B);
    g.GradientStops.Add(new GradientStop(left ? off : on, 0)); g.GradientStops.Add(new GradientStop(on, 0.5)); g.GradientStops.Add(new GradientStop(right ? off : on, 1)); g.Freeze(); return g;
  }
  static void Arc(DrawingContext dc, double cx, double cy, double r, double from, double sweep, Pen p) {
    double a = from * Math.PI / 180, b = (from + sweep) * Math.PI / 180; StreamGeometry g = new StreamGeometry();
    using (StreamGeometryContext s = g.Open()) { s.BeginFigure(new Point(cx + r * Math.Cos(a), cy + r * Math.Sin(a)), false, false); s.ArcTo(new Point(cx + r * Math.Cos(b), cy + r * Math.Sin(b)), new Size(r, r), 0, sweep > 180, SweepDirection.Clockwise, true, false); }
    g.Freeze(); dc.DrawGeometry(null, p, g);
  }
  // A check mark that draws itself. p: 0..1
  static void Tick2(DrawingContext dc, double cx, double cy, double size, double p, Pen pen) {
    Point a = new Point(cx - size * 0.48, cy + size * 0.02), b = new Point(cx - size * 0.14, cy + size * 0.36), c = new Point(cx + size * 0.50, cy - size * 0.34);
    double one = Cl(p / 0.35), two = Cl((p - 0.35) / 0.65);
    if (one > 0) dc.DrawLine(pen, a, a + (b - a) * one);
    if (two > 0) dc.DrawLine(pen, b, b + (c - b) * two);
  }

  // ------------------------------------------------------------------ the picture
  double W, H, S, now;
  static Brush back1, back2; static Size backFor;
  protected override void OnRender(DrawingContext dc) { if (ActualWidth > 10) Paint(dc); }
  void Paint(DrawingContext dc) {
    W = testT >= 0 ? sizeW : ActualWidth; H = testT >= 0 ? sizeH : ActualHeight; S = Math.Min(W, H) / 1080.0;
    now = testT >= 0 ? testT : Clock.Elapsed.TotalSeconds;
    Rect all = new Rect(0, 0, W, H);
    dc.PushClip(new RectangleGeometry(all));
    Back(dc, all); Start(dc, now);
    double dark = 1 - Ease(now / 0.5); if (dark > 0) dc.DrawRectangle(B(Colors.Black, dark), null, all);
    dc.Pop();
  }
  void Back(DrawingContext dc, Rect all) {              // the same background as the kiosk page's verification screen
    if (back1 == null || backFor != all.Size) {
      double dx = Math.Sin(160 * Math.PI / 180), dy = -Math.Cos(160 * Math.PI / 180), len = Math.Abs(W * dx) + Math.Abs(H * dy);
      LinearGradientBrush g = new LinearGradientBrush(); g.MappingMode = BrushMappingMode.Absolute;
      g.StartPoint = new Point(W / 2 - dx * len / 2, H / 2 - dy * len / 2); g.EndPoint = new Point(W / 2 + dx * len / 2, H / 2 + dy * len / 2);
      g.GradientStops.Add(new GradientStop(Navy, 0)); g.GradientStops.Add(new GradientStop(Void2, 0.45)); g.GradientStops.Add(new GradientStop(Void, 1)); g.Freeze();
      RadialGradientBrush r = new RadialGradientBrush(); r.MappingMode = BrushMappingMode.Absolute; r.Center = r.GradientOrigin = new Point(W / 2, -H * 0.1); r.RadiusX = W * 1.2; r.RadiusY = H * 0.8;
      r.GradientStops.Add(new GradientStop(Navy2, 0)); r.GradientStops.Add(new GradientStop(Color.FromArgb(0, Navy2.R, Navy2.G, Navy2.B), 0.55)); r.Freeze();
      back1 = g; back2 = r; backFor = all.Size;
    }
    dc.DrawRectangle(back1, null, all); dc.DrawRectangle(back2, null, all);
  }

  static readonly string[] Art = {
    "##7     ##7 ######7 ###7   ##7######7 ##7   ##7########7#######7 ######7  ######7 ",
    "##|     ##|##r---##7####7  ##|##r--##7L##7 ##rJL--##r--J##r----J##r----J ##r----J ",
    "##|     ##|##|   ##|##r##7 ##|######rJ L####rJ    ##|   #####7  ##|  ###7##|  ###7",
    "##|     ##|##|   ##|##|L##7##|##r--##7  L##rJ     ##|   ##r--J  ##|   ##|##|   ##|",
    "#######7##|L######rJ##| L####|######rJ   ##|      ##|   #######7L######rJL######rJ",
    "L------JL-J L-----J L-J  L---JL-----J    L-J      L-J   L------J L-----J  L-----J " };
  // The gold logo: fades in from left to right, then a band of light crosses it now and then.
  void Logo(DrawingContext dc, double x, double y, double cw, double t) {
    double ch = cw * 2; int n = Art[0].Length;
    double beam = t > 0.75 ? -16 + ((t - 0.75) % 2.6) * 78 : -99;
    for (int r = 0; r < 6; r++) for (int c = 0; c < n; c++) {
      char k = Art[r][c]; if (k == ' ') continue;
      double a = Ease((t - 0.15 - 0.45 * c / n) / 0.4); if (a <= 0) continue; a = Math.Round(a * 20) / 20;
      double px = x + c * cw, py = y + r * ch;
      Color col = Mix(r < 2 ? Mix(LogoMid, LogoHi, 1 - r * 0.45) : LogoMid, LogoLo, (r - 1.5) / 5.0);
      double d = Math.Abs(c + r * 1.6 - beam); if (d < 12) col = Mix(col, White, (1 - d / 12) * 0.9);
      if (k == '#') { double l = Math.Round(px), u = Math.Round(py); dc.DrawRectangle(B(col, a), null, new Rect(l, u, Math.Round(px + cw) - l, Math.Round(py + ch) - u)); continue; }
      Pen pn = P(Mix(col, Void2, 0.62), a, Math.Max(1, cw * 0.12)); double e = 0.3 * cw, bb = 0.7 * cw, ya = py + ch * 0.36, yb = py + ch * 0.62, xe = px + cw, ye = py + ch;
      if (k == '-') { dc.DrawLine(pn, new Point(px, ya), new Point(xe, ya)); dc.DrawLine(pn, new Point(px, yb), new Point(xe, yb)); }
      else if (k == '|') { dc.DrawLine(pn, new Point(px + e, py), new Point(px + e, ye)); dc.DrawLine(pn, new Point(px + bb, py), new Point(px + bb, ye)); }
      else {
        bool lf = k == '7' || k == 'J', dn = k == '7' || k == 'r';          // which way the corner opens
        double ox = lf ? px : xe, oy = dn ? ye : py, outX = lf ? px + bb : px + e, inX = lf ? px + e : px + bb, outY = dn ? ya : yb, inY = dn ? yb : ya;
        dc.DrawLine(pn, new Point(ox, outY), new Point(outX, outY)); dc.DrawLine(pn, new Point(outX, outY), new Point(outX, oy));
        dc.DrawLine(pn, new Point(ox, inY), new Point(inX, inY)); dc.DrawLine(pn, new Point(inX, inY), new Point(inX, oy));
      }
    }
  }

  void Start(DrawingContext dc, double t) {
    bool tall = H > W;
    double lw = tall ? W * 0.88 : Math.Min(W * 0.62, 1080 * S), cw = lw / Art[0].Length, lh = cw * 12, cx = W / 2;
    double rowH = (tall ? 92 : 76) * S, gap = (tall ? 16 : 12) * S, colW = Math.Min(W * 0.84, (tall ? 860 : 820) * S), list = Steps.Count * (rowH + gap) - gap;
    double head = lh + (tall ? 170 : 150) * S, toList = (tall ? 74 : 44) * S, total = head + toList + list + (tall ? 120 : 96) * S, y = Math.Max(24 * S, (H - total) / 2 - (tall ? 20 * S : 0));
    // ---- the logo ----
    Glow(dc, cx, y + lh * 0.55, lw * 0.75, lh * 2.1, LogoLo, 0.26 * Ease((t - 0.4) / 0.9));
    Logo(dc, cx - lw / 2 + cw / 2, y, cw, t);
    double p = Ease((t - 0.65) / 0.5), sz = (tall ? 44 : 40) * S, sp = 22 * S, sw = Wide("SERVICES", sz, MonoB, sp), sy = y + lh + 24 * S;
    if (p > 0) {
      T(dc, "SERVICES", cx - sw / 2, sy, sz, B(Ink, p), MonoB, 0, sp);
      double ln = Out((t - 0.75) / 0.7) * (lw / 2 - sw / 2 - 28 * S);
      if (ln > 2) for (int d = -1; d <= 1; d += 2) { double a = cx + d * (sw / 2 + 28 * S); dc.DrawRectangle(Fade(LogoMid, 0.9, d < 0, d > 0), null, new Rect(d < 0 ? a - ln : a, sy + sz * 0.56, ln, 2 * S)); }
    }
    double q = Ease((t - 0.85) / 0.5), v = t - VerifyAt();
    string name = Label.ToUpper(); double ns = 23 * S, ng = 5 * S, room = colW / Math.Max(1, Wide(name, ns, MonoB, ng)); if (room < 1) { ns *= room; ng *= room; }
    T(dc, name, cx, sy + (tall ? 78 : 66) * S, ns, B(Gold, q), MonoB, 1, ng);

    double x = cx - colW / 2, ly = y + head + toList;
    if (v < 0.4) {                                   // the checklist
      double away = 1 - Ease(v / 0.35);
      dc.PushOpacity(away);
      for (int i = 0; i < Steps.Count; i++) Line(dc, i, t, new Rect(x, ly + i * (rowH + gap), colW, rowH));
      // ---- progress ----
      double frac = 0; for (int i = 0; i < Steps.Count; i++) { double s0 = RowStart(i), e0 = RowEnd(i); frac += t >= e0 ? 1 : t > s0 ? 0.8 * (1 - Math.Exp(-(t - s0) * 1.6)) : 0; }
      frac /= Math.Max(1, Steps.Count);
      double by = ly + list + (tall ? 52 : 34) * S, bh = 6 * S, in2 = Ease((t - 1.1) / 0.4);
      dc.DrawRoundedRectangle(B(White, 0.07 * in2), null, new Rect(x, by, colW, bh), bh / 2, bh / 2);
      if (frac > 0.004) {
        LinearGradientBrush g = new LinearGradientBrush(LogoLo, LogoHi, 0); g.Freeze();
        dc.DrawRoundedRectangle(g, null, new Rect(x, by, Math.Max(bh, colW * frac), bh), bh / 2, bh / 2); Glow(dc, x + colW * frac, by + bh / 2, 34 * S, 16 * S, LogoHi, frac < 1 ? 0.5 : 0);
      }
      string say = frac >= 1 ? "This PC is locked down" : "Locking this PC down"; T(dc, say, cx, by + 26 * S, 24 * S, B(frac >= 1 ? Green : Dim, in2), Ui, 1);
      dc.Pop();
    }
    if (v > 0.2) Check(dc, v - 0.2, cx, ly + list * 0.5, colW, tall);
  }
  // One line of the checklist, in the same style as the kiosk page's own.
  void Line(DrawingContext dc, int i, double t, Rect r) {
    Step st = Steps[i]; double come = Ease((t - 0.75 - i * 0.08) / 0.45); if (come <= 0) return;
    bool ok = t >= RowEnd(i), run = !ok && t >= RowStart(i); Color tone = st.Mood == 0 ? Green : Amber; double since = t - RowEnd(i), bright = ok ? 1 : run ? 0.42 + 0.58 * Ease((t - RowStart(i)) / 0.2) : 0.42;
    r.Offset(0, (1 - come) * 18 * S);
    dc.PushOpacity(come * bright);
    double rad = 16 * S, mid = r.Y + r.Height / 2, ix = r.X + r.Height * 0.52, ir = r.Height * 0.25, big = r.Height * 0.31;
    Color edge = ok ? tone : run ? Gold : White;
    dc.DrawRoundedRectangle(B(ok ? tone : run ? Gold : White, ok ? 0.045 + 0.14 * Math.Max(0, 1 - since / 0.5) : run ? 0.05 : 0.018), P(edge, ok ? 0.34 : run ? 0.34 : 0.10, 1.4 * S), r, rad, rad);
    dc.DrawEllipse(B(ok ? tone : White, ok ? 0.16 : 0.04), P(ok ? tone : White, ok ? 0.5 : 0.14, 1.4 * S), new Point(ix, mid), ir, ir);
    if (ok && st.Mood == 0) Tick2(dc, ix, mid, ir * 1.0, since / 0.25, P(tone, 1, 3.2 * S));
    else if (ok) T(dc, "!", ix, mid - ir * 0.98, ir * 1.45, B(tone, 1), UiB, 1);
    else if (run) Arc(dc, ix, mid, ir * 0.56, t * 420, 250, P(GoldHi, 1, 2.6 * S));
    double size = big * 0.98; T(dc, st.Name, ix + ir + 22 * S, mid - size * 0.68, size, B(Ink, 1), UiM, 0);
    if (ok) T(dc, st.Text.ToUpper(), r.Right - 28 * S, mid - 12 * S, 20 * S, B(tone, Cl(since / 0.2)), MonoB, 2, 2 * S);
    dc.Pop();
  }
  static Geometry shield;
  static Geometry Shield() { if (shield == null) { shield = Geometry.Parse("M12,22 C12,22 20,18 20,12 L20,5 L12,2 L4,5 L4,12 C4,18 12,22 12,22 Z"); shield.Freeze(); } return shield; }
  // "Starting Kiosk Verification Protocol": the kiosk page takes over from here.
  void Check(DrawingContext dc, double v, double cx, double cy, double colW, bool tall) {
    double come = Ease(v / 0.45), tile = (tall ? 168 : 140) * S, rise = (1 - Out(v / 0.6)) * 26 * S, ty = cy - tile * 0.5 - (tall ? 96 : 70) * S + rise;
    dc.PushOpacity(come);
    for (int i = 0; i < 2; i++) { double w = (v * 0.55 + i * 0.5) % 1; double grow = tile + w * 84 * S; dc.DrawRoundedRectangle(null, P(Gold, 0.34 * (1 - w) * Ease(w / 0.15), 2 * S), new Rect(cx - grow / 2, ty + tile / 2 - grow / 2, grow, grow), grow * 0.26, grow * 0.26); }
    Glow(dc, cx, ty + tile / 2, tile * 1.5, tile * 1.5, Gold, 0.20);
    Rect box = new Rect(cx - tile / 2, ty, tile, tile); double rad = tile * 0.26;
    dc.DrawRoundedRectangle(B(Void2, 0.85), P(Gold, 0.4, 1.6 * S), box, rad, rad); dc.DrawRoundedRectangle(B(Gold, 0.07), null, box, rad, rad);
    double k = tile * 0.47 / 24; Pen line = new Pen(B(GoldHi, 1), 1.7); line.LineJoin = PenLineJoin.Round; line.Freeze();
    dc.PushTransform(new TranslateTransform(cx - 12 * k, ty + tile / 2 - 12 * k)); dc.PushTransform(new ScaleTransform(k, k));
    dc.DrawGeometry(null, line, Shield()); Tick2(dc, 12, 12, 7, (v - 0.25) / 0.4, P(GoldHi, 1, 1.7));
    dc.Pop(); dc.Pop();
    double wy = ty + tile + (tall ? 54 : 40) * S, size = 42 * S; string one = "Starting Kiosk Verification Protocol", two = "The kiosk is checking that this PC is locked down."; double room = colW / Wide(one, size, UiB, 0); if (room < 1) size *= room;
    T(dc, one, cx, wy, size, B(Ink, 1), UiB, 1); T(dc, two, cx, wy + size * 1.6, 25 * S, B(Dim, 1), Ui, 1);
    double bw = colW * 0.5, bh = 6 * S, bx = cx - bw / 2, by = wy + size * 1.6 + 78 * S, hp = (v * 0.8) % 1.5 - 0.5, l = Math.Max(0, hp), rgt = Math.Min(1, hp + 0.5);
    dc.DrawRoundedRectangle(B(White, 0.08), null, new Rect(bx, by, bw, bh), bh / 2, bh / 2);
    if (rgt > l) dc.DrawRoundedRectangle(Fade(LogoHi, 1, true, true), null, new Rect(bx + l * bw, by, (rgt - l) * bw, bh), bh / 2, bh / 2);
    dc.Pop();
  }

  // ------------------------------------------------------------------ Windows calls
  [DllImport("kernel32.dll")] static extern IntPtr GetConsoleWindow();
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int n);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int ht, uint f);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  delegate IntPtr Proc(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] static extern IntPtr SetWindowProc(IntPtr h, int n, IntPtr v);
  [DllImport("user32.dll", EntryPoint = "CallWindowProcW")] static extern IntPtr CallWindowProc(IntPtr p, IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int n);
  [DllImport("user32.dll")] static extern int SetWindowLong(IntPtr h, int n, int v);
  [DllImport("user32.dll")] static extern bool SetLayeredWindowAttributes(IntPtr h, uint key, byte alpha, uint flags);
}
}
