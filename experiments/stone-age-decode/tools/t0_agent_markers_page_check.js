// Import t0-agent-markers.json with the Track review page's own code, headless, and compare
// what the page then exports and copies with the two files written by t0_agent_markers.py.
//
//   NODE_PATH=<folder with playwright>/node_modules node tools/t0_agent_markers_page_check.js \
//     <site folder with app.js> <data folder with t0/original> <folder with the two marker files>
//
// Nothing is fetched from the network and no window opens.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const [site, data, out] = process.argv.slice(2).map((p) => path.resolve(p));
const jsonFile = path.join(out, 't0-agent-markers.json');
const wanted = JSON.parse(fs.readFileSync(jsonFile, 'utf8'));
const wantedText = fs.readFileSync(path.join(out, 't0-agent-markers.txt'), 'utf8').trimEnd();

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.route('**/*', (route) => {
      const url = new URL(route.request().url());
      assert.equal(url.origin, 'http://localhost');
      const file = url.pathname.slice(1) || 'index.html';
      const disk = file.startsWith('data/') ? path.join(data, file.slice(5)) : path.join(site, file);
      // Fonts are not tracked, so a page taken straight from Git has none.
      return fs.existsSync(disk) ? route.fulfill({ path: disk }) : route.fulfill({ status: 404 });
    });
    await page.addInitScript(() => {
      Object.defineProperty(navigator, 'clipboard', { value: { writeText: async (t) => { window.copied = t; } } });
    });
    const ready = (track, version) => page.waitForFunction(([t, v]) => {
      const S = window.__trackReview?.S;
      return S && S.ready && S.trackId === t && S.versionId === v;
    }, [track, version], { timeout: 60000 });
    await page.goto('http://localhost/');
    await page.waitForFunction(() => window.__trackReview?.S.ready, null, { timeout: 60000 });
    await page.selectOption('#trackSel', 't0');
    await page.waitForFunction(() => window.__trackReview.S.trackId === 't0' && window.__trackReview.S.ready, null, { timeout: 60000 });
    await page.selectOption('#verSel', 'original');
    await ready('t0', 'original');

    const importFile = async () => {
      await page.evaluate(() => { document.querySelector('#jsonMsg').textContent = ''; });
      await page.setInputFiles('#jsonFile', jsonFile);
      await page.waitForFunction(() => document.querySelector('#jsonMsg').textContent, null, { timeout: 60000 });
      return page.textContent('#jsonMsg');
    };
    assert.equal(await importFile(), 'Imported ' + wanted.notes.length + '.');
    assert.equal(await page.locator('#nlist li').count(), wanted.notes.length);

    const pending = page.waitForEvent('download');
    await page.click('#download');
    const exported = JSON.parse(fs.readFileSync(await (await pending).path(), 'utf8'));
    assert.deepEqual(exported, wanted, 'the page exports the same file it imported');

    await page.click('#copyAll');
    await page.waitForFunction(() => typeof window.copied === 'string', null, { timeout: 60000 });
    assert.equal(await page.evaluate(() => window.copied), wantedText, 'Copy all gives the text file');

    assert.equal(await importFile(), 'Imported 0.', 'a second import adds nothing');
    assert.deepEqual(errors, []);
    console.log('ok: imported ' + wanted.notes.length + ' notes; export and Copy all match the files');
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
