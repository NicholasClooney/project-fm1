// Simulated scroll and touch events against the scrub logic (no real browser here).
process.argv[2] = 'trim';
const fs = require('fs');
let src = fs.readFileSync('run.js', 'utf8');
src = src.slice(0, src.indexOf('(async () => {'));
src = src.replace("const cx = ", "//");
eval(src + `
(async () => {
  for (let i = 0; i < 200 && !w.__trackReview.S.ready; i++) await sleep(100);
  const T = w.__trackReview, S = T.S, sc = $('#scroll');
  const ev = (n) => sc.dispatchEvent(new w.Event(n));
  const userScroll = (v) => { sc.scrollLeft = v; ev('scroll'); };
  // 1. paused: drag the timeline
  T.seek(5); ev('scroll');                       // our own write echoes back
  assert(Math.abs(S.pos - 5) < 1e-9, 'own scroll write is ignored');
  ev('touchstart'); userScroll(600); userScroll(660);
  assert(Math.abs(S.pos - 11) < 1e-9, 'paused drag moves the position: ' + S.pos);
  ev('touchend'); await sleep(260); flush();
  assert(!S.playing && Math.abs(S.pos - 11) < 1e-9 && sc.scrollLeft === 660, 'paused drag ends where it was left');
  // 2. playing: frames write the scroll position, echoes are ignored
  log.length = 0;
  $('#play').click(); await sleep(20); flush();
  w.__ctx.currentTime += 1.05; flush(); ev('scroll'); flush();
  assert(S.playing && Math.abs(T.curPos() - 12) < 1e-6 && Math.abs(sc.scrollLeft - 720) < 1e-6, 'playing: timeline follows, echo ignored');
  // 3. playing: touch and hold without moving keeps the sound going
  ev('touchstart'); w.__ctx.currentTime += 0.5; flush(); ev('touchend'); flush();
  assert(S.playing && log.filter((x) => x[0] === 'stop').length === 0, 'a still touch does not interrupt playback');
  // 4. playing: drag forward 2 s, sound stops during the drag and resumes from the new place
  ev('touchstart'); w.__ctx.currentTime += 0.3; flush();
  const before = T.curPos(), sl0 = sc.scrollLeft;
  userScroll(sl0 + 60); userScroll(sl0 + 120);
  assert(!S.playing && Math.abs(S.pos - (before + 2)) < 1e-6, 'drag while playing scrubs from the heard position: ' + S.pos.toFixed(3) + ' vs ' + (before + 2).toFixed(3));
  assert($('#play').getAttribute('aria-label') === 'Pause', 'button still shows pause during the drag');
  ev('touchend'); await sleep(260); flush(); await sleep(20); flush();
  const st = log.filter((x) => x[0] === 'start').pop();
  assert(S.playing && Math.abs(st[2] - (before + 2)) < 1e-4, 'playback resumes from the dragged position: ' + st[2]);
  assert(Math.abs(sc.scrollLeft - T.curPos() * S.pps) < 1.5, 'scroll position is back in step with the audio');
  // 5. loop: a seek outside the loop moves the loop
  $('#loopSel').value = '1'; $('#loopSel').dispatchEvent(new w.Event('change'));
  T.seek(40); const st2 = log.filter((x) => x[0] === 'start').pop();
  assert(st2[3] && st2[3][0] <= 40 && st2[3][1] > 40, 'loop follows a seek: ' + JSON.stringify(st2[3]));
  process.exit(process.exitCode || 0);
})().catch((e) => { console.error('ERR', e); process.exit(2); });
`);
