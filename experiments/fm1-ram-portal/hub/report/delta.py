"""python3 delta.py [local-catalog.json] -- no package downloads or device access."""
import json,subprocess,sys,pathlib,collections
P=pathlib.Path
cache=json.loads(P(__file__).with_name('cache.json').read_text())
data=json.loads(P(sys.argv[1]).read_bytes() if len(sys.argv)>1 else subprocess.check_output(['curl','-fsSL','--max-time','60','https://thefirmwarehub.com/catalog.json']))
ids=cache['by_id'];known=cache['by_sha256']
rows=sorted(data['firmwares'],key=lambda r:-(r.get('installs') or 0))
todo=collections.defaultdict(list)
for r in rows:
 h=r.get('sha256')
 if not h or h not in known:todo[h or '?'].append(r['id'])
print(data['updated'],len(rows),'listings;',len(todo),'unknown hashes')
print('New or changed IDs:',[r['id'] for r in rows if r.get('sha256')!=ids.get(r['id'])])
print('Removed:', sorted(set(ids)-{r['id'] for r in rows}))
for h,group in todo.items():print(h,group)
print('Top 10:',', '.join(r['id'] for r in rows[:10]))
