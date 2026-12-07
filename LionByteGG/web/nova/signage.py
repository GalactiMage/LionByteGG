"""Digital signage for the arena TVs.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timedelta, timezone
from flask import jsonify, make_response, render_template, request, send_from_directory, session
import os
import re
import requests
import time
import uuid

from equipment_db import get_all_items

from .core import (
    api_perm_required, app, DATA_DIR, has_perm, load_json_file, logger, login_required,
    page_permission_required,
)
from .ggleap import _pc_poll_seconds, _pc_snapshot
from .arena_kiosk import (
    _arena_announcement, _arena_closed_message, _arena_closing_soon, _arena_hours_label,
    _arena_hours_summary, _arena_is_open_now, _arena_schedule, _arena_today_entry, _clean_str,
    DEFAULT_ARENA_CONFIG, load_arena_config, _parse_hhmm, save_arena_config,
)


# -- Digital Signage (arena TVs) -------------------------------------------

DISCORD_EVENTS_FILE = os.path.join(DATA_DIR, "discord_events.json")
SIGNAGE_MEDIA_DIR = os.path.join(DATA_DIR, "signage_media")
SIGNAGE_MEDIA_MAX_BYTES = 12 * 1024 * 1024
_SIGNAGE_MEDIA_NAME_RE = re.compile(r"^[a-f0-9]{32}\.(png|jpg|mp4|webm)$")
SIGNAGE_VIDEO_MAX_BYTES = 95 * 1024 * 1024          # under the tunnel's 100 MB upload limit
_SIGNAGE_VIDEO_RE = re.compile(r"^(https://[^\s\"'()<>\\]{1,500}\.(mp4|webm)(\?[^\s\"'()<>\\]{0,200})?|/signage/media/[a-f0-9]{32}\.(mp4|webm))$", re.IGNORECASE)
_SIGNAGE_URL_RE = re.compile(r"^(https://[^\s\"'()<>\\]{1,500}|/signage/media/[a-f0-9]{32}\.(png|jpg))$")
_SIGNAGE_YT_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")
_SIGNAGE_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _signage_safe_headline(text):
    """Slide headlines may use <br> and <em>…</em> for styling (as the signage
    design does) — every other character is HTML-escaped."""
    import html as _html
    out = _html.escape(_clean_str(text, 160))
    for tag in ("br", "em", "/em"):
        out = out.replace(f"&lt;{tag}&gt;", f"<{tag}>")
    # Unbalanced <em> would bleed styling into the rest of the slide.
    if out.count("<em>") != out.count("</em>"):
        out = out.replace("<em>", "").replace("</em>", "")
    return out


def _sg_img(v):
    v = _clean_str(v, 500)
    return v if _SIGNAGE_URL_RE.match(v) else ""


def _sg_video(v):
    """A video for a slide: one uploaded to the media library, or a direct https link to an .mp4/.webm file."""
    v = _clean_str(v, 700)
    return v if _SIGNAGE_VIDEO_RE.match(v) else ""


def _sg_num(v, lo, hi, default, cast=int):
    try:
        return max(lo, min(hi, cast(v)))
    except (TypeError, ValueError):
        return default


def _clean_signage_cfg(raw):
    """Validate every signage setting, filling anything missing from the defaults."""
    default = DEFAULT_ARENA_CONFIG["signage"]
    raw = raw if isinstance(raw, dict) else {}
    slides = []
    for s in (raw.get("slides") or [])[:20]:
        if not isinstance(s, dict):
            continue
        h = _clean_str(s.get("h"), 160)
        video = _sg_video(s.get("video"))
        if not h and not video:          # a slide needs a headline, unless it's a video slide
            continue
        slides.append({
            "video": video,
            "bg": _sg_img(s.get("bg")),
            "tag": _clean_str(s.get("tag"), 40),
            "h": h,
            "p": _clean_str(s.get("p"), 300),
            "seconds": _sg_num(s.get("seconds"), 0, 120, 0),
        })
    sponsors = []
    for x in (raw.get("sponsors") or [])[:40]:     # more than fit on the bar: the TVs rotate through them
        if isinstance(x, str):
            x = {"name": x}
        if not isinstance(x, dict):
            continue
        name, logo = _clean_str(x.get("name"), 30), _sg_img(x.get("logo"))
        if name or logo:
            sponsors.append({"name": name, "logo": logo})
    video = _clean_str(raw.get("radio_video"), 20)

    def sub(key, cleaner):
        src = raw.get(key) if isinstance(raw.get(key), dict) else {}
        return {k: cleaner(k, src.get(k, dv), dv) for k, dv in default[key].items()}

    brand = sub("brand", lambda k, v, dv: _sg_img(v) if k == "logo" else _clean_str(v, 40))
    theme = sub("theme", lambda k, v, dv: v if isinstance(v, str) and _SIGNAGE_HEX_RE.match(v) else dv)
    show = sub("show", lambda k, v, dv: bool(v))
    labels = sub("labels", lambda k, v, dv: _clean_str(v, 40))
    overlays = sub("overlays", lambda k, v, dv: bool(v) if k == "auto" else (
        _sg_num(v, 0, 120, dv) if k == "closed_minutes" else (
            _sg_num(v, 10, 900, dv) if k == "warn_seconds" else _clean_str(v, 120))))
    return {
        "template": raw.get("template") if raw.get("template") in SIGNAGE_TEMPLATES else "default",
        "fx_sounds": bool(raw.get("fx_sounds", True)),
        "fx_volume": _sg_num(raw.get("fx_volume"), 0, 100, default["fx_volume"]),
        "fx_quality": raw.get("fx_quality") if raw.get("fx_quality") in ("auto", "high", "lite", "off") else "auto",
        "ticker": _clean_str(raw.get("ticker"), 600),
        "sponsors": sponsors,
        "radio_video": video if _SIGNAGE_YT_RE.match(video) else "",
        "radio_label": _clean_str(raw.get("radio_label"), 60),
        "radio_volume": _sg_num(raw.get("radio_volume"), 0, 100, default["radio_volume"]),
        "slides": slides if slides else default["slides"],
        "brand": brand, "theme": theme, "show": show, "labels": labels, "overlays": overlays,
        "slide_seconds": _sg_num(raw.get("slide_seconds"), 4, 120, default["slide_seconds"]),
        "slide_dim": _sg_num(raw.get("slide_dim"), 0, 90, default["slide_dim"]),
        "ticker_speed": _sg_num(raw.get("ticker_speed"), 15, 300, default["ticker_speed"]),
        "ticker_announcement": bool(raw.get("ticker_announcement", True)),
        "ticker_events": bool(raw.get("ticker_events", True)),
        "events_max": _sg_num(raw.get("events_max"), 1, 8, default["events_max"]),
        "events_mode": raw.get("events_mode") if raw.get("events_mode") in ("scroll", "limit") else default["events_mode"],
        "events_scroll_speed": _sg_num(raw.get("events_scroll_speed"), 10, 120, default["events_scroll_speed"]),
        "weather_lat": _sg_num(raw.get("weather_lat"), -90.0, 90.0, default["weather_lat"], float),
        "weather_lon": _sg_num(raw.get("weather_lon"), -180.0, 180.0, default["weather_lon"], float),
    }


# WMO weather codes (Open-Meteo) -> (label, icon key used by the signage page)
_WMO = {0: ("Clear", "sun"), 1: ("Mostly Clear", "sun"), 2: ("Partly Cloudy", "partly"), 3: ("Overcast", "cloud"),
        45: ("Fog", "fog"), 48: ("Fog", "fog"), 51: ("Light Drizzle", "rain"), 53: ("Drizzle", "rain"),
        55: ("Heavy Drizzle", "rain"), 61: ("Light Rain", "rain"), 63: ("Rain", "rain"), 65: ("Heavy Rain", "rain"),
        66: ("Freezing Rain", "rain"), 67: ("Freezing Rain", "rain"), 71: ("Light Snow", "snow"), 73: ("Snow", "snow"),
        75: ("Heavy Snow", "snow"), 77: ("Snow Grains", "snow"), 80: ("Rain Showers", "rain"), 81: ("Rain Showers", "rain"),
        82: ("Heavy Showers", "rain"), 85: ("Snow Showers", "snow"), 86: ("Snow Showers", "snow"),
        95: ("Thunderstorm", "storm"), 96: ("Thunderstorm", "storm"), 99: ("Thunderstorm", "storm")}
_signage_weather_cache = {}   # (lat, lon) -> {"at", "data"}
_nws_station_cache = {}       # (lat, lon) -> {"at", "id"}
_NWS_HEADERS = {"User-Agent": "PNW Esports Arena signage (Nova)", "Accept": "application/geo+json"}


def _nws_icon(code, night):
    """NWS icon code (skc, sct, ovc, rain, snow, tsra ...) -> the signage icon key."""
    c = (code or "").split(",")[0].replace("wind_", "")
    if c.startswith("tsra") or c.startswith("hurricane") or c.startswith("tropical") or c == "tornado":
        return "storm"
    if c in ("snow", "blizzard", "rain_snow", "snow_sleet", "snow_fzra", "cold"):
        return "snow"
    if c.startswith("rain") or c in ("fzra", "sleet", "rain_fzra", "rain_sleet"):
        return "rain"
    if c in ("fog", "haze", "smoke", "dust"):
        return "fog"
    if c in ("bkn", "ovc"):
        return "cloud"
    if c == "sct":
        return "partly_night" if night else "partly"
    return "moon" if night else "sun"                       # skc, few, hot


def _nws_observation(lat, lon):
    """Latest real reading from the nearest NWS weather station (e.g. Gary airport for Hammond)."""
    key = (round(lat, 3), round(lon, 3))
    st = _nws_station_cache.get(key)
    if not st or time.time() - st["at"] > 86400:
        pts = requests.get(f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}", headers=_NWS_HEADERS, timeout=6).json()
        stations = requests.get(pts["properties"]["observationStations"], headers=_NWS_HEADERS, timeout=6).json()
        st = _nws_station_cache[key] = {"at": time.time(), "id": stations["features"][0]["properties"]["stationIdentifier"]}
    o = requests.get(f"https://api.weather.gov/stations/{st['id']}/observations/latest", headers=_NWS_HEADERS, timeout=6).json()["properties"]
    icon_url = o.get("icon") or ""
    night = "/night/" in icon_url
    code = icon_url.rsplit("/", 1)[-1].split("?")[0] if icon_url else ""
    t = (o.get("temperature") or {}).get("value")
    h = (o.get("relativeHumidity") or {}).get("value")
    w = (o.get("windSpeed") or {}).get("value")           # km/h
    return {"station": st["id"], "tempF": None if t is None else round(t * 9 / 5 + 32), "humid": None if h is None else round(h),
            "wind": None if w is None else round(w * 0.621371), "cond": (o.get("textDescription") or "").strip(),
            "icon": _nws_icon(code, night) if code else None}


def _signage_weather(lat=41.5834, lon=-87.5):
    """Weather from Open-Meteo (free, no API key). Cached 10 min per location on
    the server so any number of TVs polling never multiplies the outbound calls."""
    cache = _signage_weather_cache.setdefault((round(lat, 3), round(lon, 3)), {"at": 0.0, "data": None})
    if cache["data"] and time.time() - cache["at"] < 600:
        return cache["data"]
    try:
        r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=6, params={
            "latitude": lat, "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
            "daily": "temperature_2m_max,temperature_2m_min",
            "temperature_unit": "fahrenheit", "wind_speed_unit": "mph",
            "timezone": "America/Chicago", "forecast_days": 1,
        })
        r.raise_for_status()
        j = r.json()
        cur, daily = j.get("current") or {}, j.get("daily") or {}
        cond, icon = _WMO.get(int(cur.get("weather_code", -1)), ("—", "cloud"))
        if not cur.get("is_day", 1):                          # clear / partly cloudy at night
            icon = {"sun": "moon", "partly": "partly_night"}.get(icon, icon)
        temp, humid, wind = round(cur.get("temperature_2m")), round(cur.get("relative_humidity_2m", 0)), round(cur.get("wind_speed_10m", 0))
        # Open-Meteo is a forecast model and can be well off for "right now" (e.g. 82% humidity when the
        # airport measured 52%). Use the real reading from the nearest NWS station when it's available.
        source = "model"
        try:
            obs = _nws_observation(lat, lon)
            if obs.get("tempF") is not None:
                temp = obs["tempF"]
            if obs.get("humid") is not None:
                humid = obs["humid"]
            if obs.get("wind") is not None:
                wind = obs["wind"]
            if obs.get("cond"):
                cond = obs["cond"]
            if obs.get("icon"):
                icon = obs["icon"]
            source = obs.get("station") or source
        except Exception as e:
            logger.info(f"[SIGNAGE] NWS observation unavailable, using the forecast model: {e}")
        high = round((daily.get("temperature_2m_max") or [temp])[0])
        low = round((daily.get("temperature_2m_min") or [temp])[0])
        data = {
            "tempF": temp, "cond": cond, "icon": icon,
            "high": max(high, temp), "low": min(low, temp),   # never "43° now, high 38°"
            "humid": f"{humid}%",
            "wind": f"{wind} mph",
            "source": source,
        }
        cache.update(at=time.time(), data=data)
    except Exception as e:
        logger.warning(f"[SIGNAGE] weather fetch failed: {e}")
        cache["at"] = time.time() - 480  # retry in ~2 min, keep last good data
    return cache["data"]


def _signage_consoles_available():
    """Consoles aren't in GGLeap — count the console-category stock in Inventory."""
    try:
        return sum(int(i.get("current_quantity") or 0) for i in get_all_items() if (i.get("category") or "") == "console")
    except Exception:
        return 0


def _signage_close_at(cfg):
    """Today's closing time (ISO) while the arena is open, else None."""
    if not _arena_is_open_now(cfg):
        return None
    entry, _ = _arena_today_entry(cfg)
    end = _parse_hhmm(entry.get("end"), 24.0)
    now = datetime.now()
    close = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=end)
    return close.astimezone().isoformat(timespec="seconds")  # with UTC offset, so any TV timezone parses it right


# Public address of this Nova server (Cloudflare tunnel) — what the arena TVs open.
SIGNAGE_PUBLIC_URL = (os.environ.get("NOVA_PUBLIC_URL") or "https://lionbytegg.magenetwork.org").rstrip("/")

# TVs report in on every poll (?screen=<id>&name=<label>) so the editor can show
# which screens are live. In-memory only — it's a presence indicator, not data.
_signage_screens = {}
_signage_screen_reload = set()   # screen ids asked to reload on their next poll
_SIGNAGE_SCREEN_ID_RE = re.compile(r"[^A-Za-z0-9_-]")


def _signage_note_screen():
    """Record the heartbeat; returns True if this screen has a pending reload."""
    if request.args.get("preview"):
        return False
    sid = _SIGNAGE_SCREEN_ID_RE.sub("", request.args.get("screen", ""))[:40]
    if not sid:
        return False
    now = time.time()
    for k in [k for k, v in _signage_screens.items() if now - v["last_seen"] > 600]:
        _signage_screens.pop(k, None)
    if sid in _signage_screens or len(_signage_screens) < 200:
        _signage_screens[sid] = {"last_seen": now, "name": _clean_str(request.args.get("name"), 40)}
    if sid in _signage_screen_reload:
        _signage_screen_reload.discard(sid)
        return True
    return False


def _signage_screens_online():
    now = time.time()
    return sorted(
        [{"id": k, "name": v["name"] or f"Screen {k[:6]}", "seen_seconds_ago": int(now - v["last_seen"])}
         for k, v in _signage_screens.items() if now - v["last_seen"] <= 60],
        key=lambda s: s["name"].lower())


def _signage_events(limit=8):
    """Upcoming/live Discord scheduled events. Discord keeps un-started events as
    'scheduled' forever and many have no end time, so an event with no end is
    assumed to run 3 h (an 'active' one up to 12 h) — this keeps finished matches
    from lingering on the TVs or showing as LIVE when they're long over."""
    data = load_json_file(DISCORD_EVENTS_FILE, {}) or {}
    now = datetime.now(timezone.utc)
    out = []
    for e in data.get("events") or []:
        try:
            end = datetime.fromisoformat(e["end"]) if e.get("end") else None
            start = datetime.fromisoformat(e["start"]) if e.get("start") else None
        except Exception:
            continue
        if not start:
            continue
        active = (e.get("status") or "") == "active"
        eff_end = end or (start + timedelta(hours=12 if active else 3))
        if eff_end <= now:
            continue  # already over — the bot's cache can be a couple of minutes stale
        ev = {k: e.get(k) for k in ("name", "description", "start", "end", "location", "status", "image", "interested")}
        ev["live"] = active or start <= now
        out.append(ev)
    out.sort(key=lambda x: (not x["live"], x["start"] or ""))
    return out[:limit], data.get("fetched_at")


# Signage page designs. Each is its own template file, so a seasonal design can never break the default one.
SIGNAGE_TEMPLATES = {"default": "signage.html", "halloween": "signage_halloween.html", "christmas": "signage_christmas.html"}


@app.route('/signage')
def arena_signage():
    """Public read-only TV screen. Shows only non-sensitive arena info.
    ?template=<name> previews a design without publishing it."""
    tpl = request.args.get("template")
    if tpl not in SIGNAGE_TEMPLATES:
        tpl = _clean_signage_cfg(load_arena_config().get("signage") or DEFAULT_ARENA_CONFIG["signage"])["template"]
    resp = make_response(render_template(SIGNAGE_TEMPLATES[tpl]))
    resp.headers["Cache-Control"] = "no-store"   # a refreshed TV always gets the latest page
    return resp


def _signage_hours_ms(cfg):
    """Today's opening/closing moments (epoch ms) straight from the Arena Manager
    schedule, plus the master open switch. TVs use these with the server clock
    to fire the 30/15-minute warnings and the closed screen on time."""
    now = datetime.now()
    entry, _ = _arena_today_entry(cfg, now)
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
    open_ms = close_ms = None
    if entry.get("open", True):
        open_ms = int((day0 + timedelta(hours=_parse_hhmm(entry.get("start"), 0.0))).timestamp() * 1000)
        close_ms = int((day0 + timedelta(hours=_parse_hhmm(entry.get("end"), 24.0))).timestamp() * 1000)
    return {"open": open_ms, "close": close_ms, "master_open": bool(cfg.get("open", True)),
            "is_open": _arena_is_open_now(cfg)}


@app.route('/api/signage/data')
def api_signage_data():
    """Public, read-only feed for the signage TVs — no PII, served from caches
    (GGLeap status cache + the bot's Discord events cache), so polling it costs
    no extra GGLeap or Discord API calls."""
    reload_now = _signage_note_screen()
    cfg = load_arena_config()
    # Exactly the PC Manager's numbers — same snapshot, same counting rules.
    snap = _pc_snapshot()
    c = snap["counts"]
    available, in_use, reserved, offline, total = c["available"], c["in_use"], c["reserved"], c["offline"], c["total"]
    events, fetched_at = _signage_events(limit=30)
    ann = _arena_announcement(cfg)
    sig = _clean_signage_cfg(cfg.get("signage") or DEFAULT_ARENA_CONFIG["signage"])
    resp = jsonify({
        "success": True,
        "arena_name": cfg.get("arena_name") or "PNW Esports Arena",
        "open": _arena_is_open_now(cfg),
        "closing_soon": _arena_closing_soon(cfg),
        "close_at": _signage_close_at(cfg),
        "hours_today": _arena_hours_label(cfg),
        "closed_message": _arena_closed_message(cfg),
        "hours_summary": _arena_hours_summary(cfg),
        "schedule": _arena_schedule(cfg),
        "pcs": {"available": available, "in_use": in_use, "reserved": reserved, "offline": offline,
                "total": total, "consoles": _signage_consoles_available()},
        "reload_token": int(cfg.get("signage_reload_token") or 0),
        "reload_now": reload_now,
        "poll_seconds": _pc_poll_seconds(),
        "hours_ms": _signage_hours_ms(cfg),
        "server_ms": int(time.time() * 1000),
        "pcs_stale": snap["stale"],
        "announcement": {"enabled": ann["enabled"], "text": ann["text"], "color": ann["color"]},
        "events": events,
        "events_updated": fetched_at,
        "weather": _signage_weather(sig["weather_lat"], sig["weather_lon"]),
        "content": sig,
        "server_time": datetime.now().isoformat(timespec="seconds"),
    })
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/signage/url')
@api_perm_required('section.arena')
def api_signage_url():
    return jsonify({"success": True, "url": f"{SIGNAGE_PUBLIC_URL}/signage"})


@app.route('/arena/signage')
@login_required
@page_permission_required('page.arena_controls')
def arena_signage_editor():
    return render_template('signage_editor.html', signage_url=f"{SIGNAGE_PUBLIC_URL}/signage",
                           can_edit=has_perm('arena.signage'))


@app.route('/api/arena/signage')
@api_perm_required(['page.arena_controls', 'arena.signage'])
def api_arena_signage_get():
    cfg = load_arena_config()
    resp = jsonify({
        "success": True,
        "content": _clean_signage_cfg(cfg.get("signage") or DEFAULT_ARENA_CONFIG["signage"]),
        "reload_token": int(cfg.get("signage_reload_token") or 0),
        "published_at": cfg.get("signage_published_at"),
        "published_by": cfg.get("signage_published_by"),
        "screens": _signage_screens_online(),
        "media": _signage_media_list(),
        "url": f"{SIGNAGE_PUBLIC_URL}/signage",
    })
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _signage_actor():
    u = session.get('dashboard_user') or {}
    return _clean_str(u.get('display_name') or u.get('username') or 'Staff', 60)


@app.route('/api/arena/signage', methods=['POST'])
@api_perm_required('arena.signage')
def api_arena_signage_publish():
    """Publish signage content. TVs pick it up on their next poll (~10 s)."""
    data = request.get_json(silent=True) or {}
    content = data.get("content")
    if not isinstance(content, dict):
        return jsonify({"success": False, "error": "Missing content"}), 400
    cfg = load_arena_config()
    old_tpl = _clean_signage_cfg(cfg.get("signage") or DEFAULT_ARENA_CONFIG["signage"])["template"]
    cfg["signage"] = _clean_signage_cfg(content)
    if cfg["signage"]["template"] != old_tpl:
        # A different design is a different page — make every TV reload into it.
        cfg["signage_reload_token"] = int(cfg.get("signage_reload_token") or 0) + 1
    cfg["signage_published_at"] = datetime.now().isoformat(timespec="seconds")
    cfg["signage_published_by"] = _signage_actor()
    save_arena_config(cfg)
    return jsonify({"success": True, "content": cfg["signage"], "published_at": cfg["signage_published_at"]})


@app.route('/api/arena/signage/refresh', methods=['POST'])
@api_perm_required('arena.signage')
def api_arena_signage_refresh():
    """Force every TV to fully reload the signage page on its next poll."""
    cfg = load_arena_config()
    cfg["signage_reload_token"] = int(cfg.get("signage_reload_token") or 0) + 1
    save_arena_config(cfg)
    return jsonify({"success": True, "reload_token": cfg["signage_reload_token"]})


@app.route('/api/arena/signage/screens/<sid>/reload', methods=['POST'])
@api_perm_required('arena.signage')
def api_arena_signage_reload_screen(sid):
    sid = _SIGNAGE_SCREEN_ID_RE.sub("", sid)[:40]
    if sid not in _signage_screens:
        return jsonify({"success": False, "error": "That screen isn't connected."}), 404
    _signage_screen_reload.add(sid)
    return jsonify({"success": True})


# Signage images: uploads are re-encoded through Pillow (strips metadata and any
# non-image payload), stored under random names, and served publicly for the TVs.
def _signage_media_list():
    if not os.path.isdir(SIGNAGE_MEDIA_DIR):
        return []
    out = []
    for name in os.listdir(SIGNAGE_MEDIA_DIR):
        if _SIGNAGE_MEDIA_NAME_RE.match(name):
            p = os.path.join(SIGNAGE_MEDIA_DIR, name)
            out.append({"name": name, "url": f"/signage/media/{name}", "size": os.path.getsize(p),
                        "mtime": os.path.getmtime(p), "kind": "video" if name.endswith((".mp4", ".webm")) else "image"})
    out.sort(key=lambda m: m["mtime"], reverse=True)
    return out


@app.route('/signage/media/<name>')
def signage_media(name):
    if not _SIGNAGE_MEDIA_NAME_RE.match(name or ""):
        return ("Not found", 404)
    resp = send_from_directory(SIGNAGE_MEDIA_DIR, name, max_age=86400)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@app.route('/api/arena/signage/media')
@api_perm_required(['page.arena_controls', 'arena.signage'])
def api_arena_signage_media():
    resp = jsonify({"success": True, "media": _signage_media_list()})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route('/api/arena/signage/upload', methods=['POST'])
@api_perm_required('arena.signage')
def api_arena_signage_upload():
    file = request.files.get("file")
    if not file:
        return jsonify({"success": False, "error": "No file received."}), 400
    fname = (file.filename or "").lower()
    if (file.mimetype or "").startswith("video/") or fname.endswith((".mp4", ".webm", ".m4v", ".mov")):
        return _signage_upload_video(file)
    raw = file.read(SIGNAGE_MEDIA_MAX_BYTES + 1)
    if len(raw) > SIGNAGE_MEDIA_MAX_BYTES:
        return jsonify({"success": False, "error": "Image is too large (12 MB max)."}), 400
    if len(_signage_media_list()) >= 200:
        return jsonify({"success": False, "error": "Media library is full (200 images) — delete some first."}), 400
    try:
        from PIL import Image
        import io as _io
        img = Image.open(_io.BytesIO(raw))
        img.verify()
        img = Image.open(_io.BytesIO(raw))
        img.load()
    except Exception:
        return jsonify({"success": False, "error": "That file isn't a valid image (PNG, JPG, WEBP or GIF)."}), 400
    img.thumbnail((2560, 2560))
    out = _io.BytesIO()
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        img.convert("RGBA").save(out, format="PNG", optimize=True)
        ext = "png"
    else:
        img.convert("RGB").save(out, format="JPEG", quality=88, optimize=True)
        ext = "jpg"
    os.makedirs(SIGNAGE_MEDIA_DIR, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(SIGNAGE_MEDIA_DIR, name), "wb") as f:
        f.write(out.getvalue())
    return jsonify({"success": True, "url": f"/signage/media/{name}", "name": name})


def _signage_upload_video(file):
    if len(_signage_media_list()) >= 200:
        return jsonify({"success": False, "error": "Media library is full (200 files). Delete some first."}), 400
    os.makedirs(SIGNAGE_MEDIA_DIR, exist_ok=True)
    tmp = os.path.join(SIGNAGE_MEDIA_DIR, f".upload-{uuid.uuid4().hex}")
    size = 0
    try:
        with open(tmp, "wb") as f:
            while True:
                chunk = file.stream.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > SIGNAGE_VIDEO_MAX_BYTES:
                    raise ValueError("too big")
                f.write(chunk)
        with open(tmp, "rb") as f:
            head = f.read(16)
        if len(head) >= 12 and head[4:8] == b"ftyp":
            brand = head[8:12]
            if brand in (b"qt  ",):
                raise TypeError("mov")
            ext = "mp4"
        elif head[:4] == b"\x1a\x45\xdf\xa3":
            ext = "webm"
        else:
            raise TypeError("unknown")
        name = f"{uuid.uuid4().hex}.{ext}"
        os.replace(tmp, os.path.join(SIGNAGE_MEDIA_DIR, name))
        return jsonify({"success": True, "url": f"/signage/media/{name}", "name": name, "kind": "video"})
    except ValueError:
        return jsonify({"success": False, "error": "That video is too big (95 MB max). Try exporting it at 1080p."}), 400
    except TypeError as e:
        msg = ("That's a QuickTime (.mov) file. Please export it as MP4 (H.264) so the TVs can play it."
               if str(e) == "mov" else "That file isn't an MP4 or WebM video.")
        return jsonify({"success": False, "error": msg}), 400
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


@app.route('/api/arena/signage/media/<name>', methods=['DELETE'])
@api_perm_required('arena.signage')
def api_arena_signage_media_delete(name):
    if not _SIGNAGE_MEDIA_NAME_RE.match(name or ""):
        return jsonify({"success": False, "error": "Not found."}), 404
    try:
        os.remove(os.path.join(SIGNAGE_MEDIA_DIR, name))
    except FileNotFoundError:
        pass
    return jsonify({"success": True})
