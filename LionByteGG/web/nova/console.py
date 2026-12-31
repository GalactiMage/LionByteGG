"""Master Terminal (admin-only live server console).

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta
from flask import jsonify, request, session
import json
import os
import platform
import re
import requests
import subprocess
import threading
import time

import arena_db
import booking_db
from suite import restart_notice

from .core import (
    ACTIVITY_LOG_FILE, admin_required, api_auth_required, app, _APP_FILE, BOT_STATUS_FILE, DATA_DIR,
    _is_full_access_user, load_json_file, log_activity,
)
from .music import MUSIC_BOT_API_URL, _music_http
from .ggleap import (
    _arena_active_sessions, get_ggleap_jwt, GGLEAP_BASE_URL, GGLEAP_DAILY_LIMIT, _ggleap_data_fresh,
    _ggleap_get_machines, _ggleap_is_paused, _ggleap_usage, _ggleap_usage_lock, _ggleap_usage_today,
    _pc_snapshot, _secs_since,
)
from .arena_kiosk import (
    _arena_is_open_now, _arena_kiosk_online, _clean_str, load_arena_config, load_arena_signins,
    load_arena_state, save_arena_config, save_arena_state,
)
from .bookings import _bk_time_label
from .settings_hub import _sh_arena_snapshot, _sh_db, _sh_diff, _sh_record, _SH_SECRET_KEYS


# ============ MASTER CONSOLE (admin-only live server console) ============
# Streams the LionByteGG bot's and Nova's mirrored console logs (utils/console_capture.py),
# shows every LionByte service process live, and runs a fixed set of read-only console
# commands. There is deliberately NO arbitrary shell execution from the browser.
try:
    import psutil
except ImportError:  # the console degrades to logs-only without it
    psutil = None

CONSOLE_DIR = os.path.join(DATA_DIR, "console")
CONSOLE_SOURCES = {"lionbytegg": "LionByteGG bot", "nova": "Nova server"}
NOVA_VERSION = "v27.3.1"
app.jinja_env.globals["NOVA_VERSION"] = NOVA_VERSION   # shown in the sidebar, account menu and About Nova
_WS_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(_APP_FILE))))
CONSOLE_SERVICES = [
    {"id": "lionbytegg", "name": "LionByteGG", "role": "Main Discord bot", "match": "main.py", "cwd": os.path.join(_WS_ROOT, "LionByteGG"), "log": "lionbytegg"},
    {"id": "lionshiftgg", "name": "LionShiftGG", "role": "Shift manager bot", "match": "main.py", "cwd": os.path.join(_WS_ROOT, "LionShiftGG")},
    {"id": "boilercraftgg", "name": "BoilerCraftGG", "role": "Minecraft bot", "match": "bot.py", "cwd": os.path.join(_WS_ROOT, "BoilerCraftGG")},
    {"id": "lionbeatsgg", "name": "LionBeatsGG", "role": "Music bot", "match": "index.js", "cwd": os.path.join(_WS_ROOT, "LionBeatsGG", "bot")},
    {"id": "lavalink", "name": "Lavalink", "role": "Audio server", "match": "Lavalink.jar", "cwd": None},
    {"id": "nova", "name": "Nova", "role": "Web dashboard", "self": True, "log": "nova"},
]
_console_procs = {}   # pid -> psutil.Process, kept so cpu_percent() measures between polls

# How "Start LionServices.bat" launches each service (folder + command), so the console
# can start a crashed service the same way: in its own minimized window, wrapped in
# run_forever.bat so it keeps auto-restarting.
CONSOLE_LAUNCH = {
    "lionbytegg":    {"title": "LionByteGG Bot",    "cwd": os.path.join(_WS_ROOT, "LionByteGG"),                 "cmd": ["python", "main.py"]},
    "lionshiftgg":   {"title": "LionShiftGG Bot",   "cwd": os.path.join(_WS_ROOT, "LionShiftGG"),                "cmd": ["python", "main.py"]},
    "boilercraftgg": {"title": "BoilerCraftGG Bot", "cwd": os.path.join(_WS_ROOT, "BoilerCraftGG"),              "cmd": ["python", "bot.py"]},
    "lavalink":      {"title": "Lavalink",          "cwd": os.path.join(_WS_ROOT, "LionBeatsGG", "lavalink"),    "cmd": ["java", "-jar", "Lavalink.jar"]},
    "lionbeatsgg":   {"title": "LionBeatsGG Bot",   "cwd": os.path.join(_WS_ROOT, "LionBeatsGG", "bot"),         "cmd": ["node", "src/index.js"]},
    "nova":          {"title": "Web Dashboard",     "cwd": os.path.join(_WS_ROOT, "LionByteGG", "web"),          "cmd": ["python", "run.py", "--production"]},
}
CONSOLE_RUN_FOREVER = os.path.join(_WS_ROOT, "LionByteGG", "run_forever.bat")
_console_power = {"action": None, "at": 0, "by": ""}      # pending host reboot / shutdown


def _console_supervised(proc):
    """True when the process runs inside run_forever.bat (it'll be restarted if it exits)."""
    try:
        par = proc.parent()
        for _ in range(3):
            if not par:
                break
            if "run_forever" in " ".join(par.cmdline() or []).lower():
                return True
            par = par.parent()
    except Exception:
        pass
    return False


def _console_launch(sid):
    """Start a service in its own minimized window under run_forever.bat."""
    spec = CONSOLE_LAUNCH.get(sid)
    if not spec or not os.path.isdir(spec["cwd"]):
        return False, "don't know how to start this service"
    try:
        env = dict(os.environ)
        env.pop("LIONBYTE_SUPERVISED", None)
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 7                     # SW_SHOWMINNOACTIVE: minimized, don't steal focus
        subprocess.Popen(["cmd.exe", "/k", "title", spec["title"], "&&", "call", CONSOLE_RUN_FOREVER, *spec["cmd"]],
                         cwd=spec["cwd"], env=env, startupinfo=si,
                         creationflags=subprocess.CREATE_NEW_CONSOLE | subprocess.CREATE_NEW_PROCESS_GROUP)
        return True, None
    except Exception as e:
        return False, str(e)


def _console_restart_service(sid):
    """Restart one service. Returns (ok, message)."""
    svc = next((x for x in CONSOLE_SERVICES if x["id"] == sid), None)
    if not svc:
        return False, f"Unknown service '{sid}'."
    proc = _console_find_procs().get(sid)
    if sid == "nova":
        supervised = os.environ.get("LIONBYTE_SUPERVISED") == "1"

        def _bounce():
            time.sleep(restart_notice.SHORT_LEAD_S)   # let this response, and the notice to open pages and TVs, go out first
            if supervised:
                os._exit(3)                     # run_forever.bat starts a fresh Nova in ~5s
            _console_launch("nova")             # unsupervised: a new Nova replaces this one
        restart_notice.announce("nova", restart_notice.SHORT_LEAD_S)
        threading.Thread(target=_bounce, daemon=True).start()
        return True, "Nova is restarting — the console reconnects by itself in about 20 seconds."
    if not proc:
        ok, err = _console_launch(sid)
        return (True, f"{svc['name']} wasn't running — started it.") if ok else (False, f"Couldn't start {svc['name']}: {err}")
    supervised = _console_supervised(proc)
    try:
        for child in proc.children(recursive=True):
            child.kill()
        proc.kill()
    except Exception as e:
        return False, f"Couldn't stop {svc['name']}: {e}"
    if supervised:
        return True, f"{svc['name']} stopped — its watcher restarts it in about 5 seconds."
    ok, err = _console_launch(sid)
    return (True, f"{svc['name']} restarted in a new window.") if ok else (False, f"Stopped {svc['name']} but couldn't start it again: {err}")


def _console_power_cmd(action, seconds, who):
    """Schedule a host reboot / shutdown (Windows 'shutdown' with a countdown)."""
    seconds = max(10, min(600, seconds))
    flag = "/r" if action == "reboot" else "/s"
    msg = f"LionByteGG Nova: server {'restart' if action == 'reboot' else 'shutdown'} requested by {who} from the Master Console"
    r = subprocess.run(["shutdown", flag, "/t", str(seconds), "/c", msg[:500]], capture_output=True, text=True, timeout=15)
    if r.returncode != 0:
        return False, (r.stderr or r.stdout or f"exit code {r.returncode}").strip()
    _console_power.update(action=action, at=time.time() + seconds, by=who)
    restart_notice.announce(action, seconds)
    return True, None


def _console_backup():
    """Consistent copies of every SQLite database (online backup API) into data/backups/<stamp>/.
    Keeps the 10 newest backups."""
    import sqlite3, shutil
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(DATA_DIR, "backups", stamp)
    os.makedirs(dest, exist_ok=True)
    done, total = [], 0
    for d in {DATA_DIR, os.path.join(os.path.dirname(os.path.abspath(_APP_FILE)), "data")}:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".db"):
                continue
            src = sqlite3.connect(os.path.join(d, fn), timeout=10)
            out_name = fn if not any(x[0] == fn for x in done) else f"web-{fn}"
            dst = sqlite3.connect(os.path.join(dest, out_name))
            with dst:
                src.backup(dst)
            dst.close(); src.close()
            size = os.path.getsize(os.path.join(dest, out_name))
            done.append((out_name, size)); total += size
    root = os.path.join(DATA_DIR, "backups")
    olds = sorted(x for x in os.listdir(root) if os.path.isdir(os.path.join(root, x)))
    for old in olds[:-10]:
        shutil.rmtree(os.path.join(root, old), ignore_errors=True)
    return dest, done, total


def _console_quick_fix():
    """Safe, automatic repairs. Returns [(text, cls)]."""
    import sqlite3
    out = []
    add = lambda t, c="": out.append((t, c))
    fixed = warns = 0
    add("Quick Fix — checking everything and repairing what's safe to repair", "head")

    flag = os.path.join(DATA_DIR, ".services_stopped")
    if os.path.exists(flag):
        try:
            os.remove(flag); fixed += 1
            add("  ✓ Cleared the 'Stop Server' flag so crashed services auto-restart again", "ok")
        except OSError as e:
            warns += 1; add(f"  ✗ Couldn't clear the stop flag: {e}", "err")

    procs = _console_find_procs()
    for svc in CONSOLE_SERVICES:
        if svc["id"] in procs:
            continue
        ok, err = _console_launch(svc["id"])
        if ok:
            fixed += 1; add(f"  ✓ {svc['name']} was offline — started it", "ok")
        else:
            warns += 1; add(f"  ✗ {svc['name']} is offline and couldn't be started: {err}", "err")
    if all(x["id"] in procs for x in CONSOLE_SERVICES):
        add("  ✓ All services are running", "ok")

    try:
        if _ggleap_is_paused():
            warns += 1; add("  ! GGLeap is paused (daily budget) — PC data refreshes when it resets", "warn")
        elif not _ggleap_data_fresh():
            get_ggleap_jwt()
            _, err = _ggleap_get_machines(max_age=0, force=True)
            if err:
                warns += 1; add(f"  ! GGLeap data was stale; refresh failed: {err}", "warn")
            else:
                fixed += 1; add("  ✓ GGLeap data was stale — renewed the login and refreshed PCs", "ok")
        else:
            add("  ✓ GGLeap data is fresh", "ok")
    except Exception as e:
        warns += 1; add(f"  ! GGLeap check failed: {e}", "warn")

    bad = 0
    for d in {DATA_DIR, os.path.join(os.path.dirname(os.path.abspath(_APP_FILE)), "data")}:
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if not fn.endswith(".db"):
                continue
            try:
                conn = sqlite3.connect(os.path.join(d, fn), timeout=5)
                res = conn.execute("PRAGMA quick_check").fetchone()[0]
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                conn.execute("PRAGMA optimize")
                conn.close()
                if res != "ok":
                    bad += 1; add(f"  ✗ {fn}: integrity problem — {res}. Run 'backup' and contact an admin.", "err")
            except Exception as e:
                bad += 1; add(f"  ✗ {fn}: {e}", "err")
    warns += bad
    if not bad:
        add("  ✓ Databases pass integrity checks (and were compacted)", "ok")

    try:
        r = _music_http.get(f"{MUSIC_BOT_API_URL}/api/status", timeout=3)
        add("  ✓ Music bot API is answering" if r.ok else f"  ! Music bot API answered HTTP {r.status_code}", "ok" if r.ok else "warn")
        warns += 0 if r.ok else 1
    except Exception:
        warns += 1; add("  ! Music bot API isn't answering (it may still be starting)", "warn")

    h = _console_host()
    if h and h.get("disk_pct", 0) >= 90:
        warns += 1; add(f"  ! Disk is {h['disk_pct']}% full — only {h['disk_free_gb']} GB free", "warn")
    elif h:
        add(f"  ✓ Disk OK — {h['disk_free_gb']} GB free", "ok")

    try:
        a = _console_heartbeats().get("arena", {})
        if a.get("kiosks") and a["kiosks_online"] < a["kiosks"]:
            warns += 1; add(f"  ! {a['kiosks'] - a['kiosks_online']} kiosk(s) offline — check their power / Wi-Fi ('kiosks' for details)", "warn")
    except Exception:
        pass

    if _console_power.get("action") and _console_power["at"] > time.time():
        add(f"  ! A server {_console_power['action']} is scheduled — type 'cancel' to stop it", "warn")
    add(f"Done — {fixed} fixed, {warns} need attention.", "ok" if not warns else "warn")
    return out


def _console_logs_tail_all(n):
    rows = []
    for src in CONSOLE_SOURCES:
        lines, _ = _console_tail(src, n)
        rows += [dict(l, src=src) for l in lines]
    rows.sort(key=lambda l: (l.get("d", ""), l.get("t", "")))
    return rows


def _console_find_procs():
    """{service_id: psutil.Process} for every LionByte service that's running."""
    found = {}
    if not psutil:
        return found
    me = os.getpid()
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            nm = (p.info["name"] or "").lower()
            if not nm.startswith(("python", "node", "java")):
                continue
            cmd = " ".join(p.info["cmdline"] or []).lower()
            for svc in CONSOLE_SERVICES:
                if svc["id"] in found:
                    continue
                if svc.get("self"):
                    if p.pid == me:
                        found[svc["id"]] = p
                        break
                    continue
                if svc["match"].lower() not in cmd:
                    continue
                if svc["cwd"]:
                    try:
                        cwd = p.cwd()
                    except Exception:
                        cwd = ""
                    if os.path.normcase(os.path.normpath(cwd)) != os.path.normcase(os.path.normpath(svc["cwd"])):
                        continue
                found[svc["id"]] = p
                break
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return found


def _console_proc_stats(p):
    proc = _console_procs.get(p.pid)
    first = proc is None
    if first:
        proc = _console_procs[p.pid] = p
    with proc.oneshot():
        cpu = proc.cpu_percent(None) / (psutil.cpu_count() or 1)
        mem = proc.memory_info().rss
        started = proc.create_time()
        threads = proc.num_threads()
    return {"pid": p.pid, "cpu": None if first else round(cpu, 1), "mem_mb": round(mem / 1048576, 1),
            "uptime_s": int(time.time() - started), "threads": threads}


def _console_services():
    procs = _console_find_procs()
    live = {p.pid for p in procs.values()}
    for pid in [k for k in _console_procs if k not in live]:
        _console_procs.pop(pid, None)
    out = []
    for svc in CONSOLE_SERVICES:
        row = {"id": svc["id"], "name": svc["name"], "role": svc["role"], "running": svc["id"] in procs, "log": svc.get("log")}
        if row["running"]:
            try:
                row.update(_console_proc_stats(procs[svc["id"]]))
            except Exception:
                pass
        out.append(row)
    return out


def _console_heartbeats():
    beats = {}
    st = load_json_file(BOT_STATUS_FILE, {}) or {}
    beats["bot"] = {"age_s": _secs_since(st.get("last_update")), "latency_ms": st.get("latency"),
                    "members": st.get("members"), "status": st.get("status")}
    with _ggleap_usage_lock:
        used = int(_ggleap_usage.get("total", 0)) if _ggleap_usage.get("date") == _ggleap_usage_today() else 0
    beats["ggleap"] = {"used": used, "limit": GGLEAP_DAILY_LIMIT, "fresh": bool(_ggleap_data_fresh())}
    try:
        cfg, state = load_arena_config(), load_arena_state()
        kids = list(cfg.get("kiosks", {}))
        beats["arena"] = {"open": _arena_is_open_now(cfg), "kiosks": len(kids),
                          "kiosks_online": sum(1 for k in kids if _arena_kiosk_online(state, k)[0]),
                          "sessions": len(_arena_active_sessions())}
    except Exception as e:
        beats["arena"] = {"error": str(e)}
    logs = {}
    for src in CONSOLE_SOURCES:
        path = os.path.join(CONSOLE_DIR, f"{src}.log")
        if os.path.exists(path):
            logs[src] = {"size": os.path.getsize(path), "age_s": int(time.time() - os.path.getmtime(path))}
    beats["logs"] = logs
    return beats


def _console_host():
    if not psutil:
        return {}
    vm = psutil.virtual_memory()
    du = psutil.disk_usage(_WS_ROOT)
    return {"cpu": psutil.cpu_percent(None), "cores": psutil.cpu_count(), "ram_pct": vm.percent,
            "ram_used_gb": round(vm.used / 1073741824, 1), "ram_total_gb": round(vm.total / 1073741824, 1),
            "disk_pct": du.percent, "disk_free_gb": round(du.free / 1073741824, 1),
            "boot_s": int(time.time() - psutil.boot_time()), "host": platform.node(),
            "python": platform.python_version(), "os": f"{platform.system()} {platform.release()}"}


@app.route('/api/console/overview')
@api_auth_required
@admin_required
def api_console_overview():
    pw = dict(_console_power) if _console_power.get("action") and _console_power["at"] > time.time() else None
    if pw:
        pw["in_s"] = int(pw["at"] - time.time())
    resp = jsonify({"success": True, "services": _console_services(), "host": _console_host(),
                    "beats": _console_heartbeats(), "version": NOVA_VERSION, "power": pw,
                    "server_time": datetime.now().isoformat(timespec="seconds")})
    resp.headers["Cache-Control"] = "no-store"
    return resp


_CONSOLE_LINE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) (OUT|ERR|SYS) ?(.*)$")


def _console_parse(text):
    lines = []
    for raw in text.splitlines():
        m = _CONSOLE_LINE_RE.match(raw)
        if m:
            lines.append({"t": m.group(1)[11:], "d": m.group(1)[:10], "lvl": m.group(2), "text": m.group(3)})
        elif raw.strip():
            lines.append({"t": "", "d": "", "lvl": "OUT", "text": raw})
    return lines


def _console_tail(src, max_lines):
    path = os.path.join(CONSOLE_DIR, f"{src}.log")
    if not os.path.exists(path):
        return [], 0
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        start = max(0, size - 160 * 1024)
        f.seek(start)
        data = f.read()
    if start:
        data = data.split(b"\n", 1)[-1]
    return _console_parse(data.decode("utf-8", "replace"))[-max_lines:], size


@app.route('/api/console/logs')
@api_auth_required
@admin_required
def api_console_logs():
    """New console lines since `offset` (byte position). offset=-1 → the recent tail."""
    src = request.args.get("source", "lionbytegg")
    if src not in CONSOLE_SOURCES:
        return jsonify({"success": False, "error": "Unknown source"}), 400
    path = os.path.join(CONSOLE_DIR, f"{src}.log")
    if not os.path.exists(path):
        return jsonify({"success": True, "lines": [], "offset": 0, "missing": True})
    try:
        offset = int(request.args.get("offset", -1))
    except ValueError:
        offset = -1
    size = os.path.getsize(path)
    if offset < 0 or offset > size:  # first load, or the file was trimmed since last poll
        lines, end = _console_tail(src, 500)
        resp = jsonify({"success": True, "lines": lines, "offset": end, "reset": True})
    else:
        with open(path, "rb") as f:
            f.seek(offset)
            data = f.read(512 * 1024)
        cut = data.rfind(b"\n")
        data = data[:cut + 1] if cut >= 0 else b""  # only hand back complete lines
        resp = jsonify({"success": True, "lines": _console_parse(data.decode("utf-8", "replace")),
                        "offset": offset + len(data)})
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _fmt_dur(s):
    if s is None:
        return "—"
    s = int(s)
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{d}d {h}h" if d else (f"{h}h {m}m" if h else (f"{m}m {s}s" if m else f"{s}s"))


def _console_cmd(line):
    """Run one whitelisted, read-only console command. Returns [(text, cls), ...]."""
    from .guide import _nova_guide_user
    parts = line.strip().split()
    if not parts:
        return []
    cmd, args = parts[0].lower(), parts[1:]
    out = []
    add = lambda text, cls="": out.append((text, cls))

    if cmd in ("help", "?"):
        add("Available commands", "head")
        for name, desc in [
            ("status", "Every LionByte service — running state, PID, CPU, memory, uptime"),
            ("health", "Full health check: services, bot heartbeat, GGLeap, arena, databases"),
            ("bot", "LionByteGG bot heartbeat — latency, members, last sync"),
            ("ggleap", "GGLeap API budget used today and data freshness"),
            ("pcs", "Live PC counts from the shared GGLeap cache"),
            ("arena", "Arena open state, kiosks online, active sessions"),
            ("db", "Database files, sizes and integrity check"),
            ("sys", "Host machine — CPU, RAM, disk, uptime"),
            ("logs <lionbytegg|nova> [n]", "Print the last n console lines (default 25)"),
            ("jobs", "Bot job queue summary"),
            ("whoami", "Your Nova account"),
            ("version", "Nova and runtime versions"),
            ("", ""),
            ("— Investigate —", None),
            ("errors [n]", "Most recent errors from every console (default 20)"),
            ("grep <text>", "Search the bot and Nova console output"),
            ("top", "Heaviest processes on the server (memory / CPU time)"),
            ("net", "Internet, Discord, GGLeap and music-bot reachability with timings"),
            ("ports", "Which ports each service is listening on"),
            ("kiosks", "Every kiosk — online state and last check-in"),
            ("sessions", "Who is on which PC right now"),
            ("bookings", "Today's online bookings"),
            ("music", "Music bot — players, listeners, connection"),
            ("env", "Which settings are configured (values hidden)"),
            ("uptime", "Nova and host uptime"),
            ("", ""),
            ("stats", "Today's check-ins, sessions, bookings, incidents"),
            ("activity [n] [text]", "Recent Nova activity log — who did what"),
            ("who <name|email>", "Look up an arena visitor — visits, last seen, ban/watch"),
            ("pc <name>", "One station's live status, who's on it, lock state"),
            ("flags [n]", "Recent sign-in flags (bans, name mismatches, limits)"),
            ("incidents [all]", "Open incident reports"),
            ("wellness", "Active wellness checks"),
            ("changes [n]", "Recent settings changes"),
            ("get <path>", "Read an arena setting, e.g. get signin_guard"),
            ("backups · disk · time", "Backup list, biggest data files, server clock"),
            ("", ""),
            ("— Control —", None),
            ("arena open|close", "Flip the arena master switch"),
            ("announce <text>|off", "Set or clear the kiosk announcement banner"),
            ("kiosk reload|unlock <id|all>", "Reload or unlock kiosks remotely"),
            ("signage reload", "Reload every signage TV"),
            ("", ""),
            ("— Fix —", None),
            ("fix", "Quick Fix: restart crashed services, refresh GGLeap, repair databases…"),
            ("restart <service|all>", "Restart a service (lionbytegg, lionshiftgg, boilercraftgg, lionbeatsgg, lavalink, nova)"),
            ("start <service>", "Start a service that isn't running"),
            ("backup", "Back up every database to data/backups (keeps the last 10)"),
            ("", ""),
            ("— Power (server machine) —", None),
            ("reboot [seconds]", "Restart the whole server machine after a countdown (default 60s)"),
            ("shutdown [seconds]", "Turn the server machine off after a countdown (default 60s)"),
            ("cancel", "Cancel a scheduled reboot / shutdown"),
            ("", ""),
            ("clear", "Clear the console   ·   exit  close it"),
        ]:
            if desc is None:
                add(name, "head")
            elif not name:
                add("")
            else:
                add(f"  {name:<28}{desc}")
        add("Reboot and shutdown ask for confirmation first and can be cancelled during the countdown.", "dim")
        return out

    if cmd == "status":
        add(f"{'SERVICE':<15}{'STATE':<10}{'PID':<8}{'CPU':>6}{'MEMORY':>11}{'UPTIME':>11}", "head")
        for s in _console_services():
            if s["running"]:
                cpu = "…" if s.get("cpu") is None else f"{s['cpu']}%"
                add(f"{s['name']:<15}{'online':<10}{s.get('pid', ''):<8}{cpu:>6}{str(s.get('mem_mb', '')) + ' MB':>11}{_fmt_dur(s.get('uptime_s')):>11}", "ok")
            else:
                add(f"{s['name']:<15}{'offline':<10}{'—':<8}{'—':>6}{'—':>11}{'—':>11}", "err")
        return out

    if cmd == "bot":
        b = _console_heartbeats()["bot"]
        age = b.get("age_s")
        cls = "ok" if age is not None and age < 120 else "warn"
        add(f"Heartbeat   {_fmt_dur(age)} ago" if age is not None else "Heartbeat   never", cls)
        add(f"Latency     {b.get('latency_ms', '—')} ms")
        add(f"Members     {b.get('members', '—')}")
        add(f"Status      {b.get('status', '—')}")
        return out

    if cmd == "ggleap":
        g = _console_heartbeats()["ggleap"]
        pct = round(g["used"] / g["limit"] * 100, 1) if g["limit"] else 0
        add(f"API calls today  {g['used']:,} / {g['limit']:,}  ({pct}%)", "ok" if pct < 80 else "warn")
        add(f"Shared cache     {'fresh' if g['fresh'] else 'stale'}", "ok" if g["fresh"] else "warn")
        return out

    if cmd == "pcs":
        snap = _pc_snapshot()
        c = snap["counts"]
        add(f"Available {c['available']}   In use {c['in_use']}   Reserved {c['reserved']}   Offline {c['offline']}   Disabled {c['disabled']}   Total {c['total']}", "ok")
        if snap.get("stale"):
            add(f"Data is stale ({snap.get('data_age')}s old) — GGLeap may be slow or rate-limited.", "warn")
        return out

    if cmd == "arena" and not args:
        a = _console_heartbeats()["arena"]
        if a.get("error"):
            add(a["error"], "err")
            return out
        add(f"Arena        {'OPEN' if a['open'] else 'CLOSED'}", "ok" if a["open"] else "dim")
        add(f"Kiosks       {a['kiosks_online']}/{a['kiosks']} online", "ok" if a["kiosks_online"] == a["kiosks"] else "warn")
        add(f"Sessions     {a['sessions']} active")
        return out

    if cmd == "db":
        import sqlite3
        dirs = [DATA_DIR, os.path.join(os.path.dirname(os.path.abspath(_APP_FILE)), "data")]
        add(f"{'DATABASE':<34}{'SIZE':>10}  CHECK", "head")
        for d in dirs:
            if not os.path.isdir(d):
                continue
            for fn in sorted(os.listdir(d)):
                if not fn.endswith(".db"):
                    continue
                path = os.path.join(d, fn)
                try:
                    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=3)
                    res = conn.execute("PRAGMA quick_check").fetchone()[0]
                    conn.close()
                except Exception as e:
                    res = f"error: {e}"
                size = os.path.getsize(path)
                rel = os.path.relpath(path, _WS_ROOT)
                add(f"{rel:<34}{size / 1024:>8.0f}KB  {res}", "ok" if res == "ok" else "err")
        return out

    if cmd == "sys":
        h = _console_host()
        if not h:
            add("psutil isn't installed on the server.", "err")
            return out
        add(f"Host     {h['host']}  ·  {h['os']}  ·  Python {h['python']}")
        add(f"CPU      {h['cpu']}% across {h['cores']} cores", "ok" if h["cpu"] < 80 else "warn")
        add(f"Memory   {h['ram_used_gb']} / {h['ram_total_gb']} GB  ({h['ram_pct']}%)", "ok" if h["ram_pct"] < 85 else "warn")
        add(f"Disk     {h['disk_free_gb']} GB free  ({h['disk_pct']}% used)", "ok" if h["disk_pct"] < 90 else "warn")
        add(f"Uptime   {_fmt_dur(h['boot_s'])} since last reboot")
        return out

    if cmd == "logs":
        src = (args[0].lower() if args else "lionbytegg")
        if src not in CONSOLE_SOURCES:
            add(f"Unknown log '{src}'. Try: {', '.join(CONSOLE_SOURCES)}", "err")
            return out
        try:
            n = max(1, min(200, int(args[1]))) if len(args) > 1 else 25
        except ValueError:
            n = 25
        lines, _ = _console_tail(src, n)
        if not lines:
            add(f"No console output captured yet for {CONSOLE_SOURCES[src]}.", "warn")
        for ln in lines:
            add(f"{ln['t']}  {ln['text']}", "err" if ln["lvl"] == "ERR" else "")
        return out

    if cmd == "jobs":
        jobs = load_json_file(os.path.join(DATA_DIR, "job_progress.json"), {}) or {}
        counts = {}
        for j in jobs.values():
            counts[j.get("status", "?")] = counts.get(j.get("status", "?"), 0) + 1
        add("  ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "No jobs recorded.")
        running = [k for k, j in jobs.items() if j.get("status") in ("running", "in_progress")]
        add(f"{len(running)} running right now — don't restart the bot until this is 0." if running else "Nothing running — safe to restart the bot.",
            "warn" if running else "ok")
        return out

    if cmd == "whoami":
        name, _ = _nova_guide_user()
        du = session.get("dashboard_user") or {}
        add(f"{name}  (@{du.get('username', 'legacy')})  ·  {'Admin' if _is_full_access_user() else du.get('group_name', 'User')}")
        return out

    if cmd == "version":
        add(f"Nova {NOVA_VERSION}  ·  Python {platform.python_version()}  ·  Flask {__import__('flask').__version__}")
        return out

    if cmd == "health":
        add("Running health check…", "head")
        for s in _console_services():
            add(f"  {'✓' if s['running'] else '✗'} {s['name']:<15}{'running' if s['running'] else 'NOT RUNNING'}", "ok" if s["running"] else "err")
        beats = _console_heartbeats()
        age = beats["bot"].get("age_s")
        add(f"  {'✓' if age is not None and age < 120 else '!'} Bot heartbeat   {_fmt_dur(age)} ago" if age is not None else "  ! Bot heartbeat   never", "ok" if age is not None and age < 120 else "warn")
        g = beats["ggleap"]
        add(f"  {'✓' if g['fresh'] else '!'} GGLeap cache    {'fresh' if g['fresh'] else 'stale'} · {g['used']:,}/{g['limit']:,} calls", "ok" if g["fresh"] else "warn")
        a = beats.get("arena", {})
        if "kiosks" in a:
            add(f"  {'✓' if a['kiosks_online'] == a['kiosks'] else '!'} Kiosks          {a['kiosks_online']}/{a['kiosks']} online", "ok" if a["kiosks_online"] == a["kiosks"] else "warn")
        for ln, cls in _console_cmd("db")[1:]:
            add("  " + ("✓ " if cls == "ok" else "✗ ") + ln.strip(), cls)
        add("Health check complete.", "head")
        return out

    who = _nova_guide_user()[0]

    if cmd in ("fix", "quickfix", "repair"):
        out.extend(_console_quick_fix())
        return out

    if cmd in ("restart", "start"):
        if not args:
            add(f"Usage: {cmd} <service>   services: {', '.join(x['id'] for x in CONSOLE_SERVICES)}" + ("  (or 'all')" if cmd == "restart" else ""), "warn")
            return out
        target = args[0].lower()
        alias = {"bot": "lionbytegg", "main": "lionbytegg", "shift": "lionshiftgg", "minecraft": "boilercraftgg",
                 "music": "lionbeatsgg", "web": "nova", "dashboard": "nova", "audio": "lavalink"}
        target = alias.get(target, target)
        ids = [x["id"] for x in CONSOLE_SERVICES]
        if target == "all" and cmd == "restart":
            targets = [i for i in ids if i != "nova"] + ["nova"]   # Nova last: it drops this connection
        elif target in ids:
            targets = [target]
        else:
            add(f"Unknown service '{args[0]}'. Try: {', '.join(ids)}", "err")
            return out
        if "lionbytegg" in targets and "--force" not in args:
            jobs = load_json_file(os.path.join(DATA_DIR, "job_progress.json"), {}) or {}
            running = [k for k, j in jobs.items() if j.get("status") in ("running", "in_progress")]
            if running:
                add(f"The LionByteGG bot has {len(running)} job(s) running — restarting now would interrupt them.", "warn")
                add(f"Wait for them to finish ('jobs'), or run '{line.strip()} --force'.", "dim")
                return out
        procs = _console_find_procs()
        for t in targets:
            if cmd == "start" and t in procs:
                add(f"{t} is already running (pid {procs[t].pid}). Use 'restart {t}' instead.", "warn")
                continue
            ok, msg = _console_restart_service(t)
            add(("✓ " if ok else "✗ ") + msg, "ok" if ok else "err")
            log_activity(action="console_service_restart", category="admin", details=f"{who}: {cmd} {t} — {msg}", success=ok)
        return out

    if cmd in ("reboot", "shutdown", "poweroff"):
        action = "reboot" if cmd == "reboot" else "shutdown"
        nums = [a for a in args if a.isdigit()]
        secs = int(nums[0]) if nums else 60
        if "confirm" not in [a.lower() for a in args]:
            add(f"This will {'RESTART' if action == 'reboot' else 'TURN OFF'} the whole server machine — every bot, Nova, the kiosks' server and signage go down.", "warn")
            add(f"To go ahead type:  {cmd} confirm {secs}     (cancel any time during the countdown with 'cancel')", "dim")
            return out
        ok, err = _console_power_cmd(action, secs, who)
        if not ok:
            add(f"✗ Windows refused the {action}: {err}", "err")
            return out
        when = (datetime.now() + timedelta(seconds=max(10, min(600, secs)))).strftime("%I:%M:%S %p").lstrip("0")
        add(f"✓ Server {action} scheduled for {when} ({max(10, min(600, secs))}s).", "warn")
        add("Type 'cancel' to stop it.", "dim")
        log_activity(action=f"console_{action}", category="admin", details=f"{who} scheduled a server {action} from the Master Console", success=True)
        if action == "shutdown":
            add("Nobody can turn the server back on from Nova — someone has to press its power button.", "warn")
        return out

    if cmd in ("cancel", "abort"):
        r = subprocess.run(["shutdown", "/a"], capture_output=True, text=True, timeout=10)
        pending = _console_power.get("action")
        _console_power.update(action=None, at=0, by="")
        if r.returncode == 0:
            restart_notice.clear()
            add(f"✓ Cancelled the scheduled {pending or 'reboot/shutdown'}.", "ok")
            log_activity(action="console_power_cancel", category="admin", details=f"{who} cancelled a scheduled server {pending}", success=True)
        else:
            add("Nothing was scheduled.", "dim")
        return out

    if cmd == "backup":
        dest, files, total = _console_backup()
        for fn, size in files:
            add(f"  ✓ {fn:<28}{size / 1024:>9.0f} KB", "ok")
        add(f"Backed up {len(files)} database(s), {total / 1048576:.1f} MB → {os.path.relpath(dest, _WS_ROOT)}", "head")
        log_activity(action="console_backup", category="admin", details=f"{who} backed up the databases", success=True)
        return out

    if cmd == "errors":
        n = int(args[0]) if args and args[0].isdigit() else 20
        # Python logging writes every level to stderr, so match on the text, not the stream.
        rx = re.compile(r"traceback|exception|\berror\b|failed|critical", re.I)
        rows = [l for l in _console_logs_tail_all(1500) if rx.search(l["text"] or "") and "[SLOW]" not in (l["text"] or "")]
        if not rows:
            add("No errors in the recent console output. 🎉", "ok")
        for l in rows[-n:]:
            add(f"{l.get('d', '')[5:]} {l['t']}  {'BOT ' if l['src'] == 'lionbytegg' else 'NOVA'}  {l['text'][:220]}", "err")
        return out

    if cmd in ("grep", "find", "search"):
        q = " ".join(args).strip().lower()
        if not q:
            add("Usage: grep <text>", "warn")
            return out
        rows = [l for l in _console_logs_tail_all(3000) if q in (l["text"] or "").lower()]
        add(f"{len(rows)} match(es) for '{q}'" + (" — showing the last 60" if len(rows) > 60 else ""), "head")
        for l in rows[-60:]:
            add(f"{l.get('d', '')[5:]} {l['t']}  {'BOT ' if l['src'] == 'lionbytegg' else 'NOVA'}  {l['text'][:220]}", "err" if l["lvl"] == "ERR" else "")
        return out

    if cmd == "top":
        rows = []
        for pr in psutil.process_iter(["pid", "name", "memory_info", "cpu_times"]):
            try:
                mi, ct = pr.info["memory_info"], pr.info["cpu_times"]
                rows.append((pr.info["name"] or "?", pr.info["pid"], mi.rss if mi else 0, (ct.user + ct.system) if ct else 0))
            except Exception:
                continue
        mine = {pr.pid: sid for sid, pr in _console_find_procs().items()}
        add(f"{'PROCESS':<26}{'PID':>7}{'MEMORY':>11}{'CPU TIME':>12}  SERVICE", "head")
        for name, pid, rss, cpu in sorted(rows, key=lambda r: -r[2])[:12]:
            add(f"{name[:25]:<26}{pid:>7}{rss / 1048576:>8.0f} MB{_fmt_dur(cpu):>12}  {mine.get(pid, '')}", "ok" if pid in mine else "")
        return out

    if cmd in ("net", "ping"):
        import concurrent.futures as _cf
        targets = [("Internet (Google)", "https://www.google.com/generate_204"), ("Discord API", "https://discord.com/api/v10/gateway"),
                   ("GGLeap API", GGLEAP_BASE_URL.rsplit("/", 1)[0] + "/"), ("Music bot", f"{MUSIC_BOT_API_URL}/api/status")]

        def _probe(t):
            t0 = time.time()
            try:
                r = (_music_http if t[0] == "Music bot" else requests).get(t[1], timeout=5)
                return t[0], int((time.time() - t0) * 1000), r.status_code, None
            except Exception as e:
                return t[0], int((time.time() - t0) * 1000), None, type(e).__name__
        with _cf.ThreadPoolExecutor(4) as ex:
            for name, ms, code, err in ex.map(_probe, targets):
                if err:
                    add(f"  ✗ {name:<20}{'unreachable':<14}{err}", "err")
                else:
                    add(f"  ✓ {name:<20}{str(ms) + ' ms':<14}HTTP {code}", "ok" if ms < 800 else "warn")
        return out

    if cmd == "ports":
        names = {pr.pid: sid for sid, pr in _console_find_procs().items()}
        try:
            conns = [c for c in psutil.net_connections(kind="inet") if c.status == psutil.CONN_LISTEN and c.pid in names]
        except Exception as e:
            add(f"Couldn't read network ports: {e}", "err")
            return out
        seen = set()
        add(f"{'SERVICE':<16}{'ADDRESS':<24}PID", "head")
        for c in sorted(conns, key=lambda c: (names[c.pid], c.laddr.port)):
            key = (names[c.pid], c.laddr.port)
            if key in seen:
                continue
            seen.add(key)
            add(f"{names[c.pid]:<16}{c.laddr.ip + ':' + str(c.laddr.port):<24}{c.pid}", "ok")
        if not conns:
            add("No listening ports found for LionByte services.", "warn")
        return out

    if cmd == "kiosks":
        cfg, state = load_arena_config(), load_arena_state()
        add(f"{'KIOSK':<24}{'STATE':<10}LAST SEEN", "head")
        for kid, k in (cfg.get("kiosks") or {}).items():
            online, ls = _arena_kiosk_online(state, kid)
            age = _secs_since(ls) if ls else None
            add(f"{(k.get('label') or kid)[:23]:<24}{'online' if online else 'OFFLINE':<10}{(_fmt_dur(age) + ' ago') if age is not None else 'never'}", "ok" if online else "err")
        return out

    if cmd == "sessions":
        rows = _arena_active_sessions()
        if not rows:
            add("Nobody is on a PC right now.", "dim")
        for r in rows:
            started = r.get("started_at")
            mins = (_secs_since(started) or 0) // 60 if started else None
            add(f"{(r.get('machine') or '')[:14]:<15}{(r.get('name') or 'Unknown')[:26]:<27}{r.get('status', ''):<10}{(str(mins) + ' min') if mins is not None else ''}")
        add(f"{len(rows)} active", "head")
        return out

    if cmd == "bookings":
        d0 = datetime.combine(datetime.now().date(), datetime.min.time())
        rows = booking_db.list_range(int(d0.timestamp()), int(d0.timestamp()) + 86400, kind="personal", include_code=False)
        if not rows:
            add("No online bookings today.", "dim")
        for b in sorted(rows, key=lambda b: b["start_ts"]):
            add(f"{_bk_time_label(b['start_ts']):>8}  {(b.get('machine_name') or '')[:14]:<15}{(b.get('name') or '')[:24]:<25}{b['status']}",
                "ok" if b["status"] in ("checked_in", "completed") else "warn" if b["status"] == "booked" else "dim")
        return out

    if cmd == "music":
        try:
            m = _music_http.get(f"{MUSIC_BOT_API_URL}/api/status", timeout=4).json()
            players = m.get("players", []) or []
            add(f"Music bot   {m.get('status', 'online')}", "ok")
            add(f"Players     {len(players)} active · {sum(p.get('listenerCount', 1) for p in players)} listening")
            for pl in players[:8]:
                t = pl.get("track") or pl.get("current") or {}
                add(f"  ♪ {(t.get('title') or 'idle')[:60]}", "dim")
        except Exception as e:
            add(f"Music bot isn't answering: {type(e).__name__}", "err")
        return out

    if cmd == "env":
        keys = ["DISCORD_BOT_TOKEN", "GGLEAP_AUTH_TOKEN_STATUS", "GGLEAP_AUTH_TOKEN_GAMES", "SECURITY_CODE", "MUSIC_BOT_API_KEY",
                "MUSIC_BOT_API_URL", "NOVA_PUBLIC_URL", "NOVA_THREADS", "NOVA_SECURE_COOKIES", "FLASK_SECRET_KEY", "NOVA_PUID_PEPPER"]
        for k in keys:
            v = os.environ.get(k)
            add(f"  {'✓' if v else '·'} {k:<28}{'set' if v else 'not set'}", "ok" if v else "dim")
        add("Values are never shown here. Edit the .env file (or Bot Settings) to change them.", "dim")
        return out

    if cmd == "uptime":
        me = psutil.Process(os.getpid())
        add(f"Nova     up {_fmt_dur(time.time() - me.create_time())}   (pid {me.pid})")
        add(f"Server   up {_fmt_dur(time.time() - psutil.boot_time())}")
        return out

    # ───────────── Extra commands (v2) ─────────────
    def _ts_short(iso):
        try:
            dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
            if dt.tzinfo:
                dt = dt.astimezone().replace(tzinfo=None)
            return dt.strftime("%m-%d %H:%M")
        except Exception:
            return str(iso or "")[:16]

    def _arena_write(mutate, label):
        before = _sh_arena_snapshot()
        cfg = load_arena_config()
        mutate(cfg)
        save_arena_config(cfg)
        _sh_record("Arena", _sh_diff(before, _sh_arena_snapshot()), "terminal")
        log_activity(action="console_arena_change", category="admin", details=f"{who}: {label} (Master Terminal)", success=True)

    if cmd in ("services", "ps"):
        return _console_cmd("status")

    if cmd == "time":
        now = datetime.now().astimezone()
        add(f"Server time   {now.strftime('%A %b %d %Y  %I:%M:%S %p').replace(' 0', ' ')}  ({now.tzname()}, UTC{now.strftime('%z')})")
        cfg = load_arena_config()
        add(f"Arena is      {'OPEN' if _arena_is_open_now(cfg) else 'CLOSED'} right now", "ok" if _arena_is_open_now(cfg) else "dim")
        return out

    if cmd == "stats":
        today = datetime.now().strftime("%Y-%m-%d")
        recs = [r for r in load_arena_signins() if (r.get("signed_in_at") or "")[:10] == today]
        uniq = len({(r.get("email") or r.get("name") or "").lower() for r in recs})
        add(f"Today ({today})", "head")
        add(f"  Check-ins        {len(recs)}  ({uniq} unique)", "ok")
        add(f"  On a PC now      {len(_arena_active_sessions())}")
        try:
            d0 = datetime.combine(datetime.now().date(), datetime.min.time())
            bks = booking_db.list_range(int(d0.timestamp()), int(d0.timestamp()) + 86400, kind="personal", include_code=False)
            add(f"  Bookings today   {len(bks)}  ({sum(1 for b in bks if b['status'] in ('checked_in', 'completed'))} checked in)")
        except Exception:
            pass
        try:
            add(f"  Open incidents   {sum(1 for i in arena_db.list_incidents(500) if i['status'] == 'open')}")
            add(f"  Wellness checks  {len(arena_db.list_active_wellness_checks())} active")
        except Exception:
            pass
        return out

    if cmd in ("activity", "audit"):
        n = next((int(a) for a in args if a.isdigit()), 25)
        q = " ".join(a for a in args if not a.isdigit()).lower()
        rows = load_json_file(ACTIVITY_LOG_FILE, []) or []
        rows = sorted(rows, key=lambda r: r.get("timestamp") or "")
        if q:
            rows = [r for r in rows if q in json.dumps(r, default=str).lower()]
        add(f"{'WHEN':<13}{'WHO':<18}{'ACTION':<26}DETAILS", "head")
        for r in rows[-min(n, 200):]:
            u = (r.get("user") or {}).get("name") or "System"
            add(f"{_ts_short(r.get('timestamp')):<13}{u[:17]:<18}{(r.get('action') or '')[:25]:<26}{(r.get('details') or '')[:140]}",
                "" if r.get("success", True) else "err")
        if not rows:
            add("Nothing matches.", "dim")
        return out

    if cmd in ("who", "student", "lookup"):
        q = " ".join(args).strip()
        if len(q) < 2:
            add("Usage: who <name or email>", "warn")
            return out
        rows = arena_db.list_students(q, limit=5000)[:15]
        if not rows:
            add(f"No arena visitor matches '{q}'.", "dim")
        for s in rows:
            w = arena_db.watchlist_get(s["email"]) if s.get("email") else None
            tag = f"  [{(w.get('mode') or 'watch').upper()}]" if w else ""
            add(f"{(s['name'] or '?')[:26]:<27}{(s['email'] or '')[:30]:<31}{s['visits']:>4} visits   last {_ts_short(s['last_at'])}{tag}",
                "err" if w and w.get("mode") == "ban" else "warn" if w else "ok")
            if s.get("notes"):
                add(f"    {s['notes']} staff note(s) on file", "dim")
        return out

    if cmd in ("pc", "station"):
        q = " ".join(args).strip().lower()
        snap = _pc_snapshot()
        if not q:
            add("Usage: pc <name>   e.g. pc island 3 s2", "warn")
            return out
        hits = [m for m in snap["machines"] if q.replace(" ", "") in (m["machine"] or "").lower().replace(" ", "")]
        if not hits:
            add(f"No station matches '{q}'.", "dim")
        for m in hits[:12]:
            cls = {"available": "ok", "active": "warn", "reserved": "warn", "offline": "err", "disabled": "err"}.get(m["seat_status"], "")
            add(f"{m['machine']:<18}{m['seat_status']:<11}{'locked' if m['locked'] else 'unlocked':<10}{(m.get('name') or '')[:26]:<27}"
                + (f"{(m.get('session_secs') or 0) // 60} min" if m.get("session_secs") else ""), cls)
            if m.get("disabled"):
                add(f"    out of service since {_ts_short(m.get('disabled_since'))} by {m.get('disabled_by') or '?'}", "dim")
        return out

    if cmd == "flags":
        n = int(args[0]) if args and args[0].isdigit() else 15
        rows = arena_db.recent_flags(n)
        if not rows:
            add("No recent sign-in flags.", "ok")
        for f in rows:
            add(f"{_ts_short(f.get('at') or f.get('created_at')):<13}{(f.get('kind') or '')[:14]:<15}{(f.get('name') or '')[:22]:<23}{(f.get('reason') or '')[:90]}",
                "err" if f.get("severity") == "high" else "warn" if f.get("severity") == "med" else "")
        return out

    if cmd in ("incidents", "reports"):
        rows = [i for i in arena_db.list_incidents(300) if "all" in args or i["status"] == "open"]
        add(f"{len(rows)} {'' if 'all' in args else 'open '}incident report(s)", "head")
        for i in rows[:25]:
            add(f"#{i['id']:<5}{_ts_short(i['created_at']):<13}{i['severity']:<8}{i['title'][:44]:<45}{i['involved_name'][:22]}",
                "err" if i["severity"] in ("high", "critical") else "warn" if i["severity"] == "medium" else "")
        return out

    if cmd == "wellness":
        rows = arena_db.list_active_wellness_checks()
        if not rows:
            add("No active wellness checks.", "ok")
        for w in rows:
            add(f"{w['machine_name'][:16]:<17}{w['student_name'][:24]:<25}{w['tier']:<9}{w['status']:<12}due {_ts_short(w['due_at'])}",
                "err" if w["status"] in ("overdue", "locked") else "warn")
        return out

    if cmd in ("changes", "settings-history"):
        n = int(args[0]) if args and args[0].isdigit() else 20
        try:
            with _sh_db() as conn:
                rows = [dict(r) for r in conn.execute("SELECT * FROM settings_history ORDER BY id DESC LIMIT ?", (n,)).fetchall()]
        except Exception as e:
            add(f"Couldn't read history: {e}", "err")
            return out
        if not rows:
            add("No settings changes recorded yet.", "dim")
        for r in reversed(rows):
            add(f"{_ts_short(r['at']):<13}{(r['user'] or '')[:16]:<17}{r['area']:<12}{r['path'][:38]:<39}{(r['old'] or '')[:18]} → {(r['new'] or '')[:30]}")
        return out

    if cmd == "get":
        path = (args[0] if args else "").strip(".")
        cfg = load_arena_config()
        cfg.pop("watchlist", None)
        val = cfg
        for k in [p for p in path.split(".") if p]:
            val = val.get(k) if isinstance(val, dict) else None
        if path.split(".")[-1] in _SH_SECRET_KEYS:
            val = "(hidden)"
        if val is None and path:
            add(f"No arena setting at '{path}'.", "err")
        elif isinstance(val, dict):
            add(f"arena.{path or '(root)'} has {len(val)} keys:", "head")
            for k, v in val.items():
                if k in ("disclaimers", "signage", "booking", "kiosks", "day_hours") or isinstance(v, (dict, list)):
                    add(f"  {k:<28}{type(v).__name__} ({len(v)})", "dim")
                else:
                    add(f"  {k:<28}{'(hidden)' if k in _SH_SECRET_KEYS else json.dumps(v)}")
        else:
            add(f"arena.{path} = {json.dumps(val, default=str)[:400]}", "ok")
        add("Change settings at /settings", "dim")
        return out

    if cmd == "arena" and args and args[0].lower() in ("open", "close", "on", "off"):
        on = args[0].lower() in ("open", "on")
        _arena_write(lambda c: c.__setitem__("open", on), f"arena master switch {'ON' if on else 'OFF'}")
        add(f"✓ Arena master switch is now {'ON — kiosks follow the weekly hours' if on else 'OFF — every kiosk is closed'}.", "ok" if on else "warn")
        return out

    if cmd in ("announce", "announcement"):
        txt = " ".join(args).strip()
        if not txt:
            a = load_arena_config().get("announcement") or {}
            add(f"Announcement is {'ON' if a.get('enabled') else 'OFF'}: {a.get('text') or '(no text)'}", "ok" if a.get("enabled") else "dim")
            add("Usage: announce <text>   ·   announce off", "dim")
            return out
        if txt.lower() in ("off", "clear", "stop"):
            _arena_write(lambda c: c.setdefault("announcement", {}).__setitem__("enabled", False), "kiosk announcement off")
            add("✓ Kiosk announcement turned off.", "ok")
            return out
        def _m(c):
            a = c.setdefault("announcement", {})
            a.update(enabled=True, text=_clean_str(txt, 200))
        _arena_write(_m, f"kiosk announcement: {txt[:80]}")
        add(f"✓ Every kiosk now shows: {txt[:200]}", "ok")
        return out

    if cmd == "kiosk":
        sub = (args[0].lower() if args else "")
        cfg = load_arena_config()
        kids = list((cfg.get("kiosks") or {}).keys())
        if sub not in ("reload", "unlock") or len(args) < 2:
            add("Usage: kiosk reload <id|all>   ·   kiosk unlock <id|all>", "warn")
            add("Kiosks: " + ", ".join(kids), "dim")
            return out
        target = args[1]
        targets = kids if target == "all" else [k for k in kids if k == target or (cfg["kiosks"][k].get("label") or "").lower() == " ".join(args[1:]).lower()]
        if not targets:
            add(f"Unknown kiosk '{target}'. Kiosks: {', '.join(kids)}", "err")
            return out
        tok = "reload_token" if sub == "reload" else "unlock_token"
        for t in targets:
            cfg["kiosks"][t][tok] = int(cfg["kiosks"][t].get(tok, 0)) + 1
        save_arena_config(cfg)
        if sub == "unlock":
            state = load_arena_state()
            for t in targets:
                if t in state:
                    state[t]["locked"] = False
                    state[t]["attempts"] = 0
            save_arena_state(state)
        log_activity(action=f"console_kiosk_{sub}", category="admin", details=f"{who}: kiosk {sub} {', '.join(targets)}", success=True)
        add(f"✓ Sent {sub} to {', '.join(targets)} — kiosks pick it up within a few seconds.", "ok")
        return out

    if cmd == "signage" and args and args[0].lower() in ("reload", "refresh"):
        cfg = load_arena_config()
        cfg["signage_reload_token"] = int(cfg.get("signage_reload_token") or 0) + 1
        save_arena_config(cfg)
        log_activity(action="console_signage_reload", category="admin", details=f"{who}: reloaded every signage TV", success=True)
        add("✓ Every signage TV will reload on its next check (a few seconds).", "ok")
        return out

    if cmd == "backups":
        root = os.path.join(DATA_DIR, "backups")
        dirs = sorted([d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))], reverse=True) if os.path.isdir(root) else []
        if not dirs:
            add("No backups yet. Run 'backup' to make one.", "dim")
        for d in dirs:
            p = os.path.join(root, d)
            files = [f for f in os.listdir(p) if os.path.isfile(os.path.join(p, f))]
            size = sum(os.path.getsize(os.path.join(p, f)) for f in files)
            add(f"{d:<20}{len(files):>3} files  {size / 1048576:>7.1f} MB", "ok")
        return out

    if cmd == "disk":
        rows = []
        for base, _dirs, files in os.walk(DATA_DIR):
            if os.path.sep + "backups" in base:
                continue
            for f in files:
                try:
                    rows.append((os.path.getsize(os.path.join(base, f)), os.path.relpath(os.path.join(base, f), DATA_DIR)))
                except OSError:
                    pass
        add(f"Biggest files in data/  ({sum(r[0] for r in rows) / 1048576:.1f} MB total, {len(rows)} files)", "head")
        for size, rel in sorted(rows, reverse=True)[:12]:
            add(f"  {size / 1048576:>8.2f} MB  {rel}", "warn" if size > 50 * 1048576 else "")
        return out

    add(f"Unknown command '{cmd}'. Type 'help' for the list.", "err")
    return out


@app.route('/api/console/exec', methods=['POST'])
@api_auth_required
@admin_required
def api_console_exec():
    line = str((request.get_json(silent=True) or {}).get("cmd", ""))[:200]
    if not line.strip():
        return jsonify({"success": True, "lines": []})
    try:
        rows = _console_cmd(line)
    except Exception as e:
        rows = [(f"Command failed: {e}", "err")]
    if line.strip().split()[0].lower() not in ("help", "?", "clear"):
        log_activity(action="console_command", category="admin", details=f"Master Console: {line.strip()}", success=True)
    return jsonify({"success": True, "lines": [{"text": t, "cls": c} for t, c in rows]})
