"""
LionByte Master Terminal (PyQt6): the full-screen status board on the server.
Ctrl+Alt+Q or the Exit button to close. Closing it never stops any service.
"""
import os, sys, json, time, math, socket, subprocess, platform
from collections import deque
from datetime import datetime

# ---------------------------------------------------------------------------
# Bootstrap dependencies
# ---------------------------------------------------------------------------
def _bootstrap():
    for pkg in ("PyQt6", "psutil"):
        try:
            __import__(pkg)
        except ImportError:
            subprocess.check_call(
                [sys.executable.replace("pythonw", "python"), "-m", "pip",
                 "install", pkg, "-q"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
_bootstrap()

from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QFrame, QHBoxLayout, QVBoxLayout,
    QGridLayout, QDialog, QSizePolicy, QScrollArea, QGraphicsOpacityEffect,
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, QObject, QRectF, QPointF, QPropertyAnimation, QEasingCurve,
)
from PyQt6.QtGui import (
    QPainter, QColor, QShortcut, QKeySequence, QIcon, QPen, QBrush, QLinearGradient,
    QRadialGradient, QPainterPath, QFont, QFontMetrics, QPixmap,
)
import psutil

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR       = os.path.dirname(os.path.abspath(__file__))
DATA_DIR       = os.path.join(BASE_DIR, "data")
ACTIVITY_PATH  = os.path.join(DATA_DIR, "activity_log.json")
WORKSPACE_ROOT = os.path.dirname(BASE_DIR)
VERSION        = "27.3.1"

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
C = {
    "bg":      "#08080c",
    "panel":   "#101016",
    "panel2":  "#15151d",
    "border":  "#20202a",
    "border2": "#2a2a36",
    "muted":   "#5f5f6b",
    "dim":     "#8b8b97",
    "text":    "#ececf1",
    "gold":    "#e8c26a",
    "green":   "#4ade80",
    "red":     "#f87171",
    "orange":  "#fb923c",
    "amber":   "#fbbf24",
    "cyan":    "#22d3ee",
    "purple":  "#a78bfa",
    "blue":    "#60a5fa",
    "slate":   "#94a3b8",
}
UI   = "Segoe UI"
MONO = "Cascadia Mono" if sys.platform == "win32" else "Consolas"

# ---------------------------------------------------------------------------
# Service definitions (same folders/scripts as before: the worker below finds them)
# ---------------------------------------------------------------------------
SERVICES = {
    "LionByteGG":    {"letter":"L","sub":"Main Discord bot",  "color":C["gold"],
                      "script":"main.py","dir":BASE_DIR,"runtime":"python"},
    "LionShiftGG":   {"letter":"S","sub":"Shift management",  "color":C["purple"],
                      "script":"main.py",
                      "dir":os.path.join(WORKSPACE_ROOT,"LionShiftGG"),"runtime":"python"},
    "BoilerCraftGG": {"letter":"B","sub":"Minecraft community","color":C["red"],
                      "script":"bot.py",
                      "dir":os.path.join(WORKSPACE_ROOT,"BoilerCraftGG"),"runtime":"python"},
    "LionBeatsGG":   {"letter":"M","sub":"Music bot",         "color":C["cyan"],
                      "script":os.path.join("src","index.js"),
                      "dir":os.path.join(WORKSPACE_ROOT,"LionBeatsGG","bot"),"runtime":"node"},
    "Lavalink":      {"letter":"A","sub":"Audio server",      "color":C["slate"],
                      "script":"Lavalink.jar",
                      "dir":os.path.join(WORKSPACE_ROOT,"LionBeatsGG","lavalink"),"runtime":"java"},
    "Nova":          {"letter":"N","sub":"Web dashboard",     "color":C["blue"],
                      "script":"run.py",
                      "dir":os.path.join(BASE_DIR,"web"),"runtime":"python"},
}
ORDER = ["LionByteGG","LionShiftGG","BoilerCraftGG","LionBeatsGG","Lavalink","Nova"]

GLOBAL_QSS = f"""
* {{ font-family: '{UI}', Arial, sans-serif; }}
QWidget {{ background: transparent; color: {C["text"]}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px; border: none; }}
QScrollBar::handle:vertical {{ background: {C["border2"]}; border-radius: 3px; min-height: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
"""


def rgba(hex_, alpha):
    """CSS-style see-through colour for Qt style sheets (Qt reads #RRGGBBAA wrongly)."""
    c = QColor(hex_)
    return f"rgba({c.red()},{c.green()},{c.blue()},{alpha})"


def qc(hex_, alpha=255):
    c = QColor(hex_)
    c.setAlpha(alpha)
    return c


def font(size, weight=QFont.Weight.Normal, family=UI):
    f = QFont(family)
    f.setPixelSize(size)
    f.setWeight(weight)
    return f


def label(text, size=13, color=None, weight=QFont.Weight.Normal, family=UI):
    l = QLabel(text)
    l.setFont(font(size, weight, family))
    l.setStyleSheet(f"color:{color or C['text']};background:transparent;")
    return l


# ===========================================================================
# Animation clock: one 30 fps timer drives every moving part
# ===========================================================================
class Anim(QObject):
    tick = pyqtSignal(float)

    def __init__(self):
        super().__init__()
        self.t0 = time.time()
        self._timer = QTimer(self)
        self._timer.timeout.connect(lambda: self.tick.emit(time.time() - self.t0))
        self._timer.start(33)

    def stop(self):
        self._timer.stop()


ANIM = None


# ===========================================================================
# Painted building blocks
# ===========================================================================
class Card(QFrame):
    """Rounded panel with a hairline border and an optional coloured top edge."""
    def __init__(self, accent=None, radius=14, parent=None):
        super().__init__(parent)
        self._accent = accent
        self._radius = radius
        self._dim = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def set_dim(self, dim):
        if dim != self._dim:
            self._dim = dim
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, self._radius, self._radius)
        g = QLinearGradient(0, 0, 0, r.height())
        g.setColorAt(0, qc(C["panel2"]))
        g.setColorAt(1, qc(C["panel"]))
        p.fillPath(path, QBrush(g))
        if self._accent and not self._dim:
            glow = QLinearGradient(0, 0, 0, 70)
            glow.setColorAt(0, qc(self._accent, 34))
            glow.setColorAt(1, qc(self._accent, 0))
            p.save()
            p.setClipPath(path)
            p.fillRect(QRectF(0, 0, r.width(), 70), QBrush(glow))
            p.fillRect(QRectF(self._radius, 0, r.width() - 2 * self._radius, 2), qc(self._accent, 200))
            p.restore()
        p.setPen(QPen(qc(C["border"]), 1))
        p.drawPath(path)
        p.end()


class PulseDot(QWidget):
    """Status light. Online lights breathe; offline ones sit still."""
    def __init__(self, size=10, parent=None):
        super().__init__(parent)
        self._color = qc(C["red"])
        self._live = False
        self._t = 0.0
        self.setFixedSize(size * 3, size * 3)
        self._s = size
        if ANIM:
            ANIM.tick.connect(self._on_tick)

    def set_state(self, color, live):
        self._color = qc(color)
        self._live = live
        self.update()

    def _on_tick(self, t):
        if self._live and self.isVisible():
            self._t = t
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        if self._live:
            ph = (self._t % 2.0) / 2.0
            ring = QColor(self._color)
            ring.setAlpha(int(120 * (1 - ph)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ring)
            rr = self._s / 2 + ph * self._s
            p.drawEllipse(c, rr, rr)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(c, self._s / 2, self._s / 2)
        p.end()


class Spark(QWidget):
    """Small area chart of the last N samples."""
    def __init__(self, color, n=60, height=34, parent=None, fixed_max=None):
        super().__init__(parent)
        self._c = qc(color)
        self._data = deque([0.0] * n, maxlen=n)
        self._max = fixed_max
        self._dim = False
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def push(self, v):
        v = float(v or 0)
        if v > 0 and not any(self._data):
            self._data.extend([v] * self._data.maxlen)     # first reading: start the line there
        self._data.append(v)
        self.update()

    def set_color(self, color):
        self._c = qc(color)
        self.update()

    def set_dim(self, d):
        self._dim = d
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        data = list(self._data)
        top = self._max or max(max(data) * 1.15, 1e-6)
        step = w / max(1, len(data) - 1)
        pts = [QPointF(i * step, h - 2 - (min(v, top) / top) * (h - 6)) for i, v in enumerate(data)]
        col = qc(C["muted"]) if self._dim else self._c
        area = QPainterPath(QPointF(0, h))
        for pt in pts:
            area.lineTo(pt)
        area.lineTo(QPointF(w, h))
        area.closeSubpath()
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, qc(col.name(), 70))
        g.setColorAt(1, qc(col.name(), 0))
        p.fillPath(area, QBrush(g))
        line = QPainterPath(pts[0])
        for pt in pts[1:]:
            line.lineTo(pt)
        p.setPen(QPen(col, 1.6))
        p.drawPath(line)
        if not self._dim:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawEllipse(pts[-1], 2.6, 2.6)
        p.end()


class RingGauge(QWidget):
    """Animated ring: eases toward the new value."""
    def __init__(self, title, color, parent=None):
        super().__init__(parent)
        self._title = title
        self._color = qc(color)
        self._target = 0.0
        self._val = 0.0
        self._detail = ""
        self.setMinimumSize(118, 150)
        if ANIM:
            ANIM.tick.connect(self._on_tick)

    def set(self, pct, detail, color=None):
        self._target = max(0.0, min(100.0, pct))
        self._detail = detail
        if color:
            self._color = qc(color)
        self.update()

    def _on_tick(self, _t):
        if abs(self._target - self._val) > 0.05:
            self._val += (self._target - self._val) * 0.14
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        d = min(w - 16, 104)
        r = QRectF((w - d) / 2, 6, d, d)
        p.setPen(QPen(qc(C["border2"]), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(r, 225 * 16, -270 * 16)
        span = -270 * 16 * (self._val / 100.0)
        grad = QPen(self._color, 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(grad)
        if self._val > 0.3:
            p.drawArc(r, 225 * 16, int(span))
        p.setPen(qc(C["text"]))
        p.setFont(font(24, QFont.Weight.DemiBold))
        p.drawText(r.adjusted(0, -6, 0, -6), Qt.AlignmentFlag.AlignCenter, f"{self._val:.0f}%")
        p.setFont(font(11, QFont.Weight.Medium))
        p.setPen(qc(C["dim"]))
        p.drawText(QRectF(0, r.bottom() - 26, w, 18), Qt.AlignmentFlag.AlignHCenter, self._title.upper())
        p.setFont(font(12))
        p.setPen(qc(C["muted"]))
        p.drawText(QRectF(0, r.bottom() + 8, w, 20), Qt.AlignmentFlag.AlignHCenter, self._detail)
        p.end()


class SweepLine(QWidget):
    """2 px accent under the top bar with a slow travelling highlight."""
    def __init__(self, color, parent=None):
        super().__init__(parent)
        self._c = qc(color)
        self._t = 0.0
        self.setFixedHeight(2)
        if ANIM:
            ANIM.tick.connect(self._on_tick)

    def set_color(self, color):
        self._c = qc(color)

    def _on_tick(self, t):
        self._t = t
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        w = self.width()
        x = ((self._t * 0.12) % 1.4 - 0.2) * w
        g = QLinearGradient(x - w * 0.25, 0, x + w * 0.25, 0)
        g.setColorAt(0, qc(self._c.name(), 40))
        g.setColorAt(0.5, qc(self._c.name(), 255))
        g.setColorAt(1, qc(self._c.name(), 40))
        p.fillRect(self.rect(), QBrush(g))
        p.end()


class Backdrop(QWidget):
    """Dims the board while a confirm dialog is open."""
    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 150))
        p.end()


# ===========================================================================
# Service card
# ===========================================================================
class ServiceRow(Card):
    """One service. (Kept the old class name: the worker reads row._pid.)"""
    def __init__(self, name: str, defn: dict, parent=None):
        super().__init__(accent=defn["color"], parent=parent)
        self.name = name
        self.defn = defn
        self._state = None
        self._pid = None
        color = defn["color"]
        self.setMinimumHeight(168)

        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 14)
        v.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(12)
        self._badge = QLabel(defn["letter"])
        self._badge.setFixedSize(44, 44)
        self._badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._badge.setFont(font(19, QFont.Weight.Bold))
        self._badge.setStyleSheet(f"background:{rgba(color, 38)};color:{color};border:1px solid {rgba(color, 85)};border-radius:12px;")
        top.addWidget(self._badge)
        names = QVBoxLayout()
        names.setSpacing(1)
        self._name_lbl = label(name, 16, C["text"], QFont.Weight.DemiBold)
        self._sub_lbl = label(defn["sub"], 12, C["dim"])
        names.addWidget(self._name_lbl)
        names.addWidget(self._sub_lbl)
        top.addLayout(names)
        top.addStretch()
        pill = QFrame()
        pill.setObjectName("pill")
        self._pill = pill
        pl = QHBoxLayout(pill)
        pl.setContentsMargins(4, 2, 12, 2)
        pl.setSpacing(0)
        self._dot = PulseDot(8)
        self._status = label("Offline", 12, C["red"], QFont.Weight.DemiBold)
        pl.addWidget(self._dot)
        pl.addWidget(self._status)
        top.addWidget(pill, 0, Qt.AlignmentFlag.AlignTop)
        v.addLayout(top)

        stats = QHBoxLayout()
        stats.setSpacing(22)
        self._mem_lbl = self._stat(stats, "MEMORY")
        self._cpu_lbl = self._stat(stats, "CPU")
        self._pid_lbl = self._stat(stats, "PID")
        stats.addStretch()
        v.addLayout(stats)

        self._spark = Spark(color, n=60, height=36)
        v.addWidget(self._spark)
        self._paint_state(False)

    def _stat(self, layout, title):
        box = QVBoxLayout()
        box.setSpacing(0)
        box.addWidget(label(title, 10, C["muted"], QFont.Weight.DemiBold))
        val = label("—", 15, C["text"], QFont.Weight.DemiBold, MONO)
        box.addWidget(val)
        layout.addLayout(box)
        return val

    def _paint_state(self, online):
        col = C["green"] if online else C["red"]
        self._dot.set_state(col, online)
        self._status.setText("Online" if online else "Offline")
        self._status.setStyleSheet(f"color:{col};background:transparent;")
        self._pill.setStyleSheet(f"QFrame#pill{{background:{rgba(col, 26)};border:1px solid {rgba(col, 64)};border-radius:13px;}}")
        self.set_dim(not online)
        self._spark.set_dim(not online)
        self._name_lbl.setStyleSheet(f"color:{C['text'] if online else C['dim']};background:transparent;")

    def refresh(self, running: bool, memory: float = 0.0, pid=None, cpu: float = 0.0):
        if running != self._state:
            self._state = running
            self._paint_state(running)
        if running:
            self._pid_lbl.setText(str(pid or "—"))
            self._mem_lbl.setText(f"{memory:.0f} MB")
            self._cpu_lbl.setText(f"{cpu:.0f}%")
            self._spark.push(memory)
        else:
            for l in (self._pid_lbl, self._mem_lbl, self._cpu_lbl):
                l.setText("—")
            self._spark.push(0)


# ===========================================================================
# Background worker (unchanged logic: finds each service's process)
# ===========================================================================
class Worker(QObject):
    bots_signal     = pyqtSignal(dict)
    activity_signal = pyqtSignal(list)

    def __init__(self, app):
        super().__init__()
        self.app        = app
        self._running   = True
        self._act_mtime = 0.0
        self._proc_cpu  = {}   # pid -> psutil.Process for cpu_percent

    def stop(self): self._running = False

    def run(self):
        while self._running:
            try:
                self.bots_signal.emit(self._scan())
            except Exception:
                pass
            try:
                self._load_activity()
            except Exception:
                pass
            time.sleep(2.0)

    def _scan(self) -> dict:
        result = {n: {"running": False, "pid": None, "memory": 0.0, "cpu": 0.0}
                  for n in SERVICES}

        # Stored-PID fast path
        for name, row in self.app.rows.items():
            if row._pid is None:
                continue
            try:
                p = psutil.Process(row._pid)
                if p.is_running() and p.status() not in (
                        psutil.STATUS_ZOMBIE, psutil.STATUS_DEAD):
                    mem = p.memory_info().rss / (1024**2)
                    if row._pid not in self._proc_cpu:
                        self._proc_cpu[row._pid] = p
                        p.cpu_percent(interval=None)
                        cpu = 0.0
                    else:
                        cpu = self._proc_cpu[row._pid].cpu_percent(interval=None)
                    result[name] = {"running": True, "pid": row._pid,
                                    "memory": mem, "cpu": cpu}
                    continue
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            row._pid = None
            self._proc_cpu.pop(row._pid, None)

        # CWD scan
        cwd_map = {
            os.path.normcase(os.path.normpath(d["dir"])): n
            for n, d in SERVICES.items()
        }
        try:
            for proc in psutil.process_iter(["pid","name","cmdline","memory_info"]):
                try:
                    info  = proc.info
                    pid   = info["pid"]
                    if pid == os.getpid():
                        continue
                    cl    = " ".join(info["cmdline"] or []).lower()
                    if "master_terminal" in cl:
                        continue
                    pname = (info["name"] or "").lower()
                    mem   = (info["memory_info"].rss/(1024**2)) if info["memory_info"] else 0.0
                    try:
                        cwd = os.path.normcase(os.path.normpath(proc.cwd()))
                    except Exception:
                        cwd = ""
                    matched = cwd_map.get(cwd)
                    is_py   = "python" in pname
                    is_node = "node"   in pname
                    is_java = "java"   in pname
                    if is_py and matched and matched not in ("LionBeatsGG","Lavalink"):
                        if not result[matched]["running"]:
                            if pid not in self._proc_cpu:
                                self._proc_cpu[pid] = proc
                                proc.cpu_percent(interval=None)
                                cpu = 0.0
                            else:
                                cpu = self._proc_cpu[pid].cpu_percent(interval=None)
                            result[matched] = {"running":True,"pid":pid,"memory":mem,"cpu":cpu}
                    elif is_node and (matched == "LionBeatsGG" or "index.js" in cl):
                        if not result["LionBeatsGG"]["running"]:
                            result["LionBeatsGG"] = {"running":True,"pid":pid,"memory":mem,"cpu":0.0}
                    elif is_java and (matched == "Lavalink" or "lavalink" in cl):
                        if not result["Lavalink"]["running"]:
                            result["Lavalink"] = {"running":True,"pid":pid,"memory":mem,"cpu":0.0}
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        except Exception:
            pass

        # Clean dead pids from cpu tracker
        live = {v["pid"] for v in result.values() if v["pid"]}
        for dead in list(self._proc_cpu):
            if dead not in live:
                del self._proc_cpu[dead]

        return result

    def _load_activity(self):
        try:
            if not os.path.exists(ACTIVITY_PATH):
                return
            mt = os.path.getmtime(ACTIVITY_PATH)
            if mt == self._act_mtime:
                return
            self._act_mtime = mt
            with open(ACTIVITY_PATH, encoding="utf-8") as f:
                self.activity_signal.emit(json.load(f)[:25])
        except Exception:
            pass


# ===========================================================================
# Confirm dialog
# ===========================================================================
class ConfirmDialog(QDialog):
    def __init__(self, parent, title: str, body: str, ok_text: str, ok_color: str, icon: str = "!"):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(520, 260)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        box = Card(accent=ok_color, radius=16)
        outer.addWidget(box)
        bl = QVBoxLayout(box)
        bl.setContentsMargins(30, 26, 30, 24)
        bl.setSpacing(0)

        head = QHBoxLayout()
        head.setSpacing(14)
        ic = QLabel(icon)
        ic.setFixedSize(42, 42)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setFont(font(20, QFont.Weight.Bold))
        ic.setStyleSheet(f"background:{rgba(ok_color, 34)};color:{ok_color};border:1px solid {rgba(ok_color, 85)};border-radius:12px;")
        head.addWidget(ic)
        ttl = label(title, 18, C["text"], QFont.Weight.DemiBold)
        head.addWidget(ttl)
        head.addStretch()
        bl.addLayout(head)
        bl.addSpacing(14)

        bd = label(body.replace("\n", " "), 13, C["dim"])
        bd.setWordWrap(True)
        bl.addWidget(bd)
        bl.addStretch()

        btns = QHBoxLayout()
        btns.setSpacing(10)
        btns.addStretch()
        cancel = QPushButton("Cancel")
        cancel.setFixedSize(120, 38)
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.setFont(font(13, QFont.Weight.DemiBold))
        cancel.setStyleSheet(
            f"QPushButton{{background:{C['panel2']};color:{C['text']};border:1px solid {C['border2']};border-radius:9px;}}"
            f"QPushButton:hover{{background:{C['border2']};}}")
        cancel.clicked.connect(self.reject)
        ok = QPushButton(ok_text)
        ok.setFixedSize(150, 38)
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.setFont(font(13, QFont.Weight.DemiBold))
        ok.setStyleSheet(
            f"QPushButton{{background:{ok_color};color:#0b0b10;border:none;border-radius:9px;}}"
            f"QPushButton:hover{{background:{QColor(ok_color).lighter(112).name()};}}")
        ok.clicked.connect(self.accept)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        bl.addLayout(btns)

        QShortcut(QKeySequence("Escape"), self).activated.connect(self.reject)
        scr = QApplication.primaryScreen().geometry()
        self.move(scr.x() + (scr.width() - self.width()) // 2, scr.y() + (scr.height() - self.height()) // 2)


# ===========================================================================
# Main window
# ===========================================================================
ACT_COLORS = [("incident", C["red"]), ("wellness", C["cyan"]), ("ban", C["red"]), ("suspend", C["red"]),
              ("login", C["blue"]), ("kiosk", C["purple"]), ("arena", C["purple"]), ("booking", C["green"]),
              ("settings", C["amber"]), ("email", C["gold"]), ("restart", C["orange"]), ("error", C["red"])]


def act_color(action):
    a = (action or "").lower()
    for k, c in ACT_COLORS:
        if k in a:
            return c
    return C["slate"]


class MasterTerminal(QWidget):
    log_sig = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("LionByte Master Terminal")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        scr = QApplication.primaryScreen().geometry()
        self.setGeometry(scr)
        self.setStyleSheet(GLOBAL_QSS)
        self.setAutoFillBackground(False)

        ico = os.path.join(DATA_DIR, "lion_icon.ico")
        if os.path.isfile(ico):
            self.setWindowIcon(QIcon(ico))

        self.start_time  = datetime.now()
        self._bots       = {n: {"running": False, "pid": None, "memory": 0.0, "cpu": 0.0} for n in SERVICES}
        self._act_lines  = []
        self._sys_msgs   = []
        self._last_net   = psutil.net_io_counters()
        self._last_net_t = time.time()
        self.rows: dict[str, ServiceRow] = {}
        self._total_ram  = psutil.virtual_memory().total / (1024**2)
        self._fades      = []
        psutil.cpu_percent(interval=None)

        self._build()
        self.log_sig.connect(self._append_sys)
        QShortcut(QKeySequence("Ctrl+Alt+Q"), self).activated.connect(self._exit_prompt)

        self._worker = Worker(self)
        self._thread = QThread()
        self._worker.moveToThread(self._thread)
        self._worker.bots_signal.connect(self._on_bots)
        self._worker.activity_signal.connect(self._on_activity)
        self._thread.started.connect(self._worker.run)
        self._thread.start()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()
        QTimer.singleShot(60, self._intro)

    # -- background ----------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), qc(C["bg"]))
        g = QRadialGradient(QPointF(self.width() * 0.18, -80), self.width() * 0.55)
        g.setColorAt(0, qc(C["gold"], 22))
        g.setColorAt(1, qc(C["gold"], 0))
        p.fillRect(self.rect(), QBrush(g))
        g2 = QRadialGradient(QPointF(self.width() * 0.95, self.height() + 60), self.width() * 0.5)
        g2.setColorAt(0, qc(C["blue"], 16))
        g2.setColorAt(1, qc(C["blue"], 0))
        p.fillRect(self.rect(), QBrush(g2))
        p.end()

    # -- helpers -------------------------------------------------------------
    def _btn(self, text, color, w=None, h=36, primary=False):
        b = QPushButton(text)
        if w:
            b.setFixedSize(w, h)
        else:
            b.setFixedHeight(h)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFont(font(13, QFont.Weight.DemiBold))
        b.setStyleSheet(
            f"QPushButton{{background:{rgba(color, 30)};color:{color};border:1px solid {rgba(color, 85)};border-radius:9px;padding:0 14px;}}"
            f"QPushButton:hover{{background:{rgba(color, 52)};border-color:{rgba(color, 140)};}}"
            f"QPushButton:pressed{{background:{rgba(color, 70)};}}")
        return b

    def _section(self, title, right=None):
        h = QHBoxLayout()
        h.setContentsMargins(2, 0, 2, 0)
        h.addWidget(label(title, 13, C["dim"], QFont.Weight.DemiBold))
        h.addStretch()
        if right is not None:
            h.addWidget(right)
        return h

    # -- layout --------------------------------------------------------------
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top bar
        topbar = QWidget()
        topbar.setFixedHeight(76)
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(28, 0, 24, 0)
        tb.setSpacing(14)
        mark = QLabel("L")
        mark.setFixedSize(42, 42)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFont(font(21, QFont.Weight.Black))
        mark.setStyleSheet(f"background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #f6dc9a,stop:1 {C['gold']});"
                           f"color:#1a1405;border-radius:12px;")
        tb.addWidget(mark)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label("LionByte", 20, C["text"], QFont.Weight.DemiBold))
        names.addWidget(label(f"Master Terminal  ·  {platform.node() or 'Server'}", 12, C["dim"]))
        tb.addLayout(names)
        tb.addStretch()

        self._hero = QFrame()
        self._hero.setObjectName("hero")
        hl = QHBoxLayout(self._hero)
        hl.setContentsMargins(8, 4, 18, 4)
        hl.setSpacing(2)
        self._hero_dot = PulseDot(9)
        self._hero_lbl = label("Checking services…", 14, C["dim"], QFont.Weight.DemiBold)
        hl.addWidget(self._hero_dot)
        hl.addWidget(self._hero_lbl)
        tb.addWidget(self._hero)
        tb.addStretch()

        self._uptime_lbl = label("Up 0m", 13, C["dim"], QFont.Weight.Medium, MONO)
        up_box = QFrame()
        up_box.setObjectName("upbox")
        up_box.setStyleSheet(f"QFrame#upbox{{background:{C['panel']};border:1px solid {C['border']};border-radius:10px;}}")
        ul = QHBoxLayout(up_box)
        ul.setContentsMargins(12, 6, 12, 6)
        ul.addWidget(self._uptime_lbl)
        tb.addWidget(up_box)
        tb.addSpacing(8)
        clock = QVBoxLayout()
        clock.setSpacing(0)
        self._clock_lbl = label("", 22, C["text"], QFont.Weight.DemiBold)
        self._clock_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._date_lbl = label("", 12, C["dim"])
        self._date_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        clock.addWidget(self._clock_lbl)
        clock.addWidget(self._date_lbl)
        tb.addLayout(clock)
        tb.addSpacing(10)
        exit_btn = self._btn("Exit", C["slate"], w=84, h=36)
        exit_btn.clicked.connect(self._exit_prompt)
        tb.addWidget(exit_btn)
        root.addWidget(topbar)
        self._sweep = SweepLine(C["gold"])
        root.addWidget(self._sweep)

        # Body
        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(24, 20, 24, 14)
        bl.setSpacing(20)
        root.addWidget(body, stretch=1)

        # Left: services + activity
        left = QVBoxLayout()
        left.setSpacing(12)
        self._svc_sum = label("", 13, C["dim"], QFont.Weight.Medium)
        left.addLayout(self._section("Services", self._svc_sum))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        for i, name in enumerate(ORDER):
            row = ServiceRow(name, SERVICES[name])
            self.rows[name] = row
            grid.addWidget(row, i // 3, i % 3)
            self._fades.append(row)
        left.addLayout(grid)
        left.addSpacing(6)

        self._act_count = label("", 12, C["muted"])
        left.addLayout(self._section("Activity", self._act_count))
        act_card = Card()
        acl = QVBoxLayout(act_card)
        acl.setContentsMargins(6, 6, 6, 6)
        self._act_scroll = QScrollArea()
        self._act_scroll.setWidgetResizable(True)
        self._act_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._act_box = QWidget()
        self._act_v = QVBoxLayout(self._act_box)
        self._act_v.setContentsMargins(8, 4, 8, 4)
        self._act_v.setSpacing(0)
        self._act_v.addStretch()
        self._act_scroll.setWidget(self._act_box)
        acl.addWidget(self._act_scroll)
        left.addWidget(act_card, stretch=1)
        self._fades.append(act_card)
        bl.addLayout(left, stretch=1)

        # Right: system
        right = QVBoxLayout()
        right.setSpacing(12)
        rw = QWidget()
        rw.setFixedWidth(440)
        rw.setLayout(right)
        bl.addWidget(rw)

        right.addLayout(self._section("System"))
        sys_card = Card(accent=C["gold"])
        sl = QHBoxLayout(sys_card)
        sl.setContentsMargins(10, 18, 10, 14)
        self._cpu = RingGauge("CPU", C["green"])
        self._ram = RingGauge("Memory", C["blue"])
        self._disk = RingGauge("Disk", C["purple"])
        for g in (self._cpu, self._ram, self._disk):
            sl.addWidget(g)
        right.addWidget(sys_card)
        self._fades.append(sys_card)

        right.addLayout(self._section("Network"))
        net_card = Card()
        nl = QVBoxLayout(net_card)
        nl.setContentsMargins(18, 14, 18, 14)
        nl.setSpacing(8)
        nrow = QHBoxLayout()
        self._up_lbl = label("↑ 0.00 MB/s", 15, C["cyan"], QFont.Weight.DemiBold, MONO)
        self._dn_lbl = label("↓ 0.00 MB/s", 15, C["purple"], QFont.Weight.DemiBold, MONO)
        nrow.addWidget(self._up_lbl)
        nrow.addStretch()
        nrow.addWidget(self._dn_lbl)
        nl.addLayout(nrow)
        self._up_spark = Spark(C["cyan"], n=60, height=34)
        self._dn_spark = Spark(C["purple"], n=60, height=34)
        nl.addWidget(self._dn_spark)
        nl.addWidget(self._up_spark)
        right.addWidget(net_card)
        self._fades.append(net_card)

        right.addLayout(self._section("Machine"))
        mach = Card()
        ml = QGridLayout(mach)
        ml.setContentsMargins(18, 14, 18, 14)
        ml.setHorizontalSpacing(16)
        ml.setVerticalSpacing(7)
        cores = psutil.cpu_count(logical=True)
        phys = psutil.cpu_count(logical=False)
        mem_t = psutil.virtual_memory().total / (1024**3)
        try:
            boot = datetime.fromtimestamp(psutil.boot_time()).strftime("%b %d, %I:%M %p").replace(" 0", " ")
        except Exception:
            boot = "—"
        try:
            ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            ip = "—"
        facts = [("System", f"{platform.system()} {platform.release()}"), ("Processor", f"{phys} cores · {cores} threads"),
                 ("Memory", f"{mem_t:.1f} GB"), ("Python", sys.version.split()[0]), ("Address", ip), ("Booted", boot)]
        for i, (k, val) in enumerate(facts):
            ml.addWidget(label(k, 12, C["muted"]), i, 0)
            vv = label(val, 12, C["text"], QFont.Weight.Medium)
            vv.setAlignment(Qt.AlignmentFlag.AlignRight)
            ml.addWidget(vv, i, 1)
        right.addWidget(mach)
        self._fades.append(mach)

        right.addLayout(self._section("Power"))
        pw = Card()
        pl = QVBoxLayout(pw)
        pl.setContentsMargins(16, 14, 16, 14)
        pl.setSpacing(8)
        rb = self._btn("Restart server", C["orange"])
        rb.clicked.connect(lambda: self._power_prompt(
            "Restart server",
            "Restarting the server stops every service in 15 seconds. All the bots and Nova go offline "
            "until the computer has fully restarted.",
            "Restart now", C["orange"],
            lambda: self._power("reboot"),
        ))
        sb = self._btn("Shut down PC", C["red"])
        sb.clicked.connect(lambda: self._power_prompt(
            "Shut down PC",
            "This powers off the computer in 15 seconds. Every service stops until someone turns it back on.",
            "Shut down", C["red"],
            lambda: self._power("shutdown"),
        ))
        pl.addWidget(rb)
        pl.addWidget(sb)
        right.addWidget(pw)
        self._fades.append(pw)
        right.addStretch()

        # Footer
        footer = QWidget()
        footer.setFixedHeight(34)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(28, 0, 28, 0)
        fl.addWidget(label(f"LionByteGG  ·  Nova {VERSION}  ·  made with \u2665 by Jay Moon", 12, C["muted"]))
        fl.addStretch()
        self._footer_l = label("", 12, C["muted"], family=MONO)
        fl.addWidget(self._footer_l)
        fl.addSpacing(18)
        fl.addWidget(label("Ctrl+Alt+Q to exit  ·  services keep running", 12, C["muted"]))
        root.addWidget(footer)

    def _intro(self):
        """Cards fade in one after another."""
        for i, w in enumerate(self._fades):
            eff = QGraphicsOpacityEffect(w)
            eff.setOpacity(0.0)
            w.setGraphicsEffect(eff)
            a = QPropertyAnimation(eff, b"opacity", w)
            a.setDuration(420)
            a.setStartValue(0.0)
            a.setEndValue(1.0)
            a.setEasingCurve(QEasingCurve.Type.OutCubic)
            a.finished.connect(lambda w=w: w.setGraphicsEffect(None))   # drop the effect: it's costly to keep
            QTimer.singleShot(70 * i, a.start)
            w._fade_anim = a

    # -- slots ---------------------------------------------------------------
    def _on_bots(self, bots: dict):
        self._bots = bots
        self._refresh_services()

    def _on_activity(self, data: list):
        rows = []
        for e in data[:20]:
            ts = e.get("timestamp", "")
            try:
                t = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().strftime("%I:%M %p").lstrip("0")
            except Exception:
                t = ts[11:16] if len(ts) >= 16 else "--:--"
            act = str(e.get("action", "")).replace("_", " ").strip()
            u = e.get("user", {})
            un = u.get("name", "System") if isinstance(u, dict) else str(u or "System")
            det = str(e.get("details", "")).strip()
            rows.append((t, act, un, det))
        self._act_lines = rows
        self._redraw_log()

    def _append_sys(self, line: str):
        self._sys_msgs.insert(0, line)
        self._sys_msgs = self._sys_msgs[:10]
        self._redraw_log()

    def _act_row(self, t, act, who, det, fresh=False):
        w = QFrame()
        w.setObjectName("arow")
        w.setStyleSheet(f"QFrame#arow{{border-bottom:1px solid {C['border']};background:{'rgba(232,194,106,0.07)' if fresh else 'transparent'};}}")
        w.setFixedHeight(42)
        h = QHBoxLayout(w)
        h.setContentsMargins(10, 0, 10, 0)
        h.setSpacing(12)
        tl = label(t, 12, C["muted"], QFont.Weight.Medium, MONO)
        tl.setFixedWidth(70)
        h.addWidget(tl)
        col = act_color(act)
        chip = QLabel(act.title() or "Event")
        chip.setFont(font(11, QFont.Weight.DemiBold))
        chip.setStyleSheet(f"background:{rgba(col, 30)};color:{col};border-radius:8px;padding:0 9px;")
        chip.setFixedSize(150, 24)
        chip.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        h.addWidget(chip)
        wl = label(who, 13, C["text"], QFont.Weight.Medium)
        wl.setFixedWidth(150)
        h.addWidget(wl)
        dl = label(det, 13, C["dim"])
        dl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        dl.setToolTip(det)
        h.addWidget(dl, 1)
        return w

    def _redraw_log(self):
        while self._act_v.count() > 1:
            it = self._act_v.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        prev = getattr(self, "_seen_acts", None)
        items = [(m[2:10].strip(), "Terminal", "System", m[10:].strip()) for m in self._sys_msgs] + list(self._act_lines)
        if not items:
            empty = label("No activity yet. Staff actions in Nova show up here.", 13, C["muted"])
            empty.setContentsMargins(10, 14, 10, 14)
            self._act_v.insertWidget(0, empty)
        for i, it in enumerate(items):
            key = "|".join(it)
            self._act_v.insertWidget(i, self._act_row(*it, fresh=prev is not None and key not in prev))
        self._seen_acts = {"|".join(it) for it in items}
        # Size the list to its rows so it scrolls (instead of squeezing rows on top of each other).
        self._act_box.setMinimumHeight(max(1, len(items)) * 42 + 8)
        self._act_count.setText(f"latest {len(items)}" if items else "")

    def log(self, msg: str):
        self.log_sig.emit(f"  {datetime.now().strftime('%H:%M:%S')}  {msg}")

    # -- tick (every 1 s) ----------------------------------------------------
    def _tick(self):
        now = datetime.now()
        self._clock_lbl.setText(now.strftime("%I:%M:%S %p").lstrip("0"))
        self._date_lbl.setText(now.strftime("%A, %B %d").replace(" 0", " "))
        up = now - self.start_time
        h, r = divmod(int(up.total_seconds()), 3600)
        m, s = divmod(r, 60)
        d, h = divmod(h, 24)
        self._uptime_lbl.setText("Up " + (f"{d}d {h}h {m}m" if d else (f"{h}h {m:02d}m" if h else f"{m}m {s:02d}s")))
        self._update_resources()

    def _update_resources(self):
        cpu = psutil.cpu_percent(interval=None)
        cpu_c = C["green"] if cpu < 50 else C["orange"] if cpu < 80 else C["red"]
        self._cpu.set(cpu, f"{psutil.cpu_count()} threads", cpu_c)
        mem = psutil.virtual_memory()
        mem_c = C["blue"] if mem.percent < 60 else C["orange"] if mem.percent < 85 else C["red"]
        self._ram.set(mem.percent, f"{mem.used/(1024**3):.1f} / {mem.total/(1024**3):.0f} GB", mem_c)
        try:
            dk = psutil.disk_usage("C:/" if os.name == "nt" else "/")
            dk_c = C["purple"] if dk.percent < 70 else C["orange"] if dk.percent < 90 else C["red"]
            self._disk.set(dk.percent, f"{dk.used/(1024**3):.0f} / {dk.total/(1024**3):.0f} GB", dk_c)
        except Exception:
            pass
        now = time.time()
        el = now - self._last_net_t
        if el >= 1.0:
            net = psutil.net_io_counters()
            up_s = (net.bytes_sent - self._last_net.bytes_sent) / el / 1_048_576
            dn_s = (net.bytes_recv - self._last_net.bytes_recv) / el / 1_048_576
            self._last_net, self._last_net_t = net, now
            self._up_lbl.setText(f"↑ {up_s:.2f} MB/s")
            self._dn_lbl.setText(f"↓ {dn_s:.2f} MB/s")
            self._up_spark.push(up_s)
            self._dn_spark.push(dn_s)

    def _refresh_services(self):
        online, total_ram = 0, 0.0
        for name, row in self.rows.items():
            info = self._bots.get(name, {})
            r = info.get("running", False)
            row.refresh(r, memory=info.get("memory", 0.0), pid=info.get("pid"), cpu=info.get("cpu", 0.0))
            if r:
                online += 1
                total_ram += info.get("memory", 0.0)
        total = len(self.rows)
        self._footer_l.setText(f"{total_ram/1024:.2f} GB used by services")
        self._svc_sum.setText(f"{online} of {total} online  ·  {total_ram:.0f} MB")
        if online == total:
            col, txt = C["green"], "All systems operational"
        elif online > 0:
            col, txt = C["amber"], f"{total - online} service{'s' if total - online != 1 else ''} offline"
        else:
            col, txt = C["red"], "All services offline"
        self._hero_dot.set_state(col, True)
        self._hero_lbl.setText(txt)
        self._hero_lbl.setStyleSheet(f"color:{col};background:transparent;")
        self._hero.setStyleSheet(f"QFrame#hero{{background:{rgba(col, 20)};border:1px solid {rgba(col, 64)};border-radius:18px;}}")
        self._sweep.set_color(col if online != total else C["gold"])

    # -- exit / power --------------------------------------------------------
    def _modal(self, dlg):
        shade = Backdrop(self)
        shade.setGeometry(self.rect())
        shade.show()
        try:
            return dlg.exec()
        finally:
            shade.deleteLater()

    def _exit_prompt(self):
        dlg = ConfirmDialog(
            self, "Close the Master Terminal?",
            "Only this board closes. Every service keeps running in its own window.",
            "Close", C["slate"], icon="×",
        )
        if self._modal(dlg):
            self._quit()

    def _power_prompt(self, title, body, ok_text, ok_color, action):
        dlg = ConfirmDialog(self, title, body, ok_text, ok_color, icon="⏻")
        if self._modal(dlg):
            action()

    def _power(self, kind):
        """Restart or turn off this PC. Open Nova pages and the TVs hear about it first, so they
        show "Be right back" instead of freezing (suite/restart_notice.py)."""
        wait = 3
        try:
            from suite import restart_notice
            wait = restart_notice.LEAD_S
            restart_notice.announce(kind, wait)
        except Exception:
            pass                       # the restart still goes ahead without the notice
        os.system(f"shutdown {'/r' if kind == 'reboot' else '/s'} /t {wait}")

    def _quit(self):
        self._timer.stop()
        if ANIM:
            ANIM.stop()
        self._worker.stop()
        self._thread.quit()
        self._thread.wait(2000)
        QApplication.quit()


# ===========================================================================
def main():
    global ANIM
    app = QApplication(sys.argv)
    app.setApplicationName("LionByte Master Terminal")
    app.setStyle("Fusion")
    ANIM = Anim()
    w = MasterTerminal()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
