// Run beside the locally configured run.js, with node --expose-gc.
const fs = require('node:fs');
const check = require('node:assert/strict');
check(global.gc, 'use node --expose-gc');
const src = fs.readFileSync('run.js', 'utf8').split('(async () => {')[0];
eval(src + '(' + measure.toString() + ')().catch(e => { console.error(e); process.exit(1); })');

async function measure() {
  const T = w.__trackReview;
  const deadline = performance.now() + 60000;
  while (!T.S.ready && performance.now() < deadline) await sleep(10);
  check(T.S.ready && T.audio().length === 7, 'restore all v3.4 stems');
  T.seek(24);
  $('#loopSel').value = '4';
  $('#loopSel').dispatchEvent(new w.Event('change'));
  $('#play').click();
  await sleep(0);
  flush();
  check(T.S.playing && T.S.loopBars, 'loop playback');
  const nodes = () => {
    const walker = w.document.createTreeWalker(w.document);
    let n = 0;
    while (walker.nextNode()) n++;
    return n;
  };
  const initial = nodes();
  const bars = T.S.track.bars;
  const period = bars[T.S.loopFrom + T.S.loopBars] - bars[T.S.loopFrom];
  for (const minute of [0, 10, 30, 60]) {
    const times = [];
    for (let i = 0; i < 360; i++) {
      w.__ctx.currentTime = 0.05 + Math.round(minute * 60 / period) * period + i / 60;
      check.equal(rafQ.length, 1);
      const start = performance.now();
      flush();
      if (i >= 60) times.push(performance.now() - start);
    }
    check.equal(nodes(), initial);
    times.sort((a, b) => a - b);
    global.gc();
    console.log(minute, 'min', times[150].toFixed(2), 'ms median', times[285].toFixed(2),
      'ms p95', (process.memoryUsage().heapUsed / 1048576).toFixed(2), 'MiB', nodes(), 'nodes');
  }
  w.close();
}
