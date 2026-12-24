# does subtracting the drum-only bar (same position in bars 1-4) cancel the drums in later bars?
import sys; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
o=orig()
def band(x,lo,hi): return ss.sosfiltfilt(ss.butter(4,[lo,hi],'bp',fs=SR,output='sos'),x,axis=0)
def rms(x): return 10*np.log10((x**2).mean()+1e-12)
B={'40-150':(40,150),'150-400':(150,400),'400-1200':(400,1200),'1.2-3k':(1200,3000),'3-6k':(3000,6000),'6-10k':(6000,10000)}
bb={k:band(o,*v) for k,v in B.items()}
print('residual after subtracting the drum-only bar, dB re the bar itself (0 = nothing cancels, very negative = identical samples)')
print('bar src  '+'  '.join(f'{k:>8s}' for k in B))
for bar in [5,6,7,8,9,13,14,15,16,17,21,22,29]:
    src=(bar-1)%4+1; row=[]
    for k in B:
        a=bb[k][(bar-1)*BAR:bar*BAR]; d=bb[k][(src-1)*BAR:src*BAR]
        best=min(rms(a-np.roll(d,s,axis=0)) for s in range(-3,4)); row.append(best-rms(a))
    print(f'{bar:3d} {src:3d}  '+'  '.join(f'{v:8.1f}' for v in row))
