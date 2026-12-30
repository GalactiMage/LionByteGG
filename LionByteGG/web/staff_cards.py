"""Kiosk staff cards: printed cards with a 39-digit barcode that open a kiosk's staff menu.

Each card holds a random 39-digit number (about 129 bits, from `secrets`). Nova never
stores the number: only a SHA-256 fingerprint of it, so the file can't be turned back into
a working card. A scan is checked against every active card in constant time. Cards can be
revoked one at a time (a lost card), and every use is written to the kiosk's admin log.

The number is shown exactly once, when the card is made, so it can be printed. "Print again"
gives the same card a brand-new number (the old printed copy stops working), and "Delete"
removes a card from the file completely.
File: data/kiosk_staff_cards.json (data/ is git-ignored).
"""
import hashlib
import hmac
import os
import re
import secrets
import threading
import uuid
from datetime import datetime

CODE_DIGITS = 39
_HERE = os.path.dirname(os.path.abspath(__file__))
CARDS_FILE = os.path.join(os.path.dirname(_HERE), "data", "kiosk_staff_cards.json")
_lock = threading.RLock()


def _fingerprint(code):
    return hashlib.sha256(b"nova-kiosk-staff-card-v1:" + code.encode("ascii")).hexdigest()


def clean_code(raw):
    """The 39 digits of a scan, or '' if it isn't one."""
    d = re.sub(r"\D", "", str(raw or ""))
    return d if len(d) == CODE_DIGITS else ""


def _load():
    import json
    try:
        with open(CARDS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("cards"), list):
            return data
    except FileNotFoundError:
        pass
    except Exception:
        pass
    return {"cards": []}


def _save(data):
    import json
    os.makedirs(os.path.dirname(CARDS_FILE), exist_ok=True)
    tmp = CARDS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, CARDS_FILE)


def _public(c):
    return {"id": c["id"], "label": c.get("label") or "Staff card", "created_at": c.get("created_at"),
            "created_by": c.get("created_by") or "", "last_used_at": c.get("last_used_at"),
            "last_used_kiosk": c.get("last_used_kiosk") or "", "uses": int(c.get("uses") or 0),
            "revoked_at": c.get("revoked_at"), "reprinted_at": c.get("reprinted_at"),
            "reprints": int(c.get("reprints") or 0)}


def _new_code():
    return str(secrets.randbelow(9 * 10 ** (CODE_DIGITS - 1)) + 10 ** (CODE_DIGITS - 1))   # 39 digits, no leading 0


def make_card(label, created_by=""):
    """Create a card. Returns (public_record, code); the code is never stored or shown again."""
    code = _new_code()
    label = re.sub(r"\s+", " ", str(label or "")).strip()[:40] or "Staff card"
    rec = {"id": uuid.uuid4().hex[:12], "label": label, "hash": _fingerprint(code),
           "created_at": datetime.now().isoformat(timespec="seconds"), "created_by": str(created_by or "")[:60],
           "last_used_at": None, "last_used_kiosk": "", "uses": 0, "revoked_at": None}
    with _lock:
        data = _load()
        data["cards"].append(rec)
        _save(data)
    return _public(rec), code


def verify(raw, kiosk_label=""):
    """The card (public record) a scan belongs to, or None. Records the use."""
    code = clean_code(raw)
    if not code:
        return None
    fp = _fingerprint(code).encode()
    with _lock:
        data = _load()
        hit = None
        for c in data["cards"]:
            if hmac.compare_digest(str(c.get("hash", "")).encode(), fp) and not c.get("revoked_at") and hit is None:
                hit = c
        if hit is None:
            return None
        hit["last_used_at"] = datetime.now().isoformat(timespec="seconds")
        hit["last_used_kiosk"] = str(kiosk_label or "")[:60]
        hit["uses"] = int(hit.get("uses") or 0) + 1
        try:
            _save(data)
        except Exception:
            pass
        return _public(hit)


def list_cards():
    with _lock:
        return [_public(c) for c in _load()["cards"]]


def any_active():
    try:
        return any(not c.get("revoked_at") for c in _load()["cards"])
    except Exception:
        return False


def revoke(card_id):
    with _lock:
        data = _load()
        for c in data["cards"]:
            if c.get("id") == card_id and not c.get("revoked_at"):
                c["revoked_at"] = datetime.now().isoformat(timespec="seconds")
                _save(data)
                return _public(c)
    return None


def reissue(card_id):
    """Print again: the card gets a new number, so any copy printed before stops working at once.
    Only for a card that's on. Returns (public_record, code) or (None, None)."""
    code = _new_code()
    with _lock:
        data = _load()
        for c in data["cards"]:
            if c.get("id") == card_id and not c.get("revoked_at"):
                c["hash"] = _fingerprint(code)
                c["reprinted_at"] = datetime.now().isoformat(timespec="seconds")
                c["reprints"] = int(c.get("reprints") or 0) + 1
                _save(data)
                return _public(c), code
    return None, None


def delete(card_id):
    """Remove a card from the file completely (its fingerprint, name and history). Returns its
    public record, or None if there's no such card."""
    with _lock:
        data = _load()
        keep, gone = [], None
        for c in data["cards"]:
            if c.get("id") == card_id and gone is None:
                gone = c
            else:
                keep.append(c)
        if gone is None:
            return None
        data["cards"] = keep
        _save(data)
        return _public(gone)


def rename(card_id, label):
    label = re.sub(r"\s+", " ", str(label or "")).strip()[:40]
    if not label:
        return None
    with _lock:
        data = _load()
        for c in data["cards"]:
            if c.get("id") == card_id:
                c["label"] = label
                _save(data)
                return _public(c)
    return None


def print_card(code, label):
    """Template values for one card on kiosk_staff_cards_print.html ("Staff Key 3" -> "Staff Key" + gold "3")."""
    m = re.match(r"^(.*?)(?:\s+(\d+))?$", str(label or "Staff card"))
    return {"svg": barcode_svg(code, module_mm=0.254, height_mm=12.0), "label_main": m.group(1) or "Staff card",
            "label_num": m.group(2) or ""}


def next_label():
    """"Staff Key N" with the next unused number."""
    nums = [int(m.group(1)) for c in list_cards() for m in [re.search(r"(\d+)$", c["label"])] if m]
    return f"Staff Key {max(nums, default=0) + 1}"


# ---- Code 128 (set C for digit pairs) as SVG, for printing ----------------------------
_C128 = ["212222", "222122", "222221", "121223", "121322", "131222", "122213", "122312", "132212", "221213",
         "221312", "231212", "112232", "122132", "122231", "113222", "123122", "123221", "223211", "221132",
         "221231", "213212", "223112", "312131", "311222", "321122", "321221", "312212", "322112", "322211",
         "212123", "212321", "232121", "111323", "131123", "131321", "112313", "132113", "132311", "211313",
         "231113", "231311", "112133", "112331", "132131", "113123", "113321", "133121", "313121", "211331",
         "231131", "213113", "213311", "213131", "311123", "311321", "331121", "312113", "312311", "332111",
         "314111", "221411", "431111", "111224", "111422", "121124", "121421", "141122", "141221", "112214",
         "112412", "122114", "122411", "142112", "142211", "241211", "221114", "413111", "241112", "134111",
         "111242", "121142", "121241", "114212", "124112", "124211", "411212", "421112", "421211", "212141",
         "214121", "412121", "111143", "111341", "131141", "114113", "114311", "411113", "411311", "113141",
         "114131", "311141", "411131", "211412", "211214", "211232", "2331112"]
_START_B, _START_C, _CODE_B, _STOP = 104, 105, 100, 106


def code128_values(digits):
    """Symbol values for a digit string: set C pairs, the last odd digit in set B."""
    vals = [_START_C]
    pairs = len(digits) // 2 * 2
    for i in range(0, pairs, 2):
        vals.append(int(digits[i:i + 2]))
    if len(digits) % 2:
        vals += [_CODE_B, ord(digits[-1]) - 32]
    check = (vals[0] + sum(v * (i + 1) for i, v in enumerate(vals[1:]))) % 103
    return vals + [check, _STOP]


def code128_modules(digits):
    """Bar/space widths in modules, starting with a bar."""
    widths = []
    for v in code128_values(digits):
        widths += [int(ch) for ch in _C128[v]]
    return widths


def barcode_svg(code, module_mm=0.25, height_mm=13.0, quiet=10):
    """A print-size SVG (mm units) of the card's barcode, black on white."""
    widths = code128_modules(code)
    total = sum(widths) + 2 * quiet
    x, rects = quiet, []
    for i, w in enumerate(widths):
        if i % 2 == 0:
            rects.append(f'<rect x="{x}" y="0" width="{w}" height="1"/>')
        x += w
    wmm = total * module_mm
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{wmm:.3f}mm" height="{height_mm}mm" '
            f'viewBox="0 0 {total} 1" preserveAspectRatio="none" shape-rendering="crispEdges">'
            f'<rect width="{total}" height="1" fill="#fff"/><g fill="#000">{"".join(rects)}</g></svg>')
