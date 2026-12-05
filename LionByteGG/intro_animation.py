#!/usr/bin/env python3
"""LionByteGG startup intro (runs before the service launcher).

1. "Starting LionServices..." typed out (unchanged).
2. The LIONBYTEGG logo decodes in: every letter scrambles through glyphs, then snaps into
   place left to right with a white flash.
3. A beam of light sweeps across the gold, an underline draws out from the centre and the
   tagline types in.
4. A short hold, then everything fades out and the launcher takes over.

    python intro_animation.py            normal use (called by "Start LionServices.bat")
"""
import sys, time, random, os, math

# ── Windows: ANSI + UTF-8 ────────────────────────────────────────────────────
os.system('')
if sys.platform == 'win32':
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        ctypes.windll.kernel32.SetConsoleCP(65001)
    except Exception:
        pass
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

RST = "\033[0m"
W = "\033[97m"
HID, SHW = "\033[?25l", "\033[?25h"
CLS = "\033[2J\033[H"


def rgb(c):
    c = c.lstrip("#")
    return f"\033[38;2;{int(c[0:2], 16)};{int(c[2:4], 16)};{int(c[4:6], 16)}m"


def mix(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    t = max(0.0, min(1.0, t))
    return "#" + "".join(f"{round(int(a[i:i+2], 16) + (int(b[i:i+2], 16) - int(a[i:i+2], 16)) * t):02x}" for i in (0, 2, 4))


def at(row, col):
    return f"\033[{row};{col}H"


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


# ── The logo, in a 3D "shadow" block style ───────────────────────────────────
FONT = {
    "L": ["██╗     ", "██║     ", "██║     ", "██║     ", "███████╗", "╚══════╝"],
    "I": ["██╗", "██║", "██║", "██║", "██║", "╚═╝"],
    "O": [" ██████╗ ", "██╔═══██╗", "██║   ██║", "██║   ██║", "╚██████╔╝", " ╚═════╝ "],
    "N": ["███╗   ██╗", "████╗  ██║", "██╔██╗ ██║", "██║╚██╗██║", "██║ ╚████║", "╚═╝  ╚═══╝"],
    "B": ["██████╗ ", "██╔══██╗", "██████╔╝", "██╔══██╗", "██████╔╝", "╚═════╝ "],
    "Y": ["██╗   ██╗", "╚██╗ ██╔╝", " ╚████╔╝ ", "  ╚██╔╝  ", "   ██║   ", "   ╚═╝   "],
    "T": ["████████╗", "╚══██╔══╝", "   ██║   ", "   ██║   ", "   ██║   ", "   ╚═╝   "],
    "E": ["███████╗", "██╔════╝", "█████╗  ", "██╔══╝  ", "███████╗", "╚══════╝"],
    "G": [" ██████╗ ", "██╔════╝ ", "██║  ███╗", "██║   ██║", "╚██████╔╝", " ╚═════╝ "],
}
WORD = "LIONBYTEGG"
ART = ["" for _ in range(6)]
for i, ch in enumerate(WORD):
    for r in range(6):
        ART[r] += FONT[ch][r] + (" " if i < len(WORD) - 1 else "")
LW, LH = len(ART[0]), len(ART)

TERM_W, TERM_H = 110, 48
LEFT = (TERM_W - LW) // 2 + 1           # 1-based column where the logo starts
TOP = 17                                 # 1-based row of the logo's first line
TAG = "P N W   E S P O R T S   ·   S E R V I C E   S U I T E"
VER = "v26.12.9"

# colours
G_DEEP, G_MID, G_HI = "#b8862f", "#e8c26a", "#fbe3a1"
SHADOW = "#6e5527"
SCRAMBLE = "▓▒░#%&*+=<>/\\"

_rng = random.Random(7)
CELLS = []                               # (row, col, char, lock_time)
for r in range(LH):
    for c in range(LW):
        ch = ART[r][c]
        if ch != " ":
            lock = 0.15 + (c / LW) * 1.15 + _rng.uniform(0, 0.2) + r * 0.015
            CELLS.append((r, c, ch, lock))
_scr = {(r, c): [_rng.choice(SCRAMBLE) for _ in range(8)] for r, c, _, _ in CELLS}

T_DECODE = 1.55                          # every cell has locked by here
T_SWEEP = (1.55, 2.45)
T_LINE = (2.15, 2.75)
T_TAG = (2.55, 3.55)
T_END = 4.75
T_FADE = (4.35, 4.75)


def base_color(r, c, ch):
    """The settled colour of one cell: a gold gradient across, lighter at the top; shadow strokes darker."""
    if ch != "█":
        return SHADOW
    across = 0.5 + 0.5 * math.sin(c / LW * math.pi * 1.6 - 0.6)
    col = mix(G_DEEP, G_MID, across)
    return mix(col, G_HI, max(0.0, 0.45 - r * 0.11))


def compose(t):
    """The intro at time t (seconds after the typewriter): a list of (row, col, text) writes."""
    fade = 1.0 - ease((t - T_FADE[0]) / (T_FADE[1] - T_FADE[0])) if t > T_FADE[0] else 1.0
    beam = None
    if T_SWEEP[0] <= t <= T_SWEEP[1]:
        beam = -12 + (LW + 24) * ease((t - T_SWEEP[0]) / (T_SWEEP[1] - T_SWEEP[0]))
    rows = []
    grid = [[" "] * LW for _ in range(LH)]
    for r, c, ch, lock in CELLS:
        if t < lock - 0.42:
            continue
        if t < lock:                                             # scrambling
            k = int((t * 30 + r * 3 + c) % 8)
            g = _scr[(r, c)][k]
            p = 1 - (lock - t) / 0.42
            grid[r][c] = rgb(mix("#2a2418", "#8a6a2e", p)) + g
            continue
        col = base_color(r, c, ch)
        since = t - lock
        if since < 0.16:                                          # the snap: a quick white flash
            col = mix("#ffffff", col, since / 0.16)
        if beam is not None:                                      # the light sweep
            d = abs(c - beam + r * 1.6)
            if d < 7:
                col = mix(col, "#fffaf0", (1 - d / 7) * (0.85 if ch == "█" else 0.4))
        if fade < 1:
            col = mix("#000000", col, fade)
        grid[r][c] = rgb(col) + ch
    for r in range(LH):
        rows.append((TOP + r, LEFT, "".join(grid[r]) + RST))
    # underline, drawn out from the centre
    if t >= T_LINE[0]:
        p = ease((t - T_LINE[0]) / (T_LINE[1] - T_LINE[0]))
        half = int((LW // 2) * p)
        mid = LW // 2
        line = []
        for c in range(LW):
            if mid - half <= c <= mid + half:
                edge = 1 - abs(c - mid) / max(1, LW / 2)
                col = mix("#3a2f1a", G_MID, edge)
                if fade < 1:
                    col = mix("#000000", col, fade)
                line.append(rgb(col) + "━")
            else:
                line.append(" ")
        rows.append((TOP + LH + 1, LEFT, "".join(line) + RST))
    # tagline + version, typed in
    if t >= T_TAG[0]:
        n = int(len(TAG) * min(1.0, (t - T_TAG[0]) / (T_TAG[1] - T_TAG[0])))
        tcol = mix("#000000", "#a1a1aa", fade)
        cursor = rgb(mix("#000000", G_MID, fade)) + "▍" if n < len(TAG) and int(t * 6) % 2 == 0 else " "
        rows.append((TOP + LH + 3, (TERM_W - len(TAG)) // 2 + 1, rgb(tcol) + TAG[:n] + cursor + " " * (len(TAG) - n) + RST))
        if t >= T_TAG[1]:
            vcol = mix("#000000", "#5b5b66", fade * ease((t - T_TAG[1]) / 0.4))
            rows.append((TOP + LH + 5, (TERM_W - len(VER)) // 2 + 1, rgb(vcol) + VER + RST))
    return rows


def _typewrite(msg, color=W, delay=0.05):
    for ch in msg:
        sys.stdout.write(color + ch + RST)
        sys.stdout.flush()
        time.sleep(delay)
    print()


def main():
    out = sys.stdout
    try:
        out.write(HID + CLS)
        out.flush()
        # ── 1. "Starting LionServices..." (unchanged) ──
        print("\n" * (34 // 2 - 1), end="")
        _typewrite("         Starting LionServices...", W, 0.055)
        time.sleep(2.0)
        out.write(CLS)
        out.flush()
        # ── 2-4. decode, sweep, tagline, fade ──
        start = time.time()
        while True:
            t = time.time() - start
            buf = "".join(at(r, c) + s for r, c, s in compose(min(t, T_END)))
            out.write(buf)
            out.flush()
            if t >= T_END:
                break
            time.sleep(1 / 40)
        time.sleep(0.15)
        out.write(CLS)
        out.flush()
    finally:
        out.write(RST + SHW)
        out.flush()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.stdout.write(RST + SHW)
        sys.exit(0)
