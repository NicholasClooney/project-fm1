from pathlib import Path
import json
d=Path(__file__).resolve().parent
r=d.parent
rows=json.loads((r/'analyzer/profiles.json').read_text())
rows[2]['fwsc_sha256']=(d/'evidence/baseline.sha256').read_text().strip()
rows[2]['name']+=' · lab build'
for n in (128,140):
 a=json.loads((d/f'evidence/{n}.json').read_text())
 rows.append(dict(name=f'MOSS-1 · {n} KiB patch',fwsc_sha256=a['sha256'],claims=[[hex(x),hex(x+8192),'pair'] for x in a['map']],install_end=hex(a['app_end'])))
page=(d/'template.html').read_text().replace('/*PROFILES*/[]',json.dumps(rows).replace('<','\\u003c'))
(r/'FM1-Preflight.html').write_text(page)
