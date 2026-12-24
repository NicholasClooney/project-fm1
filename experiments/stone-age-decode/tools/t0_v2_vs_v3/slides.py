# pitch at the start of each mallet melody note: does it slide up into the note? (peak frequency in a band from 4 semitones below to 1 above)
import sys, json; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
sys.path.insert(0,str(S/'m91w/tools')); import t0_v3_notes as N3
o=orig().mean(1); ref=20*np.log10(np.sqrt((o[:N]**2).mean()))
W=2048; NF=1<<16; w=np.hanning(W); fr=np.fft.rfftfreq(NF,1/SR)
def track(x,s,m,lo=4.3,hi=1.0):
    sel=(fr>=hz(m-lo))&(fr<=hz(m+hi)); out=[]
    for k in range(-2,22):
        c=s+int(k*0.0125*SR); X=np.abs(np.fft.rfft(x[c-W//2:c+W//2]*w,NF))/(w.sum()/2); i=np.argmax(X[sel]); out.append((k*12.5,fr[sel][i],20*np.log10(X[sel][i]+1e-9)-ref))
    return out
rows=[]
print('bar beat note | cents re the note, every 12.5 ms from the grid position (level dB re track RMS under it)')
for n in N3.mallet_notes():
    if not 13<=n['bar']<=20: continue
    m=n['midi']; s=pos(n['bar'],n['beat']); tr=track(o,s,m)
    c=[1200*np.log2(f/hz(m)) for _,f,_ in tr]; l=[v for *_,v in tr]
    pk=int(np.argmax(l[:10])); 
    # settle: first time after the peak-level frame from which pitch stays within 25 cents for 4 frames
    st=next((i for i in range(pk,len(c)-4) if all(abs(c[j]-4)<25 for j in range(i,i+4))),None)
    rows.append(dict(bar=n['bar'],beat=n['beat'],note=nn(m),start_cents=round(c[pk]),start_lvl=round(l[pk],1),strike_ms=tr[pk][0],settle_ms=None if st is None else tr[st][0]))
    print(f"{n['bar']:3d} {n['beat']:4.2f} {nn(m):4s}| "+' '.join(f'{v:+5.0f}' for v in c)); print(' '*14+' '.join(f'{v:5.0f}' for v in l))
print()
for r in rows: print(r)
json.dump(rows,open(str(S/'m911')+'/scoops.json','w'),indent=1)
