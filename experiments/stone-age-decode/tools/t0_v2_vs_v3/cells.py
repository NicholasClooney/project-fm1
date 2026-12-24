# cell-by-cell comparison of narrow-band levels (per semitone, per 16th) between the original and a version, bars 13-20
import sys; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
o=orig().mean(1); ref=20*np.log10(np.sqrt((o[:N]**2).mean())); hop=int(0.005*SR); lo,hi=70,92
def roll(x): return {m:db(het(x,hz(m)*2**(2/1200),bw=9))[::hop]-ref for m in range(lo,hi)}
EO=roll(o)
def cell(E,m,bar,k): a=int(pos(bar,1+k/4+0.02)/hop); b=int(pos(bar,1+(k+1)/4+0.02)/hop); return E[m][a:b].max()
for src in sys.argv[1:]:
    x={'v2':v2,'v3':v3}[src]().mean(1); EV=roll(x)
    print(f'##### {src}: MISSING = original loud, version >=8 dB quieter; EXTRA = version loud, original >=8 dB quieter (levels dB re track RMS)')
    for bar in range(13,21):
        miss=[];extra=[]
        for k in range(16):
            for m in range(lo,hi):
                a=cell(EO,m,bar,k); b=cell(EV,m,bar,k); d=cell(EO,m,(bar-1)%4+1,k)
                if a>-11 and a-d>=8 and a-b>=8: miss.append(f'{1+k/4:.2f} {nn(m)} o{a:.0f}/v{b:.0f}')
                if b>-11 and b-a>=8: extra.append(f'{1+k/4:.2f} {nn(m)} v{b:.0f}/o{a:.0f}')
        print(f'bar {bar}\n   MISSING: '+'; '.join(miss)+'\n   EXTRA:   '+'; '.join(extra))
