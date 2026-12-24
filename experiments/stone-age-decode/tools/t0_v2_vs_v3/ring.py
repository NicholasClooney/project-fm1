# how long each melody note rings: level of its fundamental per 16th after the strike, re its own peak (max inside each 16th, so the pulse does not hide it)
import sys, json; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
sys.path.insert(0,str(S/'m91w/tools')); import t0_v3_notes as N3
o=orig().mean(1); ref=20*np.log10(np.sqrt((o[:N]**2).mean()))
X={'orig':o,'v2':(v2('mallet')+v2('bell')).mean(1),'v3':v3('mallet').mean(1)}
E={k:{} for k in X}
def lev(k,m):
    if m not in E[k]: E[k][m]=db(het(X[k],hz(m)*2**(2/1200),11))-ref
    return E[k][m]
notes=[n for n in N3.mallet_notes() if 13<=n['bar']<=20]; rows=[]
print('level per 16th after the strike, dB re the note\'s own peak; "x" = the same pitch is struck again or drum bar is as loud')
for i,n in enumerate(notes):
    m=n['midi']; s=pos(n['bar'],n['beat']); nxt=next((pos(q['bar'],q['beat']) for q in notes[i+1:] if q['midi']==m),10**9)
    line=f"{n['bar']:3d} {n['beat']:4.2f} {nn(m):4s}"; r=dict(bar=n['bar'],beat=n['beat'],note=nn(m))
    for k in X:
        e=lev(k,m); pk=e[s:s+int(0.25*BEAT)].max(); v=[]
        for j in range(1,9):
            a=s+int(j*BEAT/4); 
            if a>=nxt-int(0.05*SR): break
            v.append(e[a:a+int(BEAT/4)].max()-pk)
        # ring time: first 16th where the level is 15 dB under the peak
        t15=next((j for j,x in enumerate(v,1) if x<-15),None); r[k]=[round(x,1) for x in v]; r[k+'_t15']=t15
        line+=f" | {k} "+' '.join(f'{x:4.0f}' for x in v)+f" ({'>'+str(len(v)) if t15 is None else t15}/16)"
    rows.append(r); print(line)
json.dump(rows,open(str(S/'m911')+'/ring.json','w'),indent=1)
