# short-time spectral peak track: strongest peaks in a frequency range every 15 ms (46 ms Hann window, zero-padded)
import sys; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
src=sys.argv[1]; x={'orig':orig,'v2':v2,'v3':v3}[src]().mean(1); o=orig().mean(1); ref=20*np.log10(np.sqrt((o[:N]**2).mean()))
bar=int(sys.argv[2]); b0=float(sys.argv[3]); b1=float(sys.argv[4]); flo=float(sys.argv[5]); fhi=float(sys.argv[6]); W=int(float(sys.argv[7])*SR) if len(sys.argv)>7 else 2048
NF=1<<16; w=np.hanning(W); fr=np.fft.rfftfreq(NF,1/SR); sel=(fr>=flo)&(fr<=fhi); step=int(0.015*SR)
def peaks(x,s):
    X=20*np.log10(np.abs(np.fft.rfft(x[s-W//2:s+W//2]*w,NF))/(w.sum()/2)+1e-9)-ref; Xs=X[sel]; f=fr[sel]
    idx=[i for i in range(1,len(Xs)-1) if Xs[i]>Xs[i-1] and Xs[i]>=Xs[i+1]]; idx.sort(key=lambda i:-Xs[i]); return [(f[i],Xs[i]) for i in idx[:4]]
for s in range(pos(bar,b0),pos(bar,b1),step):
    p=peaks(x,s); d=peaks(o,s-(bar-1)*BAR+((bar-1)%4)*BAR) if src=='orig' else []
    print(f'{1+(s-(bar-1)*BAR)/BEAT:5.2f} {s/SR:7.3f}  '+'  '.join(f'{f:6.1f}Hz {nn(f2m(f)):>3s}{100*(f2m(f)-round(f2m(f))):+4.0f}c {l:5.1f}' for f,l in p if l>p[0][1]-14)+('   | drum bar: '+' '.join(f'{nn(f2m(f))}{l:.0f}' for f,l in d[:2]) if d else ''))
