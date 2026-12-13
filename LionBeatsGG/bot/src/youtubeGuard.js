// YouTube auto-fix for LionBeatsGG.
//
// YouTube changes its player every few weeks, which breaks the Lavalink YouTube add-on
// (youtube-plugin) until a new version comes out. This guard keeps music working on its own:
//
//   1. Every few hours (and soon after real YouTube playback errors) it test-plays a few songs
//      on its own private Lavalink session (fake server ids, no Discord voice, no sound).
//   2. If YouTube is broken, it downloads the newest YouTube add-on builds from the official
//      Lavalink repository (checked against their SHA-1), puts each into its own folder under
//      lavalink/plugin-sets/ and points Lavalink at it via lavalink/youtube-guard.yml.
//   3. It restarts Lavalink ONLY while nobody is listening (run_forever.bat starts it again),
//      test-plays again, keeps the version that works, and goes back to the old one if none do.
//
// No Google account is needed. Everything it does is written to lavalink/youtube-guard-state.json
// and shown on Nova's LionBeatsGG page. Nothing here ever reads or writes application-secrets.yml.

import fs from 'fs';
import path from 'path';
import http from 'http';
import crypto from 'crypto';
import { execFile } from 'child_process';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const WebSocket = require('ws');

const GROUP_PATH = 'dev/lavalink/youtube/youtube-plugin';
const REPOS = {
    release: 'https://maven.lavalink.dev/releases',
    snapshot: 'https://maven.lavalink.dev/snapshots'
};
// Songs that are always on YouTube. A mix of search and direct links, like real use.
const PROBE_SONGS = [
    'https://www.youtube.com/watch?v=kJQP7kiw5Fk',      // Despacito
    'ytmsearch:Blinding Lights The Weeknd',
    'ytsearch:Mr. Brightside The Killers'
];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const short = v => (v && /^[0-9a-f]{40}$/.test(v) ? v.slice(0, 8) : v);

export function createYoutubeGuard(opts) {
    const o = {
        lavalinkDir: opts.lavalinkDir,
        host: opts.host || '127.0.0.1',
        port: opts.port || 2333,
        password: opts.password || '',
        isIdle: opts.isIdle || (() => true),
        log: opts.log || ((...a) => console.log('[YouTube auto-fix]', ...a)),
        supervisorMatch: opts.supervisorMatch || 'run_forever',
        stopFlag: opts.stopFlag || null,
        checkEveryMs: opts.checkEveryMs ?? 6 * 3600 * 1000,
        firstCheckMs: opts.firstCheckMs ?? 3 * 60 * 1000,
        idleWaitMs: opts.idleWaitMs ?? 2 * 3600 * 1000,
        startTimeoutMs: opts.startTimeoutMs ?? 3 * 60 * 1000,
        probeHoldMs: opts.probeHoldMs ?? 12000,
        maxCandidates: opts.maxCandidates ?? 3,
        fetchImpl: opts.fetchImpl || globalThis.fetch,
        repos: opts.repos || REPOS,
        probeSongs: opts.probeSongs || PROBE_SONGS
    };
    const guardYml = path.join(o.lavalinkDir, 'youtube-guard.yml');
    const stateFile = path.join(o.lavalinkDir, 'youtube-guard-state.json');
    const setsDir = path.join(o.lavalinkDir, 'plugin-sets');

    let state = { status: 'unknown', message: 'Not checked yet.', running: null, lastCheck: null, lastFix: null, failed: {}, events: [] };
    try { state = { ...state, ...JSON.parse(fs.readFileSync(stateFile, 'utf8')) }; } catch { /* first run */ }
    let busy = false, timer = null, recentErrors = [], lastErrorCheck = 0;

    function save() {
        try {
            const tmp = stateFile + '.tmp';
            fs.writeFileSync(tmp, JSON.stringify(state, null, 2));
            fs.renameSync(tmp, stateFile);
        } catch (e) { o.log('could not save state:', e.message); }
    }
    function event(text) {
        o.log(text);
        state.events.unshift({ at: new Date().toISOString(), text });
        state.events = state.events.slice(0, 25);
        save();
    }
    function setStatus(status, message) { state.status = status; state.message = message; save(); }

    // ---------- Lavalink REST / private probe session ----------
    function req(method, p, body, timeoutMs = 20000) {
        return new Promise((resolve, reject) => {
            const r = http.request({ host: o.host, port: o.port, path: p, method, timeout: timeoutMs,
                headers: { Authorization: o.password, 'Content-Type': 'application/json' } }, res => {
                let d = ''; res.on('data', c => d += c);
                res.on('end', () => { let j = d; try { j = JSON.parse(d || '{}'); } catch { /* text */ } resolve({ status: res.statusCode, body: j }); });
            });
            r.on('timeout', () => r.destroy(new Error('timeout')));
            r.on('error', reject);
            if (body) r.write(JSON.stringify(body));
            r.end();
        });
    }
    async function runningYoutubeVersion() {
        try {
            const r = await req('GET', '/v4/info', null, 5000);
            if (r.status !== 200) return { up: r.status !== 401, version: null };
            const p = (r.body.plugins || []).find(x => x.name === 'youtube-plugin');
            return { up: true, version: p ? p.version : null };
        } catch { return { up: false, version: null }; }
    }

    // Test-plays the probe songs on a private session. ok = at least 2 of 3 really started.
    async function probe() {
        const results = [];
        let ws;
        try {
            const sid = await new Promise((resolve, reject) => {
                ws = new WebSocket(`ws://${o.host}:${o.port}/v4/websocket`, { headers: {
                    Authorization: o.password, 'User-Id': '100000000000000001', 'Client-Name': 'LionBeatsGG-youtube-check/1.0' } });
                const t = setTimeout(() => reject(new Error('no session')), 8000);
                ws.on('message', m => { try { const d = JSON.parse(m); if (d.op === 'ready') { clearTimeout(t); resolve(d.sessionId); } } catch { /* ignore */ } });
                ws.on('error', e => { clearTimeout(t); reject(e); });
            });
            const events = {};
            ws.on('message', m => { try { const d = JSON.parse(m); if (d.op === 'event') (events[d.guildId] ||= []).push(d); } catch { /* ignore */ } });
            let g = 900000000000000100n + BigInt(Math.floor(Math.random() * 1000) * 10);
            await Promise.all(o.probeSongs.map(async ident => {
                const gid = String(g++);
                const res = { song: ident, ok: false, why: '' };
                results.push(res);
                try {
                    const l = (await req('GET', '/v4/loadtracks?identifier=' + encodeURIComponent(ident))).body;
                    const tr = l.loadType === 'track' ? l.data : l.loadType === 'search' ? l.data[0] : l.loadType === 'playlist' ? l.data.tracks[0] : null;
                    if (!tr) { res.why = 'could not find the song (' + (l.loadType || 'no answer') + ')'; return; }
                    res.title = tr.info.title;
                    await req('PATCH', `/v4/sessions/${sid}/players/${gid}`, { track: { encoded: tr.encoded }, volume: 1 });
                    const until = Date.now() + o.probeHoldMs;
                    while (Date.now() < until) {
                        if ((events[gid] || []).some(e => e.type === 'TrackExceptionEvent' || e.type === 'TrackEndEvent')) break;
                        await sleep(500);
                    }
                    const evs = events[gid] || [];
                    const ex = evs.find(e => e.type === 'TrackExceptionEvent');
                    const p = (await req('GET', `/v4/sessions/${sid}/players/${gid}`)).body;
                    if (ex) {
                        res.why = String(ex.exception?.message || 'playback error').split(/\r?\n/)[0].trim().slice(0, 160);
                        // Why each YouTube client failed ("Client [WEB] failed: ..."), to tell a block from a bug.
                        res.clients = String(ex.exception?.cause || '').split(/\r?\n/).filter(l => /failed:/.test(l)).map(l => l.trim().slice(0, 140)).slice(0, 12);
                    }
                    else if (!evs.some(e => e.type === 'TrackStartEvent')) res.why = 'never started';
                    else if (!(p && p.track)) res.why = 'stopped right away';
                    else res.ok = true;
                } catch (e) { res.why = e.message; }
                finally { await req('DELETE', `/v4/sessions/${sid}/players/${gid}`).catch(() => {}); }
            }));
        } catch (e) {
            return { reachable: false, ok: false, results, error: e.message };
        } finally { try { ws && ws.close(); } catch { /* ignore */ } }
        const good = results.filter(r => r.ok).length;
        return { reachable: true, ok: good >= Math.min(2, o.probeSongs.length), good, total: results.length, results };
    }

    // ---------- plugin folders ----------
    function activeDir() {
        try {
            const m = fs.readFileSync(guardYml, 'utf8').match(/pluginsDir:\s*"?([^"\n]+?)"?\s*$/m);
            if (m) return path.resolve(o.lavalinkDir, m[1]);
        } catch { /* not written yet */ }
        return path.join(o.lavalinkDir, 'plugins');
    }
    function youtubeJarIn(dir) {
        try { return fs.readdirSync(dir).find(f => /^youtube-plugin-.+\.jar$/i.test(f)) || null; } catch { return null; }
    }
    function versionOfJar(name) { return name ? name.replace(/^youtube-plugin-/i, '').replace(/\.jar$/i, '') : null; }
    function pointLavalinkAt(dir) {
        const rel = './' + path.relative(o.lavalinkDir, dir).split(path.sep).join('/');
        const text = '# Written automatically by the LionBeatsGG YouTube auto-fix (bot/src/youtubeGuard.js).\n' +
            '# It tells Lavalink which folder of add-ons to load. Do not edit by hand.\n' +
            `lavalink:\n  pluginsDir: "${rel}"\n`;
        const tmp = guardYml + '.tmp';
        fs.writeFileSync(tmp, text);
        fs.renameSync(tmp, guardYml);
    }

    async function getText(url) {
        const r = await o.fetchImpl(url, { signal: AbortSignal.timeout(30000) });
        if (!r.ok) throw new Error(`${url} -> HTTP ${r.status}`);
        return r.text();
    }
    async function candidates(exclude) {
        const lists = [];
        for (const [kind, repo] of Object.entries(o.repos)) {
            try {
                const xml = await getText(`${repo}/${GROUP_PATH}/maven-metadata.xml`);
                const latest = (xml.match(/<latest>([^<]+)<\/latest>/) || xml.match(/<release>([^<]+)<\/release>/) || [])[1];
                const updated = (xml.match(/<lastUpdated>(\d+)<\/lastUpdated>/) || [])[1] || '0';
                const versions = [...xml.matchAll(/<version>([^<]+)<\/version>/g)].map(m => m[1]);
                // Only the newest release is worth trying (older ones are older than what we run);
                // for test builds the newest few, newest first.
                const order = kind === 'release' ? [latest] : [latest, ...versions.reverse()];
                lists.push({ kind, repo, updated, order: order.filter(Boolean) });
            } catch (e) { o.log(`could not read the ${kind} list: ${e.message}`); }
        }
        lists.sort((a, b) => b.updated.localeCompare(a.updated));  // newest repository activity first
        const out = [], seen = new Set(exclude.filter(Boolean));
        const take = (l, n) => { let k = 0; for (const v of l.order) { if (k >= n) break; if (seen.has(v)) continue; seen.add(v); out.push({ version: v, repo: l.repo, kind: l.kind }); k++; } };
        for (const l of lists) take(l, 1);          // newest of each kind first
        for (const l of lists) take(l, 2);          // then the test builds just before
        const failedRecently = v => state.failed[v] && Date.now() - Date.parse(state.failed[v]) < 3 * 24 * 3600 * 1000;
        return out.filter(c => !failedRecently(c.version)).slice(0, o.maxCandidates);
    }
    async function prepareSet(c, fromDir) {
        const dir = path.join(setsDir, 'youtube-' + short(c.version));
        const jarName = `youtube-plugin-${c.version}.jar`;
        fs.mkdirSync(dir, { recursive: true });
        // Bring along every other add-on (e.g. LavaSrc for Spotify) unchanged.
        for (const f of fs.readdirSync(fromDir)) {
            if (!/\.jar$/i.test(f) || /^youtube-plugin-/i.test(f)) continue;
            if (!fs.existsSync(path.join(dir, f))) fs.copyFileSync(path.join(fromDir, f), path.join(dir, f));
        }
        for (const f of fs.readdirSync(dir)) if (/^youtube-plugin-/i.test(f) && f !== jarName) fs.rmSync(path.join(dir, f), { force: true });
        const target = path.join(dir, jarName);
        if (!fs.existsSync(target)) {
            const base = `${c.repo}/${GROUP_PATH}/${c.version}/${jarName}`;
            const sha1 = (await getText(base + '.sha1')).trim().split(/\s+/)[0].toLowerCase();
            const r = await o.fetchImpl(base, { signal: AbortSignal.timeout(120000) });
            if (!r.ok) throw new Error(`download failed (HTTP ${r.status})`);
            const buf = Buffer.from(await r.arrayBuffer());
            const got = crypto.createHash('sha1').update(buf).digest('hex');
            if (got !== sha1) throw new Error('download was damaged (checksum mismatch)');
            if (buf.length < 100000 || buf[0] !== 0x50 || buf[1] !== 0x4b) throw new Error('download is not a plugin file');
            fs.writeFileSync(target + '.part', buf);
            fs.renameSync(target + '.part', target);
        }
        return dir;
    }
    function cleanupSets(keep) {
        let dirs = [];
        try { dirs = fs.readdirSync(setsDir).map(d => path.join(setsDir, d)); } catch { return; }
        const keepSet = new Set(keep.map(k => path.resolve(k)));
        dirs.filter(d => !keepSet.has(path.resolve(d)))
            .sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)
            .slice(2)  // also keep the two most recent spare folders
            .forEach(d => { try { fs.rmSync(d, { recursive: true, force: true }); } catch { /* in use */ } });
    }

    // ---------- restarting Lavalink safely ----------
    function run(cmd, args) {
        return new Promise(resolve => execFile(cmd, args, { windowsHide: true, timeout: 30000 }, (err, out) => resolve(err ? '' : String(out))));
    }
    async function lavalinkProcess() {
        const net = await run('netstat', ['-ano', '-p', 'TCP']);
        const line = net.split(/\r?\n/).find(l => new RegExp(`:${o.port}\\s+\\S+\\s+LISTENING\\s+\\d+`).test(l));
        const pid = line ? Number(line.trim().split(/\s+/).pop()) : null;
        if (!pid) return null;
        const ps = `$p=Get-CimInstance Win32_Process -Filter "ProcessId=${pid}"; $q=Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)"; "$($p.Name)|$($q.CommandLine)"`;
        const info = (await run('powershell', ['-NoProfile', '-NonInteractive', '-Command', ps])).trim();
        const [name, parentCmd] = [info.split('|')[0], info.split('|').slice(1).join('|')];
        return { pid, name, supervised: parentCmd.toLowerCase().includes(o.supervisorMatch.toLowerCase()) };
    }
    async function waitForIdle() {
        const until = Date.now() + o.idleWaitMs;
        let told = false;
        while (!o.isIdle()) {
            if (Date.now() > until) return false;
            if (!told) { told = true; setStatus('waiting', 'Waiting for everyone to finish listening before updating the YouTube add-on.'); }
            await sleep(30000);
        }
        return true;
    }
    async function restartLavalink() {
        if (o.stopFlag && fs.existsSync(o.stopFlag)) throw new Error('services were stopped from Nova, so Lavalink was not restarted');
        const proc = await lavalinkProcess();
        if (!proc) throw new Error('could not find the running Lavalink');
        if (!/^java(w)?\.exe$/i.test(proc.name || '')) throw new Error(`the program on port ${o.port} is not Lavalink (${proc.name || 'unknown'})`);
        if (!proc.supervised) throw new Error('Lavalink was not started by the LionByte launcher, so it would not come back on its own');
        if (!(await waitForIdle())) throw new Error('people were listening for too long - will try again later');
        await run('taskkill', ['/PID', String(proc.pid), '/F']);
        const until = Date.now() + o.startTimeoutMs;
        await sleep(6000);
        while (Date.now() < until) {
            const r = await runningYoutubeVersion();
            if (r.up && r.version) return r.version;
            await sleep(3000);
        }
        throw new Error('Lavalink did not come back after the restart');
    }

    // ---------- the fix ----------
    async function check(reason) {
        if (busy) return state;
        busy = true;
        try {
            const run0 = await runningYoutubeVersion();
            if (!run0.up) { state.lastCheck = new Date().toISOString(); setStatus('lavalink-down', 'The music server (Lavalink) is not running, so YouTube could not be checked.'); return state; }
            state.running = run0.version;
            const p = await probe();
            state.lastCheck = new Date().toISOString();
            state.lastProbe = { at: state.lastCheck, reason, ...p };
            if (p.ok) { setStatus('ok', `YouTube is working (${p.good} of ${p.total} test songs played).`); return state; }
            if (!p.reachable) { setStatus('lavalink-down', 'Could not talk to the music server to check YouTube.'); return state; }
            if (isIpBlock(p)) {
                // YouTube is refusing this PC's internet address. A newer add-on can't fix that, so
                // don't restart the music server for nothing; just keep checking.
                if (state.status !== 'blocked') event('YouTube is blocking this PC\'s internet address ("not a bot" / "requires login"). A newer add-on can\'t fix that; checking again every few hours.');
                setStatus('blocked', 'YouTube is blocking this PC\'s internet address, so most songs won\'t play. This usually lifts on its own; the auto-fix keeps checking.');
                return state;
            }
            event(`YouTube test failed (${p.good} of ${p.total} played, reason: ${reason}). Starting the auto-fix.`);
            await heal(run0.version);
            return state;
        } catch (e) {
            setStatus('error', 'The auto-fix hit a problem: ' + e.message);
            event('Auto-fix problem: ' + e.message);
            return state;
        } finally { busy = false; }
    }

    // Every failed song was refused with "not a bot" / "requires login" (and no add-on bug like a
    // broken cipher): that's YouTube blocking the IP address, not something an update fixes.
    function isIpBlock(p) {
        const failed = (p.results || []).filter(r => !r.ok);
        if (!failed.length) return false;
        const BLOCK = /not a bot|requires login|sign in to confirm|LOGIN_REQUIRED/i;
        const BUG = /sig function|cipher|signature|n function|decipher|script/i;
        return failed.every(r => {
            const lines = r.clients || [];
            return lines.length > 0 && lines.some(l => BLOCK.test(l)) && !lines.some(l => BUG.test(l));
        });
    }

    async function tryDir(dir, label) {
        pointLavalinkAt(dir);
        setStatus('fixing', `Trying YouTube add-on ${label}...`);
        const ver = await restartLavalink();
        state.running = ver;
        const p = await probe();
        state.lastProbe = { at: new Date().toISOString(), reason: 'after update to ' + label, ...p };
        save();
        return p.ok;
    }

    async function heal(runningVersion) {
        const origDir = activeDir();
        const origVersion = versionOfJar(youtubeJarIn(origDir));
        // A newer add-on may already be in place but Lavalink was never restarted to load it.
        if (origVersion && origVersion !== runningVersion) {
            event(`Lavalink is still running add-on ${short(runningVersion)} although ${short(origVersion)} is installed. Restarting it to load the new one.`);
            if (await tryDir(origDir, short(origVersion))) {
                state.lastFix = { at: new Date().toISOString(), from: runningVersion, to: origVersion };
                setStatus('ok', `Fixed: YouTube works again with add-on ${short(origVersion)}.`);
                event(`Fixed: YouTube works with add-on ${short(origVersion)}.`);
                return;
            }
            state.failed[origVersion] = new Date().toISOString();
        }
        const list = await candidates([runningVersion, origVersion]);
        if (!list.length) {
            setStatus('broken', 'YouTube is not working and no newer YouTube add-on is out yet. Will check again in a few hours.');
            event('No newer YouTube add-on available yet.');
            return;
        }
        let restarted = false;
        for (const c of list) {
            let dir;
            try {
                setStatus('fixing', `Downloading YouTube add-on ${short(c.version)} (${c.kind})...`);
                dir = await prepareSet(c, origDir);
            } catch (e) { event(`Could not get add-on ${short(c.version)}: ${e.message}`); continue; }  // e.g. internet hiccup: not the add-on's fault
            try {
                restarted = true;
                if (await tryDir(dir, short(c.version))) {
                    state.lastFix = { at: new Date().toISOString(), from: runningVersion, to: c.version };
                    setStatus('ok', `Fixed: YouTube works again with add-on ${short(c.version)}.`);
                    event(`Fixed: YouTube works with add-on ${short(c.version)}.`);
                    cleanupSets([dir, origDir]);
                    return;
                }
                event(`Add-on ${short(c.version)} did not fix YouTube.`);
                state.failed[c.version] = new Date().toISOString();
            } catch (e) {
                event(`Add-on ${short(c.version)}: ${e.message}`);
                if (/listening for too long|stopped from Nova|not started by|not Lavalink|could not find/.test(e.message)) {
                    pointLavalinkAt(origDir);  // nothing was restarted; leave things as they were
                    setStatus('broken', 'YouTube is not working. ' + e.message.charAt(0).toUpperCase() + e.message.slice(1) + '.');
                    return;
                }
                state.failed[c.version] = new Date().toISOString();
            }
        }
        // Nothing helped: go back to what was there before.
        if (!restarted) {
            pointLavalinkAt(origDir);
            setStatus('broken', 'YouTube is not working and the newer add-ons could not be downloaded. Will try again in a few hours.');
            return;
        }
        event('No add-on fixed YouTube. Going back to the previous one.');
        try { await tryDir(origDir, short(origVersion || 'previous')); } catch (e) { event('Going back failed: ' + e.message); }
        setStatus('broken', 'YouTube is not working and the newest add-ons did not fix it. Will try again in a few hours.');
    }

    return {
        start() {
            if (timer) return;
            setTimeout(() => check('first check after start'), o.firstCheckMs).unref?.();
            timer = setInterval(() => check('regular check'), o.checkEveryMs);
            timer.unref?.();
        },
        stop() { if (timer) clearInterval(timer); timer = null; },
        // Called on real YouTube playback errors: two within 15 minutes trigger a check (at most every 20 min).
        reportPlaybackError(text) {
            if (!/All clients failed|not a bot|confirm you|sig function|cipher|signature|requires login|403/i.test(text || '')) return;
            const now = Date.now();
            recentErrors = recentErrors.filter(t => now - t < 15 * 60 * 1000);
            recentErrors.push(now);
            if (recentErrors.length >= 2 && now - lastErrorCheck > 20 * 60 * 1000 && !busy) {
                lastErrorCheck = now;
                setTimeout(() => check('songs failing to play'), 5000);
            }
        },
        check,
        probe,
        status() {
            return { status: state.status, message: state.message, running: state.running, lastCheck: state.lastCheck,
                lastFix: state.lastFix, busy, events: state.events.slice(0, 5) };
        }
    };
}
