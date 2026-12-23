// Headless layout and clipboard checks using a local two-bar track with no audio.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');

async function check(browser) {
  const page = await browser.newPage({ viewport: { width: 1024, height: 768 }, hasTouch: true });
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  const track = {
    id: 't0', title: 'sabgm_t0', version: 'v2', duration: 4.8971,
    bars: [0, 2.4485, 4.8971], beatsPerBar: 4, original: { name: 'Original', short: 'Original' }, parts: []
  };
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    assert.equal(url.origin, 'http://review.test');
    if (url.pathname === '/data/tracks.json') {
      return route.fulfill({ json: { tracks: [{ ...track, versions: [{ id: 'v2', label: 'v2' }] }] } });
    }
    if (url.pathname.endsWith('/track.json')) return route.fulfill({ json: track });
    return route.fulfill({ path: path.join(__dirname, '../site', url.pathname === '/' ? 'index.html' : url.pathname) });
  });
  await page.addInitScript(() => {
    const base = { track: 't0', version: 'v2', kind: 'part', text: 'text' };
    const comments = [
      { ...base, id: 'second', t: 2.04 },
      { ...base, id: 'first', t: 0, part: 'drums', partName: 'Drums', done: true },
      { ...base, id: 'other', t: 1, track: 't1' },
      ...Array.from({ length: 20 }, (_, i) => ({ ...base, id: 'old' + i, version: 'v1', t: 3, kind: 'note' }))
    ];
    localStorage.setItem('trackReview.comments.v1', JSON.stringify({ comments }));
  });
  await page.goto('http://review.test/');
  await page.waitForSelector('#nlist li');
  const box = selector => page.locator(selector).boundingBox();
  const stage = await box('.stage'), panel = await box('.notes');
  assert(panel.x >= stage.x + stage.width && Math.abs(panel.y - stage.y) < 1);
  assert(await page.locator('#nlist').evaluate(el => {
    const y = window.scrollY;
    el.scrollTop = 150;
    const independent = el.scrollTop === 150 && window.scrollY === y;
    el.scrollTop = 0;
    return independent;
  }));
  await page.locator('#nlist li .body').nth(1).tap();
  assert.equal(await page.evaluate(() => window.__trackReview.S.pos), 2.04);
  assert(await page.isVisible('#composer'));
  assert.equal(await page.inputValue('#cText'), 'text');
  await page.keyboard.press('Escape');

  const expected = [
    'Track review notes: sabgm_t0, v2',
    '1) 0:00.00 (bar 1, beat 1.0) [Drums] [New part]: text',
    '2) 0:02.04 (bar 1, beat 4.3) [Whole mix] [New part]: text'
  ].join('\n');
  // Plain HTTP with no clipboard API. Capture the selection at execCommand time.
  await page.evaluate(() => {
    document.execCommand = command => {
      const ta = document.activeElement;
      window.copied = ta.value.slice(ta.selectionStart, ta.selectionEnd);
      return command === 'copy';
    };
  });
  await page.click('#copyAll');
  assert.equal(await page.evaluate(() => window.copied), expected);
  assert.equal(await page.innerText('#copyStatus'), 'Copied');
  assert(!await page.isVisible('#manualCopy'));
  await page.evaluate(() => {
    document.execCommand = () => false;
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: async () => { throw Error('denied'); } } });
  });
  await page.click('#copyAll');
  assert(await page.isVisible('#manualCopy'));
  assert.equal(await page.evaluate(() => {
    const ta = document.activeElement;
    return ta.value.slice(ta.selectionStart, ta.selectionEnd);
  }), expected);
  await page.evaluate(() => {
    window.copied = '';
    navigator.clipboard.writeText = async text => { window.copied = text; };
  });
  await page.click('#copyAll');
  assert.equal(await page.evaluate(() => window.copied), expected);
  assert.equal(await page.innerText('#copyStatus'), 'Copied');
  assert(!await page.isVisible('#manualCopy'));
  await page.setViewportSize({ width: 375, height: 740 });
  const phone = await box('.stage');
  assert((await box('.notes')).y >= phone.y + phone.height);
  assert.deepEqual(errors, []);
  console.log('Panel layout, entry editing, exact copy format and clipboard fallbacks passed');
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  try { await check(browser); } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
