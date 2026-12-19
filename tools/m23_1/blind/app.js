"use strict";
// All sources run in sync; switching only moves which gain is open, so it is gapless and keeps position.
const $ = (id) => document.getElementById(id);
const db = (x) => Math.pow(10, x / 20);
let ctx, session, buffers = {}, nodes = {}, sources = [];
let active = "ref", playing = false, loop = false, loopStart = 0, loopEnd = 0;
let offset = 0, startedAt = 0, duration = 0;
let state = { ratings: {}, ranking: [], notes: "", complete: false };

const gains = () => ({ ref: session.reference.gain_db, ...Object.fromEntries(session.slots.map((s) => [s.slot, s.gain_db])) });

function position() {
  if (!playing) return offset;
  let p = offset + (ctx.currentTime - startedAt);
  if (loop && loopEnd > loopStart && p >= loopStart) p = loopStart + ((p - loopStart) % (loopEnd - loopStart));
  return duration ? Math.min(p, duration) : p;
}

function stopSources() { sources.forEach((s) => { try { s.stop(); } catch (e) {} }); sources = []; }

function start(at) {
  stopSources();
  const when = ctx.currentTime + 0.02;
  for (const key of Object.keys(buffers)) {
    const src = ctx.createBufferSource();
    src.buffer = buffers[key];
    if (loop && loopEnd > loopStart) { src.loop = true; src.loopStart = loopStart; src.loopEnd = loopEnd; }
    src.connect(nodes[key]);
    src.start(when, at);
    sources.push(src);
  }
  offset = at; startedAt = when; playing = true;
}

// iOS Safari: everything audio-related must run synchronously inside the tap. The silent <audio> moves
// output to the media channel (plays with the ring switch on silent); resume() unlocks the AudioContext.
function unlock() {
  if (ctx.state !== "running") ctx.resume();
  const a = $("unlock");
  if (a.paused) { const p = a.play(); if (p && p.catch) p.catch(() => {}); }
}
function play() { unlock(); start(offset >= duration ? 0 : offset); render(); }
function pause() { offset = position(); stopSources(); playing = false; $("unlock").pause(); render(); }
function seek(t) { offset = Math.max(0, Math.min(t, duration)); if (playing) start(offset); render(); }

function select(key) {
  active = key;
  if (playing) unlock();
  const g = gains();
  for (const k of Object.keys(nodes)) nodes[k].gain.setTargetAtTime(k === key ? db(g[k]) : 0, ctx.currentTime, 0.004);
  render();
}

function setLoop(on) {
  loop = on && loopEnd > loopStart;
  if (playing) start(position());
  render();
}

function save(complete) {
  state.complete = !!complete;
  state.notes = $("notes").value;
  fetch("/api/results", { method: "POST", body: JSON.stringify(state) })
    .then((r) => r.json().then((j) => { $("saved").textContent = r.ok ? "saved" : (j.error || "error"); }))
    .catch(() => { $("saved").textContent = "save failed"; });
}

function render() {
  $("play").textContent = playing ? "Pause" : "Play";
  $("play").classList.toggle("on", playing);
  $("ref").classList.toggle("on", active === "ref");
  $("loopbtn").classList.toggle("on", loop);
  const n = session.slots.length;
  document.querySelectorAll(".cand").forEach((el) => el.classList.toggle("active", el.dataset.slot === active));
  document.querySelectorAll(".cand button.sw").forEach((b) => b.classList.toggle("on", b.dataset.slot === active));
  document.querySelectorAll(".stars button").forEach((b) => b.classList.toggle("on", state.ratings[b.dataset.slot] >= +b.dataset.v));
  document.querySelectorAll("#ranks select").forEach((sel) => { sel.value = String(state.ranking.indexOf(sel.dataset.slot) + 1); });
  $("status").textContent = `Listening to: ${active === "ref" ? "original reference" : "candidate " + active}`;
}

function setRank(slot, rank) {
  state.ranking = state.ranking.filter((s) => s !== slot);
  if (rank > 0) { while (state.ranking.length < rank - 1) state.ranking.push(null); state.ranking.splice(rank - 1, 0, slot); }
  state.ranking = state.ranking.filter((s) => s);
  render(); save(false);
}

function build() {
  const cands = $("cands");
  session.slots.forEach((s, i) => {
    const div = document.createElement("div");
    div.className = "cand"; div.dataset.slot = s.slot;
    div.innerHTML = `<div class="row"><button class="sw" data-slot="${s.slot}">${s.slot} (${i + 1})</button><span class="stars"></span></div>`;
    const stars = div.querySelector(".stars");
    for (let v = 1; v <= 5; v++) {
      const b = document.createElement("button");
      b.dataset.slot = s.slot; b.dataset.v = v; b.textContent = v;
      b.onclick = () => { state.ratings[s.slot] = v; render(); save(false); };
      stars.appendChild(b);
    }
    div.querySelector(".sw").onclick = () => select(s.slot);
    cands.appendChild(div);
    const sel = document.createElement("select");
    sel.dataset.slot = s.slot;
    sel.innerHTML = `<option value="0">-</option>` + session.slots.map((_, k) => `<option value="${k + 1}">${k + 1}</option>`).join("");
    sel.onchange = () => setRank(s.slot, +sel.value);
    const label = document.createElement("label");
    label.append(`${s.slot} rank `, sel);
    $("ranks").appendChild(label);
  });
}

async function init() {
  session = await (await fetch("/api/session")).json();
  state = { ...state, ...session.state };
  $("notes").value = state.notes || "";
  ctx = new (window.AudioContext || window.webkitAudioContext)();
  const entries = [["ref", session.reference.url], ...session.slots.map((s) => [s.slot, s.url])];
  await Promise.all(entries.map(async ([key, url]) => {
    buffers[key] = await ctx.decodeAudioData(await (await fetch(url)).arrayBuffer());
    nodes[key] = ctx.createGain(); nodes[key].gain.value = 0; nodes[key].connect(ctx.destination);
  }));
  duration = Math.min(...Object.values(buffers).map((b) => b.duration));
  const lp = session.loop || { start: 0, end: Math.min(2, duration) };
  loopStart = lp.start; loopEnd = Math.min(lp.end, duration);
  $("ls").value = +loopStart.toFixed(2); $("le").value = +loopEnd.toFixed(2);
  for (const o of session.loops || []) {
    const b = document.createElement("button");
    b.textContent = `loop ${o.start}-${o.end} s`;
    b.onclick = () => { loopStart = o.start; loopEnd = Math.min(o.end, duration); $("ls").value = +loopStart.toFixed(2); $("le").value = +loopEnd.toFixed(2); setLoop(true); };
    $("loops").appendChild(b);
  }
  build(); select("ref");
  $("play").onclick = () => (playing ? pause() : play());
  $("ref").onclick = () => select("ref");
  $("loopbtn").onclick = () => setLoop(!loop);
  $("ls").onchange = () => { loopStart = +$("ls").value; setLoop(loop); };
  $("le").onchange = () => { loopEnd = +$("le").value; setLoop(loop); };
  $("setstart").onclick = () => { loopStart = position(); $("ls").value = loopStart.toFixed(2); setLoop(loop); };
  $("setend").onclick = () => { loopEnd = position(); $("le").value = loopEnd.toFixed(2); setLoop(loop); };
  $("seek").oninput = () => seek(($("seek").value / 1000) * duration);
  $("notes").onchange = () => save(false);
  $("done").onclick = () => save(true);
  document.addEventListener("keydown", (e) => {
    if (/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
    const k = e.key.toLowerCase();
    if (k === " ") { e.preventDefault(); playing ? pause() : play(); }
    else if (k === "r") select("ref");
    else if (k === "l") setLoop(!loop);
    else if (k === "[") $("setstart").click();
    else if (k === "]") $("setend").click();
    else if (+k >= 1 && +k <= session.slots.length) select(session.slots[+k - 1].slot);
  });
  setInterval(() => {
    const p = position();
    $("pos").textContent = `${p.toFixed(2)} / ${duration.toFixed(2)} s` + (loop ? `  (looping ${loopStart.toFixed(2)}-${loopEnd.toFixed(2)})` : "");
    $("seek").value = duration ? (p / duration) * 1000 : 0;
    if (playing && !loop && p >= duration) pause();
  }, 50);
  render();
}
init().catch((e) => { $("status").textContent = "Failed: " + e; });
