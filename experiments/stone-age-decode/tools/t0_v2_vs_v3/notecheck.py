# every mallet note of v2 and v3 in bars 13-20 against the original: level of the note's own pitch in the part alone
# vs the original at the same time; where the original lacks it, the strongest original pitch nearby that the drum-only bar lacks
import sys, json; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
o=orig().mean(1); ref=20*np.log10(np.sqrt((o[:N]**2).mean())); hop=int(0.005*SR); lo,hi=56,100
def roll(x): return {m:db(het(x,hz(m)*2**(2/1200),bw=9))[::hop]-ref for m in range(lo,hi)}
EO=roll(o)
def pk(E,m,s,w=(0.0,0.14)): return E[m][int((s+w[0]*SR)/hop):int((s+w[1]*SR)/hop)+1].max()
def check(name,stem,notes,thr):
    ES=roll(stem); rows=[]
    for n in sorted(notes,key=lambda n:(n['bar'],n['beat'])):
        if not 13<=n['bar']<=20: continue
        m=n['midi']; 
        if not lo+3<=m<hi-3: continue
        s=pos(n['bar'],n['beat']); v=pk(ES,m,s)
        if v<thr: continue
        a=pk(EO,m,s); sd=s-(n['bar']-1)*BAR+((n['bar']-1)%4)*BAR; d=pk(EO,m,sd)
        # strongest original pitch within +-3 semitones not explained by the drum-only bar
        alt=max(((pk(EO,q,s)-max(0,pk(EO,q,sd)-pk(EO,q,s)+8)*100,pk(EO,q,s),q) for q in range(m-3,m+4)),key=lambda t:t[0])
        rows.append(dict(bar=n['bar'],beat=round(n['beat'],2),t=round(s/SR,3),midi=m,note=nn(m),ver=round(v,1),orig=round(a,1),drum=round(d,1),alt=nn(alt[2]),alt_lvl=round(alt[1],1)))
    print(f'#### {name}: {len(rows)} notes at {thr} dB or louder in the part alone')
    print('bar beat  time_s  note  part  orig  drumbar  verdict')
    for r in rows:
        short=r['ver']-r['orig']
        verdict='ok' if short<6 else ('WEAK in original' if short<10 else 'ABSENT in original')
        if short>=6 and r['alt']!=r['note'] and r['alt_lvl']>r['orig']+6: verdict+=f" -> original has {r['alt']} at {r['alt_lvl']}"
        if r['orig']-r['drum']<6 and short<6: verdict='ok (drum-only bar has it too)'
        print(f"{r['bar']:3d} {r['beat']:5.2f} {r['t']:7.3f} {r['note']:4s} {r['ver']:6.1f} {r['orig']:6.1f} {r['drum']:6.1f}   {verdict}")
    return rows
n2=json.load(open(S/'m91w/scratch/work/out/t0/notes_B.json')); st2=(v2('mallet')+v2('bell')).mean(1)
sys.path.insert(0,str(S/'m91w/tools')); import t0_v3_notes as N3
st3=v3('mallet').mean(1)
r2=check('v2 mallet+bell',st2,n2,float(sys.argv[1]) if len(sys.argv)>1 else -10); r3=check('v3 mallet',st3,N3.mallet_notes(),-40)
json.dump(dict(v2=r2,v3=r3),open(str(S/'m911')+'/notecheck.json','w'),indent=1)
