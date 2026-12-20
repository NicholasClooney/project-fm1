from pathlib import Path
from base64 import b64encode
d=Path('tp/firmware/build/emu')
s=(d/'index.html').read_text().replace('<link rel="stylesheet" href="../fonts/fonts.css">','').replace('Switch on','开启 Tidepool BT Config').replace('<div class="devicebox">','<p style="text-align:center;color:inherit">HOME 设置或返回 · OCT ± 切换自动保存 · 长按 HOME 3 秒随机组合 · FX 蓝牙</p><div class="devicebox">')
for n in ['app.wasm','app_worklet.js','worklet.js']:
 b=(d/n).read_bytes()
 if n=='app_worklet.js': b=b'\n'.join((d/'parts'/f).read_bytes() for f in ['parts_worklet.js','resample_worklet.js'])
 s=s.replace('"'+n+'"','"data:'+('application/wasm' if n.endswith('wasm') else 'text/javascript')+';base64,'+b64encode(b).decode()+'"')
Path('Tidepool-BT-Config.html').write_text(s)
