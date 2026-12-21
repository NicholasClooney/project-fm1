// Firmware Hub picker, part 2: the DOM. Runs after the flasher page's own script, in the same scope,
// and uses its pkg, reset(), file and $. Hub text is untrusted: it only ever goes into textContent.
const HUB = { catalog: '__CATALOG__', base: '__BASE__', compat: '__COMPAT__', device: 'm-vave-fm-1', day: 864e5 };
const hubBox = $('hubbox'), hubQ = $('hubq'), hubSel = $('hubsel'), hubNote = $('hubnote'), hubGet = $('hubget');
const hubRes = $('hubres'), hubMsg = $('hubmsg'), hubSrc = $('hubsrc'), hubConf = $('hubconf'), hubRead = $('hubread');
const hubVar = $('hubvar'), hubVarTxt = $('hubvartxt');
const RANK = { supported: 0, unverified: 1, unsupported: 2 };
// Used when placements.json cannot be loaded (offline), so a manual flash is never unguarded. Copy of M81's
// notices at m81-placement; the loaded file wins.
const HUB_NOTICES = {
  "occupies": "The Wi-Fi flasher keeps a copy of itself in a reserved block of the synth's user memory, chosen for the firmware you have installed.",
  "overwrites": "Installing it overwrites only space the reviewed firmware map shows as unused.",
  "risk": "The firmware itself can write over this block later, for example when it saves presets or samples. If that happens the flasher stops working until it is reinstalled.",
  "reinstall": "Reinstall the flasher from the phone over USB MIDI. This also works when the flasher's self-check fails."
};
let hubList = [], hubNotices = null, hubStaged = null;
async function hubJson(url) {
  const r = await fetch(url, { credentials: 'omit' });
  if (!r.ok) throw Error(url);
  return r.json();
}
// The Hub asks for at most one catalog read a day: keep the small FM-1 part of it for 24 hours.
async function hubCatalog() {
  try {
    const c = JSON.parse(localStorage.getItem('fm1hub'));
    if (Date.now() - c.at < HUB.day && Array.isArray(c.list)) return c.list;
  } catch {}
  const cat = await hubJson(HUB.catalog);
  const list = (cat.firmwares || [])
    .filter(f => (f.devices || []).includes(HUB.device) && /^fw\/[\w.\/-]+\.fwsc$/.test(f.pkg) && !f.linkOnly)
    .map(f => ({ id: String(f.id), name: String(f.name), version: String(f.version), author: String(f.author),
      source: String(f.source || ''), pkg: f.pkg, sha256: f.sha256, size: f.size, beta: !!f.beta }));
  try { localStorage.setItem('fm1hub', JSON.stringify({ at: Date.now(), list })); } catch {}
  return list;
}
// Verdicts come from M81's placements.json (docs/development/hub-picker.md), matched by the package
// SHA-256. A variant with status "ok" has a reserved slot for the flasher: supported. Every variant
// "needs review", or no entry, or no list: unverified. Any other reason (no free run): unsupported.
function hubVerdicts(list, compat) {
  const m = {};
  for (const v of (compat && compat.versions) || []) m[v.sha256] = v;
  for (const f of list) {
    const v = m[f.sha256];
    f.place = v || null;
    f.status = 'unverified';
    f.note = !compat ? 'The placement list could not be loaded.' : 'No reviewed flasher placement for this package yet.';
    if (!v) continue;
    const vs = [v.packed, v.unpacked].filter(Boolean);
    if (vs.some(x => x.status === 'ok')) { f.status = 'supported'; f.note = ''; }
    else if (!vs.every(x => /^needs review/.test(x.reason || ''))) {
      f.status = 'unsupported';
      f.note = String((vs[0] && vs[0].reason) || 'No placement for the flasher.');
    }
  }
}
function hubRender() {
  const q = hubQ.value.trim().toLowerCase();
  hubSel.textContent = '';
  hubList.forEach((f, i) => {
    if (!(f.name + ' ' + f.author).toLowerCase().includes(q)) return;
    const o = document.createElement('option');
    o.value = i;
    o.textContent = f.name + ' ' + f.version + (f.beta ? ' (beta)' : '') + ' · ' + f.status;
    hubSel.append(o);
  });
  hubPick();
}
function hubGate() {
  const f = hubList[hubSel.value];
  hubGet.disabled = !f || f.status === 'unsupported' || (!hubNotices);
}
function hubPick() {
  const f = hubList[hubSel.value];
  if (hubStaged && pkg === hubStaged) { pkg = null; reset(); }
  hubRes.textContent = '';
  hubNote.textContent = f ? f.author + ' · ' + f.status + (f.note ? ': ' + f.note : '') : '';
  hubSrc.hidden = !f || !f.source.startsWith('https://');
  if (!hubSrc.hidden) hubSrc.href = f.source;
  hubConfHide();
  hubGate();
}
$('hubload').onclick = async () => {
  const b = $('hubload');
  b.disabled = true;
  hubBox.hidden = false;
  hubMsg.textContent = 'Loading the Firmware Hub…';
  try {
    const [list, got] = await Promise.all([hubCatalog(), hubJson(HUB.compat).catch(() => null)]);
    const compat = got && got.schema === 1 && got.notices && Array.isArray(got.versions) ? got : null;
    hubNotices = compat && compat.notices;
    hubVerdicts(list, compat);
    hubList = list.sort((a, b) => RANK[a.status] - RANK[b.status] || a.name.localeCompare(b.name) ||
      b.version.localeCompare(a.version));
    hubMsg.textContent = list.length + ' FM-1 firmwares.' + (compat ? '' : ' Compatibility list unavailable.');
    hubRender();
  } catch {
    hubMsg.textContent = 'The Firmware Hub could not be reached. Choose a file below instead.';
  } finally { b.disabled = false; }
};
hubQ.oninput = hubRender;
hubSel.onchange = hubPick;
// A different package from the file picker replaces any Hub one.
function hubClear() { hubRes.textContent = ''; hubConfHide(); }
hubGet.onclick = async () => {
  const f = hubList[hubSel.value];
  if (!f) return;
  hubGet.disabled = hubSel.disabled = true;
  pkg = null;
  reset();
  try {
    hubRes.textContent = 'Downloading ' + Math.round(f.size / 1000) + ' KB…';
    const r = await fetch(HUB.base + f.pkg, { credentials: 'omit' });
    if (!r.ok) throw Error('download failed (' + r.status + ')');
    const u = new Uint8Array(await r.arrayBuffer());
    if (u.length !== f.size) throw Error('size differs from the Hub list');
    const sha = sha256(u);
    if (sha !== f.sha256) throw Error('SHA-256 differs from the Hub list');
    const a = analyse(u);
    hubStaged = new Blob([u]);
    file.value = '';
    hubConfirm(f);
    hubRes.textContent = a.identity + ' passes. Writes 0x4000 to 0x93000 (' + a.sectors + ' sectors)' +
      (a.ota ? '; ota.bin ' + a.ota + ' B is checked and never written' : '') +
      '. SHA-256 ' + sha.slice(0, 8) + '… matches the Hub. Read the notice below to continue.';
  } catch (e) {
    hubRes.textContent = 'Not sent: ' + (e.message || 'failed') + '.';
  } finally {
    hubSel.disabled = false;
    hubGate();
    reset();
  }
};
// Required step: the notices and the chosen variant's numbers, verbatim, before Check package unlocks.
function hubConfHide() { hubConf.hidden = true; hubRead.checked = false; hubStaged = null; }
function hubVariant() {
  const v = hubList[hubSel.value].place;
  const x = v && v[hubVar.value];
  hubVarTxt.textContent = x ? 'Flasher variant: ' + hubVar.value + '\nSize: ' + x.kib + ' KiB, ' + x.sectors + ' sectors\nRange: ' + x.range +
    '\nOverwrites: ' + (x.overwrites ?? x.affects) : 'No reviewed flasher placement for this firmware: its size, range and affected data are unknown.';
}
// f is the Hub entry, or null for a file from the picker: the four generic notices, no per-version numbers.
function hubConfirm(f) {
  $('hubwarn').textContent = f && f.status === 'unverified' ? 'Not verified: ' + f.note : '';
  const n = hubNotices || HUB_NOTICES;
  for (const k of ['occupies', 'overwrites', 'risk', 'reinstall']) $('hub' + k).textContent = String(n[k]);
  hubVar.textContent = '';
  for (const k of ['packed', 'unpacked']) {
    if (!(f && f.place && f.place[k] && f.place[k].status === 'ok')) continue;
    const o = document.createElement('option');
    o.value = k;
    o.textContent = k + ' (' + f.place[k].kib + ' KiB)';
    hubVar.append(o);
  }
  hubVar.hidden = !hubVar.options.length;
  if (f) hubVariant();
  else hubVarTxt.textContent = '';
  hubRead.checked = false;
  hubConf.hidden = false;
}
hubVar.onchange = hubVariant;
hubRead.onchange = () => { pkg = hubRead.checked ? hubStaged : null; reset(); };
function hubManual(f) {
  if (!f) return;
  hubStaged = f;
  hubConfirm(null);
}
