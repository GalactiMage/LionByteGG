#!/usr/bin/env python3
"""LionByte Service Launcher: the animated part of "Start LionServices.bat".

Starts the six LionByte services exactly the way the batch file always has (each in its own
minimized window, kept alive by run_forever.bat), and shows each one coming online live.

    python launcher_ui.py           start everything (normal use, called by the batch file)
    python launcher_ui.py --demo    preview the animation without starting anything

Exit codes: 0 = done.  The batch file falls back to its plain launcher only if this script
never got as far as starting a service (data/.launch_started is written right before).
"""
import os, sys, time, socket, subprocess, platform, math, urllib.request
from datetime import datetime

DEMO = "--demo" in sys.argv
BASE = os.path.dirname(os.path.abspath(__file__))          # ...\LionByteGG\LionByteGG
ROOT = os.path.dirname(BASE)                                # ...\LionByteGG
DATA = os.path.join(BASE, "data")
VERSION = "26.12.9"

try:
    import psutil
except Exception:          # still works without it; bots are then marked "started" instead of checked
    psutil = None

# ── console setup: ANSI colours + UTF-8 on Windows ─────────────────────────────────────────
os.system("")
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

RST, BOLD, DIM = "\033[0m", "\033[1m", "\033[2m"
HIDE, SHOW, HOME, CLR, EOL = "\033[?25l", "\033[?25h", "\033[H", "\033[2J", "\033[K"


def rgb(c, bg=False):
    c = c.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return f"\033[{48 if bg else 38};2;{r};{g};{b}m"


def mix(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(f"{round(int(a[i:i+2], 16) + (int(b[i:i+2], 16) - int(a[i:i+2], 16)) * max(0, min(1, t))):02x}" for i in (0, 2, 4))


INK, SUB, MUTED, LINE, BG = "#f4f4f6", "#a1a1aa", "#5b5b66", "#2a2a33", "#0b0b10"
GOLD, GREEN, AMBER, RED = "#e8c26a", "#4ade80", "#fbbf24", "#f87171"
SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


def vis_len(s):
    out, i = 0, 0
    while i < len(s):
        if s[i] == "\033":
            j = s.find("m", i)
            if j == -1:
                break
            i = j + 1
            continue
        out += 1
        i += 1
    return out


def pad(s, w):
    return s + " " * max(0, w - vis_len(s))


# ── the six services: same commands, titles, colours and folders as the batch file ─────────
def _svc(key, title, label, role, color, folder, conscol, command, check):
    return {"key": key, "title": title, "label": label, "role": role, "color": color, "dir": folder,
            "conscol": conscol, "command": command, "check": check,
            "state": "waiting", "t0": None, "t1": None, "seen": None, "note": "", "pid": None, "mem": None}


SERVICES = [
    _svc("lbg", "LionByteGG Bot", "LionByteGG", "Main Discord bot", "#e8c26a", BASE, "0A", "python main.py",
         {"exe": "python", "cl": "main.py"}),
    _svc("shift", "LionShiftGG Bot", "LionShiftGG", "Shift management", "#a78bfa", os.path.join(ROOT, "LionShiftGG"), "0D",
         "python main.py", {"exe": "python", "cl": "main.py"}),
    _svc("craft", "BoilerCraftGG Bot", "BoilerCraftGG", "Minecraft community", "#f87171", os.path.join(ROOT, "BoilerCraftGG"), "04",
         "python bot.py", {"exe": "python", "cl": "bot.py"}),
    _svc("lava", "Lavalink", "Lavalink", "Audio backend", "#94a3b8", os.path.join(ROOT, "LionBeatsGG", "lavalink"), "07",
         "java -jar Lavalink.jar", {"port": 2333}),
    _svc("beats", "LionBeatsGG Bot", "LionBeatsGG", "Music bot", "#22d3ee", os.path.join(ROOT, "LionBeatsGG", "bot"), "0B",
         "node src/index.js", {"exe": "node", "cl": "index.js", "any_dir": True}),
    _svc("nova", "Web Dashboard", "Nova", "Web dashboard", "#60a5fa", os.path.join(BASE, "web"), "09",
         "python run.py --production", {"port": 5000, "http": "http://127.0.0.1:5000/login"}),
]
TIMEOUT = {"lava": 45, "nova": 75}          # seconds before we stop waiting for "online"
BOT_TIMEOUT = 25
STABLE_S = 3.0                               # a bot process has to stay up this long to count as online


def start_command(s):
    """The exact `start` line the batch file uses for this service."""
    rf = os.path.join(BASE, "run_forever.bat")
    return f'start "{s["title"]}" /D "{s["dir"]}" /min cmd /k "color {s["conscol"]} && call "{rf}" {s["command"]}"'


def launch(s):
    if DEMO:
        return
    subprocess.Popen(start_command(s), shell=True, cwd=BASE)


# ── readiness checks (read-only) ───────────────────────────────────────────────────────────
def _norm(p):
    return os.path.normcase(os.path.normpath(p))


def find_process(s):
    """The service's own process, matched like the Master Terminal does (folder + program)."""
    if not psutil or "exe" not in s["check"]:
        return None
    want_dir = _norm(s["dir"])
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            name = (p.info["name"] or "").lower()
            if s["check"]["exe"] not in name or "pythonw" in name:
                continue
            cl = " ".join(p.info["cmdline"] or []).lower()
            if s["check"]["cl"] not in cl or "master_terminal" in cl or "launcher_ui" in cl:
                continue
            if not s["check"].get("any_dir"):
                try:
                    if _norm(p.cwd()) != want_dir:
                        continue
                except Exception:
                    continue
            return p
        except Exception:
            continue
    return None


def port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def http_ok(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return 200 <= r.status < 500
    except Exception as e:
        return getattr(e, "code", 0) and 200 <= e.code < 500


def already_running(s):
    if "port" in s["check"]:
        return port_open(s["check"]["port"])
    return find_process(s) is not None


# ── demo timeline (no services are touched) ────────────────────────────────────────────────
_demo_ready = {"lbg": 2.6, "shift": 3.1, "craft": 2.8, "lava": 6.0, "beats": 2.4, "nova": 5.2}


def check(s, now):
    """Advance one service's state. Returns True once it's finished (online / warning)."""
    if s["state"] in ("online", "warn", "skip"):
        return True
    if s["state"] != "starting":
        return False
    el = now - s["t0"]
    if DEMO:
        if el >= _demo_ready[s["key"]]:
            s.update(state="online", t1=now, pid=4000 + SERVICES.index(s) * 137, mem=60 + SERVICES.index(s) * 23)
        return s["state"] == "online"
    limit = TIMEOUT.get(s["key"], BOT_TIMEOUT)
    if "port" in s["check"]:
        up = port_open(s["check"]["port"]) and (not s["check"].get("http") or http_ok(s["check"]["http"]))
        if up:
            s.update(state="online", t1=now)
            return True
    else:
        p = find_process(s)
        if p:
            s["pid"] = p.pid
            try:
                s["mem"] = p.memory_info().rss / 1048576
            except Exception:
                pass
            s["seen"] = s["seen"] or now
            if now - s["seen"] >= STABLE_S:
                s.update(state="online", t1=now)
                return True
            s["note"] = "running, settling in"
        else:
            if s["seen"]:
                s["note"] = "restarted itself, waiting"   # crashed and run_forever is bringing it back
            s["seen"] = None
            if not psutil and el > 4:
                s.update(state="warn", t1=now, note="started (can't check without psutil)")
                return True
    if el > limit:
        s.update(state="warn", t1=now, note=s["note"] or "started, but didn't answer yet. Check its window")
        return True
    return False


# ── drawing ────────────────────────────────────────────────────────────────────────────────
W = 100


def box_top(title_l, title_r):
    inner = W - 4
    return (f"  {rgb(LINE)}╭{'─' * inner}╮{RST}\n"
            f"  {rgb(LINE)}│{RST} {pad(title_l, inner - 2 - vis_len(title_r))}{title_r} {rgb(LINE)}│{RST}")


def gradient_text(text, c1, c2, phase=0.0):
    out = []
    n = max(1, len(text) - 1)
    for i, ch in enumerate(text):
        t = (i / n + phase) % 1.0
        t = 1 - abs(1 - 2 * t)
        out.append(rgb(mix(c1, c2, t)) + ch)
    return "".join(out) + RST


def bar(frac, width, t, done=False):
    full = int(frac * width)
    out = []
    for i in range(width):
        if i < full:
            col = mix(GOLD, GREEN, i / max(1, width - 1)) if not done else mix(GREEN, "#a7f3d0", (math.sin(t * 4 - i * 0.25) + 1) / 2)
            out.append(rgb(col) + "█")
        elif i == full and not done and frac < 1:
            out.append(rgb(mix(LINE, GOLD, (math.sin(t * 8) + 1) / 2)) + "▌")
        else:
            out.append(rgb("#1f1f27") + "█")
    return "".join(out) + RST


def frame(t, started_at, events, finale=None):
    now = time.time()
    rows = []
    host = platform.node() or "this PC"
    clock = datetime.now().strftime("%a %b %d  ·  %I:%M:%S %p").replace(" 0", " ")
    title = f"{rgb(GOLD)}{BOLD}◆{RST}  {gradient_text('L I O N B Y T E', '#e8c26a', '#fff1c7', t * 0.25)}   {rgb(SUB)}Service Launcher{RST}"
    rows.append(box_top(title, f"{rgb(SUB)}{clock}{RST}"))
    sub = f"{rgb(MUTED)}Starting the LionByte suite on {rgb(SUB)}{host}{rgb(MUTED)}{'   ·   PREVIEW (nothing is started)' if DEMO else ''}{RST}"
    rows.append(f"  {rgb(LINE)}│{RST} {pad(sub, W - 6 - len('v' + VERSION))}{rgb(MUTED)}v{VERSION}{RST} {rgb(LINE)}│{RST}")
    rows.append(f"  {rgb(LINE)}╰{'─' * (W - 4)}╯{RST}")
    rows.append("")
    rows.append(f"   {rgb(MUTED)}{pad('SERVICE', 24)}{pad('ROLE', 24)}{pad('STATUS', 38)}{'TIME':>8}{RST}")
    rows.append(f"   {rgb(LINE)}{'─' * (W - 6)}{RST}")
    for i, s in enumerate(SERVICES):
        c = s["color"]
        st = s["state"]
        pulse = (math.sin(t * 6 + i) + 1) / 2
        if st == "starting":
            dot = rgb(mix("#33333d", c, 0.35 + 0.65 * pulse)) + "●"
        elif st in ("online", "skip"):
            dot = rgb(c) + "●"
        elif st == "warn":
            dot = rgb(AMBER) + "●"
        else:
            dot = rgb("#33333d") + "○"
        name = f"{dot}{RST}  {rgb(c if st != 'waiting' else MUTED)}{BOLD if st != 'waiting' else ''}{s['label']}{RST}"
        role = f"{rgb(SUB if st != 'waiting' else MUTED)}{s['role']}{RST}"
        el = (s["t1"] or now) - s["t0"] if s["t0"] else None
        if st == "waiting":
            status = f"{rgb(MUTED)}waiting{RST}"
        elif st == "starting":
            sp = SPIN[int(t * 12) % len(SPIN)]
            lim = TIMEOUT.get(s["key"], BOT_TIMEOUT)
            prog = min(1.0, (el or 0) / (_demo_ready[s["key"]] if DEMO else min(lim, 12)))
            mini = "".join((rgb(c) + "▰") if k < int(prog * 10) else (rgb("#2a2a33") + "▱") for k in range(10)) + RST
            label = s["note"] or ("waiting for port %d" % s["check"]["port"] if "port" in s["check"] else "starting")
            status = f"{rgb(c)}{sp}{RST} {rgb(INK)}{pad(label, 24)[:24]}{RST} {mini}"
        elif st == "online":
            extra = f"  {rgb(MUTED)}PID {s['pid']} · {s['mem']:.0f} MB{RST}" if s.get("pid") and s.get("mem") else ""
            if s["key"] == "nova":
                extra = f"  {rgb(MUTED)}localhost:5000{RST}"
            elif s["key"] == "lava":
                extra = f"  {rgb(MUTED)}port 2333{RST}"
            status = f"{rgb(GREEN)}{BOLD}✓ online{RST}{extra}"
        elif st == "skip":
            status = f"{rgb(GREEN)}✓ already running{RST}"
        else:
            status = f"{rgb(AMBER)}{BOLD}! {RST}{rgb(AMBER)}{s['note'][:34]}{RST}"
        tm = f"{rgb(MUTED)}{el:6.1f}s{RST}" if el is not None and st != "skip" else ""
        rows.append(f"   {pad(name, 24)}{pad(role, 24)}{pad(status, 38)}{tm:>8}")
        rows.append("")
    rows.append(f"   {rgb(LINE)}{'─' * (W - 6)}{RST}")
    done = sum(1 for s in SERVICES if s["state"] in ("online", "skip"))
    finished = sum(1 for s in SERVICES if s["state"] in ("online", "skip", "warn"))
    total_t = now - started_at
    rows.append("")
    rows.append(f"   {bar(finished / len(SERVICES), 64, t, done=finale is not None)}   {rgb(INK)}{BOLD}{done}{RST}{rgb(SUB)} / {len(SERVICES)} online{RST}   {rgb(MUTED)}{total_t:5.1f}s{RST}")
    rows.append("")
    if finale:
        rows.append("   " + finale)
    else:
        rows.append("")
    rows.append("")
    rows.append(f"   {rgb(MUTED)}ACTIVITY{RST}")
    for e in events[-7:]:
        rows.append(f"   {e}")
    for _ in range(7 - len(events[-7:])):
        rows.append("")
    return HOME + "\n".join(r + EOL for r in rows)


def ev(color, mark, text):
    return f"{rgb(MUTED)}{datetime.now().strftime('%H:%M:%S')}{RST}  {rgb(color)}{mark}{RST} {rgb(SUB)}{text}{RST}"


# ── main ───────────────────────────────────────────────────────────────────────────────────
def main():
    out = sys.stdout
    out.write(CLR + HIDE)
    started_at = time.time()
    events = []
    t = 0.0
    idx = 0                    # next service to start
    next_start = started_at + 0.6
    gate = None                # a service we must wait on (Lavalink) before starting the next one
    marker = os.path.join(DATA, ".launch_started")
    try:
        while True:
            now = time.time()
            t = now - started_at
            # start the next service when it's time
            if idx < len(SERVICES) and now >= next_start and (gate is None or gate["state"] in ("online", "warn")):
                s = SERVICES[idx]
                if not DEMO and already_running(s):
                    s.update(state="skip", t0=now, t1=now)
                    events.append(ev(GREEN, "•", f"{s['label']} is already running, so it wasn't started again"))
                else:
                    if not DEMO and not os.path.exists(marker):
                        try:
                            os.makedirs(DATA, exist_ok=True)
                            open(marker, "w").close()
                        except Exception:
                            pass
                    try:
                        launch(s)
                        s.update(state="starting", t0=now)
                        events.append(ev(s["color"], "▸", f"Starting {s['label']} ({s['role'].lower()}) in its own minimized window"))
                    except Exception as e:
                        s.update(state="warn", t0=now, t1=now, note="couldn't start it")
                        events.append(ev(RED, "✕", f"{s['label']}: couldn't start ({e})"))
                gate = s if s["key"] == "lava" else None
                idx += 1
                next_start = now + 1.6
            # check everything that's starting
            for s in SERVICES:
                was = s["state"]
                check(s, now)
                if was == "starting" and s["state"] == "online":
                    events.append(ev(GREEN, "✓", f"{s['label']} is online after {s['t1'] - s['t0']:.1f}s"))
                elif was == "starting" and s["state"] == "warn":
                    events.append(ev(AMBER, "!", f"{s['label']}: {s['note']}"))
            out.write(frame(t, started_at, events))
            out.flush()
            if idx >= len(SERVICES) and all(s["state"] in ("online", "skip", "warn") for s in SERVICES):
                break
            time.sleep(1 / 15)

        # finale + countdown to the Master Terminal
        ok = all(s["state"] in ("online", "skip") for s in SERVICES)
        total = time.time() - started_at
        end = time.time() + 3.6
        while time.time() < end:
            t = time.time() - started_at
            left = max(1, math.ceil(end - time.time() - 0.6))
            if ok:
                head = gradient_text("ALL SYSTEMS ONLINE", "#4ade80", "#d9f99d", t * 0.6)
                fin = f"{rgb(GREEN)}{BOLD}✔{RST}  {BOLD}{head}{RST}   {rgb(SUB)}everything came up in {total:.1f}s{RST}   {rgb(MUTED)}Opening Master Terminal in {left}…{RST}"
            else:
                n = sum(1 for s in SERVICES if s["state"] == "warn")
                fin = (f"{rgb(AMBER)}{BOLD}!{RST}  {rgb(AMBER)}{BOLD}{n} service{'s' if n != 1 else ''} still starting{RST}   "
                       f"{rgb(SUB)}they keep retrying on their own; check their windows if it stays that way{RST}   {rgb(MUTED)}Master Terminal in {left}…{RST}")
            out.write(frame(t, started_at, events, finale=fin))
            out.flush()
            time.sleep(1 / 15)
    finally:
        out.write(RST + SHOW + "\n")
        out.flush()
    if not DEMO:
        try:
            subprocess.Popen('start "" /d "{}" pythonw master_terminal.py'.format(BASE), shell=True, cwd=BASE)
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.stdout.write(RST + SHOW + "\n")
        sys.exit(0)
