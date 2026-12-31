/* ─── ARENA RADIO (shared by every signage design; included inside the page's main script) ───
   YouTube IFrame API. Starts with sound as soon as the page opens, and gets itself going again
   after a hiccup, with nobody touching the TV.
   - A slow start, buffering or a pause is never treated as "sound not allowed": we just press play again.
   - Only when the browser really refuses sound (no button pressed since the page opened, on some TVs)
     does it play muted, and then it keeps trying to turn the sound on by itself.
   - Once sound has played on this page the browser allows it, so we don't mute after that. ─── */
let radioId = null, ytPlayer = null, ytReady = false, ytLoadAt = 0;
const RD_START_MS = 12000;      // how long a slow TV gets to start with sound before we fall back to muted
const RD_UNMUTE_MS = 4000;      // the same, when turning sound on for a stream that is already playing
const RD_REBUILD_MS = 60000;    // stuck this long: build a fresh player
const RD_RETRY_MS = [5000, 15000, 30000, 60000, 120000];   // waits between tries at turning sound on
const RD_ERROR_MS = [1500, 5000, 15000, 30000, 60000];     // YouTube player errors: come back fast, slow down if they repeat
const RD = { madeAt: 0, stallAt: 0, limit: RD_START_MS, good: 0, soundOk: false, blocked: false, tries: 0, nextTry: 0, soundAt: 0, errs: 0, playSince: 0, errT: null };

function loadYT() {
  // Retry the API script if a TV came up before its network was ready.
  const old = document.getElementById('yt-api');
  if (old && Date.now() - ytLoadAt < 20000) return;
  if (old) old.remove();
  ytLoadAt = Date.now();
  const s = document.createElement('script');
  s.id = 'yt-api'; s.src = 'https://www.youtube.com/iframe_api';
  document.head.appendChild(s);
}
window.onYouTubeIframeAPIReady = () => { ytReady = true; if (radioId && !ytPlayer) createPlayer(radioId); };

function destroyPlayer() {
  clearTimeout(RD.errT);
  if (ytPlayer) { try { ytPlayer.destroy(); } catch (e) {} }
  ytPlayer = null;
  const f = document.getElementById('radio-frame');
  if (f) f.remove();
}
function createPlayer(id) {
  destroyPlayer();
  const d = document.createElement('div'); d.id = 'radio-frame';
  document.querySelector('.yt-wrap').prepend(d);
  Object.assign(RD, { madeAt: Date.now(), stallAt: 0, limit: RD_START_MS, good: 0, soundOk: false, blocked: false, playSince: 0 });
  const mine = ytPlayer = new YT.Player('radio-frame', {
    videoId: id,
    playerVars: { autoplay: 1, controls: 0, modestbranding: 1, rel: 0, loop: 1, playlist: id, playsinline: 1, iv_load_policy: 3, disablekb: 1, origin: location.origin },
    events: {
      onReady: e => {
        if (mine !== ytPlayer) return;
        RD.stallAt = 0;
        if (PREVIEW) { e.target.mute(); e.target.playVideo(); } else soundOn();
      },
      onStateChange: e => {
        if (mine !== ytPlayer) return;
        if (e.data === YT.PlayerState.ENDED) e.target.playVideo();
        else if (e.data === YT.PlayerState.PAUSED) setTimeout(checkAudio, 250);
      },
      // The browser itself says sound isn't allowed yet.
      onAutoplayBlocked: () => { if (mine === ytPlayer && !RD.soundOk) { RD.blocked = true; checkAudio(); } },
      // YouTube's player gives up now and then (error 5): build a fresh one right away.
      onError: () => {
        if (mine !== ytPlayer) return;
        clearTimeout(RD.errT);
        RD.errT = setTimeout(() => { if (radioId && mine === ytPlayer) createPlayer(radioId); }, RD_ERROR_MS[Math.min(RD.errs++, RD_ERROR_MS.length - 1)]);
      }
    }
  });
}
function soundOn() {
  RD.blocked = false; RD.good = 0;
  ytPlayer.unMute(); ytPlayer.setVolume(RADIO_VOL); ytPlayer.playVideo();
}
// True through short interruptions too, so a hiccup can't trigger a reload.
function radioHasSound() { return !!(radioId && RD.soundAt && Date.now() - RD.soundAt < 30 * 60 * 1000); }

function checkAudio() {
  if (!radioId || !ytPlayer) return;
  const now = Date.now();
  if (!ytPlayer.getPlayerState || !ytPlayer.isMuted) {          // the player itself never came up
    if (now - RD.madeAt > RD_REBUILD_MS) createPlayer(radioId);
    return;
  }
  const st = ytPlayer.getPlayerState(), muted = ytPlayer.isMuted();
  if (st === YT.PlayerState.PLAYING) {
    RD.stallAt = 0;
    if (!RD.playSince) RD.playSince = now;
    if (now - RD.playSince > 10000) RD.errs = 0;
    if (PREVIEW) { if (!muted) ytPlayer.mute(); }
    else if (!muted) { if (++RD.good >= 3) { RD.soundOk = true; RD.tries = 0; RD.soundAt = now; } }
    else if (now >= RD.nextTry) { RD.limit = RD_UNMUTE_MS; soundOn(); }
  } else {
    RD.good = RD.playSince = 0;
    if (!RD.stallAt) RD.stallAt = now;
    const stuck = now - RD.stallAt;
    if (stuck > RD_REBUILD_MS) { createPlayer(radioId); return; }
    if (!PREVIEW && !muted && !RD.soundOk && (RD.blocked || stuck > RD.limit)) {
      RD.blocked = false; RD.stallAt = now;
      RD.nextTry = now + RD_RETRY_MS[Math.min(RD.tries++, RD_RETRY_MS.length - 1)];
      ytPlayer.mute(); ytPlayer.playVideo();
    } else if (st !== YT.PlayerState.BUFFERING) ytPlayer.playVideo();
  }
  document.getElementById('radio-muted').classList.toggle('on', !PREVIEW && ytPlayer.isMuted());
}
// Any button on the remote still turns sound on straight away.
function unlockAudio() {
  if (PREVIEW || !ytPlayer || !ytPlayer.unMute) return;
  RD.tries = 0; RD.stallAt = 0; RD.limit = RD_UNMUTE_MS;
  soundOn();
  setTimeout(checkAudio, 600);
}
['keydown', 'pointerdown', 'touchstart'].forEach(ev => document.addEventListener(ev, unlockAudio, { passive: true }));
document.addEventListener('visibilitychange', () => { if (!document.hidden) { RD.stallAt = 0; checkAudio(); } });   // TV woke up
setInterval(checkAudio, 2000);
setInterval(() => { if (radioId && !ytReady) loadYT(); }, 20000);   // API never loaded: try again

function renderRadio(c) {
  const id = shown('radio') && SAFE_YT.test(c.radio_video || '') ? c.radio_video : '';
  if (id !== radioId) {   // only rebuild on change so the stream never restarts mid-song
    radioId = id;
    if (!id) {
      destroyPlayer();
      document.getElementById('radio-muted').classList.remove('on');
    } else if (ytReady) {
      createPlayer(id);
    } else {
      loadYT();
    }
  }
  setText('radio-label', id ? (c.radio_label || '—') : 'Radio off');
}

/* Every 6 h the page checks whether it should reload. A reload can cost the TV its permission to play
   sound, so while the radio is playing it only reloads for a new version of the page, after closing. */
const PAGE_VERSION = {{ (page_version or '')|tojson }};
const PAGE_OPENED = Date.now();
if (!PREVIEW) setInterval(() => {
  if (Date.now() - PAGE_OPENED < 6 * 3600 * 1000) return;
  const updated = !!(DATA && DATA.page_version && DATA.page_version !== PAGE_VERSION);
  const closed = !!(HOURS && HOURS.is_open === false);
  if (!radioHasSound() || (updated && closed)) sigNet.reload();   // only once the page is sure to load
}, 10 * 60 * 1000);

