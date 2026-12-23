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
