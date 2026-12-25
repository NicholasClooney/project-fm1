// The listening-queue page in jsdom, against a stand-in for its server. No audio, no window.
const { JSDOM } = require('jsdom');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const site = path.join(__dirname, '../site');
const file = { label: 'Ours alone', src: 'media/x/a.m4a' };
const queue = () => ({
  items: [
    { id: 'm95-low', mission: 'M95', group: 'low', question: 'Is ours the same?', default: 'same',
      check: { status: 'fail', text: 'template distance 9.1 dB' },
      files: { a: { ...file, label: 'Original' }, b: file }, verdict: null },
    { id: 'm95-low-alt1', mission: 'M95', group: 'low', question: 'Which is closer?', default: 'A',
      check: { status: 'none', text: '' },
      files: { ref: file, a: file, b: file }, verdict: { target: 'm95-low-alt1', verdict: 'A', note: 'keep', at: '2026-12-25T08:00:00Z' } },
    { id: 'm95-old', mission: 'M95', group: 'low', question: 'Old round?', default: 'A', check: { status: 'none', text: '' },
      files: { a: file }, verdict: null, superseded: { reason: 'replaced by round r2', at: '2026-12-25T08:10:00Z' } },
    { id: 'm90-hit', mission: 'M90', group: '', question: 'Does the hit sound right?', default: 'A',
      check: { status: 'pass', text: 'score 98%' }, files: { a: file }, verdict: null }
  ],
  entrances: { t0: { track: 't0', duration: 70, audio: 'track.wav', entrances: [
    { id: 'e01', number: 1, seconds: 0, bar: 1, bands: ['35 Hz to 11.0 kHz'], strength: 645, folded: 2, clip: 'e01_mix.wav', band_clip: 'e01_band.wav', verdict: null },
    { id: 'e02', number: 2, seconds: 2.23, bar: 1, bands: ['2.8 kHz to 3.6 kHz'], strength: 43, folded: 0, clip: 'e02_mix.wav', band_clip: 'e02_band.wav', verdict: null },
    { id: 'e03', number: 3, seconds: 35, bar: 15, bands: ['222 Hz to 280 Hz'], strength: 21, folded: 0, clip: 'e03_mix.wav', band_clip: 'e03_band.wav', verdict: null }
  ] } }
});

async function open(server) {
  const posts = [];
  const dom = new JSDOM(fs.readFileSync(path.join(site, 'queue.html'), 'utf8'), {
    url: 'http://queue.test/queue.html', runScripts: 'outside-only', pretendToBeVisual: true
  });
  const { window } = dom;
  window.HTMLMediaElement.prototype.pause = function () {};
  window.document.execCommand = () => false;
  window.fetch = async (url, options) => {
    if (!options) return { ok: true, json: async () => queue() };
    posts.push(JSON.parse(options.body));
    if (!server.up) throw new Error('offline');
    const saved = { ...posts.at(-1), at: '2026-12-25T09:30:00Z' };
    return { ok: true, json: async () => ({ saved }) };
  };
  window.eval(fs.readFileSync(path.join(site, 'queue.js'), 'utf8'));
  await window.listeningQueue.ready;
  const settle = () => new Promise(resolve => setTimeout(resolve, 0));
  return { window, document: window.document, posts, settle };
}
const card = (document, id) => document.querySelector(`[data-item="${id}"]`);
const press = (root, label) => [...root.querySelectorAll('.answers button')].find(b => b.textContent === label).click();

async function main() {
  const server = { up: true };
  let { window, document, posts, settle } = await open(server);

  // Everything waiting is on one list, grouped by mission, with its question, default and files.
  // Items a newer round replaced are counted apart and hidden until asked for.
  assert.equal(document.getElementById('count').textContent, '2 waiting, 1 answered, 1 superseded');
  assert.equal(card(document, 'm95-old'), null);
  document.getElementById('show-superseded').click();
  assert(card(document, 'm95-old').classList.contains('superseded'));
  assert.equal(card(document, 'm95-old').querySelector('.check').textContent, 'Superseded: replaced by round r2');
  document.getElementById('show-superseded').click();
  assert.equal(card(document, 'm95-old'), null);
  assert.deepEqual([...document.querySelectorAll('.group')].map(h => h.textContent), ['M95 · low', 'M90']);
  const low = card(document, 'm95-low');
  assert.equal(low.querySelector('.q').textContent, 'Is ours the same?');
  assert.equal(low.querySelector('.default').textContent, 'If no answer comes: same');
  assert.deepEqual([...low.querySelectorAll('audio')].map(a => a.getAttribute('src')), ['queue-data/media/x/a.m4a', 'queue-data/media/x/a.m4a']);
  assert.deepEqual([...low.querySelectorAll('.answers button')].map(b => b.textContent), ['A', 'B', 'same']);
  // A round that failed its automatic check is still shown, with the result.
  assert.equal(low.querySelector('.check.fail').textContent, 'Automatic check failed: template distance 9.1 dB');
  assert(low.classList.contains('failed'));
  // An item with one file has no B to choose.
  assert.deepEqual([...card(document, 'm90-hit').querySelectorAll('.answers button')].map(b => b.textContent), ['A', 'same']);
  // An earlier answer is shown as given.
  const alt = card(document, 'm95-low-alt1');
  assert.equal(alt.querySelector('[aria-pressed="true"]').textContent, 'A');
  assert.equal(alt.querySelector('.note').value, 'keep');
  assert.equal(alt.querySelector('.state').textContent, 'Saved: A at 08:00 UTC');

  // One press sends the answer with the note; no pasting.
  low.querySelector('.note').value = '低音不够 deep';
  press(low, 'B');
  await settle();
  assert.deepEqual(posts, [{ target: 'm95-low', verdict: 'B', note: '低音不够 deep' }]);
  assert.equal(low.querySelector('.state').textContent, 'Saved: B at 09:30 UTC');
  assert.equal(document.getElementById('count').textContent, '1 waiting, 2 answered, 1 superseded');
  // Editing the note afterwards sends it with the same answer.
  low.querySelector('.note').value = 'changed';
  low.querySelector('.note').dispatchEvent(new window.Event('change'));
  await settle();
  assert.deepEqual(posts[1], { target: 'm95-low', verdict: 'B', note: 'changed' });

  // Answered items can be hidden to leave only what is waiting.
  document.getElementById('show-answered').click();
  assert.deepEqual([...document.querySelectorAll('[data-item]')].map(c => c.dataset.item), ['m90-hit']);
  document.getElementById('show-answered').click();

  // Entrances: every mark on a timeline, each with two clips and three answers.
  document.getElementById('tab-entrances').click();
  assert.equal(document.getElementById('view-queue').hidden, true);
  const flags = [...document.querySelectorAll('#timeline .flag')];
  assert.deepEqual(flags.map(f => [f.textContent, f.style.left]), [['1', '0%'], ['2', (100 * 2.23 / 70) + '%'], ['3', '50%']]);
  const marks = [...document.querySelectorAll('[data-entrance]')];
  assert.deepEqual([...marks[1].querySelectorAll('audio')].map(a => a.getAttribute('src')),
    ['queue-data/entrances/t0/e02_mix.wav', 'queue-data/entrances/t0/e02_band.wav']);
  assert.deepEqual([...marks[0].querySelectorAll('.answers button')].map(b => b.textContent), ['New instrument', 'Not new']);
  assert.deepEqual([...marks[2].querySelectorAll('.answers button')].map(b => b.textContent), ['New instrument', 'Same as an earlier one', 'Not new']);
  marks[0].querySelector('.name').value = 'drums';
  press(marks[0], 'New instrument');
  await settle();
  assert.deepEqual(posts.at(-1), { target: 't0/e01', verdict: 'new', name: 'drums', note: '' });
  assert(document.querySelector('#timeline .flag').classList.contains('new'));
  // "Same as an earlier one" says which one.
  marks[2].querySelector('select').value = 'e02';
  press(marks[2], 'Same as an earlier one');
  await settle();
  assert.deepEqual(posts.at(-1), { target: 't0/e03', verdict: 'same-as', name: '', note: '', same_as: 'e02' });
  assert.equal(document.getElementById('entrance-count').textContent, '2 of 3 answered, 1 new instruments');
  // A flag moves the whole-track player to just before its mark.
  flags[2].click();
  assert.equal(document.getElementById('whole').currentTime, 34.5);

  // Without the server the answer stays in the browser and Copy all still carries everything.
  server.up = false;
  document.getElementById('tab-queue').click();
  press(card(document, 'm90-hit'), 'same');
  await settle();
  assert.match(card(document, 'm90-hit').querySelector('.state').textContent, /^Not saved to the file\. Kept in this browser: same/);
  document.getElementById('copy').click();
  assert.equal(document.getElementById('out').value, [
    'Listening queue verdicts',
    'M95 m95-low: B | changed',
    'M95 m95-low-alt1: A | keep',
    'M90 m90-hit: same',
    't0 entrance e01 at 0:00.00: new instrument, named "drums"',
    't0 entrance e02 at 0:02.23: no answer',
    't0 entrance e03 at 0:35.00: same as e02'
  ].join('\n'));
  assert.equal(document.getElementById('copy').textContent, 'Select and copy the text above');
  // The unsent answer survives a reload of the page.
  const kept = window.localStorage.getItem('listening-queue-unsent-v1');
  ({ window, document, posts, settle } = await open(server));
  window.localStorage.setItem('listening-queue-unsent-v1', kept);
  window.eval(fs.readFileSync(path.join(site, 'queue.js'), 'utf8'));
  await window.listeningQueue.ready;
  assert.equal(card(document, 'm90-hit').querySelector('[aria-pressed="true"]').textContent, 'same');

  // The page asks for nothing outside its own address.
  const html = fs.readFileSync(path.join(site, 'queue.html'), 'utf8') + fs.readFileSync(path.join(site, 'queue.js'), 'utf8');
  assert.equal(/https?:\/\//.test(html), false);
  console.log('queue page: ok');
}
main().catch(error => { console.error(error); process.exit(1); });
