"use strict";
// Pairwise review page. Every pool clip is decoded once at start, so a trial never waits on the network.
const $ = (id) => document.getElementById(id);
let ctx, buffers = {}, state, src = null, playingKey = null;

function stop() {
  if (src) { try { src.stop(); } catch (e) { /* already ended */ } src = null; }
  playingKey = null;
  for (const id of ["orig", "pa", "pb"]) $(id).classList.remove("playing");
}
function play(key, btn) {
  const same = playingKey === key;
  stop();
  if (same) return;
  if (ctx.state !== "running") ctx.resume();
  src = ctx.createBufferSource();
  src.buffer = buffers[key];
  src.connect(ctx.destination);
  const mine = src;
  src.onended = () => { if (src === mine) stop(); };
  src.start();
  playingKey = key;
  $(btn).classList.add("playing");
}

function fmt(s) { s = Math.round(s); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }

function drawRanking(el) {
  const top = Math.max(0.5, ...state.ranking.map((r) => Math.abs(r.score)));
  el.innerHTML = state.ranking.map((r) =>
    `<div><b style="width:36px">${r.code}</b><span class="b" style="width:${Math.max(4, 120 + 120 * r.score / top)}px"></span>` +
    `<span>${r.score.toFixed(2)} ±${r.se.toFixed(2)} (${r.n})</span></div>`).join("");
}

function render() {
  stop();
  const t = state.trial;
  $("count").textContent = `${Math.min(state.done + 1, state.total)} / ${state.total}`;
  $("bar").firstElementChild.style.width = `${100 * state.done / state.total}%`;
  $("time").textContent = fmt(state.elapsed);
  drawRanking($("rank"));
  if (!t) {
    $("main").classList.add("hide");
    $("end").classList.remove("hide");
    $("endmsg").textContent = `${state.done} pairs answered in ${fmt(state.elapsed)}. Results are saved.`;
    drawRanking($("rank2"));
    return;
  }
  $("end").classList.add("hide");
  $("main").classList.remove("hide");
  $("orig").onclick = () => play("orig", "orig");
  $("pa").onclick = () => play(t.a, "pa");
  $("pb").onclick = () => play(t.b, "pb");
  const answer = (choice) => post({ n: t.n, choice });
  $("aa").onclick = () => answer("a");
  $("ab").onclick = () => answer("b");
  $("same").onclick = () => answer("same");
}

async function post(body) {
  const r = await fetch("/api/answer", { method: "POST", body: JSON.stringify(body) });
  if (r.ok) { state = await r.json(); } else { state = await (await fetch("/api/state")).json(); }
  render();
}

// iOS Safari: audio must start inside a tap, and a looping silent <audio> moves output to the media
// channel so it also plays with the ring switch on silent.
function unlockIOS() {
  const n = 800, v = new DataView(new ArrayBuffer(44 + n * 2));
  const str = (o, t) => [...t].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); str(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true);
  v.setUint16(22, 1, true); v.setUint32(24, 8000, true); v.setUint32(28, 16000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  str(36, "data"); v.setUint32(40, n * 2, true);
  const a = new Audio(URL.createObjectURL(new Blob([v], { type: "audio/wav" })));
  a.loop = true; a.setAttribute("playsinline", ""); a.play().catch(() => {});
}

async function init() {
  state = await (await fetch("/api/state")).json();
  ctx = new (window.AudioContext || window.webkitAudioContext)();
  const load = async (url) => {
    const bytes = await (await fetch(url)).arrayBuffer();
    return new Promise((ok, bad) => ctx.decodeAudioData(bytes, ok, bad));
  };
  const jobs = [["orig", state.original], ...state.clips.map((c) => [c.code, c.url])];
  let n = 0;
  await Promise.all(jobs.map(async ([key, url]) => {
    buffers[key] = await load(url);
    $("loading").textContent = `Loading clips ${++n} / ${jobs.length}`;
  }));
  $("loading").classList.add("hide");
  const go = $("go");
  go.textContent = state.done ? `Resume at ${state.done + 1} / ${state.total}` : `Start (${state.total} pairs)`;
  go.classList.remove("hide");
  go.onclick = () => { unlockIOS(); ctx.resume(); $("start").remove(); render(); };
  $("undo").onclick = () => post({ choice: "undo" });
  $("rk").onclick = () => { const r = $("rank"); r.style.display = r.style.display === "block" ? "none" : "block"; };
  setInterval(() => { if (state.trial) { state.elapsed += 1; $("time").textContent = fmt(state.elapsed); } }, 1000);
}
init().catch((e) => { $("loading").textContent = "Failed to load: " + e; });
