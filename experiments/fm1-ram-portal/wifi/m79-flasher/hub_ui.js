// Firmware Hub picker, part 2: the DOM. Runs after the flasher page's own script, in the same scope,
// and uses its pkg, reset(), file and $. Hub text is untrusted: it only ever goes into textContent.
const HUB = { catalog: '__CATALOG__', base: '__BASE__', compat: '__COMPAT__', device: 'm-vave-fm-1', day: 864e5 };
const hubBox = $('hubbox'), hubQ = $('hubq'), hubSel = $('hubsel'), hubNote = $('hubnote'), hubGet = $('hubget');
const hubRes = $('hubres'), hubOk = $('hubok'), hubMsg = $('hubmsg'), hubSrc = $('hubsrc');
const RANK = { supported: 0, unverified: 1, unsupported: 2 };
let hubList = [];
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
// Verdicts come from our compatibility list (docs/development/hub-picker.md). No entry, a changed
// package hash or no list at all means "unverified"; only an explicit "unsupported" blocks.
function hubVerdicts(list, compat) {
  const m = {};
  for (const c of (compat && compat.entries) || []) m[c.id + '\n' + c.version] = c;
  for (const f of list) {
    const c = m[f.id + '\n' + f.version];
    f.status = 'unverified';
    f.note = !compat ? 'The compatibility list could not be loaded.' : 'No verdict for this version yet.';
    if (!c) continue;
    if (c.sha256 && c.sha256 !== f.sha256) f.note = 'The package changed since it was checked.';
    else if (c.status === 'supported' || c.status === 'unsupported') { f.status = c.status; f.note = String(c.note || ''); }
    else f.note = String(c.note || f.note);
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
  hubGet.disabled = !f || f.status === 'unsupported' || (f.status === 'unverified' && !hubOk.checked);
}
function hubPick() {
  const f = hubList[hubSel.value];
  hubRes.textContent = '';
  hubNote.textContent = f ? f.author + ' · ' + f.status + (f.note ? ': ' + f.note : '') : '';
  hubSrc.hidden = !f || !f.source.startsWith('https://');
  if (!hubSrc.hidden) hubSrc.href = f.source;
  $('hubokrow').hidden = !f || f.status !== 'unverified';
  hubOk.checked = false;
  hubGate();
}
$('hubload').onclick = async () => {
  const b = $('hubload');
  b.disabled = true;
  hubBox.hidden = false;
  hubMsg.textContent = 'Loading the Firmware Hub…';
  try {
    const [list, compat] = await Promise.all([hubCatalog(), hubJson(HUB.compat).catch(() => null)]);
    hubVerdicts(list, compat && compat.schema === 1 ? compat : null);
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
hubOk.onchange = hubGate;
// A different package from the file picker replaces any Hub one.
function hubClear() { hubRes.textContent = ''; }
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
    pkg = new Blob([u]);
    file.value = '';
    hubRes.textContent = a.identity + ' passes. Writes 0x4000 to 0x93000 (' + a.sectors + ' sectors)' +
      (a.ota ? '; ota.bin ' + a.ota + ' B is checked and never written' : '') +
      '. SHA-256 ' + sha.slice(0, 8) + '… matches the Hub. Press Check package.';
  } catch (e) {
    hubRes.textContent = 'Not sent: ' + (e.message || 'failed') + '.';
  } finally {
    hubSel.disabled = false;
    hubGate();
    reset();
  }
};
