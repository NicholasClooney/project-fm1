from pathlib import Path
from base64 import b64encode
from hashlib import sha256
import zipfile
old='Tidepool-BT-Sleep'
new=old+'3'
a=Path(old+'.fwsc').read_bytes()
b=Path('tp/firmware/build/tidepool.fwsc').read_bytes()
assert b'SELECT: ROW' in Path('tp/firmware/build/tidepool.bin').read_bytes()
Path(new+'.fwsc').write_bytes(b)
s=Path(old+'.html').read_text().replace(b64encode(a).decode(),b64encode(b).decode()).replace(sha256(a).hexdigest(),sha256(b).hexdigest()).replace('3B9B7EBE','9659676F').replace('Tidepool BT Sleep','Tidepool BT Sleep 3').replace('打开睡眠设置，','打开睡眠设置，SELECT 选行，OCT ± 调节。')
assert b64encode(b).decode() in s and sha256(b).hexdigest() in s
Path(new+'.html').write_text(s)
Path('page.mjs').write_text(s.split('<script type="module">')[1].split('</script>')[0])
Path('verify3.js').write_text(Path('verify.js').read_text().replace(old,new))
r=Path('README.md').read_text().replace(old,new).replace('3B9B7EBE','9659676F').replace('15/30/45','1/2/3/5/10/15/30/45').replace('计入总时长。','计入总时长，最长等于定时时长。SELECT 选中金色行，OCT ± 修改。底部 K2 +1 表示收到 K2 正向一格，VALUE 为当前档位映射到 0–100 的值。菜单按需刷新，真机旋钮问题尚待确认。').replace('11 组','14 组')
with zipfile.ZipFile(new+'.zip','w',compression=8) as z:
 z.writestr('README.md',r)
 z.write('tp/firmware/build/host/night.png','night.png')
 z.write('tp/firmware/build/host/reverse.png','reverse.png')
 for f in [new+'.html',new+'.fwsc']:z.write(f)
 for p in [*Path('tidepool-bt/checks').glob('*.log'),*Path('tp').rglob('*')]:
  if p.is_file() and 'build' not in p.parts and '__pycache__' not in p.parts:z.write(p)
