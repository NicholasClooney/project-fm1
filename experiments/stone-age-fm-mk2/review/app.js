"use strict";
// Every source (reference, candidates, stems) loops in sync from one start time. Switching only moves
// gain, so it is gapless and sample-aligned. Pause = ctx.suspend(), which freezes the shared clock.
const $ = (id) => document.getElementById(id);
const db = (x) => Math.pow(10, x / 20);
const KEYS = "1234567890qwetyuiop";
let ctx, session, buffers = {}, gainNodes = {}, sources = [], dur = 0, t0 = 0, paused = false;
let bus, hpOn = false, lastCand = null, directGain, hpGain;
let active = "ref", state = { ratings: {}, tags: {}, notes: "" };
const stemOff = {}, stemSolo = {};  // slot -> {index:true}
let saveTimer = null;

const rateable = () => session.slots;
const position = () => (((ctx.currentTime - t0) % dur) + dur) % dur;

function startAll(at) {
  sources.forEach((s) => { try { s.stop(); } catch (e) {} });
  sources = [];
  const when = ctx.currentTime + 0.03;
  for (const [key, buf] of Object.entries(buffers)) {
    const src = ctx.createBufferSource();
    src.buffer = buf; src.loop = true;
    src.connect(gainNodes[key]);
    src.start(when, at);
    sources.push(src);
  }
  t0 = when - at;
}

function stemsAltered(slot) {
  const n = (session.slots.find((s) => s.slot === slot).stems || []).length;
  for (let i = 0; i < n; i++) if (stemOff[slot]?.[i] || stemSolo[slot]?.[i]) return true;
  return false;
}
function stemAudible(slot, i) {
  const solos = Object.values(stemSolo[slot] || {}).some(Boolean);
  return solos ? !!stemSolo[slot][i] : !stemOff[slot]?.[i];
}

function applyGains() {
  const now = ctx.currentTime, set = (k, v) => gainNodes[k].gain.setTargetAtTime(v, now, 0.004);
  set("ref", active === "ref" ? db(session.reference.gain_db) : 0);
  for (const s of session.slots) {
    const on = active === s.slot, alt = on && stemsAltered(s.slot);
    set(s.slot, on && !alt ? db(s.gain_db) : 0);
    s.stems.forEach((st, i) => set(`${s.slot}.${i}`, alt && stemAudible(s.slot, i) ? db(st.gain_db) : 0));
  }
}

function select(key) {
  if (key !== "ref" && !session.slots.some((s) => s.slot === key)) return;
  if (key !== "ref") lastCand = key;
  active = key; applyGains(); render();
  const el = document.querySelector(`.cand[data-slot="${key}"]`);
  if (el) el.scrollIntoView({ block: "nearest", behavior: "smooth" });
}
// Quick A/B: original <-> the candidate you were last on (first one if none yet). Gain-only, playhead untouched.
function toggleAB() {
  if (active !== "ref") return select("ref");
  select(lastCand || session.slots[0].slot);
}
// High band only: the shared bus (original and candidates alike) goes through the same ~1 kHz high-pass.
function setHighBand(on) {
  hpOn = on;
  const now = ctx.currentTime;
  directGain.gain.setTargetAtTime(on ? 0 : 1, now, 0.01);
  hpGain.gain.setTargetAtTime(on ? 1 : 0, now, 0.01);
  render();
}
function togglePlay() {
  if (paused) { ctx.resume(); paused = false; } else { ctx.suspend(); paused = true; }
  render();
}
function seek(frac) { const resume = paused; startAll(frac * dur); if (resume) { /* stays suspended; position set */ } render(); }

function save() {
  state.notes = $("notes").value;
  $("saved").textContent = "saving...";
  fetch("/api/results", { method: "POST", body: JSON.stringify(state) })
    .then((r) => { $("saved").textContent = r.ok ? "saved" : "SAVE FAILED"; })
    .catch(() => { $("saved").textContent = "SAVE FAILED"; });
}
function rate(slot, v) {
  if (state.ratings[slot] === v) delete state.ratings[slot]; else state.ratings[slot] = v;
  render(); save();
}
function toggleTag(slot, tag) {
  const t = state.tags[slot] || (state.tags[slot] = []);
  const i = t.indexOf(tag);
  if (i >= 0) t.splice(i, 1); else t.push(tag);
  render(); save();
}

function build() {
  const box = $("cands");
  box.innerHTML = "";
  session.slots.forEach((s, n) => {
    const el = document.createElement("div");
    el.className = "cand";
    el.dataset.slot = s.slot;
    const key = (KEYS[n] || "").toUpperCase();
    el.innerHTML = `<button class="sw" data-slot="${s.slot}"><span>${s.slot}</span><small>${key ? "key " + key : ""}</small></button>`;
    el.querySelector(".sw").onclick = () => select(s.slot);
    {
      const stars = document.createElement("div"); stars.className = "stars";
      for (let v = 1; v <= 5; v++) {
        const b = document.createElement("button"); b.textContent = v; b.dataset.v = v; b.dataset.slot = s.slot;
        b.onclick = () => rate(s.slot, v); stars.appendChild(b);
      }
      el.appendChild(stars);
      const tags = document.createElement("div"); tags.className = "tags";
      session.tags.forEach((t) => { const b = document.createElement("button"); b.textContent = t; b.onclick = () => toggleTag(s.slot, t); tags.appendChild(b); });
      el.appendChild(tags);
    }
    if (s.stems.length) {
      const st = document.createElement("div"); st.className = "stems"; st.append("stems:");
      s.stems.forEach((x, i) => {
        const g = document.createElement("span"); g.className = "st";
        const m = document.createElement("button"); m.textContent = x.name; m.title = "mute / unmute";
        const o = document.createElement("button"); o.textContent = "solo"; o.className = "solo";
        m.onclick = () => { (stemOff[s.slot] ||= {})[i] = !stemOff[s.slot][i]; select(s.slot); applyGains(); render(); };
        o.onclick = () => { (stemSolo[s.slot] ||= {})[i] = !stemSolo[s.slot][i]; select(s.slot); applyGains(); render(); };
        m.dataset.i = i; o.dataset.i = i; g.append(m, o); st.appendChild(g);
      });
      el.appendChild(st);
    }
    box.appendChild(el);
  });
}

function render() {
  $("play").textContent = paused ? "Play" : "Pause";
  $("play").classList.toggle("on", !paused);
  $("ref").classList.toggle("on", active === "ref");
  const s = session.slots.find((x) => x.slot === active);
  $("now").textContent = (active === "ref" ? "Original" : "Candidate " + active) + (hpOn ? " (high band)" : "");
  $("hp").classList.toggle("on", hpOn);
  $("ab").classList.toggle("on", active !== "ref");
  $("ab").textContent = active === "ref" ? "A/B: to " + (lastCand || session.slots[0].slot) : "A/B: to original";
  document.querySelectorAll(".cand").forEach((el) => {
    const slot = el.dataset.slot;
    el.classList.toggle("active", slot === active);
    el.querySelectorAll(".stars button").forEach((b) => b.classList.toggle("on", state.ratings[slot] >= +b.dataset.v));
    const tags = state.tags[slot] || [];
    el.querySelectorAll(".tags button").forEach((b) => b.classList.toggle("on", tags.includes(b.textContent)));
    el.querySelectorAll(".stems .st").forEach((g, i) => {
      g.children[0].classList.toggle("off", !!stemOff[slot]?.[i]);
      g.children[1].classList.toggle("on", !!stemSolo[slot]?.[i]);
    });
  });
  const total = rateable().length, done = Object.keys(state.ratings).length;
  $("ptext").textContent = `rated ${done} of ${total}`;
  $("prog").firstElementChild.style.width = `${(100 * done) / total}%`;
}

let peaks = null;
function drawWave() {
  const c = $("wave"), g = c.getContext("2d"), w = c.width = c.clientWidth * devicePixelRatio, h = c.height = 56 * devicePixelRatio;
  g.clearRect(0, 0, w, h);
  if (!peaks) {
    const d = buffers.ref.getChannelData(0)  /* always the original: the shared timeline */; peaks = [];
    const step = Math.ceil(d.length / 600);
    for (let i = 0; i < d.length; i += step) { let m = 0; for (let j = i; j < Math.min(i + step, d.length); j++) m = Math.max(m, Math.abs(d[j])); peaks.push(m); }
    const mx = Math.max(...peaks) || 1; peaks = peaks.map((p) => p / mx);
  }
  g.fillStyle = "#3b4a63";
  peaks.forEach((p, i) => { const x = (i / peaks.length) * w; g.fillRect(x, h / 2 - (p * h) / 2, Math.max(1, w / peaks.length), p * h); });
  const x = (position() / dur) * w;
  g.fillStyle = "#6aa9ff"; g.fillRect(x - 1, 0, 2 * devicePixelRatio, h);
}
function tick() { drawWave(); requestAnimationFrame(tick); }

document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "TEXTAREA" || e.ctrlKey || e.metaKey || e.altKey || !session) return;
  const k = e.key.toLowerCase();
  if (e.code === "Space") { e.preventDefault(); togglePlay(); return; }
  if (e.shiftKey && /^Digit[1-5]$/.test(e.code)) { if (active !== "ref") rate(active, +e.code.slice(5)); return; }
  if (k === "r") return select("ref");
  if (k === "b") return toggleAB();
  if (k === "h") return setHighBand(!hpOn);
  if (k === "home") { startAll(0); return; }
  if (k === "arrowright" || k === "arrowleft") {
    e.preventDefault();
    const order = session.slots.map((s) => s.slot), i = order.indexOf(active);
    select(order[k === "arrowright" ? (i + 1) % order.length : (i <= 0 ? order.length - 1 : i - 1)]); return;
  }
  const n = KEYS.indexOf(k);
  if (n >= 0 && n < session.slots.length && !e.shiftKey) select(session.slots[n].slot);
});

// iOS Safari: audio must start inside a tap, and a looping silent <audio> moves output to the media
// channel so it also plays with the ring switch on silent. Both happen in the first tap on Start.
function unlockIOS() {
  const n = 800, v = new DataView(new ArrayBuffer(44 + n * 2));
  const str = (o, t) => [...t].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); str(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true);
  v.setUint16(22, 1, true); v.setUint32(24, 8000, true); v.setUint32(28, 16000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  str(36, "data"); v.setUint32(40, n * 2, true);
  const a = new Audio(URL.createObjectURL(new Blob([v], { type: "audio/wav" })));
  a.loop = true; a.setAttribute("playsinline", ""); a.play().catch(() => {});
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && ctx && !paused && ctx.state !== "running") ctx.resume(); });

async function init() {
  session = await (await fetch("/api/session")).json();
  state = Object.assign({ ratings: {}, tags: {}, notes: "" }, session.state);
  $("notes").value = state.notes;
  if (session.round != null) document.title = `Blind review, round ${session.round}`;
  ctx = new AudioContext();
  const load = async (url) => ctx.decodeAudioData(await (await fetch(url)).arrayBuffer());
  const jobs = [["ref", session.reference.url]];
  session.slots.forEach((s) => { jobs.push([s.slot, s.url]); s.stems.forEach((st, i) => jobs.push([`${s.slot}.${i}`, st.url])); });
  bus = ctx.createGain(); directGain = ctx.createGain(); hpGain = ctx.createGain(); hpGain.gain.value = 0;
  const hp1 = ctx.createBiquadFilter(), hp2 = ctx.createBiquadFilter();  // two in series: 24 dB/oct
  for (const f of [hp1, hp2]) { f.type = "highpass"; f.frequency.value = 1000; f.Q.value = 0.707; }
  bus.connect(directGain); directGain.connect(ctx.destination);
  bus.connect(hp1); hp1.connect(hp2); hp2.connect(hpGain); hpGain.connect(ctx.destination);
  const bufs = await Promise.all(jobs.map(([, u]) => load(u)));
  jobs.forEach(([k], i) => { buffers[k] = bufs[i]; const g = ctx.createGain(); g.gain.value = 0; g.connect(bus); gainNodes[k] = g; });
  dur = buffers.ref.length / buffers.ref.sampleRate;
  const bad = Object.entries(buffers).filter(([, b]) => b.length !== buffers.ref.length || b.sampleRate !== buffers.ref.sampleRate).map(([k]) => k);
  if (bad.length) console.warn("length/rate mismatch (not sample-aligned):", bad);
  build(); render();
  const go = $("go");
  go.textContent = `${session.round != null ? "Round " + session.round + ": s" : "S"}tart listening (${rateable().length} candidates)`;
  go.onclick = () => { unlockIOS(); ctx.resume(); startAll(0); paused = false; applyGains(); select("ref"); $("start").remove(); requestAnimationFrame(tick); };
  go.onkeydown = null;
  $("play").onclick = togglePlay;
  $("ref").onclick = () => select("ref");
  $("ab").onclick = toggleAB;
  $("hp").onclick = () => setHighBand(!hpOn);
  $("wave").onclick = (e) => { const r = e.target.getBoundingClientRect(); seek((e.clientX - r.left) / r.width); };
  $("notes").onchange = save;
}
init().catch((e) => { $("go").textContent = "Error: " + e.message; });
