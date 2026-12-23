// Run from tests with Playwright Chromium. All requests are fulfilled from disk.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const site = path.resolve(__dirname, '../site');
const data = path.resolve(__dirname, process.argv[2] || '../site', 'data');

async function test(browser) {
  const page = await browser.newPage({ viewport: { width: 375, height: 740 }, hasTouch: true });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    assert.equal(url.origin, 'http://localhost');
    const file = url.pathname.slice(1) || 'index.html';
    return route.fulfill({ path: file.startsWith('data/') ? path.join(data, file.slice(5)) : path.join(site, file) });
  });
  await page.addInitScript(() => {
    window.AudioContext = class extends AudioContext {
      get currentTime() { return window.clock || 0; }
      get outputLatency() { return 0; }
      createBufferSource() {
        const source = super.createBufferSource();
        source.start = () => { window.starts = (window.starts || 0) + 1; };
        source.stop = () => {};
        return source;
      }
    };
  });
  const press = key => page.keyboard.press(key);
  const ready = () => page.waitForFunction(() => window.__trackReview?.S.ready);
  const notes = () => page.evaluate(() => JSON.parse(localStorage.getItem('trackReview.comments.v1') || '{}').comments || []);
  const download = async () => {
    const pending = page.waitForEvent('download');
    await page.click('#download');
    return JSON.parse(fs.readFileSync(await (await pending).path(), 'utf8'));
  };
  await page.goto('http://localhost/');
  await ready();
  await page.focus('#addNote');
  await press('Space');
  await page.waitForFunction(() => window.__trackReview.S.playing);
  assert.equal(await page.evaluate(() => window.starts === window.__trackReview.audio().length), true);
  assert.equal(await page.isVisible('#composer'), false);
  await page.evaluate(() => { window.clock = 4; });
  const time = await page.evaluate(() => window.__trackReview.curPos());
  await press('m');
  assert.equal((await notes())[0].t, Math.round(time * 1000) / 1000);
  assert(await page.evaluate(() => window.__trackReview.S.playing));
  await press('Space');
  assert(!await page.evaluate(() => window.__trackReview.S.playing));
  await page.evaluate(() => window.__trackReview.seek(8.25));
  await page.tap('#addNote');
  assert(await page.evaluate(() => document.activeElement.id === 'cText'));
  const box = await page.locator('#composer').boundingBox();
  const cv = await page.locator('#cv').boundingBox();
  const x = cv.x + cv.width * 0.4;
  assert(box.x <= x && box.x + box.width >= x && box.y >= cv.y && box.y < cv.y + cv.height);
  await page.keyboard.type('new sound');
  assert.equal(await page.inputValue('#cText'), 'new sound');
  assert(!await page.evaluate(() => window.__trackReview.S.playing));
  await press('Enter');
  assert.equal((await notes())[1].t, 8.25);
  for (const escape of [true, false]) {
    await page.tap('#addNote');
    await page.keyboard.type('discard');
    if (escape) await press('Escape'); else await page.tap('#cv', { position: { x: 20, y: 8 } });
    assert(!await page.isVisible('#composer'));
    assert.equal((await notes()).length, 2);
  }
  await page.locator('.acts button').first().tap();
  await page.fill('#cText', 'entry');
  await page.tap('#cSave');
  await page.reload();
  await ready();
  const exported = await download();
  assert.equal(exported.notes[0].kind, 'part');
  assert.equal(exported.notes[0].text, 'entry');
  assert(exported.notes[0].bar > 0);
  await page.locator('.acts button').nth(1).tap();
  await page.getByText('Yes, delete').tap();
  assert.equal((await notes()).length, 1);
  await page.setInputFiles('#jsonFile', { name: 'notes.json', mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify(exported)) });
  await page.getByText('Imported 1.').waitFor();
  assert.deepEqual(await download(), exported);
  // A small wobble is a tap. The editor follows the flag, not the playhead.
  await page.setViewportSize({ width: 1100, height: 850 });
  await page.waitForFunction(() => document.querySelector('#cv').clientWidth === document.querySelector('#scroll').clientWidth);
  const seek = t => page.evaluate(t => window.__trackReview.seek(t), t);
  const pos = () => page.evaluate(() => window.__trackReview.S.pos);
  const pps = await page.evaluate(() => window.__trackReview.S.pps);
  const target = async t => {
    await page.locator('#cv').evaluate(el => el.scrollIntoView({ block: 'start' }));
    const r = await page.locator('#cv').boundingBox();
    return { x: Math.round(r.x + Math.round(r.width * 0.4) + (t - await pos()) * pps), y: Math.round(r.y + 8) };
  };
  await seek(7);
  const note = await target(8.25);
  await page.mouse.move(note.x, note.y);
  await page.mouse.down();
  await page.mouse.move(note.x + 3, note.y);
  await page.mouse.up();
  assert.equal(await page.inputValue('#cText'), 'new sound');
  assert(await page.isVisible('#cDelete'));
  const editor = await page.locator('#composer').boundingBox();
  assert(Math.abs(editor.x + editor.width / 2 - note.x) < 2);
  await page.fill('#cText', 'changed');
  await press('Escape');
  assert.equal(await pos(), 7);
  await page.mouse.click(note.x, note.y);
  assert.equal(await page.inputValue('#cText'), 'new sound');
  await page.fill('#cText', 'changed');
  await page.click('#cSave');
  await page.mouse.move(note.x, note.y);
  await page.mouse.down();
  await page.mouse.move(note.x + 37, note.y, { steps: 4 });
  assert.match(await page.innerText('#dragTime'), /bar [0-9]/);
  await page.mouse.up();
  assert(!await page.isVisible('#composer'));
  assert.equal(await pos(), 7);
  const moved = Math.round((8.25 + 37 / pps) * 1000) / 1000;
  assert.equal((await notes()).find(n => n.text === 'changed').t, moved);

  await page.setViewportSize({ width: 375, height: 740 });
  await page.waitForFunction(() => document.querySelector('#cv').clientWidth === document.querySelector('#scroll').clientWidth);
  const before = exported.notes[0].seconds;
  await seek(before);
  const flag = await target(before);
  await page.touchscreen.tap(flag.x, flag.y);
  assert(await page.isVisible('#composer'));
  assert.equal(await page.inputValue('#cText'), 'entry');
  await press('Escape');
  const session = await page.context().newCDPSession(page);
  const finger = (type, dx) => session.send('Input.dispatchTouchEvent', {
    type, touchPoints: type === 'touchEnd' ? [] : [{ x: flag.x + dx, y: flag.y }]
  });
  await page.click('#play');
  await page.waitForFunction(() => window.__trackReview.S.playing);
  const starts = await page.evaluate(() => window.starts);
  await finger('touchStart', 0);
  await page.evaluate(() => { window.clock = 0.5; });
  await page.waitForFunction(t => window.__trackReview.S.pos > t, before);
  const playingTime = await pos();
  await finger('touchMove', -26);
  await finger('touchMove', -43);
  assert(await page.isVisible('#dragTime'));
  await finger('touchEnd');
  assert(!await page.isVisible('#composer'));
  assert(!await page.isVisible('#dragTime'));
  assert.equal(await pos(), playingTime);
  assert(await page.evaluate(() => window.__trackReview.S.playing));
  assert.equal(await page.evaluate(() => window.starts), starts);
  await page.reload();
  await ready();
  const after = await download();
  const markerTime = Math.round((before - 43 / pps) * 1000) / 1000;
  assert.equal(after.notes[0].seconds, markerTime);
  assert.equal(after.notes[1].seconds, moved);
  await seek(markerTime);
  const relocated = await target(markerTime);
  await page.touchscreen.tap(relocated.x, relocated.y);
  await page.tap('#cDelete');
  assert.equal((await notes()).length, 1);
  if (process.argv[2]) {
    for (const id of 't0 t1 f0 f1 d0 d1 d2 b0 b1 s1'.split(' ')) {
      await page.selectOption('#trackSel', id);
      await ready();
      await page.selectOption('#verSel', 'original');
      await ready();
      assert(await page.evaluate(() => window.__trackReview.S.origOn && window.__trackReview.audio().length === 1));
      await page.tap('#markPart');
      const result = await download();
      assert.equal(result.track, id);
      assert.equal(result.notes[0].bar, id.startsWith('t') ? 1 : null);
    }
  }
  assert.deepEqual(errors, []);
  console.log('Keyboard, popover, persistence, JSON and marker checks passed');
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  try { await test(browser); } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
