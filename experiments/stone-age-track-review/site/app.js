/* Track review: a synced multitrack player with note lanes and timed comments.
   Data lives beside the page: data/tracks.json lists tracks and versions, and
   data/<track>/<version>/track.json holds bars, parts, notes and audio file names.
   Add a version or a track by adding its folder and listing it in tracks.json. */
'use strict';
(function () {
  const $ = (s) => document.querySelector(s);
  const mk = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  };
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
  const noteName = (p) => NOTE_NAMES[((p % 12) + 12) % 12] + (Math.floor(p / 12) - 1);
  const fmtTime = (t, d) => {
    d = d == null ? 2 : d;
    const k = Math.pow(10, d);
    t = Math.round(Math.max(0, t) * k) / k;
    const m = Math.floor(t / 60);
    const s = t - m * 60;
    return m + ':' + (s < 10 ? '0' : '') + s.toFixed(d);
  };

  const RULER_H = 46;        // flags row, bar row, seconds row
  const PLAYHEAD_AT = 0.4;   // playhead position as a share of the visible width
  const ZOOMS = [15, 30, 60, 120, 240];   // pixels per second
  const WAVE_BINS = 400;     // waveform points per second
  const MP3_LEAD = 1105 / 44100;   // encoder delay, used only if a browser does not trim it
  const LS_COMMENTS = 'trackReview.comments.v1';
  const LS_VIEW = 'trackReview.view.v1';

  const S = {
    index: null, trackId: null, versionId: null, track: null,
    pos: 0, playing: false, pps: 60,
    origOn: false, rebuildOn: true, off: new Set(), solo: new Set(),
    loopBars: 0, loopFrom: 0,
    selLane: null, selNote: null,       // selNote: {part, i}
    hotComment: null,
    ready: false,
  };
  let lanes = [];          // [{id, kind, name, short, color, y, h, part, lo, hi, rowH, maxLen, peaks}]
  let totalH = RULER_H;
  let viewW = 300;
  let dpr = 1;
  let colors = null;

  const scroller = $('#scroll'), spacer = $('#spacer'), canvas = $('#cv'), g = canvas.getContext('2d');

  /* ---------- time helpers ---------- */
  const dur = () => (S.track ? S.track.duration : 0);
  function barIndexAt(t) {
    const b = S.track.bars;
    let lo = 0, hi = b.length - 2;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (b[mid] <= t + 1e-6) lo = mid; else hi = mid - 1;
    }
    return Math.max(0, lo);
  }
  function barBeat(t) {
    if (!S.track.bars.length) return { bar: null, beat: null };
    const b = S.track.bars, i = barIndexAt(t);
    const len = b[i + 1] - b[i];
    const beat = 1 + clamp((t - b[i]) / len, 0, 0.99999) * S.track.beatsPerBar;
    return { bar: i + 1, beat: Math.floor(beat * 10 + 1e-4) / 10 };
  }
  const barBeatText = (t) => { const x = barBeat(t); if (!x.bar) return 'No bar grid'; return 'bar ' + x.bar + ', beat ' + x.beat.toFixed(1); };
  function loopRange() {
    if (!S.loopBars || !S.track) return null;
    const b = S.track.bars, last = b.length - 1;
    const a = clamp(S.loopFrom, 0, last - 1);
    return [b[a], b[Math.min(a + S.loopBars, last)]];
  }

  /* ---------- audio ---------- */
  const AC = window.AudioContext || window.webkitAudioContext;
  let ctx = null, master = null;
  let audio = [];           // [{id, buf, gain, src, lead}]
  let playRef = null;       // {when, offset}
  let loadToken = 0;
  let silentEl = null;

  function ensureCtx() {
    if (ctx) return ctx;
    try { ctx = new AC({ sampleRate: 44100, latencyHint: 'interactive' }); } catch (e) { ctx = new AC(); }
    master = ctx.createGain();
    master.gain.value = 0.9;
    master.connect(ctx.destination);
    ctx.onstatechange = () => {
      if (S.playing && ctx.state !== 'running') { S.pos = curPos(); haltAudio(); S.playing = false; setScroll(S.pos); syncTransport(); requestDraw(); }
    };
    return ctx;
  }
  function decode(ab) {
    return new Promise((res, rej) => {
      try {
        const p = ctx.decodeAudioData(ab, res, rej);
        if (p && p.catch) p.catch(rej);
      } catch (e) { rej(e); }
    });
  }
  function monoIfSame(buf) {
    if (buf.numberOfChannels < 2) return buf;
    const a = buf.getChannelData(0), b = buf.getChannelData(1);
    for (let i = 0; i < a.length; i += 53) if (Math.abs(a[i] - b[i]) > 2e-4) return buf;
    const m = ctx.createBuffer(1, buf.length, buf.sampleRate);
    m.getChannelData(0).set(a);
    return m;
  }
  // Some browsers keep an mp3's lead-in of about 25 ms, which would put the sound late against
  // the notes. The data records where each file's sound first gets loud; measure the same thing
  // in this browser's decode and shift by the difference.
  function leadIn(buf, expected) {
    if (typeof expected !== 'number') return buf.duration - dur() > 0.02 ? MP3_LEAD : 0;
    const chans = [];
    for (let c = 0; c < Math.min(2, buf.numberOfChannels); c++) chans.push(buf.getChannelData(c));
    let peak = 0;
    for (let c = 0; c < chans.length; c++) { const d = chans[c]; for (let i = 0; i < d.length; i++) { const v = d[i] < 0 ? -d[i] : d[i]; if (v > peak) peak = v; } }
    if (!peak) return 0;
    const th = 0.1 * peak, n = buf.length;
    let first = -1;
    for (let i = 0; i < n && first < 0; i++) {
      for (let c = 0; c < chans.length; c++) { const v = chans[c][i]; if (v > th || -v > th) { first = i; break; } }
    }
    if (first < 0) return 0;
    const shift = first / buf.sampleRate - expected;
    return shift > 0.0005 && shift < 0.06 ? shift : 0;
  }
  function makePeaks(buf, lead) {
    const sr = buf.sampleRate, n = Math.ceil(dur() * WAVE_BINS);
    const out = new Float32Array(n);
    const chans = [];
    for (let c = 0; c < buf.numberOfChannels; c++) chans.push(buf.getChannelData(c));
    const step = sr / WAVE_BINS, off = Math.round(lead * sr);
    let mx = 0;
    for (let i = 0; i < n; i++) {
      const a = off + Math.floor(i * step), b = Math.min(buf.length, off + Math.floor((i + 1) * step));
      let m = 0;
      for (let c = 0; c < chans.length; c++) {
        const d = chans[c];
        for (let j = a; j < b; j++) { const v = d[j] < 0 ? -d[j] : d[j]; if (v > m) m = v; }
      }
      out[i] = m;
      if (m > mx) mx = m;
    }
    // The scale is monotonic, so apply it once before taking per-pixel maxima.
    if (mx) for (let i = 0; i < n; i++) out[i] = Math.pow(out[i] / mx, 0.7);
    return out;
  }
  async function loadAudio(base) {
    const token = ++loadToken;
    ensureCtx();
    haltAudio();
    S.playing = false; S.ready = false;
    audio = [];
    syncTransport();
    const want = lanes.filter((l) => l.audioFile);
    let done = 0;
    const line = $('#loadline');
    line.classList.remove('err');
    const show = () => { line.hidden = false; line.textContent = 'Loading audio, ' + done + ' of ' + want.length + ' tracks ready'; };
    show();
    const queue = want.slice();
    const failed = [];
    async function worker() {
      while (queue.length) {
        const lane = queue.shift();
        try {
          const r = await fetch(base + lane.audioFile, { cache: 'no-cache' });
          if (!r.ok) throw new Error('HTTP ' + r.status);
          const ab = await r.arrayBuffer();
          let buf = await decode(ab);
          if (token !== loadToken) return;
          buf = monoIfSame(buf);
          const lead = leadIn(buf, lane.onset);
          const gain = ctx.createGain();
          gain.gain.value = 0;
          gain.connect(master);
          audio.push({ id: lane.id, buf: buf, gain: gain, src: null, lead: lead });
          lane.peaks = makePeaks(buf, lead);
          done++; show(); requestDraw();
          await new Promise((r2) => setTimeout(r2, 0));
        } catch (e) {
          failed.push(lane.short);
        }
      }
    }
    await Promise.all([worker(), worker(), worker()]);
    if (token !== loadToken) return;
    if (failed.length) {
      line.classList.add('err');
      line.textContent = 'Could not load the audio for ' + failed.join(', ') + '. Reload the page to try again.';
      return;
    }
    S.ready = true;
    line.hidden = true;
    applyGains(true);
    syncTransport();
  }
  function audible(id) {
    if (S.solo.size) return S.solo.has(id);
    if (id === 'original') return S.origOn;
    return S.rebuildOn && !S.off.has(id);
  }
  function applyGains(now) {
    if (!ctx) return;
    audio.forEach((a) => {
      const v = audible(a.id) ? 1 : 0;
      if (now) a.gain.gain.setValueAtTime(v, ctx.currentTime);
      else a.gain.gain.setTargetAtTime(v, ctx.currentTime, 0.012);
    });
  }
  function startAudio(offset) {
    haltAudio();
    const when = ctx.currentTime + 0.05;
    const lp = loopRange();
    audio.forEach((a) => {
      const s = ctx.createBufferSource();
      s.buffer = a.buf;
      s.connect(a.gain);
      if (lp) { s.loop = true; s.loopStart = lp[0] + a.lead; s.loopEnd = lp[1] + a.lead; }
      s.start(when, Math.min(offset + a.lead, a.buf.duration - 0.001));
      a.src = s;
    });
    playRef = { when: when, offset: offset };
  }
  function haltAudio() {
    audio.forEach((a) => {
      if (a.src) { try { a.src.stop(); } catch (e) { /* not started */ } try { a.src.disconnect(); } catch (e) { /* gone */ } a.src = null; }
    });
    playRef = null;
  }
  function curPos() {
    if (!S.playing || !playRef) return S.pos;
    const lat = clamp(ctx.outputLatency || 0, 0, 0.3);
    let p = playRef.offset + Math.max(0, ctx.currentTime - playRef.when - lat);
    const lp = loopRange();
    if (lp && p >= lp[1]) p = lp[0] + ((p - lp[0]) % (lp[1] - lp[0]));
    return Math.min(p, dur());
  }
  function unmuteIOS() {
    // Keeps sound on when an iPhone's silent switch is set.
    try { if (navigator.audioSession) { navigator.audioSession.type = 'playback'; return; } } catch (e) { /* older system */ }
    if (silentEl || !/iP(hone|ad|od)/.test(navigator.userAgent)) return;
    try {
      silentEl = new Audio('data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=');
      silentEl.loop = true;
      const p = silentEl.play();
      if (p && p.catch) p.catch(() => {});
    } catch (e) { /* fine without it */ }
  }
  async function play() {
    if (!S.ready || S.playing) return;
    unmuteIOS();
    try { await ctx.resume(); } catch (e) { /* stays suspended */ }
    if (ctx.state !== 'running') {
      const line = $('#loadline');
      line.hidden = false; line.textContent = 'The browser did not start the sound. Press play again.';
      return;
    }
    $('#loadline').hidden = true;
    if (S.pos >= dur() - 0.02) setPos(0);
    anchorLoop(S.pos);
    applyGains(true);
    startAudio(S.pos);
    S.playing = true;
    syncTransport();
    requestDraw();
  }
  function pause() {
    if (!S.playing) return;
    S.pos = curPos();
    haltAudio();
    S.playing = false;
    setScroll(S.pos);
    syncTransport();
    requestDraw();
  }
  function anchorLoop(t) {
    if (!S.loopBars) return;
    const lp = loopRange();
    if (!lp || t < lp[0] - 1e-4 || t >= lp[1] - 1e-4) S.loopFrom = barIndexAt(Math.min(t, dur() - 0.01));
  }
  function setPos(t) {
    S.pos = clamp(t, 0, dur());
  }
  function seek(t) {
    setPos(t);
    anchorLoop(S.pos);
    if (S.playing) startAudio(S.pos);
    setScroll(S.pos);
    updateReadout();
    requestDraw();
  }

  /* ---------- scroll and scrub ---------- */
  let prog = null;           // our own last scroll write
  let lastSL = 0;
  const hold = { touch: false, wheel: 0, mouse: false };
  const scrub = { active: false, wasPlaying: false, timer: 0, basePos: 0, baseLeft: 0 };
  const holding = () => hold.touch || hold.mouse || performance.now() - hold.wheel < 200;

  function setScroll(t) {
    const v = t * S.pps;
    prog = { v: v, at: performance.now() };
    scroller.scrollLeft = v;
    lastSL = scroller.scrollLeft;
  }
  function beginScrub() {
    scrub.active = true;
    scrub.wasPlaying = S.playing;
    scrub.basePos = curPos();
    scrub.baseLeft = lastSL;
    if (S.playing) { S.pos = scrub.basePos; haltAudio(); S.playing = false; }
  }
  function armScrubEnd() {
    clearTimeout(scrub.timer);
    scrub.timer = setTimeout(() => {
      if (hold.touch || hold.mouse) return;
      if (!scrub.active) return;
      scrub.active = false;
      anchorLoop(S.pos);
      setScroll(S.pos);
      if (scrub.wasPlaying) { scrub.wasPlaying = false; play(); } else syncTransport();
      requestDraw();
    }, 170);
  }
  scroller.addEventListener('scroll', () => {
    const sl = scroller.scrollLeft;
    if (!scrub.active) {
      if (prog && performance.now() - prog.at < 300 && Math.abs(sl - prog.v) < 2) { lastSL = sl; return; }
      if (Math.abs(sl - lastSL) < 1.5) return;
      if (S.playing && !holding()) return;
      beginScrub();
    }
    lastSL = sl;
    setPos(scrub.basePos + (sl - scrub.baseLeft) / S.pps);
    updateReadout();
    requestDraw();
    armScrubEnd();
  }, { passive: true });
  // Reserve native scrolling for touches that did not start on a flag.
  scroller.addEventListener('touchstart', (e) => {
    if (flagDrag) { e.preventDefault(); return; }
    hold.touch = true;
    lastSL = scroller.scrollLeft;
  }, { passive: false });
  const touchEnd = () => { hold.touch = false; if (scrub.active) armScrubEnd(); };
  scroller.addEventListener('touchend', touchEnd, { passive: true });
  scroller.addEventListener('touchcancel', touchEnd, { passive: true });
  scroller.addEventListener('wheel', () => { hold.wheel = performance.now(); }, { passive: true });

  function flagAt(x, y) {
    if (y < 0 || y >= 22) return null;
    const cx = Math.round(viewW * PLAYHEAD_AT);
    let best = null, distance = 15;
    for (const c of trackComments()) {
      const d = Math.abs(cx + (c.t - S.pos) * S.pps - x);
      if (d < distance) { distance = d; best = c; }
    }
    return best;
  }

  let flagDrag = null, ignoreFlagClick = false;
  const dragTime = $('#dragTime');
  canvas.addEventListener('pointerdown', (e) => {
    ignoreFlagClick = false;
    if (!S.track || !e.isPrimary || e.button !== 0) return;
    const rect = canvas.getBoundingClientRect();
    const c = flagAt(e.clientX - rect.left, e.clientY - rect.top);
    if (!c) return;
    if (composer) closeComposer();
    flagDrag = { pointer: e.pointerId, c, x: e.clientX, origin: S.pos, start: c.t, t: c.t, moved: false };
    canvas.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  function moveFlag(e) {
    const f = flagDrag;
    if (!f || f.pointer !== e.pointerId) return;
    const dx = e.clientX - f.x;
    if (!f.moved && Math.abs(dx) < 5) return;
    f.moved = true;
    f.t = clamp(f.start + dx / S.pps, 0, dur());
    dragTime.textContent = fmtTime(f.t, 3) + (S.track.bars.length ? ' · ' + barBeatText(f.t) : '');
    dragTime.hidden = false;
    dragTime.style.left = clamp(e.clientX - dragTime.offsetWidth / 2, 4, innerWidth - dragTime.offsetWidth - 4) + 'px';
    dragTime.style.top = Math.max(4, canvas.getBoundingClientRect().top - dragTime.offsetHeight - 6) + 'px';
    requestDraw();
  }
  function cancelFlag() {
    flagDrag = null;
    dragTime.hidden = true;
    requestDraw();
  }
  canvas.addEventListener('pointermove', moveFlag);
  canvas.addEventListener('lostpointercapture', (e) => {
    if (flagDrag && flagDrag.pointer === e.pointerId) cancelFlag();
  });
  canvas.addEventListener('pointerup', (e) => {
    const f = flagDrag;
    if (!f || f.pointer !== e.pointerId) return;
    moveFlag(e);
    cancelFlag();
    ignoreFlagClick = true;
    const c = comments.find((item) => item.id === f.c.id);
    if (!c) return;
    if (!f.moved) { editFlag(c); return; }
    c.t = Math.round(f.t * 1000) / 1000;
    S.hotComment = c.id;
    touch(c);
  });
  function editFlag(c) {
    focusComment(c.id);
    openComposer(c, true);
  }

  // Mouse: drag the timeline to scrub; a plain click is handled below.
  let drag = null, suppressClick = false;
  scroller.addEventListener('pointerdown', (e) => {
    if (flagDrag || e.pointerType !== 'mouse' || e.button !== 0) return;
    hold.mouse = true;
    lastSL = scroller.scrollLeft;
    drag = e.target === canvas ? { x: e.clientX, sl: scroller.scrollLeft, moved: false } : null;
  });
  window.addEventListener('pointermove', (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x;
    if (!drag.moved && Math.abs(dx) < 4) return;
    drag.moved = true;
    scroller.scrollLeft = drag.sl - dx;
  });
  window.addEventListener('pointerup', () => {
    if (!hold.mouse) return;
    hold.mouse = false;
    if (drag && drag.moved) { suppressClick = true; setTimeout(() => { suppressClick = false; }, 0); }
    drag = null;
    if (scrub.active) armScrubEnd();
  });

  /* ---------- layout ---------- */
  function buildLanes() {
    const t = S.track;
    lanes = [];
    let y = RULER_H;
    lanes.push({ id: 'original', kind: 'wave', name: t.original.name, short: t.original.short, color: 'orig', y: y, h: 76, audioFile: t.original.audio, onset: t.original.onset });
    y += 76;
    t.parts.forEach((p, i) => {
      const lane = { id: p.id, kind: p.kind, name: p.name, short: p.short, color: String((i % 6) + 1), part: p, y: y, audioFile: p.audio, onset: p.onset, approximate: !!p.approximate };
      let maxLen = 0;
      p.notes.forEach((n) => { if (n[1] > maxLen) maxLen = n[1]; });
      lane.maxLen = maxLen;
      if (p.kind === 'rows') {
        lane.rows = p.rows.length;
        lane.h = Math.max(72, lane.rows * 6 + 14);
        lane.rowH = (lane.h - 14) / lane.rows;
      } else {
        let lo = 127, hi = 0;
        p.notes.forEach((n) => { if (n[2] < lo) lo = n[2]; if (n[2] > hi) hi = n[2]; });
        if (lo > hi) { lo = 60; hi = 60; }
        lane.lo = lo - 1; lane.hi = hi + 1;
        lane.range = noteName(lo) + (hi > lo ? ' to ' + noteName(hi) : '');
        const n = lane.hi - lane.lo + 1;
        lane.h = clamp(n * 6 + 14, 72, 118);
        lane.rowH = (lane.h - 14) / n;
      }
      y += lane.h;
      lanes.push(lane);
    });
    totalH = y;
    buildHeads();
    resize();
  }
  function noteY(lane, v) {
    if (lane.kind === 'rows') return lane.y + 7 + v * lane.rowH;
    return lane.y + 7 + (lane.hi - v) * lane.rowH;
  }
  function buildHeads() {
    const heads = $('#heads');
    heads.textContent = '';
    const rh = mk('div', 'rulerhead');
    rh.style.height = RULER_H + 'px';
    const zo = mk('button', null, '\u2212'); zo.type = 'button'; zo.id = 'zoomOut'; zo.setAttribute('aria-label', 'Zoom out');
    const zi = mk('button', null, '+'); zi.type = 'button'; zi.id = 'zoomIn'; zi.setAttribute('aria-label', 'Zoom in');
    zo.onclick = () => zoom(-1); zi.onclick = () => zoom(1);
    rh.append(zo, zi);
    heads.append(rh);
    lanes.forEach((l) => {
      const h = mk('div', 'head');
      h.dataset.id = l.id;
      h.style.height = l.h + 'px';
      h.style.setProperty('--c', 'var(--c-' + l.color + ')');
      h.append(mk('span', 'nm', l.short));
      if (l.range) h.append(mk('span', 'rg', l.range));
      else if (l.approximate) h.append(mk('span', 'rg', 'notes approx.'));
      const hb = mk('div', 'hb');
      const tog = mk('button', 'tog', 'On'); tog.type = 'button';
      const solo = mk('button', 'solo', 'Solo'); solo.type = 'button';
      tog.onclick = () => toggleLane(l.id);
      solo.onclick = () => toggleSolo(l.id);
      hb.append(tog, solo);
      h.append(hb);
      heads.append(h);
    });
    syncHeads();
  }
  function syncHeads() {
    document.querySelectorAll('.head').forEach((h) => {
      const id = h.dataset.id;
      const lane = lanes.find((l) => l.id === id);
      const on = id === 'original' ? S.origOn : (S.rebuildOn && !S.off.has(id));
      const tog = h.querySelector('.tog'), solo = h.querySelector('.solo');
      tog.setAttribute('aria-pressed', String(on));
      tog.textContent = on ? 'On' : 'Off';
      tog.setAttribute('aria-label', lane.short + (on ? ', on' : ', off'));
      solo.setAttribute('aria-pressed', String(S.solo.has(id)));
      solo.setAttribute('aria-label', 'Solo ' + lane.short);
      h.classList.toggle('silent', !audible(id));
      h.classList.toggle('sel', S.selLane === id);
    });
    document.querySelectorAll('.seg button').forEach((b) => {
      const m = b.dataset.listen;
      const cur = S.solo.size ? '' : (S.origOn && S.rebuildOn ? 'both' : S.origOn ? 'original' : S.rebuildOn ? 'rebuild' : '');
      b.setAttribute('aria-pressed', String(m === cur));
    });
    const zi = $('#zoomIn'), zo = $('#zoomOut');
    if (zi) { zi.disabled = S.pps >= ZOOMS[ZOOMS.length - 1]; zo.disabled = S.pps <= ZOOMS[0]; }
  }
  function toggleLane(id) {
    if (id === 'original') S.origOn = !S.origOn;
    else if (!S.rebuildOn) { S.rebuildOn = true; S.off.delete(id); }
    else if (S.off.has(id)) S.off.delete(id); else S.off.add(id);
    mixChanged();
  }
  function toggleSolo(id) {
    if (S.solo.has(id)) S.solo.delete(id); else S.solo.add(id);
    mixChanged();
  }
  function setListen(mode) {
    S.solo.clear();
    S.origOn = mode !== 'rebuild';
    S.rebuildOn = mode !== 'original';
    mixChanged();
  }
  function mixChanged() { applyGains(false); syncHeads(); saveView(); requestDraw(); }
  function zoom(dir) {
    const i = ZOOMS.indexOf(S.pps);
    const j = clamp((i < 0 ? 2 : i) + dir, 0, ZOOMS.length - 1);
    if (ZOOMS[j] === S.pps) return;
    const p = curPos();
    S.pps = ZOOMS[j];
    resize();
    setScroll(p);
    syncHeads(); saveView();
  }
  function resize() {
    viewW = Math.max(120, scroller.clientWidth);
    dpr = Math.min(3, window.devicePixelRatio || 1);
    canvas.style.width = viewW + 'px';
    canvas.style.height = totalH + 'px';
    canvas.width = Math.round(viewW * dpr);
    canvas.height = Math.round(totalH * dpr);
    spacer.style.height = totalH + 'px';
    spacer.style.width = Math.ceil(dur() * S.pps + viewW) + 'px';
    setScroll(curPos());
    positionComposer();
    requestDraw();
  }
  let rsT = 0;
  window.addEventListener('resize', () => { clearTimeout(rsT); rsT = setTimeout(() => { if (S.track) resize(); }, 80); });

  /* ---------- drawing ---------- */
  function readColors() {
    const cs = getComputedStyle(document.documentElement);
    const v = (n) => cs.getPropertyValue(n).trim();
    colors = { bg: v('--surface'), bg2: v('--surface-2'), ink: v('--ink'), ink2: v('--ink-2'), muted: v('--muted'), line: v('--line'), soft: v('--line-soft'), play: v('--play'), flag: v('--flag'), flagInk: v('--flag-ink'), mono: v('--mono') || 'monospace', lane: { orig: v('--c-orig') } };
    for (let i = 1; i <= 6; i++) colors.lane[i] = v('--c-' + i);
  }
  let rafId = 0;
  function requestDraw() { if (!rafId) rafId = requestAnimationFrame(frame); }
  function frame() {
    rafId = 0;
    if (S.playing) {
      const p = curPos();
      S.pos = p;
      if (!S.loopBars && p >= dur() - 0.005) { haltAudio(); S.playing = false; S.pos = dur(); setScroll(S.pos); syncTransport(); }
      else if (!holding() && !scrub.active) setScroll(p);
      updateReadout();
    }
    draw();
    if (S.playing) requestDraw();
  }
  function lowerBound(notes, t) {
    let lo = 0, hi = notes.length;
    while (lo < hi) { const m = (lo + hi) >> 1; if (notes[m][0] < t) lo = m + 1; else hi = m; }
    return lo;
  }
  function draw() {
    if (!S.track) return;
    if (!colors) readColors();
    // Keep the time scale under the finger stationary while audio advances.
    const pos = flagDrag ? flagDrag.origin : S.pos;
    const C = colors, W = viewW, H = totalH, pps = S.pps, D = dur();
    const cx = Math.round(W * PLAYHEAD_AT);
    const X = (t) => cx + (t - pos) * pps;
    const t0 = pos - cx / pps, t1 = pos + (W - cx) / pps;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, W, H);
    g.fillStyle = C.bg; g.fillRect(0, 0, W, H);
    g.fillStyle = C.bg2; g.fillRect(0, 0, W, RULER_H);
    const xa = Math.max(0, X(0)), xb = Math.min(W, X(D));
    // outside the track
    g.fillStyle = C.bg2;
    if (xa > 0) g.fillRect(0, RULER_H, xa, H - RULER_H);
    if (xb < W) g.fillRect(xb, RULER_H, W - xb, H - RULER_H);

    // loop band
    const lp = loopRange();
    if (lp) {
      g.globalAlpha = 0.1; g.fillStyle = C.play;
      g.fillRect(X(lp[0]), 0, (lp[1] - lp[0]) * pps, H);
      g.globalAlpha = 1;
    }

    // grid: bars and beats
    const bars = S.track.bars, bpb = S.track.beatsPerBar;
    g.font = '500 11px ' + C.mono; g.textBaseline = 'middle'; g.textAlign = 'left';
    for (let i = 0; i < bars.length; i++) {
      const x = X(bars[i]);
      if (i < bars.length - 1 && pps >= 30) {
        const bl = (bars[i + 1] - bars[i]) / bpb;
        g.fillStyle = C.soft;
        for (let k = 1; k < bpb; k++) {
          const xk = X(bars[i] + k * bl);
          if (xk > -1 && xk < W) g.fillRect(Math.round(xk), RULER_H, 1, H - RULER_H);
        }
      }
      if (x < -60 || x > W + 2) continue;
      g.fillStyle = C.line; g.fillRect(Math.round(x), 16, 1, H - 16);
      if (i < bars.length - 1 && (pps >= 30 || i % 2 === 0)) { g.fillStyle = C.ink; g.fillText(String(i + 1), x + 4, 24); }
    }
    // seconds
    const step = pps >= 120 ? 0.5 : pps >= 50 ? 1 : pps >= 25 ? 2 : 5;
    g.font = '400 10px ' + C.mono; g.fillStyle = C.muted;
    for (let s = Math.max(0, Math.ceil(t0 / step) * step); s <= Math.min(D, t1); s += step) {
      const x = X(s);
      g.fillRect(Math.round(x), RULER_H - 4, 1, 4);
      g.fillText(fmtTime(s, step < 1 ? 1 : 0), x + 3, 39);
    }
    g.fillStyle = C.line; g.fillRect(0, RULER_H - 1, W, 1);

    // lanes
    lanes.forEach((l) => {
      const col = C.lane[l.color];
      const on = audible(l.id);
      const dim = on ? 1 : 0.38;
      if (S.selLane === l.id) { g.globalAlpha = 0.06; g.fillStyle = col; g.fillRect(xa, l.y, xb - xa, l.h); g.globalAlpha = 1; }
      // waveform
      if (l.peaks) {
        const mid = l.y + l.h / 2, half = (l.h - 10) / 2;
        g.globalAlpha = (l.kind === 'wave' ? 0.8 : 0.2) * dim;
        g.fillStyle = col;
        // A single path with thousands of overlapping edges is expensive to rasterize.
        // At fractional scale keep shared subpixel edges in one fill to avoid seams.
        g.beginPath();
        const binsPerPx = WAVE_BINS / pps;
        for (let x = Math.floor(xa); x < xb; x++) {
          const tt = pos + (x - cx) / pps;
          let b0 = Math.floor(tt * WAVE_BINS), b1 = Math.max(b0 + 1, Math.floor(tt * WAVE_BINS + binsPerPx));
          if (b0 < 0) b0 = 0;
          if (b1 > l.peaks.length) b1 = l.peaks.length;
          let m = 0;
          for (let k = b0; k < b1; k++) if (l.peaks[k] > m) m = l.peaks[k];
          const hgt = Math.max(0.5, m * half);
          g.rect(x, mid - hgt, 1, hgt * 2);
          if ((x + 1) % 16 === 0 && Number.isInteger((x + 1) * dpr)) {
            g.fill();
            g.beginPath();
          }
        }
        g.fill();
        g.globalAlpha = 1;
      }
      // notes
      if (l.part) {
        const notes = l.part.notes;
        const nh = Math.max(3, l.rowH - 1);
        const labels = [];      // recent label boxes, to keep names from piling up
        let lastPitch = -1, lastPitchX = -1e9;
        g.font = '500 10px ' + C.mono;
        for (let i = lowerBound(notes, t0 - l.maxLen); i < notes.length; i++) {
          const n = notes[i];
          if (n[0] > t1) break;
          const x = X(n[0]), w = Math.max(2.5, n[1] * pps - 1), y = noteY(l, n[2]);
          g.globalAlpha = (0.5 + 0.5 * clamp(n[3] / 127, 0, 1)) * dim;
          g.fillStyle = col;
          g.fillRect(x, y, w, nh);
          const sel = S.selNote && S.selNote.part === l.id && S.selNote.i === i;
          if (sel) { g.globalAlpha = 1; g.strokeStyle = C.ink; g.lineWidth = 1.5; g.strokeRect(x - 1.5, y - 1.5, w + 3, nh + 3); }
          if (l.kind === 'pitch' && pps >= 60 && (sel || n[2] !== lastPitch || x > lastPitchX + 60)) {
            const ly = y - 6 >= l.y + 6 ? y - 6 : y + nh + 7;
            let free = true;
            for (let k = labels.length - 1; k >= 0 && k >= labels.length - 12; k--) {
              if (Math.abs(labels[k][0] - x) < 26 && Math.abs(labels[k][1] - ly) < 10) { free = false; break; }
            }
            if (free || sel) {
              g.globalAlpha = on ? 0.95 : 0.45; g.fillStyle = C.ink2;
              g.fillText(noteName(n[2]), x, ly);
              labels.push([x, ly]);
              lastPitch = n[2]; lastPitchX = x;
            }
          }
        }
        g.globalAlpha = 1;
      }
      g.fillStyle = C.soft; g.fillRect(0, l.y + l.h - 1, W, 1);
    });

    // comment flags
    const list = trackComments();
    g.font = '600 10px ' + C.mono; g.textAlign = 'center';
    list.forEach((c, i) => {
      const x = X(flagDrag && flagDrag.c.id === c.id ? flagDrag.t : c.t);
      if (x < -12 || x > W + 12) return;
      const hot = S.hotComment === c.id;
      g.globalAlpha = c.done ? 0.4 : 1;
      g.fillStyle = C.flag;
      g.fillRect(Math.round(x), 8, 1, RULER_H - 8);
      const lane = c.part && lanes.find((l) => l.id === c.part);
      if (lane) { g.globalAlpha *= 0.75; g.fillRect(Math.round(x) - 1, lane.y, 2, lane.h - 1); g.globalAlpha = c.done ? 0.4 : 1; }
      g.beginPath(); g.arc(x, 8, hot ? 8 : 7, 0, Math.PI * 2); g.fill();
      g.fillStyle = C.flagInk; g.fillText(String(i + 1), x, 8.5);
      g.globalAlpha = 1;
    });
    g.textAlign = 'left';

    // playhead
    g.fillStyle = C.play;
    const playX = X(S.pos);
    g.fillRect(playX - 0.75, 14, 1.5, H - 14);
    g.beginPath(); g.moveTo(playX - 6, 14); g.lineTo(playX + 6, 14); g.lineTo(playX, 23); g.closePath(); g.fill();
  }

  /* ---------- taps on the timeline ---------- */
  canvas.addEventListener('click', (e) => {
    if (suppressClick || !S.track) return;
    const r = canvas.getBoundingClientRect();
    const x = e.clientX - r.left, y = e.clientY - r.top;
    const cx = Math.round(viewW * PLAYHEAD_AT);
    const pos = curPos();
    const t = pos + (x - cx) / S.pps;
    if (y < RULER_H) {
      const flag = flagAt(x, y);
      if (flag) { editFlag(flag); return; }
      S.selLane = null; S.selNote = null;
      syncSel(); seek(t);
      return;
    }
    const lane = lanes.find((l) => y >= l.y && y < l.y + l.h);
    if (!lane) return;
    S.selLane = lane.id; S.selNote = null;
    let target = t;
    if (lane.part) {
      const notes = lane.part.notes, tol = 9 / S.pps;
      let best = -1, bs = 1e9;
      for (let i = lowerBound(notes, t - lane.maxLen - tol); i < notes.length; i++) {
        const n = notes[i];
        if (n[0] > t + tol) break;
        const dxT = t < n[0] ? n[0] - t : t > n[0] + n[1] ? t - n[0] - n[1] : 0;
        const ny = noteY(lane, n[2]) + Math.max(3, lane.rowH - 1) / 2;
        const dy = Math.abs(y - ny);
        if (dxT > tol || dy > Math.max(lane.rowH * 1.6, 11)) continue;
        const score = dy * 2 + dxT * S.pps;
        if (score < bs) { bs = score; best = i; }
      }
      if (best >= 0) { S.selNote = { part: lane.id, i: best }; target = notes[best][0]; }
    }
    syncSel();
    seek(target);
  });
  function selNoteInfo() {
    if (!S.selNote) return null;
    const lane = lanes.find((l) => l.id === S.selNote.part);
    if (!lane) return null;
    const n = lane.part.notes[S.selNote.i];
    if (!n) return null;
    const name = lane.kind === 'rows' ? lane.part.rows[n[2]] : noteName(n[2]);
    return { lane: lane, n: n, name: name };
  }
  function syncSel() {
    const info = selNoteInfo(), box = $('#selinfo'), txt = $('#selText');
    txt.textContent = '';
    if (info) {
      const b = mk('b', null, info.lane.short + ' \u00b7 ' + info.name);
      txt.append(b, document.createTextNode(' \u00b7 starts ' + fmtTime(info.n[0]) + ' (' + barBeatText(info.n[0]) + ') \u00b7 ' + info.n[1].toFixed(2) + ' s long \u00b7 loudness ' + info.n[3] + ' of 127' + (info.lane.approximate ? ' \u00b7 drum notes are approximate' : '')));
    }
    box.hidden = !info;
    syncHeads();
    requestDraw();
  }
  $('#selClear').onclick = () => { S.selNote = null; syncSel(); };

  /* ---------- transport ---------- */
  function setReadout(el, value) {
    if (el.textContent === value) return;
    if (el.firstChild && el.firstChild.nodeType === Node.TEXT_NODE) el.firstChild.data = value;
    else el.textContent = value;
  }
  const timeOutput = $('#time'), beatOutput = $('#barbeat'), retime = $('#cRetime');
  function updateReadout() {
    if (!S.track) return;
    setReadout(timeOutput, fmtTime(S.pos));
    const x = barBeat(Math.min(S.pos, dur() - 1e-4));
    setReadout(beatOutput, !x.bar ? 'Original' : 'Bar ' + x.bar + ' \u00b7 beat ' + x.beat.toFixed(1));
    if (composer) retime.hidden = Math.abs(S.pos - composer.t) < 0.02;
  }
  function syncTransport() {
    const b = $('#play');
    const showing = S.playing || (scrub.active && scrub.wasPlaying);
    b.disabled = !S.ready;
    b.setAttribute('aria-label', showing ? 'Pause' : 'Play');
    $('#playIcon').firstElementChild.setAttribute('d', showing ? 'M4 3h4v14H4zM12 3h4v14h-4z' : 'M5 3l12 7-12 7z');
    updateReadout();
  }
  $('#play').onclick = () => { if (S.playing) pause(); else play(); };
  $('#prevBar').onclick = () => stepBar(-1);
  $('#nextBar').onclick = () => stepBar(1);
  function stepBar(dir) {
    if (!S.track) return;
    if (!S.track.bars.length) return;
    const b = S.track.bars, p = curPos(), i = barIndexAt(Math.min(p, dur() - 1e-4));
    if (dir < 0) seek(p - b[i] > 0.3 ? b[i] : b[Math.max(0, i - 1)]);
    else seek(b[Math.min(b.length - 1, i + 1)]);
  }
  document.querySelectorAll('.seg button').forEach((b) => { b.onclick = () => setListen(b.dataset.listen); });
  $('#loopSel').onchange = (e) => {
    const p = curPos();
    S.loopBars = Number(e.target.value) || 0;
    if (S.loopBars) S.loopFrom = barIndexAt(Math.min(p, dur() - 0.01));
    if (S.playing) { S.pos = p; startAudio(p); }
    saveView(); requestDraw();
  };
  document.addEventListener('keydown', (e) => {
    const tag = (e.target.tagName || '').toLowerCase();
    if (e.isComposing || e.metaKey || e.ctrlKey || !S.track) return;
    if (composer && e.key === 'Escape') { e.preventDefault(); closeComposer(); return; }
    if (e.target === $('#cText') && e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!e.repeat) $('#cSave').click();
      return;
    }
    if (tag === 'textarea' || e.target.isContentEditable ||
        (tag === 'input' && !['checkbox', 'radio', 'button', 'range', 'file'].includes(e.target.type))) return;
    if (e.key === ' ') {
      e.preventDefault();
      if (!e.repeat) { if (S.playing) pause(); else play(); }
      return;
    }
    if (tag === 'input' || tag === 'select') return;
    if (e.key === 'm' || e.key === 'M') { e.preventDefault(); if (!e.repeat) markPart(); }
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault();
      const d = e.key === 'ArrowLeft' ? -1 : 1;
      if (e.shiftKey) stepBar(d); else seek(curPos() + d * (e.altKey ? 0.01 : 0.1));
    } else if (e.key === 'n' || e.key === 'N') { e.preventDefault(); openComposer(); }
  });

  /* ---------- comments ---------- */
  let comments = [];
  let pendingDeletes = new Set();
  let db = null, dbState = 'pending';   // pending | ok | slow | local
  const writeChain = {};
  let composer = null;                  // {id, t, part, note, noteOn}

  function loadLocal() {
    try {
      const d = JSON.parse(localStorage.getItem(LS_COMMENTS) || 'null');
      if (d && Array.isArray(d.comments)) { comments = d.comments.map(cleanComment).filter(Boolean); pendingDeletes = new Set(d.deleted || []); }
    } catch (e) { /* no storage */ }
  }
  function saveLocal() {
    try { localStorage.setItem(LS_COMMENTS, JSON.stringify({ comments: comments, deleted: Array.from(pendingDeletes) })); } catch (e) { /* no storage */ }
  }
  function cleanComment(c) {
    if (!c || typeof c.text !== 'string' || typeof c.id !== 'string' || !isFinite(c.t)) return null;
    const str = (v, n) => (typeof v === 'string' ? v.slice(0, n) : '');
    const out = { id: c.id.slice(0, 40), track: str(c.track, 40), trackTitle: str(c.trackTitle, 80), version: str(c.version, 40), t: Number(c.t), part: c.part ? str(c.part, 40) : null, partName: str(c.partName, 80), note: null, text: c.text.slice(0, 4000), done: !!c.done, createdAt: Number(c.createdAt) || 0, updatedAt: Number(c.updatedAt) || 0, dirty: !!c.dirty };
    out.kind = c.kind === 'part' ? 'part' : 'note';
    if (c.note && typeof c.note === 'object' && isFinite(c.note.start)) out.note = { name: str(c.note.name, 40), start: Number(c.note.start) };
    return out;
  }
  function forDb(c) {
    const o = Object.assign({}, c);
    delete o.dirty; delete o.id;
    const bb = S.track && c.track === S.trackId ? barBeat(Math.min(c.t, dur() - 1e-4)) : null;
    if (bb) { o.bar = bb.bar; o.beat = bb.beat; }
    return o;
  }
  function push(c) {
    if (!db) return;
    const id = c.id;
    const run = () => db.doc('comments/' + id).set(forDb(c)).then(() => {
      const cur = comments.find((x) => x.id === id);
      if (cur && cur.updatedAt === c.updatedAt) { cur.dirty = false; saveLocal(); renderSaveState(); }
    }).catch(() => {});
    writeChain[id] = (writeChain[id] || Promise.resolve()).then(run);
  }
  function removeRemote(id) {
    if (!db) return;
    const run = () => db.doc('comments/' + id).delete().then(() => { pendingDeletes.delete(id); saveLocal(); }).catch(() => {});
    writeChain[id] = (writeChain[id] || Promise.resolve()).then(run);
  }
  function mergeFromDb(snap, definitive) {
    const remote = new Map();
    snap.docs.forEach((d) => { const v = d.data(); const c = v && cleanComment(Object.assign({}, v, { id: d.id, dirty: false })); if (c) remote.set(d.id, c); });
    const out = [], seen = new Set();
    comments.forEach((c) => {
      const r = remote.get(c.id);
      seen.add(c.id);
      if (r) { if (c.dirty && c.updatedAt >= r.updatedAt) { out.push(c); if (definitive) push(c); } else out.push(r); }
      else if (c.dirty) { out.push(c); if (definitive) push(c); }
      else if (!definitive) out.push(c);
    });
    remote.forEach((r, id) => {
      if (seen.has(id)) return;
      if (pendingDeletes.has(id)) { if (definitive) removeRemote(id); return; }
      out.push(r);
    });
    comments = out;
    saveLocal();
    renderNotes();
    requestDraw();
  }
  async function initDb() {
    const cl = window.claude;
    if (!cl || !cl.use) { dbState = 'local'; renderSaveState(); return; }
    const timer = setTimeout(() => { if (dbState === 'pending') { dbState = 'slow'; renderSaveState(); } }, 10000);
    let d = null;
    try { d = await cl.use('db'); } catch (e) { d = null; }
    if (!d) { clearTimeout(timer); dbState = 'local'; renderSaveState(); return; }
    db = d;
    try {
      db.collection('comments').onSnapshot((snap) => {
        const definitive = !(snap.metadata && snap.metadata.fromCache);
        if (definitive) { clearTimeout(timer); dbState = 'ok'; }
        mergeFromDb(snap, definitive);
        renderSaveState();
      }, () => { clearTimeout(timer); dbState = 'local'; db = null; renderSaveState(); });
    } catch (e) { clearTimeout(timer); dbState = 'local'; db = null; renderSaveState(); }
  }
  function renderSaveState() {
    const unsent = comments.filter((c) => c.dirty).length;
    let s = '';
    if (dbState === 'ok') s = unsent ? 'Saving' : 'Saved to this page, on all your devices';
    else if (dbState === 'pending') s = 'Checking saved notes';
    else if (dbState === 'slow') s = 'Saved notes can\u2019t be reached yet. Showing this device\u2019s copy.';
    else s = 'Saved on this device only';
    $('#saveState').textContent = s;
  }
  function trackComments() {
    return comments.filter((c) => c.track === S.trackId).sort((a, b) => a.t - b.t || a.createdAt - b.createdAt);
  }
  function commentLine(c, i) {
    let s = (i + 1) + ') ' + fmtTime(c.t) + ' (' + barBeatText(Math.min(c.t, dur() - 1e-4)) + ')';
    s += ' [' + (c.partName || 'Whole mix') + ']';
    if (c.note) s += ' [note ' + c.note.name + ' at ' + fmtTime(c.note.start) + ']';
    if (S.track && c.version && c.version !== S.track.version) s += ' [written on ' + c.version + ']';
    if (c.kind === 'part') s += ' [New part]';
    return s + ': ' + c.text.replace(/\s*\n\s*/g, ' / ');
  }
  function exportText() {
    if (!S.track) return '';
    const open = trackComments().filter((c) => !c.done);
    const head = 'Track review notes: ' + S.track.title + ', ' + S.track.version;
    if (!open.length) return head + '\n(no open notes)';
    const all = trackComments();
    return head + '\n' + open.map((c) => commentLine(c, all.indexOf(c))).join('\n');
  }
  function renderNotes() {
    $('#manualCopy').hidden = true;
    $('#copyStatus').textContent = '';
    const list = trackComments(), ol = $('#nlist');
    ol.textContent = '';
    $('#nEmpty').hidden = list.length > 0;
    $('#nTitle').textContent = list.length ? 'Your notes (' + list.length + ')' : 'Your notes';
    list.forEach((c, i) => {
      const li = mk('li', (c.done ? 'done ' : '') + (S.hotComment === c.id ? 'hot' : ''));
      li.dataset.id = c.id;
      const num = mk('button', 'num', String(i + 1)); num.type = 'button'; num.setAttribute('aria-label', 'Go to note ' + (i + 1));
      li.onclick = (e) => {
        if (e.target.closest('.acts')) return;
        focusComment(c.id);
        openComposer(c);
      };
      const meta = mk('div', 'meta');
      const go = mk('button', 'go', fmtTime(c.t)); go.type = 'button';
      meta.append(go, mk('span', 'dim', barBeatText(Math.min(c.t, dur() - 1e-4))), mk('span', 'tag', c.partName || 'Whole mix'));
      if (c.note) meta.append(mk('span', 'tag', c.note.name + ' at ' + fmtTime(c.note.start)));
      if (c.version) meta.append(mk('span', 'dim', c.version));
      meta.append(mk('span', 'tag', c.kind === 'part' ? 'New part' : 'Note'));
      const body = mk('div', 'body', c.text);
      const acts = mk('div', 'acts');
      const lab = mk('label'); const cb = mk('input'); cb.type = 'checkbox'; cb.checked = c.done;
      cb.onchange = () => { c.done = cb.checked; touch(c); };
      lab.append(cb, document.createTextNode('Done'));
      const ed = mk('button', null, 'Edit'); ed.type = 'button'; ed.onclick = () => openComposer(c);
      const del = mk('button', null, 'Delete'); del.type = 'button';
      del.onclick = () => {
        acts.textContent = '';
        const yes = mk('button', null, 'Yes, delete'); yes.type = 'button';
        const no = mk('button', null, 'Keep'); no.type = 'button';
        yes.onclick = () => deleteComment(c.id);
        no.onclick = () => renderNotes();
        acts.append(document.createTextNode('Delete this note?'), yes, no);
      };
      acts.append(lab, ed, del);
      li.append(num, meta, body, acts);
      ol.append(li);
    });
    $('#exportText').value = exportText();
    renderSaveState();
  }
  function touch(c) {
    c.updatedAt = Date.now(); c.dirty = true;
    saveLocal(); push(c); renderNotes(); requestDraw();
  }
  function deleteComment(id) {
    comments = comments.filter((c) => c.id !== id);
    pendingDeletes.add(id);
    saveLocal(); removeRemote(id); renderNotes(); requestDraw();
  }
  function focusComment(id) {
    S.hotComment = id;
    document.querySelectorAll('#nlist li').forEach((li) => li.classList.toggle('hot', li.dataset.id === id));
    requestDraw();
  }
  function scrollStageIntoView() {
    try { document.querySelector('.stage').scrollIntoView({ block: 'nearest' }); } catch (e) { /* old browser */ }
  }

  function openComposer(existing, atFlag = false) {
    if (!S.track) return;
    if (S.playing) pause();
    if (existing && existing.id) {
      composer = { id: existing.id, kind: existing.kind, t: existing.t, part: existing.part, note: existing.note, noteOn: !!existing.note };
      $('#cText').value = existing.text;
      if (!atFlag) seek(existing.t);
    } else {
      $('#cText').value = '';
      const info = selNoteInfo();
      const near = info && Math.abs(info.n[0] - S.pos) < 0.02;
      composer = { id: null, t: S.pos, part: S.selLane, note: near ? { name: info.name, start: info.n[0] } : null, noteOn: !!near };
      if (near) composer.part = info.lane.id;
    }
    renderComposer();
    const box = $('#composer');
    box.hidden = false;
    const rulerTop = canvas.getBoundingClientRect().top;
    if (rulerTop < 0 || rulerTop > innerHeight - 100) {
      canvas.scrollIntoView({ block: 'start' });
    }
    positionComposer();
    $('#cText').focus({ preventScroll: true });
  }
  function positionComposer() {
    if (!composer) return;
    const box = $('#composer'), rect = canvas.getBoundingClientRect();
    const x = rect.left + Math.round(viewW * PLAYHEAD_AT) + (composer.t - S.pos) * S.pps;
    const viewport = window.visualViewport;
    const top = viewport ? viewport.offsetTop : 0;
    const height = viewport ? viewport.height : innerHeight;
    box.style.maxHeight = Math.max(100, height - 24) + 'px';
    box.style.left = clamp(x - box.offsetWidth / 2, 12, innerWidth - box.offsetWidth - 12) + 'px';
    box.style.top = clamp(rect.top + RULER_H, top + 12, top + height - box.offsetHeight - 12) + 'px';
  }
  window.addEventListener('scroll', positionComposer);
  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', positionComposer);
    window.visualViewport.addEventListener('scroll', positionComposer);
  }
  document.addEventListener('click', (e) => {
    // A pointer release already handled the flag. Discard its synthesized click
    // before outside dismissal or the normal timeline seek handler sees it.
    if (ignoreFlagClick && e.target === canvas) {
      ignoreFlagClick = false;
      e.stopPropagation();
      return;
    }
    if (composer && !$('#composer').contains(e.target)) closeComposer();
  }, true);
  function renderComposer() {
    if (!composer) return;
    $('#cDelete').hidden = !composer.id;
    $('#cText').placeholder = composer.kind === 'part' ? 'Optional description' : 'What do you hear?';
    $('#cWhen').textContent = (composer.id ? 'Editing note at ' : 'Note at ') + fmtTime(composer.t) + ' \u00b7 ' + barBeatText(Math.min(composer.t, dur() - 1e-4));
    $('#cRetime').hidden = Math.abs(S.pos - composer.t) < 0.02;
    const chips = $('#cParts');
    chips.textContent = '';
    const opts = [{ id: null, label: 'Whole mix' }].concat(lanes.map((l) => ({ id: l.id, label: l.short })));
    opts.forEach((o) => {
      const b = mk('button', 'chip', o.label);
      b.type = 'button'; b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', String((composer.part || null) === o.id));
      b.onclick = () => { composer.part = o.id; if (composer.note && !o.id) composer.noteOn = false; renderComposer(); };
      chips.append(b);
    });
    const row = $('#cNoteRow');
    row.hidden = !composer.note;
    if (composer.note) { $('#cNoteName').textContent = composer.note.name + ' at ' + fmtTime(composer.note.start); $('#cNoteOn').checked = composer.noteOn; }
  }
  $('#cNoteOn').onchange = (e) => { if (composer) composer.noteOn = e.target.checked; };
  $('#cRetime').onclick = () => { if (!composer) return; composer.t = S.pos; composer.note = null; composer.noteOn = false; renderComposer(); positionComposer(); };
  $('#cDelete').onclick = () => {
    if (!composer || !composer.id) return;
    const id = composer.id;
    closeComposer();
    deleteComment(id);
  };
  $('#cCancel').onclick = closeComposer;
  function closeComposer() { composer = null; $('#composer').hidden = true; $('#cText').value = ''; }
  $('#cSave').onclick = () => {
    if (!composer) return;
    const text = $('#cText').value.trim();
    if (!text && composer.kind !== 'part') { $('#cText').focus(); return; }
    const lane = composer.part && lanes.find((l) => l.id === composer.part);
    let c = composer.id && comments.find((x) => x.id === composer.id);
    if (!c) {
      c = newComment('note', composer.t, text);
      comments.push(c);
    }
    c.t = Math.round(composer.t * 1000) / 1000;
    c.part = lane ? lane.id : null;
    c.partName = lane ? lane.short : '';
    c.note = composer.note && composer.noteOn ? { name: composer.note.name, start: composer.note.start } : null;
    c.text = text;
    S.hotComment = c.id;
    closeComposer();
    touch(c);
  };
  $('#addNote').onclick = () => openComposer();

  function newComment(kind, seconds, text) {
    return {
      id: 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 9),
      track: S.trackId, trackTitle: S.track.title, version: S.track.version,
      kind, t: Math.round(seconds * 1000) / 1000, text,
      part: null, partName: '', note: null, done: false, createdAt: Date.now()
    };
  }
  function markPart() {
    if (!S.track) return;
    const c = newComment('part', curPos(), '');
    comments.push(c);
    S.hotComment = c.id;
    touch(c);
  }
  $('#markPart').onclick = markPart;

  $('#download').onclick = () => {
    if (!S.track) return;
    const notes = trackComments().map((c) => ({
      seconds: c.t, bar: barBeat(c.t).bar, kind: c.kind, text: c.text,
      part: c.part, partName: c.partName, note: c.note, done: c.done, version: c.version
    }));
    const json = JSON.stringify({ track: S.trackId, notes }, null, 2);
    const link = mk('a');
    link.href = URL.createObjectURL(new Blob([json], { type: 'application/json' }));
    link.download = S.trackId + '-markers.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  $('#upload').onclick = () => $('#jsonFile').click();
  $('#jsonFile').onchange = async (e) => {
    const file = e.target.files[0], track = S.track, msg = $('#jsonMsg');
    if (!file || !track) return;
    e.target.value = '';
    try {
      const data = JSON.parse(await file.text());
      if (track !== S.track || data.track !== S.trackId || !Array.isArray(data.notes)) {
        throw new Error('Wrong track');
      }
      // Validate the whole file before merging. Never use imported database IDs.
      const pending = data.notes.map((n) => {
        if (!Number.isFinite(n.seconds) || n.seconds < 0 || n.seconds > dur() + 0.001 ||
            !['part', 'note'].includes(n.kind) || typeof n.text !== 'string' ||
            n.text.length > 4000 || (n.kind === 'note' && !n.text.trim())) throw new Error('Invalid note');
        const c = newComment(n.kind, n.seconds, n.text);
        return cleanComment({ ...c, part: n.part, partName: n.partName, note: n.note,
          done: n.done, version: n.version || c.version, updatedAt: Date.now(), dirty: true });
      });
      const key = (c) => JSON.stringify([c.kind, c.t, c.text, c.part, c.note]);
      const seen = new Set(trackComments().map(key));
      let count = 0;
      for (const c of pending) {
        if (seen.has(key(c))) continue;
        seen.add(key(c));
        comments.push(c);
        push(c);
        count++;
      }
      saveLocal(); renderNotes(); requestDraw();
      msg.textContent = 'Imported ' + count + '.';
    } catch {
      msg.textContent = 'Choose a valid marker file for ' + S.trackId + '.';
    }
  };

  let copyTimer;
  $('#copyAll').onclick = async () => {
    if (!S.track) return;
    const lines = trackComments().filter(c => c.version === S.track.version).map((c, i) =>
      (i + 1) + ') ' + fmtTime(c.t) + ' (' + barBeatText(c.t) + ') [' + (c.partName || 'Whole mix') +
      '] [' + (c.kind === 'part' ? 'New part' : 'Note') + ']: ' + c.text.replace(/\s*\n\s*/g, ' / '));
    const text = ['Track review notes: ' + S.track.title + ', ' + S.track.version, ...lines].join('\n');
    const ta = $('#manualCopy'), status = $('#copyStatus');
    clearTimeout(copyTimer);
    ta.hidden = true;
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      ta.value = text;
      ta.hidden = false;
      ta.focus();
      ta.select();
      let copied = false;
      try { copied = document.execCommand('copy'); } catch { /* manual copy */ }
      if (!copied) { status.textContent = 'Selected for manual copy'; return; }
      ta.hidden = true;
    }
    status.textContent = 'Copied';
    copyTimer = setTimeout(() => { status.textContent = ''; }, 2200);
  };

  // Getting notes out: copy always works by hand from the text box; the send button shows only where it can work.
  $('#copyBtn').onclick = () => {
    const ta = $('#exportText'), msg = $('#exportMsg');
    const fallback = () => { ta.focus(); ta.select(); msg.textContent = 'Selected. Copy it from here, then paste it into the chat.'; };
    try { navigator.clipboard.writeText(ta.value).then(() => { msg.textContent = 'Copied. Paste it into the chat.'; }, fallback); } catch (e) { fallback(); }
  };
  if (window.claude && window.claude.use) {
    window.claude.use('room').then(async (room) => {
      const button = $('#sendBtn'), note = $('#exportMsg');
      const can = await (room && room.canSendToClaudeSession ? room.canSendToClaudeSession().catch(() => 'off') : 'off');
      button.hidden = can !== 'available';
      const deliver = 'userActivation' in MessageEvent.prototype ? 'send' : 'stage';
      button.onclick = () => {
        note.textContent = '';
        const open = trackComments().filter((c) => !c.done);
        const all = trackComments();
        const data = {
          kind: 'track-review-notes', track: S.track.title, version: S.track.version, text: exportText(),
          notes: open.map((c) => { const bb = barBeat(Math.min(c.t, dur() - 1e-4)); return { number: all.indexOf(c) + 1, kind: c.kind, seconds: c.t, bar: bb.bar, beat: bb.beat, part: c.partName || 'Whole mix', note: c.note ? c.note.name + ' at ' + fmtTime(c.note.start) : null, writtenOn: c.version, text: c.text }; }),
        };
        room.sendToClaudeSession(data, { deliver: deliver })
          .then(() => { note.textContent = 'Check the channel.'; })
          .catch(() => { note.textContent = 'This may not have reached Claude.'; });
      };
    }).catch(() => {});
  }

  /* ---------- loading tracks ---------- */
  function saveView() {
    try { localStorage.setItem(LS_VIEW, JSON.stringify({ track: S.trackId, pps: S.pps })); } catch (e) { /* no storage */ }
  }
  function snapshotState() {
    return { track: S.trackId, version: S.versionId, pos: S.pos, pps: S.pps, origOn: S.origOn, rebuildOn: S.rebuildOn, off: Array.from(S.off), solo: Array.from(S.solo), loopBars: S.loopBars, loopFrom: S.loopFrom, draft: composer ? { c: composer, text: $('#cText').value } : null };
  }
  async function loadTrack(trackId, versionId, restore) {
    const t = S.index.tracks.find((x) => x.id === trackId) || S.index.tracks[0];
    const v = t.versions.find((x) => x.id === versionId) || t.versions[t.versions.length - 1];
    const base = 'data/' + t.id + '/' + v.id + '/';
    haltAudio(); S.playing = false; S.ready = false; loadToken++;
    if (flagDrag) cancelFlag();
    closeComposer();
    const r = await fetch(base + 'track.json', { cache: 'no-cache' });
    if (!r.ok) throw new Error('track ' + r.status);
    S.track = await r.json();
    S.trackId = t.id; S.versionId = v.id;
    S.selLane = null; S.selNote = null; S.hotComment = null;
    S.off = new Set(); S.solo = new Set();
    S.pos = 0; S.loopBars = 0; S.loopFrom = 0; S.origOn = false; S.rebuildOn = true;
    if (restore && restore.track === t.id) {
      S.pos = clamp(Number(restore.pos) || 0, 0, S.track.duration);
      S.origOn = !!restore.origOn; S.rebuildOn = restore.rebuildOn !== false;
      S.off = new Set(restore.off || []); S.solo = new Set(restore.solo || []);
      S.loopBars = Number(restore.loopBars) || 0; S.loopFrom = Number(restore.loopFrom) || 0;
    }
    const originalOnly = !S.track.parts.length, noGrid = !S.track.bars.length;
    if (originalOnly) { S.origOn = true; S.rebuildOn = false; S.solo.clear(); }
    if (noGrid) S.loopBars = 0;
    for (const id of ['#prevBar', '#nextBar', '#loopSel']) $(id).disabled = noGrid;
    document.querySelectorAll('.seg button').forEach((b) => {
      b.disabled = originalOnly && b.dataset.listen !== 'original';
    });
    $('#jsonMsg').textContent = '';
    $('#loopSel').value = String(S.loopBars);
    const ts = $('#trackSel'), vs = $('#verSel');
    ts.textContent = ''; vs.textContent = '';
    S.index.tracks.forEach((x) => { const o = mk('option', null, x.title); o.value = x.id; ts.append(o); });
    t.versions.slice().reverse().forEach((x) => { const o = mk('option', null, x.label); o.value = x.id; vs.append(o); });
    ts.value = t.id; vs.value = v.id;
    const nb = S.track.bars.length - 1;
    const description = originalOnly ? 'Original' : 'rebuild ' + S.track.version;
    $('#sub').textContent = [S.track.title, description, nb > 0 && nb + ' bars',
      S.track.bpm && Math.round(S.track.bpm) + ' BPM', fmtTime(S.track.duration, 0)].filter(Boolean).join(' · ');
    buildLanes();
    syncSel(); syncTransport(); renderNotes(); saveView();
    if (restore && restore.track === t.id && restore.draft && restore.draft.c) {
      composer = restore.draft.c;
      $('#cText').value = restore.draft.text || '';
      renderComposer();
      $('#composer').hidden = false;
      positionComposer();
    }
    loadAudio(base);
  }
  $('#trackSel').onchange = (e) => loadTrack(e.target.value, null, null).catch(showLoadError);
  $('#verSel').onchange = (e) => loadTrack(S.trackId, e.target.value, { track: S.trackId, pos: S.pos, origOn: S.origOn, rebuildOn: S.rebuildOn, off: Array.from(S.off), solo: Array.from(S.solo), loopBars: S.loopBars, loopFrom: S.loopFrom }).catch(showLoadError);
  function showLoadError() {
    const line = $('#loadline');
    line.hidden = false; line.classList.add('err');
    line.textContent = 'Could not load this track. Reload the page to try again.';
  }

  async function start(saved) {
    saved = saved || {};
    loadLocal();
    renderSaveState();
    let view = {};
    try { view = JSON.parse(localStorage.getItem(LS_VIEW) || '{}') || {}; } catch (e) { view = {}; }
    const pps = Number(saved.pps || view.pps);
    if (ZOOMS.indexOf(pps) >= 0) S.pps = pps;
    try {
      const r = await fetch('data/tracks.json', { cache: 'no-cache' });
      if (!r.ok) throw new Error('index ' + r.status);
      S.index = await r.json();
      await loadTrack(saved.track || view.track, saved.version, saved.track ? saved : null);
    } catch (e) {
      showLoadError();
      $('#sub').textContent = 'The track list did not load';
    }
    initDb();
  }

  // Theme changes repaint the canvas.
  const repaint = () => { colors = null; requestDraw(); };
  try { window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', repaint); } catch (e) { /* old browser */ }
  try { new MutationObserver(repaint).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] }); } catch (e) { /* old browser */ }
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(requestDraw);

  const hot = window.claude && window.claude.hot;
  if (hot && hot.snapshot) { try { hot.snapshot(snapshotState); } catch (e) { /* not offered */ } }
  if (hot && hot.ready) hot.ready(start); else start((hot && hot.data) || {});

  window.__trackReview = { S: S, curPos: curPos, seek: seek, lanes: () => lanes, audio: () => audio };
})();
