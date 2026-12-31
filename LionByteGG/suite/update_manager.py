#!/usr/bin/env python3
"""LionByteGG Suite Update Manager.

Runs every time the whole suite starts ("Start LionServices.bat": boot, a Nova server
restart, or starting it by hand). It never runs when the supervisor relaunches one bot.

  1. LionGuardGG checks the student data and turns on the commit / push guard.
  2. Connects to GitHub and fetches the latest main (keeps trying for up to ~2 minutes
     while the network comes up after a reboot).
  3. If there's a new version: shows what changed, asks LionGuardGG to approve it, backs
     up the data, applies it (fast-forward only), installs new requirements, checks every
     changed Python / JSON file, and rolls back by itself if anything is wrong.
  4. Hands over to the normal launcher. A small background check then waits for Nova to
     come up on the new version and rolls the update back if it doesn't.

It only ever reads from GitHub: it never pushes, and student data is never part of an
update (it isn't in git, and LionGuardGG blocks any update that tries to touch it).
If anything goes wrong here the suite still starts normally, on the version it has.

    python update_manager.py                 normal use (called by Start LionServices.bat)
    python update_manager.py --check-only    show if there's an update, change nothing
    python update_manager.py --healthcheck   (started by itself) watch Nova after an update

Exit codes: 0 = carry on starting the suite; 3 = the start script itself was updated,
so the launcher must restart itself to run the new copy.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lionguard as lg                                    # noqa: E402

REPO = lg.REPO
SUITE = os.path.dirname(HERE)                             # C:\LionByteGG\LionByteGG
STATE_DIR = os.path.join(REPO, "backups", "update_manager")
LOG_FILE = os.path.join(STATE_DIR, "update_log.jsonl")
PENDING = os.path.join(STATE_DIR, "pending_update.json")
LAST = os.path.join(STATE_DIR, "last_run.json")
SELF_FILES = {"LionByteGG/suite/update_manager.py", "LionByteGG/suite/lionguard.py"}
START_SCRIPT = "LionByteGG/Start LionServices.bat"
TITLE = "LionByteGG Suite Update Manager"

DEFAULTS = {"enabled": True, "branch": "main", "remote": "origin", "fetch_timeout_seconds": 45,
            "max_minutes": 2, "health_wait_seconds": 300, "countdown_seconds": 5,
            "health_url": "http://127.0.0.1:5000/health"}


def config():
    cfg = dict(DEFAULTS)
    try:
        with open(lg.CONFIG_FILE, encoding="utf-8") as f:
            cfg.update((json.load(f) or {}).get("updates", {}))
    except Exception:
        pass
    return cfg


def ulog(event, **info):
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        rec = {"at": datetime.now().isoformat(timespec="seconds"), "event": event}
        rec.update(info)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        if os.path.getsize(LOG_FILE) > 1_000_000:
            with open(LOG_FILE, encoding="utf-8") as f:
                lines = f.readlines()
            with open(LOG_FILE, "w", encoding="utf-8") as f:
                f.writelines(lines[len(lines) // 2:])
    except Exception:
        pass


def _save(path, data):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(path + ".tmp", path)


git = lg.git


def short(sha):
    return (sha or "")[:7]


def nova_version(rev):
    rc, src, _ = git("show", f"{rev}:LionByteGG/web/nova/console.py")
    m = re.search(r'NOVA_VERSION\s*=\s*["\']([^"\']+)', src) if rc == 0 else None
    return m.group(1) if m else short(rev)


PARTS = [  # (label, test)
    ("Kiosks", lambda p: p.startswith("Arena Kiosks/") or "/arena_kiosk" in p or "kiosk_" in p.rsplit("/", 1)[-1]),
    ("Update Manager / LionGuardGG", lambda p: p.startswith("LionByteGG/suite/")),
    ("Nova", lambda p: p.startswith("LionByteGG/web/")),
    ("Launcher", lambda p: p.startswith("LionByteGG/") and "/" not in p[len("LionByteGG/"):]
     and (p.endswith(".bat") or p.rsplit("/", 1)[-1] in ("launcher_ui.py", "intro_animation.py", "master_terminal.py"))),
    ("LionByteGG bot", lambda p: p.startswith("LionByteGG/")),
    ("LionShiftGG bot", lambda p: p.startswith("LionShiftGG/")),
    ("BoilerCraftGG bot", lambda p: p.startswith("BoilerCraftGG/")),
    ("LionBeatsGG music", lambda p: p.startswith("LionBeatsGG/")),
    ("Docs", lambda p: p.startswith("docs/") or p.endswith(".md")),
]


def part_of(path):
    for label, test in PARTS:
        if test(path):
            return label
    return "Other"


# ── Screen ────────────────────────────────────────────────────────────────────
os.system("")
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        ctypes.windll.kernel32.SetConsoleTitleW(TITLE)
    except Exception:
        pass
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

RST, BOLD = "\033[0m", "\033[1m"
HID, SHW = "\033[?25l", "\033[?25h"
GOLD, GOLD2, DIM, WHITE = "#ffd34d", "#e8a317", "#7d8590", "#f0f3f6"
OK, BAD, WARN, BLUE = "#3fb950", "#f85149", "#d29922", "#58a6ff"
W = 104


def rgb(c):
    c = c.lstrip("#")
    return f"\033[38;2;{int(c[0:2], 16)};{int(c[2:4], 16)};{int(c[4:6], 16)}m"


def mix(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    t = max(0.0, min(1.0, t))
    return "#" + "".join(f"{round(int(a[i:i+2], 16) + (int(b[i:i+2], 16) - int(a[i:i+2], 16)) * t):02x}" for i in (0, 2, 4))


def out(s=""):
    try:
        sys.stdout.write(s + "\n")
        sys.stdout.flush()
    except Exception:
        pass


def gradient(text, a, b):
    n = max(1, len(text) - 1)
    return "".join(rgb(mix(a, b, i / n)) + ch for i, ch in enumerate(text)) + RST


def header(sub):
    out("\033[2J\033[H" + HID)
    out()
    out("  " + rgb(GOLD2) + "╔" + "═" * W + "╗" + RST)
    t = "L I O N B Y T E G G   S U I T E   U P D A T E   M A N A G E R"
    pad = (W - len(t)) // 2
    out("  " + rgb(GOLD2) + "║" + RST + " " * pad + BOLD + gradient(t, GOLD, "#ff9f1c") + " " * (W - pad - len(t)) + rgb(GOLD2) + "║" + RST)
    pad = (W - len(sub)) // 2
    out("  " + rgb(GOLD2) + "║" + RST + " " * pad + rgb(DIM) + sub + RST + " " * (W - pad - len(sub)) + rgb(GOLD2) + "║" + RST)
    out("  " + rgb(GOLD2) + "╚" + "═" * W + "╝" + RST)
    out()


def section(title):
    out()
    out("  " + rgb(GOLD) + BOLD + title + RST + "  " + rgb("#30363d") + "─" * (W - len(title) - 1) + RST)


def line(text, color=WHITE, indent=4):
    out(" " * indent + rgb(color) + text + RST)


class Step:
    """One line on screen with a spinner while it runs, then ✓ / ✗ / ! / –."""
    SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, label):
        self.label, self.detail, self._stop = label, "", threading.Event()
        self.t0 = time.time()
        self._th = threading.Thread(target=self._spin, daemon=True)
        self._th.start()

    def _row(self, icon, color, detail=""):
        label = self.label.ljust(34)
        return f"\r    {rgb(color)}{icon}{RST}  {rgb(WHITE)}{label}{RST}{rgb(DIM)}{detail[:W - 40]}{RST}\033[K"

    def _spin(self):
        i = 0
        while not self._stop.is_set():
            secs = int(time.time() - self.t0)
            msg = self.detail + (f"  {secs}s" if secs >= 3 else "")
            try:
                sys.stdout.write(self._row(self.SPIN[i % len(self.SPIN)], BLUE, msg))
                sys.stdout.flush()
            except Exception:
                pass
            i += 1
            time.sleep(0.08)

    def note(self, detail):
        self.detail = detail

    def done(self, detail="", kind="ok"):
        self._stop.set()
        self._th.join(timeout=1)
        icon, color = {"ok": ("✓", OK), "bad": ("✗", BAD), "warn": ("!", WARN), "skip": ("–", DIM)}[kind]
        try:
            sys.stdout.write(self._row(icon, color, detail) + "\n")
            sys.stdout.flush()
        except Exception:
            pass


# When this run started (kept across the self-update restart, so the hold isn't doubled).
START = float(os.environ.get("LIONBYTE_UM_T0") or time.time())


def _verify():
    """Extra checks before handing over, so the window stays up and everything is double-checked."""
    section("Final checks")
    s = Step("Checking all the code")
    try:
        _, names, _ = git("ls-files", "*.py")
        files = [n for n in names.splitlines() if n]
        bad = compile_check(files)
        if bad:
            s.done(f"{len(bad)} of {len(files)} Python files have errors (they were like this before)", "warn")
            for b in bad[:4]:
                line("• " + b, WARN, 9)
            ulog("verify_code", bad=len(bad), files=bad[:10])
        else:
            s.done(f"all {len(files)} Python files OK")
    except Exception as e:
        s.done(f"couldn't check ({type(e).__name__})", "warn")

    s = Step("Checking settings files")
    try:
        _, names, _ = git("ls-files", "*.json")
        files = [n for n in names.splitlines() if n and "node_modules/" not in n]
        bad = compile_check(files)
        s.done(f"{len(bad)} of {len(files)} have errors" if bad else f"all {len(files)} OK", "warn" if bad else "ok")
        for b in bad[:4]:
            line("• " + b, WARN, 9)
    except Exception as e:
        s.done(f"couldn't check ({type(e).__name__})", "warn")

    s = Step("Checking the newest backup")
    try:
        items = lg.list_backups()
        if not items:
            s.done("no backups yet (Nova makes one tonight)", "warn")
        else:
            import zipfile
            with zipfile.ZipFile(os.path.join(lg.BACKUP_DIR, items[0]["name"])) as z:
                broken = z.testzip()
                count = len(z.namelist())
            age = lg.last_backup_age_hours() or 0
            when = f"{int(age * 60)} min ago" if age < 1 else f"{age:.0f} h ago"
            s.done(f"{items[0]['name']} opens fine, {count} files, made {when}" if broken is None
                   else f"{items[0]['name']} is damaged", "ok" if broken is None else "bad")
    except Exception as e:
        s.done(f"couldn't open it ({type(e).__name__})", "warn")

    s = Step("LionGuardGG data check (again)")
    try:
        problems, snap = lg.check(save=True, where="final check")
        s.done(f"{len(problems)} warning(s): Directors were alerted" if problems else f"{len(snap):,} protected files still look normal",
               "warn" if problems else "ok")
    except Exception as e:
        s.done(f"couldn't run ({type(e).__name__})", "warn")

    s = Step("Checking the git copy")
    try:
        rc, _, err = git("fsck", "--connectivity-only", "--no-progress", timeout=90)
        s.done("healthy" if rc == 0 else "git reported a problem (logged)", "ok" if rc == 0 else "warn")
        if rc != 0:
            ulog("verify_git", error=(err or "")[-300:])
    except Exception as e:
        s.done(f"couldn't check ({type(e).__name__})", "warn")

    s = Step("Disk space")
    try:
        free = lg._free_gb(lg.REPO)
        used = sum(b["size"] for b in lg.list_backups()) / 1e6
        s.done(f"{free:.0f} GB free · backups use {used:.0f} MB", "ok" if free > 20 else "warn")
    except Exception as e:
        s.done(f"couldn't check ({type(e).__name__})", "warn")


def _key_pressed():
    if sys.platform != "win32":
        return False
    try:
        import msvcrt
        if msvcrt.kbhit():
            while msvcrt.kbhit():
                msvcrt.getwch()
            return True
    except Exception:
        pass
    return False


def finish(msg, color=OK, hold=3.0):
    try:
        _verify()
    except Exception:
        ulog("verify_error", error=traceback.format_exc()[-300:])
    section("Starting the suite")
    line(msg, color)
    end = time.time() + max(hold, float(config().get("countdown_seconds", 5)))     # after the final checks
    tty = sys.stdin is not None and sys.stdin.isatty()
    while True:
        left = end - time.time()
        if left <= 0:
            break
        if tty and _key_pressed():
            break
        try:
            sys.stdout.write(f"\r    {rgb(DIM)}Starting in {int(left) + 1}s"
                             + ("  ·  press any key to start now" if tty else "") + f"{RST}\033[K")
            sys.stdout.flush()
        except Exception:
            pass
        time.sleep(0.25)
    out("\r\033[K" + SHW)


# ── Steps ─────────────────────────────────────────────────────────────────────
def guard_check():
    s = Step("LionGuardGG data check")
    try:
        if not lg.hooks_installed():
            lg.install_hooks()
        problems, snap = lg.check(save=True, where="suite start")
        if problems:
            s.done(f"{len(problems)} warning(s): Directors were alerted in Nova", "warn")
            for _, m in problems[:4]:
                line("• " + m, WARN, 9)
        else:
            s.done(f"{len(snap):,} protected files look normal")
        return True
    except Exception as e:
        s.done(f"couldn't run ({type(e).__name__}): carrying on", "warn")
        ulog("guard_error", error=type(e).__name__)
        return False


def fetch(cfg):
    s = Step("Connecting to GitHub")
    deadline = time.time() + max(30, float(cfg["max_minutes"]) * 60 - 15)
    tries, err = 0, ""
    while True:
        tries += 1
        s.note("fetching the latest " + cfg["branch"] + (f" (try {tries})" if tries > 1 else ""))
        try:
            rc, _, err = git("fetch", "--quiet", "--no-tags", cfg["remote"], cfg["branch"],
                             timeout=float(cfg["fetch_timeout_seconds"]))
        except subprocess.TimeoutExpired:
            rc, err = 1, "timed out"
        if rc == 0:
            s.done("connected")
            return True
        if time.time() + 10 > deadline:
            break
        s.note(f"no connection yet, trying again (try {tries})")
        time.sleep(8)
    s.done("couldn't reach GitHub, starting the current version", "warn")
    ulog("offline", tries=tries, error=(err or "")[-160:])
    return False


def compile_check(files):
    bad = []
    for rel in files:
        full = os.path.join(REPO, rel)
        if not os.path.isfile(full):
            continue
        try:
            if rel.endswith(".py"):
                with open(full, "rb") as f:
                    compile(f.read(), full, "exec", dont_inherit=True)
            elif rel.endswith(".json"):
                with open(full, encoding="utf-8") as f:
                    json.load(f)
        except Exception as e:
            bad.append(f"{rel} ({type(e).__name__}: {getattr(e, 'lineno', '') or ''})")
    return bad


def install_requirements(files):
    """pip / npm installs for any requirements or package file the update changed."""
    problems = []
    for rel in files:
        name = rel.rsplit("/", 1)[-1]
        full = os.path.join(REPO, rel)
        if not os.path.isfile(full):
            continue
        try:
            if re.match(r"requirements.*\.txt$", name):
                r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                                    "-r", full], capture_output=True, text=True, timeout=600)
            elif name == "package.json" and "node_modules" not in rel:
                npm = "npm.cmd" if sys.platform == "win32" else "npm"
                r = subprocess.run([npm, "install", "--omit=dev", "--no-audit", "--no-fund"], cwd=os.path.dirname(full),
                                   capture_output=True, text=True, timeout=600)
            else:
                continue
            if r.returncode != 0:
                problems.append(rel)
                ulog("install_failed", file=rel, error=(r.stderr or "")[-300:])
        except Exception as e:
            problems.append(rel)
            ulog("install_failed", file=rel, error=type(e).__name__)
    return problems


SAVED_DIR = os.path.join(STATE_DIR, "saved_server_changes")
SAVED_NOTE = os.path.join(STATE_DIR, "saved_for_rollback.json")


def make_room(old, new, ahead, files):
    """GitHub's version wins, but nothing on the server is lost:
    - commits made only on the server are kept on a branch named server-saved/<time>;
    - the server's own unsaved edits (and stray new files) that the update needs to replace
      are copied to backups/update_manager/saved_server_changes/<time>/ first.
    If the update is later undone, the edits are put back."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    notes = []
    if ahead:
        branch = f"server-saved/{stamp}"
        git("branch", branch, old)
        _, subjects, _ = git("log", "--format=%s", f"{new}..{old}")
        s = Step("Server-only changes")
        s.done(f"{ahead} commit(s) only on this server kept on branch {branch}", "warn")
        for subj in subjects.splitlines()[:3]:
            line("• " + subj[:90], DIM, 9)
        ulog("saved_commits", branch=branch, commits=ahead)
        notes.append(f"{ahead} commit(s) that were only on the server are kept on the branch {branch}")
    upd = {p for _, p in files}
    _, dirty, _ = git("diff", "--name-only", "HEAD")
    _, untracked, _ = git("ls-files", "--others", "--exclude-standard")
    clash = sorted((set(dirty.splitlines()) | set(untracked.splitlines())) & upd)
    clash = [p for p in clash if p and not lg.is_private(p)]      # private files are never in an update anyway
    if clash:
        d = os.path.join(SAVED_DIR, stamp)
        saved = []
        for p in clash:
            src = os.path.join(REPO, p)
            if os.path.isfile(src):
                dst = os.path.join(d, p)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                saved.append(p)
        tracked = [p for p in saved if p in set(dirty.splitlines())]
        if tracked:
            git("checkout", "HEAD", "--", *tracked)
        for p in saved:
            if p not in tracked:
                os.remove(os.path.join(REPO, p))
        _save(SAVED_NOTE, {"old": old, "dir": d, "files": saved})
        s = Step("Server's own edits")
        s.done(f"{len(saved)} file(s) copied to backups\\update_manager\\saved_server_changes\\{stamp}", "warn")
        for p in saved[:4]:
            line("• " + p, DIM, 9)
        ulog("saved_edits", dir=stamp, files=saved[:30])
        notes.append(f"the server's own edits to {', '.join(saved[:3])}{' and more' if len(saved) > 3 else ''} were copied to "
                     f"backups\\update_manager\\saved_server_changes\\{stamp}")
    if notes:
        lg.alert("normal", "Update: server-only changes saved",
                 "GitHub's version was used. Nothing was lost: " + "; ".join(notes) + ".")


def put_back_saved(old):
    """After undoing an update: put the server's own edits back where they were."""
    note = lg._read_json(SAVED_NOTE, None)
    if not note or note.get("old") != old:
        return
    for p in note.get("files", []):
        try:
            shutil.copy2(os.path.join(note["dir"], p), os.path.join(REPO, p))
        except Exception:
            pass
    os.remove(SAVED_NOTE)
    ulog("restored_edits", files=len(note.get("files", [])))


def rollback(old, why):
    rc, _, err = git("reset", "--keep", old)
    put_back_saved(old)
    ulog("rolled_back", to=short(old), why=why, ok=rc == 0)
    lg.alert("high", "Update rolled back",
             f"A LionByteGG update was undone because {why}. The server is back on {nova_version(old)}.")
    return rc == 0


def show_changes(old, new, files):
    section("What's new")
    rc, logtxt, _ = git("log", "--no-merges", "--format=%h\t%cs\t%s", f"{old}..{new}")
    commits = [c.split("\t", 2) for c in logtxt.splitlines() if c.count("\t") >= 2]
    v_old, v_new = nova_version(old), nova_version(new)
    if v_old != v_new:
        line(f"Version   {v_old}  →  {v_new}", GOLD)
    line(f"{len(commits)} change{'s' if len(commits) != 1 else ''} · {len(files)} file{'s' if len(files) != 1 else ''}", DIM)
    out()
    for sha, day, subj in commits[:10]:
        out(f"    {rgb(GOLD2)}●{RST} {rgb(WHITE)}{subj[:W - 22]}{RST}  {rgb(DIM)}{day}{RST}")
    if len(commits) > 10:
        line(f"  … and {len(commits) - 10} more", DIM)
    counts = {}
    for _, p in files:
        counts[part_of(p)] = counts.get(part_of(p), 0) + 1
    out()
    line("Parts updated:  " + "   ".join(f"{k} ({v})" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])), BLUE)
    rc, diff, _ = git("diff", "--unified=0", old, new, "--", "CHANGELOG.md")
    notes = [l[1:].strip() for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++") and l[1:].strip()]
    if notes:
        out()
        line("From the changelog:", DIM)
        for n in notes[:8]:
            n = re.sub(r"[*_`#]+", "", n).strip()
            if n:
                line("  " + n[:W - 6], WHITE)
    ulog("update_found", old=short(old), new=short(new), commits=len(commits), files=len(files),
         version_from=v_old, version_to=v_new)


def spawn_healthcheck():
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.isfile(pyw):
        exe = pyw
    flags = 0
    if sys.platform == "win32":
        flags = 0x00000008 | 0x00000200 | 0x08000000      # DETACHED, NEW_PROCESS_GROUP, NO_WINDOW
    try:
        subprocess.Popen([exe, os.path.join(HERE, "update_manager.py"), "--healthcheck"], cwd=HERE,
                         creationflags=flags, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        ulog("healthcheck_spawn_failed", error=type(e).__name__)


def run(check_only=False, resume_from=None):
    cfg = config()
    t0 = time.time()
    header("Checking GitHub for a new version  ·  LionGuardGG is protecting student data")
    if not cfg.get("enabled", True) or os.environ.get("LIONBYTE_SKIP_UPDATES") == "1":
        line("Updates are switched off (suite_config.json). Starting the current version.", DIM)
        ulog("disabled")
        return 0

    if resume_from:                                     # the new update manager carries on after updating itself
        old = resume_from
        line("The Update Manager updated itself, carrying on with the new copy.", DIM)
        section("Applying")
        return after_merge(cfg, old, git("rev-parse", "HEAD")[1], t0)

    section("Checks")
    guard_check()
    pending = lg._read_json(PENDING, None)
    if pending and pending.get("status") == "checking":
        spawn_healthcheck()                            # last update wasn't confirmed yet (e.g. reboot mid-check)

    rc, branch, _ = git("rev-parse", "--abbrev-ref", "HEAD")
    if rc != 0:
        line("This folder isn't a git copy of LionByteGG. Starting the current version.", WARN)
        return 0
    if branch != cfg["branch"]:
        s = Step("Branch")
        s.done(f"this server is on '{branch}', updates come from '{cfg['branch']}': skipped", "skip")
        ulog("skipped", why="not on " + cfg["branch"], branch=branch)
        finish("Starting the current version.", DIM, 2)
        return 0

    if not fetch(cfg):
        finish("Starting the current version (no connection to GitHub).", WARN)
        return 0

    remote_ref = f"{cfg['remote']}/{cfg['branch']}"
    old = git("rev-parse", "HEAD")[1]
    new = git("rev-parse", remote_ref)[1]
    rc, counts, _ = git("rev-list", "--left-right", "--count", f"HEAD...{remote_ref}")
    ahead, behind = (int(x) for x in counts.split()) if rc == 0 else (0, 0)
    s = Step("Looking for a new version")
    if behind == 0:
        s.done(f"up to date ({nova_version(old)})")
        ulog("up_to_date", at=short(old))
        if (lg.last_backup_age_hours() or 999) > 20:
            b = Step("Daily LionGuardGG backup")
            ok, info = lg.backup("daily")
            b.done(info if ok else "skipped: " + info, "ok" if ok else "warn")
        finish(f"Everything is up to date. Starting LionByteGG {nova_version(old)}.  ({int(time.time() - t0)}s)")
        return 0
    s.done(f"{behind} new update{'s' if behind != 1 else ''} found: {nova_version(new)}", "ok")

    rc, names, _ = git("diff", "--name-status", "--no-renames", old, new)
    files = [tuple(l.split("\t", 1)) for l in names.splitlines() if "\t" in l]
    show_changes(old, new, files)

    section("Applying")
    s = Step("LionGuardGG approval")
    ok, problems = lg.check_update(old, new)
    if not ok:
        s.done("blocked: this update would touch private data", "bad")
        for p in problems[:6]:
            line("• " + p, BAD, 9)
        ulog("blocked", new=short(new), problems=problems[:20])
        lg.alert("high", "LionGuardGG blocked an update",
                 "An update from GitHub tried to change private data or the privacy rules, so it was not applied: "
                 + "; ".join(problems[:3]))
        finish("The update was NOT applied. Starting the current version.", WARN, 6)
        return 0
    s.done("approved: no student data or keys are touched")

    if check_only:
        finish("Check only: nothing was changed.", DIM, 1)
        return 0

    s = Step("Backing up student data")
    ok, info = lg.backup("before-update")
    if not ok:
        s.done("backup failed, so the update was not applied: " + info, "bad")
        ulog("skipped", why="backup failed")
        finish("Starting the current version.", WARN, 5)
        return 0
    s.done(info)

    # GitHub always wins. Anything that was only on this server is saved first, never thrown away.
    make_room(old, new, ahead, files)

    s = Step("Downloading the update")
    if ahead:                                           # the server had its own commits: move to GitHub's version
        rc, _, err = git("reset", "--keep", new, timeout=120)
    else:
        rc, _, err = git("merge", "--ff-only", "--quiet", remote_ref, timeout=120)
    if rc != 0:
        s.done("couldn't apply it cleanly: starting the current version", "bad")
        ulog("merge_failed", error=(err or "")[-300:])
        git("reset", "--keep", old)
        put_back_saved(old)
        finish("Starting the current version.", WARN, 5)
        return 0
    s.done(f"{short(old)} → {short(new)}")
    ulog("merged", old=short(old), new=short(new))

    if SELF_FILES & {p for _, p in files}:
        line("The Update Manager itself was updated: restarting it to finish.", DIM)
        out(SHW)
        r = subprocess.call([sys.executable, os.path.join(HERE, "update_manager.py"), "--resume", old],
                            env=dict(os.environ, LIONBYTE_UM_T0=str(START)))
        return r
    return after_merge(cfg, old, new, t0)


def after_merge(cfg, old, new, t0):
    rc, names, _ = git("diff", "--name-status", "--no-renames", old, new)
    files = [tuple(l.split("\t", 1)) for l in names.splitlines() if "\t" in l]
    changed = [p for st, p in files if not st.startswith("D")]

    reqs = [p for p in changed if re.search(r"(^|/)(requirements[^/]*\.txt|package\.json)$", p)]
    if reqs:
        s = Step("Installing new requirements")
        bad = install_requirements(reqs)
        if bad:
            s.done("failed: " + ", ".join(bad[:3]), "bad")
            rollback(old, "its new requirements couldn't be installed")
            finish(f"The update was undone. Starting {nova_version(old)}.", WARN, 6)
            return 0
        s.done(", ".join(r.rsplit("/", 1)[-1] for r in reqs))

    s = Step("Checking the new code")
    bad = compile_check([p for p in changed if p.endswith((".py", ".json"))])
    if bad:
        s.done(f"{len(bad)} file(s) have errors: undoing the update", "bad")
        for b in bad[:5]:
            line("• " + b, BAD, 9)
        rollback(old, "some of its files had errors (" + ", ".join(b.split(" ")[0] for b in bad[:3]) + ")")
        finish(f"The update was undone. Starting {nova_version(old)}.", WARN, 6)
        return 0                                        # the start script is back to the copy that's running
    s.done(f"{len([p for p in changed if p.endswith(('.py', '.json'))])} file(s) OK")

    _save(PENDING, {"status": "checking", "old": old, "new": new, "at": datetime.now().isoformat(timespec="seconds"),
                    "version_from": nova_version(old), "version_to": nova_version(new),
                    "parts": sorted({part_of(p) for _, p in files}),
                    "subject": git("log", "-1", "--format=%s", new)[1],
                    "commits": int((git("rev-list", "--count", f"{old}..{new}")[1] or "1").strip() or 1)})
    spawn_healthcheck()
    ulog("applied", old=short(old), new=short(new), secs=int(time.time() - t0))
    finish(f"Updated to {nova_version(new)}. Starting the suite, then watching Nova start up.  ({int(time.time() - t0)}s)")
    return 3 if START_SCRIPT in {p for _, p in files} else 0


# ── Health check after an update (runs hidden, in the background) ─────────────
def _nova_ok():
    try:
        with urllib.request.urlopen(config()["health_url"], timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


# part of the suite -> (folder it runs in, script it runs)
SERVICES = {"Nova": ("LionByteGG/web", "run.py"), "Kiosks": ("LionByteGG/web", "run.py"),
            "LionByteGG bot": ("LionByteGG", "main.py"), "LionShiftGG bot": ("LionShiftGG", "main.py"),
            "BoilerCraftGG bot": ("BoilerCraftGG", "bot.py"), "LionBeatsGG music": ("LionBeatsGG/bot", "index.js")}


def _restart_services(parts):
    """Stop the services an undone update had changed (always Nova): their supervisor
    (run_forever.bat) starts each one again in a few seconds, on the old code."""
    try:
        import psutil
    except ImportError:
        return []
    want = {SERVICES[p] for p in (parts or []) if p in SERVICES} | {SERVICES["Nova"]}
    want = {(os.path.normcase(os.path.join(REPO, d)), script) for d, script in want}
    hit = []
    for p in psutil.process_iter(["name", "cmdline", "cwd"]):
        try:
            name = (p.info["name"] or "").lower()
            if not (name.startswith("python") or name.startswith("node")):
                continue
            cwd = os.path.normcase(p.info["cwd"] or "")
            cmd = " ".join(p.info["cmdline"] or [])
            for d, script in want:
                if cwd == d and script in cmd:
                    p.terminate()
                    hit.append(script)
        except Exception:
            pass
    return hit


def update_title(pending):
    """Bell title: the new version, or, when the version number didn't change, the commit."""
    v_from, v_to = pending.get("version_from"), pending.get("version_to")
    if v_from and v_to and v_from != v_to:
        return f"LionByteGG updated to {v_to} (was {v_from})"
    subject = (pending.get("subject") or "").strip()
    more = int(pending.get("commits") or 1) - 1
    title = f"LionByteGG updated to {v_to} ({short(pending.get('new'))})"
    if subject:
        title += ": " + subject
    if more > 0:
        title += f" (+{more} more)"
    return title


def update_message(pending):
    """Bell message: every change in the update, in full (Nova shows line breaks and never cuts it)."""
    old, new = pending.get("old"), pending.get("new")
    rc, log, _ = git("log", "--no-merges", "--format=%s", f"{old}..{new}") if old and new else (1, "", "")
    changes = [x.strip() for x in log.splitlines() if x.strip()] if rc == 0 else []
    if not changes and pending.get("subject"):
        changes = [pending["subject"].strip()]
    msg = "The update from GitHub was applied and Nova started up fine."
    if changes:
        msg += "\n\nWhat changed:\n" + "\n".join("• " + c for c in changes)
    msg += "\n\n" + ("Parts updated: " + ", ".join(pending["parts"]) + ". " if pending.get("parts") else "No files changed overall. ")
    return msg + "Student data was backed up first."


def healthcheck():
    pending = lg._read_json(PENDING, None)
    if not pending or pending.get("status") != "checking":
        return 0
    cfg = config()
    wait = float(cfg["health_wait_seconds"]) + float(cfg.get("countdown_seconds", 5)) + 30   # Nova starts after the final checks + countdown
    stopped_flag = os.path.join(SUITE, "data", ".services_stopped")
    end, good = time.time() + wait, 0
    while time.time() < end:
        if os.path.exists(stopped_flag):
            ulog("healthcheck_cancelled", why="services stopped from Nova")
            return 0
        good = good + 1 if _nova_ok() else 0
        if good >= 3:                                   # up and staying up for ~30s
            pending["status"] = "ok"
            pending["confirmed_at"] = datetime.now().isoformat(timespec="seconds")
            _save(PENDING, pending)
            _save(LAST, pending)
            ulog("healthy", new=short(pending["new"]), version=pending.get("version_to"))
            try:
                os.remove(SAVED_NOTE)                   # the update stays: the saved copies stay in the backups folder
            except OSError:
                pass
            lg.alert("info", update_title(pending), update_message(pending))
            return 0
        time.sleep(10)
    head = git("rev-parse", "HEAD")[1]
    if head != pending["new"]:
        ulog("healthcheck_skipped", why="code changed since the update")
        pending["status"] = "unknown"
        _save(PENDING, pending)
        return 0
    ok = rollback(pending["old"], f"Nova didn't start properly on {pending.get('version_to')}")
    pending["status"] = "rolled_back" if ok else "rollback_failed"
    _save(PENDING, pending)
    ulog("restarted_after_rollback", services=_restart_services(pending.get("parts")))
    return 0


def main(argv):
    if "--healthcheck" in argv:
        try:
            return healthcheck()
        except Exception:
            ulog("healthcheck_error", error=traceback.format_exc()[-400:])
            return 0
    resume = argv[argv.index("--resume") + 1] if "--resume" in argv and len(argv) > argv.index("--resume") + 1 else None
    try:
        return run(check_only="--check-only" in argv, resume_from=resume)
    except KeyboardInterrupt:
        out(SHW)
        return 0
    except Exception:
        ulog("error", error=traceback.format_exc()[-600:])
        out(SHW)
        line("The Update Manager hit a problem, so it's starting the current version. (Logged.)", WARN)
        time.sleep(3)
        return 0
    finally:
        try:
            sys.stdout.write(SHW + RST)
            sys.stdout.flush()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
