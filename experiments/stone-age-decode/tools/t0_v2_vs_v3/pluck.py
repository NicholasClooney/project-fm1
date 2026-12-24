# plucked string, bars 13-20: per eighth, the strongest low pitches (E3..B4) in the original that the drum-only bar lacks,
# against v3's pluck note and v2's low "mallet" notes there
import sys, json; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
sys.path.insert(0,str(S/'m91w/tools')); import t0_v3_notes as N3
o=orig().mean(1); ref=20*np.log10(np.sqrt((o[:N]**2).mean())); hop=int(0.005*SR); lo,hi=50,72
X={'orig':o,'v2':(v2('mallet')+v2('bell')).mean(1),'v3':v3('pluck').mean(1)}
E={k:{m:db(het(x,hz(m),bw=4.5))[::hop]-ref for m in range(lo,hi)} for k,x in X.items()}
def cell(e,s): return e[int((s+0.03*SR)/hop):int((s+0.03*SR+BEAT/2)/hop)].max()
n2=json.load(open(S/'m91w/scratch/work/out/t0/notes_B.json')); p3={(n['bar'],n['beat']):n['midi'] for n in N3.pluck_notes()}
agree=0; tot=0; rows=[]
print('bar beat | v3 note: level in v3 / in original (over drum bar) | strongest in original, E3..B4 (level, over drum bar) | v2 low notes starting in this eighth')
for bar in range(13,21):
    for k in range(8):
        beat=1+k/2; s=pos(bar,beat); sd=s-(bar-1)*BAR+((bar-1)%4)*BAR
        c=[(cell(E['orig'][m],s),cell(E['orig'][m],s)-cell(E['orig'][m],sd),m) for m in range(lo+2,hi)]
        # an onset in this eighth: must be louder than in the eighth before by 4 dB
        c=[(a,d,m) for a,d,m in c if d>=7 and a-cell(E['orig'][m],s-int(BEAT/2))>=3]; c.sort(reverse=True); c=c[:3]
        m3=p3[(bar,beat)]; a3=cell(E['orig'][m3],s) if lo<=m3<hi else float('nan'); d3=a3-cell(E['orig'][m3],sd) if lo<=m3<hi else float('nan'); l3=cell(E['v3'][m3],s) if lo<=m3<hi else float('nan')
        v2n=sorted([(n['lvl'],n['midi']) for n in n2 if n['bar']==bar and beat-0.12<=n['beat']<beat+0.38 and n['midi']<70 and n['lvl']>=-14],reverse=True)
        top=c[0][2] if c else None; tot+=1; ok=(top==m3) or any(m==m3 for _,_,m in c); agree+=ok
        rows.append(dict(bar=bar,beat=beat,v3=nn(m3),orig_top=[nn(m) for _,_,m in c],ok=bool(ok)))
        print(f"{bar:3d} {beat:4.1f} | {nn(m3):4s} {l3:6.1f} / {a3:6.1f} ({d3:+5.1f}) {'ok ' if ok else '?? '}| "+', '.join(f'{nn(m)} {a:.0f} (+{d:.0f})' for a,d,m in c).ljust(48)+' | '+', '.join(f'{nn(m)} {l:.0f}' for l,m in v2n))
print(f'v3 pluck note among the original\'s top three onsets in {agree} of {tot} eighths'); json.dump(rows,open(str(S/'m911')+'/pluck.json','w'),indent=1)
