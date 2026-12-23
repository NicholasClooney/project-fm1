const { JSDOM } = require('jsdom');
const fs = require('fs'), path = require('path'), cp = require('child_process');
const SITE = path.resolve(__dirname, '../site');
const mode = process.argv[2] || 'trim';      // trim | untrimmed
const theme = process.argv[3] || 'light';
const W = Number(process.argv[4] || 298);
const html = fs.readFileSync(path.join(SITE, 'index.html'), 'utf8').replace('<script src="app.js"></script>', '');
const dom = new JSDOM(html, { runScripts: 'outside-only', pretendToBeVisual: true, url: 'https://example.test/' });
const w = dom.window;
// tokens
const css = html.match(/<style>([\s\S]*?)<\/style>/)[1];
const block = theme === 'dark' ? css.match(/:root\[data-theme="dark"\]\s*{([\s\S]*?)}/)[1] : '';
const base = css.match(/:root\s*{([\s\S]*?)}/)[1];
const tok = {};
for (const src of [base, block]) for (const m of src.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) tok[m[1]] = m[2].trim();
w.getComputedStyle = () => ({ getPropertyValue: (n) => (n === '--mono' ? 'monospace' : tok[n] || '') });
// fetch from disk
let lastFile = null;
w.fetch = async (u) => {
  const p = path.join(SITE, u);
  if (!fs.existsSync(p)) return { ok: false, status: 404 };
  const b = fs.readFileSync(p);
  return { ok: true, status: 200, json: async () => JSON.parse(b.toString()), arrayBuffer: async () => { const ab = new ArrayBuffer(8); ab.__file = p; return ab; } };
};
// fake audio
const log = [];
class Buf { constructor(ch, len, sr) { this.numberOfChannels = ch; this.length = len; this.sampleRate = sr; this.duration = len / sr; this.d = Array.from({ length: ch }, () => new Float32Array(len)); } getChannelData(c) { return this.d[c]; } }
class Param { constructor() { this.value = 0; } setValueAtTime(v) { this.value = v; } setTargetAtTime(v) { this.value = v; } }
class AC {
  constructor() { this.currentTime = 0; this.state = 'suspended'; this.sampleRate = 44100; this.destination = {}; this.outputLatency = 0; w.__ctx = this; }
  createGain() { return { gain: new Param(), connect() {} }; }
  createBuffer(ch, len, sr) { return new Buf(ch, len, sr); }
  createBufferSource() { const s = { connect() {}, disconnect() {}, stop() { log.push(['stop']); }, start: (when, off) => log.push(['start', +when.toFixed(4), +off.toFixed(5), s.loop ? [s.loopStart, s.loopEnd] : null]) }; return s; }
  async resume() { this.state = 'running'; }
  decodeAudioData(ab, res) {
    const raw = cp.execFileSync('ffmpeg', ['-v', 'error', '-i', ab.__file, '-f', 'f32le', '-'], { maxBuffer: 1 << 30 });
    const f = new Float32Array(raw.buffer, raw.byteOffset, raw.length / 4);
    const n = f.length / 2, lead = mode === 'untrimmed' ? 1105 : 0, total = mode === 'untrimmed' ? 2964096 : n;
    const b = new Buf(2, total, 44100);
    for (let i = 0; i < n && i + lead < total; i++) { b.d[0][i + lead] = f[2 * i]; b.d[1][i + lead] = f[2 * i + 1]; }
    res(b);
  }
}
w.AudioContext = AC;
let rafQ = [];
w.requestAnimationFrame = (f) => { rafQ.push(f); return rafQ.length; };
const flush = () => { const q = rafQ; rafQ = []; q.forEach((f) => f(0)); };
Object.defineProperty(w.HTMLElement.prototype, 'clientWidth', { get() { return this.id === 'scroll' ? W : 0; } });
w.HTMLElement.prototype.scrollIntoView = function () {};
w.devicePixelRatio = 2;
w.eval(fs.readFileSync(path.join(SITE, 'app.js'), 'utf8'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const $ = (s) => w.document.querySelector(s);
const shot = (name) => { flush(); const u = $('#cv').toDataURL('image/png'); fs.writeFileSync(name, Buffer.from(u.split(',')[1], 'base64')); };
const click = (x, y) => { const e = new w.MouseEvent('click', { clientX: x, clientY: y, bubbles: true }); $('#cv').dispatchEvent(e); };
const assert = (c, m) => { if (!c) { console.log('FAIL', m); process.exitCode = 1; } else console.log('ok  ', m); };
(async () => {
  for (let i = 0; i < 200 && !w.__trackReview.S.ready; i++) await sleep(100);
  const T = w.__trackReview, S = T.S;
  assert(S.ready, 'audio ready');
  console.log('lanes', T.lanes().map((l) => [l.id, l.y, l.h, l.range || l.rows]).join(' | '));
  console.log('audio', T.audio().map((a) => [a.id, a.buf.numberOfChannels, a.buf.duration.toFixed(4), a.lead.toFixed(5)]).join(' | '));
  console.log('heads', [...w.document.querySelectorAll('.head')].map((h) => h.textContent).join(' | '));
  console.log('sub', $('#sub').textContent, '| loadline hidden', $('#loadline').hidden, '| play disabled', $('#play').disabled);
  shot(`out_${mode}_${theme}_0.png`);
  T.seek(30.0); shot(`out_${mode}_${theme}_30.png`);
  console.log('readout', $('#time').textContent, $('#barbeat').textContent, 'scrollLeft', $('#scroll').scrollLeft);
  // play
  $('#play').click(); await sleep(20); flush();
  assert(S.playing, 'playing after click');
  console.log('starts', JSON.stringify(log.filter((x) => x[0] === 'start')));
  const starts = log.filter((x) => x[0] === 'start');
  assert(starts.length === 7 && starts.every((s) => s[1] === starts[0][1] && s[2] === starts[0][2]), 'all 7 sources start at the same time and offset');
  console.log('gains', T.audio().map((a) => a.id + ':' + a.gain.gain.value).join(' '));
  w.__ctx.currentTime += 2.05; flush();
  console.log('pos after 2s', T.curPos().toFixed(3), $('#time').textContent);
  assert(Math.abs(T.curPos() - 32.0) < 0.01, 'position follows the audio clock');
  // listen original
  w.document.querySelector('[data-listen="original"]').click();
  console.log('gains orig', T.audio().map((a) => a.id + ':' + a.gain.gain.value).join(' '));
  w.document.querySelector('[data-listen="both"]').click();
  // solo bass
  w.document.querySelector('.head[data-id="bass"] .solo').click();
  console.log('gains solo bass', T.audio().map((a) => a.id + ':' + a.gain.gain.value).join(' '));
  w.document.querySelector('.head[data-id="bass"] .solo').click();
  w.document.querySelector('[data-listen="rebuild"]').click();
  w.document.querySelector('.head[data-id="drums"] .tog').click();
  console.log('gains drums off', T.audio().map((a) => a.id + ':' + a.gain.gain.value).join(' '));
  // loop 2 bars
  log.length = 0;
  $('#loopSel').value = '2'; $('#loopSel').dispatchEvent(new w.Event('change'));
  console.log('loop start', JSON.stringify(log.filter((x) => x[0] === 'start')[0]));
  w.__ctx.currentTime += 6; flush();
  console.log('pos in loop', T.curPos().toFixed(3));
  $('#play').click(); flush();
  assert(!S.playing, 'paused');
  $('#loopSel').value = '0'; $('#loopSel').dispatchEvent(new w.Event('change'));
  // tap a bass note: bass lane, find a note near 31.19 (bar 14)
  T.seek(31.5); flush();
  const bass = T.lanes().find((l) => l.id === 'bass');
  const n = bass.part.notes.find((x) => x[0] > 31.3);
  const cx = Math.round(W * 0.4);  // Playhead at 40% of the visible timeline.
  const nx = cx + (n[0] + n[1] / 2 - 31.5) * S.pps, ny = bass.y + 7 + (bass.hi - n[2]) * bass.rowH + 2;
  click(nx, ny); flush();
  console.log('sel', $('#selText').textContent, '| pos', S.pos);
  assert(S.selNote && Math.abs(S.pos - n[0]) < 1e-6, 'tapping a note selects it and jumps to its start');
  shot(`out_${mode}_${theme}_sel.png`);
  // add note
  $('#addNote').click();
  console.log('composer', $('#cWhen').textContent, '| chips', [...w.document.querySelectorAll('.chip')].map((c) => c.textContent + (c.getAttribute('aria-checked') === 'true' ? '*' : '')).join(','), '| noteref', $('#cNoteRow').hidden ? '-' : $('#cNoteName').textContent);
  $('#cText').value = 'this bass note sounds a bit low\nsecond line';
  $('#cSave').click(); flush();
  T.seek(12.9); $('#addNote').click(); $('#cText').value = 'whole mix feels thin here'; w.document.querySelectorAll('.chip')[0].click(); $('#cSave').click(); flush();
  console.log('list:', [...w.document.querySelectorAll('#nlist li')].map((li) => li.textContent).join(' || '));
  console.log('export:\n' + $('#exportText').value);
  console.log('save state:', $('#saveState').textContent, '| stored', (w.localStorage.getItem('trackReview.comments.v1') || '').length);
  // zoom in and out
  $('#zoomIn').click(); $('#zoomIn').click(); T.seek(20.4); shot(`out_${mode}_${theme}_zoom240.png`);
  $('#zoomOut').click(); $('#zoomOut').click(); $('#zoomOut').click(); $('#zoomOut').click(); T.seek(33); shot(`out_${mode}_${theme}_zoom15.png`);
  // end of track
  $('#zoomIn').click(); $('#zoomIn').click();
  T.seek(67.0); $('#play').click(); await sleep(20); flush(); w.__ctx.currentTime += 1; flush();
  assert(!S.playing && Math.abs(S.pos - 67.1797) < 1e-3, 'stops at the end');
  // delete flow
  const li = w.document.querySelector('#nlist li'); li.querySelectorAll('.acts button')[1].click(); li.querySelector('.acts button').click(); flush();
  console.log('after delete:', w.document.querySelectorAll('#nlist li').length, 'notes');
  process.exit(process.exitCode || 0);
})().catch((e) => { console.error('ERR', e); process.exit(2); });
