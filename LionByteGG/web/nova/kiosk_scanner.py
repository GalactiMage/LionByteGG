"""Kiosk card scanners: is the scanner plugged in, and the Reset scanner button.

Part of Nova (see app.py). The barcode scanner on a kiosk is a plain USB keyboard to Windows
("HID Keyboard Device", no driver). The kiosk's launcher (launcher/kiosk_watchdog.ps1) lists
the USB keyboards that PC can see (vendor:product id and the name the device gives itself)
and sends the list with its 5-second check-in. Nova works out which one is the scanner:
  - the one staff picked (Settings > Arena > Kiosks, or the kiosk's Admin Panel), else
  - one whose name or maker says scanner. That one is remembered, so if it's unplugged later
    the kiosk says "not found" instead of "don't know".

Reset scanner leaves a request here, like Restart does in kiosk_power.py. The launcher picks it
up and starts a Windows task ("LionByteGG Scanner Reset") that turns the scanner's USB device
off and on again. The task runs as Windows itself (SYSTEM), because a normal account can't
restart devices. It is made once, when the kiosk program is installed and someone clicks Yes
on the Windows admin prompt. Launchers older than version 4 can't do any of this."""

import re
import secrets
import time

from flask import jsonify, request

from .core import api_perm_required, app, log_activity
from .arena_kiosk import _arena_kiosk_cfg, load_arena_config, save_arena_config
from .arena_pages import _arena_normalize_kid
from .kiosk_admin import _gate, kiosk_admin_note, _who

SCANNER_VERSION = 4          # launchers older than this don't report keyboards or reset scanners
RESET_SECONDS = 60           # a reset nobody picks up in this long is dropped
TASK_NAME = "LionByteGG Scanner Reset"

_DEV_ID = re.compile(r"^[0-9A-F]{4}:[0-9A-F]{4}$")
_SAYS_SCANNER = re.compile(r"scan|bar ?code|bar-code|imager|\b[12]d\b|\bqr\b|\btera\b|honeywell|zebra|symbol|datalogic|"
                           r"newland|netum|eyoyo|inateck|metrologic|opticon", re.IGNORECASE)
# Makers of barcode scanners (USB vendor ids), and of keyboards: only used to guess.
_SCANNER_MAKERS = {"0C2E", "0536", "05E0", "05F9", "080C", "1EAB", "065A"}
_KEYBOARD_MAKERS = {"046D", "045E", "413C", "03F0", "17EF", "1532", "1B1C", "1038", "046A", "3434", "04F2",
                    "04CA", "0461", "0B05", "0951", "258A", "05AC", "0D62", "1EA7", "2516"}

_seen = {}                   # kiosk id -> {"devs", "bad", "task", "at"}: what its launcher last said
_resets = {}                 # kiosk id -> {"id", "target", "until", "who", "running"}
_results = {}                # kiosk id -> {"status", "at"}: how the last reset went


def _clean_name(s):
    s = re.sub(r"[^A-Za-z0-9 ._()+-]", " ", str(s or ""))
    return " ".join(s.split())[:40]


def parse_devices(raw):
    """The launcher's list ("0C2E:0B61~Tera Scanner|046D:C31C~USB Keyboard") as
    [{"id", "name"}], cleaned. Anything that doesn't look right is dropped."""
    out, ids = [], set()
    for part in str(raw or "")[:900].split("|")[:12]:
        did, _, name = part.partition("~")
        did = did.strip().upper()
        if _DEV_ID.match(did) and did not in ids:
            ids.add(did)
            out.append({"id": did, "name": _clean_name(name)})
    return out


def _sounds_like_scanner(dev):
    return bool(_SAYS_SCANNER.search(dev.get("name") or "")) or dev["id"][:4] in _SCANNER_MAKERS


def _guess(devs):
    """With no name to go on: the one keyboard not made by a keyboard maker, if there's exactly one."""
    odd = [d for d in devs if d["id"][:4] not in _KEYBOARD_MAKERS]
    return odd[0] if len(odd) == 1 and len(devs) > 1 else None


def _launcher(kid):
    from . import kiosk_power as KP       # imported here: kiosk_power imports this module
    run = KP._launchers.get(kid) or {}
    live = time.time() - run.get("seen", 0) < KP.LIVE_SECONDS
    return run, live


def launcher_check_in(cfg, kid, args, version, server):
    """The launcher's check-in (kiosk_power.api_arena_kiosk_launcher): note its keyboards and
    any reset result, and give back what it needs to know. Never raises."""
    try:
        return _check_in(cfg, kid, args, version, server)
    except Exception:
        return {}


def _check_in(cfg, kid, args, version, server):
    if version < SCANNER_VERSION:
        _seen.pop(kid, None)
        return {}
    devs = parse_devices(args.get("kb"))
    task = {"1": True, "0": False}.get(args.get("rs"))
    _seen[kid] = {"devs": devs, "bad": args.get("kbx") == "1", "task": task, "at": time.time()}
    kcfg = _arena_kiosk_cfg(cfg, kid)
    label = kcfg.get("label") or kid
    # A reset it has started or finished ("<id>.<run|ok|fail|missing|none|deny>")
    said = str(args.get("sc") or "")
    rid, _, how = said.partition(".")
    pend = _resets.get(kid)
    if pend and rid == pend["id"]:
        if how == "run":
            pend["running"] = True
            pend["until"] = max(pend["until"], time.time() + 40)
        elif how in ("ok", "fail", "missing", "none", "deny"):
            _resets.pop(kid, None)
            _results[kid] = {"status": how, "at": time.time()}
            text = {"ok": "Scanner reset: done",
                    "fail": "Scanner reset didn't work",
                    "missing": "Scanner reset: the scanner isn't plugged in",
                    "none": "Scanner reset isn't set up on this PC yet",
                    "deny": "Scanner reset: Windows said no"}[how]
            kiosk_admin_note(kid, "scanner_ok" if how == "ok" else "scanner_fail", text, who=pend.get("who"))
            if how != "ok":
                log_activity("kiosk_scanner", "arena", f"{label}: {text}", success=False)
    # Remember a scanner we're sure about, so later we can say it's missing.
    saved = _saved(kcfg)
    if not saved and not _seen[kid]["bad"]:
        sure = [d for d in devs if _sounds_like_scanner(d)]
        if len(sure) == 1:
            _save_pick(kid, sure[0]["id"], sure[0]["name"], "auto")
            cfg = load_arena_config()
            saved = _saved(_arena_kiosk_cfg(cfg, kid))
    pick = _pick(saved, devs)
    out = {"scanner": {"id": pick["id"] if pick else "", "found": bool(pick and pick.get("here")),
                       "state": scanner_public(cfg, kid)["state"]}}
    pend = _reset(kid)
    if pend and not server and not pend.get("sent_at"):
        pend["sent_at"] = time.time()
    if pend and not server:
        out["reset"] = {"id": pend["id"], "target": pend["target"]}
    return out


def _saved(kcfg):
    s = kcfg.get("scanner")
    if isinstance(s, dict) and _DEV_ID.match(str(s.get("id") or "")):
        return {"id": s["id"], "name": _clean_name(s.get("name")), "how": s.get("how") or "staff"}
    return None


def _save_pick(kid, did, name, how):
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return
    if did:
        cfg["kiosks"][kid]["scanner"] = {"id": did, "name": _clean_name(name), "how": how}
    else:
        cfg["kiosks"][kid].pop("scanner", None)
    save_arena_config(cfg)


def _pick(saved, devs):
    """The scanner: {"id", "name", "how", "here"}, or None when we can't tell."""
    if saved:
        here = next((d for d in devs if d["id"] == saved["id"]), None)
        return {"id": saved["id"], "name": (here or {}).get("name") or saved["name"], "how": saved["how"], "here": bool(here)}
    g = _guess(devs)
    return {"id": g["id"], "name": g["name"], "how": "guess", "here": True} if g else None


def _reset(kid):
    r = _resets.get(kid)
    if r and time.time() > r["until"]:
        _resets.pop(kid, None)
        if r.get("sent_at"):                     # it went out, but no answer came back
            _results[kid] = {"status": "fail", "at": time.time()}
        r = None
    return r


def scanner_public(cfg, kid):
    """What the kiosk page, its Admin Panel and Settings show about the scanner.
    state: ok | missing | unknown | guess | error | old | offline | server."""
    kcfg = _arena_kiosk_cfg(cfg, kid)
    run, live = _launcher(kid)
    seen = _seen.get(kid) if live else None
    saved = _saved(kcfg)
    out = {"state": "offline", "id": "", "name": "", "how": "", "devices": [], "task": None,
           "reset": None, "last": None, "can_reset": False, "why": ""}
    if live and run.get("server"):
        out.update(state="server", why="This kiosk is running on the Nova server.")
    elif live and run.get("v", 0) < SCANNER_VERSION:
        out.update(state="old", why="This kiosk PC still has the older kiosk program. Install the new one on it (Nova > Launch Kiosk).")
    elif not live:
        out.update(why="Can't reach this kiosk's PC. It's off, or the kiosk program isn't running.")
    elif not seen:
        out.update(state="offline", why="Waiting for this kiosk's PC to check in.")
    elif seen["bad"]:
        out.update(state="error", task=seen["task"], why="Windows on that PC wouldn't list its USB devices.")
    else:
        devs = seen["devs"]
        pick = _pick(saved, devs)
        out["task"] = seen["task"]
        out["devices"] = [dict(d, likely=_sounds_like_scanner(d)) for d in devs]
        if pick:
            out.update(id=pick["id"], name=pick["name"] or "Card scanner", how=pick["how"])
            out["state"] = "guess" if pick["how"] == "guess" else ("ok" if pick["here"] else "missing")
        else:
            out["state"] = "unknown"
    if saved and not out["id"]:
        out.update(id=saved["id"], name=saved["name"] or "Card scanner", how=saved["how"])
    pend = _reset(kid)
    if pend:
        out["reset"] = {"state": "running" if pend.get("running") else "sent"}
    last = _results.get(kid)
    if last and time.time() - last["at"] < 15 * 60:
        out["last"] = {"status": last["status"], "ago": round(time.time() - last["at"]), "at": int(last["at"])}
    out["can_reset"], why = _can_reset(kid, out)
    if not out["why"] and why:
        out["why"] = why
    return out


def _can_reset(kid, pub):
    if pub["state"] in ("offline", "old", "server"):
        return False, ""
    if pub["task"] is False:
        return False, ("Reset scanner isn't set up on that PC yet. Install the new kiosk program on it "
                       "and click Yes when Windows asks for permission.")
    if pub["reset"]:
        return False, ""
    return True, ""


def send_reset(kid, who=None):
    """Ask this kiosk's launcher to reset its scanner. (ok, error)."""
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return False, "Unknown kiosk"
    pub = scanner_public(cfg, kid)
    if not pub["can_reset"]:
        if pub["reset"]:
            return False, "A scanner reset is already on its way."
        return False, pub["why"] or "That kiosk's PC can't be reached right now."
    target = pub["id"] if pub["id"] and pub["state"] in ("ok", "guess") else "ALL"
    _resets[kid] = {"id": secrets.token_hex(6), "target": target, "until": time.time() + RESET_SECONDS,
                    "who": who or _who(), "running": False}
    _results.pop(kid, None)
    return True, ""


def _set_pick(kid, data):
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    did = str(data.get("id") or "").strip().upper()
    label = _arena_kiosk_cfg(cfg, kid).get("label") or kid
    if not did:
        _save_pick(kid, "", "", "")
        kiosk_admin_note(kid, "scanner_pick", "Forgot which device is the card scanner")
        return jsonify({"success": True, "scanner": scanner_public(load_arena_config(), kid)})
    if not _DEV_ID.match(did):
        return jsonify({"success": False, "error": "That isn't a device on this kiosk."}), 400
    seen = _seen.get(kid) or {}
    dev = next((d for d in seen.get("devs") or [] if d["id"] == did), None)
    if not dev:
        return jsonify({"success": False, "error": "That device isn't plugged into this kiosk right now."}), 409
    _save_pick(kid, did, dev["name"], "staff")
    kiosk_admin_note(kid, "scanner_pick", f"Set the card scanner to {dev['name'] or 'USB device'} ({did})")
    log_activity("kiosk_scanner", "arena", f"{label}: card scanner set to {dev['name'] or did}")
    return jsonify({"success": True, "scanner": scanner_public(load_arena_config(), kid)})


def _do(kid, data, note_where):
    kid = _arena_normalize_kid(kid)
    cfg = load_arena_config()
    if kid not in cfg.get("kiosks", {}):
        return jsonify({"success": False, "error": "Unknown kiosk"}), 404
    do = data.get("do")
    if do == "pick":
        return _set_pick(kid, data)
    if do != "reset":
        return jsonify({"success": False, "error": "Unknown action"}), 400
    ok, err = send_reset(kid)
    if not ok:
        return jsonify({"success": False, "error": err}), 409
    kiosk_admin_note(kid, "scanner_reset", "Reset the card scanner" + note_where)
    return jsonify({"success": True, "scanner": scanner_public(load_arena_config(), kid)})


@app.route('/api/arena/kiosk/<kid>/scanner', methods=['POST'])
@api_perm_required('arena.manage')
def api_arena_kiosk_scanner(kid):
    """Settings > Arena > Kiosks: {"do": "reset"} or {"do": "pick", "id": "VID:PID" | ""}."""
    return _do(kid, request.get_json(silent=True) or {}, " from Nova Settings")


@app.route('/api/arena/kiosk/<kid>/admin/scanner', methods=['POST'])
def api_kiosk_admin_scanner(kid):
    """The kiosk's own Admin Panel (staff passcode, staff card or a Nova staff session)."""
    cfg = load_arena_config()
    data = request.get_json(silent=True) or {}
    denied = _gate(cfg, data)
    if denied:
        return denied
    return _do(kid, data, "")
