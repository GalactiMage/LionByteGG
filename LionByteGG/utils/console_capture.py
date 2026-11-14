"""Mirror a process's console (stdout/stderr) into a size-capped log file.

Nova's Master Console streams these files so staff can watch the LionByteGG
bot and the Nova server live from the browser. The original terminal window
keeps working exactly as before; this only adds a copy on disk.
"""
import os
import sys
import threading
from datetime import datetime

CONSOLE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "console")
MAX_BYTES = 2 * 1024 * 1024   # trim to the newest half once a log passes this size


class _Sink:
    """One shared, line-stamped, append-only log file per process."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.fh = open(path, "a", encoding="utf-8", errors="replace", buffering=1)

    def write(self, text):
        with self.lock:
            self.fh.write(text)
            if self.fh.tell() > MAX_BYTES:
                self._trim()

    def _trim(self):
        self.fh.close()
        with open(self.path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(max(0, os.path.getsize(self.path) - MAX_BYTES // 2))
            f.readline()  # drop the partial first line
            keep = f.read()
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(keep)
        self.fh = open(self.path, "a", encoding="utf-8", errors="replace", buffering=1)


class _Tee:
    def __init__(self, stream, sink, level):
        self._stream = stream
        self._sink = sink
        self._level = level
        self._line_start = True

    def write(self, s):
        n = len(s)
        if self._stream is not None:
            try:
                n = self._stream.write(s)
            except Exception:
                pass
        if s:
            try:
                parts = []
                for piece in s.splitlines(keepends=True):
                    if self._line_start:
                        parts.append(f"{datetime.now():%Y-%m-%d %H:%M:%S} {self._level} ")
                    parts.append(piece)
                    self._line_start = piece.endswith("\n")
                self._sink.write("".join(parts))
            except Exception:
                pass
        return n

    def flush(self):
        if self._stream is not None:
            try:
                self._stream.flush()
            except Exception:
                pass

    def isatty(self):
        return bool(self._stream and self._stream.isatty())

    def __getattr__(self, name):
        return getattr(self._stream, name)


def install(name):
    """Start mirroring this process's console into data/console/<name>.log."""
    if getattr(sys, "_nova_console_installed", False):
        return
    try:
        os.makedirs(CONSOLE_DIR, exist_ok=True)
        sink = _Sink(os.path.join(CONSOLE_DIR, f"{name}.log"))
        sink.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} SYS ===== {name} started (pid {os.getpid()}) =====\n")
        sys.stdout = _Tee(sys.stdout, sink, "OUT")
        sys.stderr = _Tee(sys.stderr, sink, "ERR")
        sys._nova_console_installed = True
    except Exception as e:  # never let logging break the service itself
        try:
            print(f"[console] capture disabled: {e}")
        except Exception:
            pass
