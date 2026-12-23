# pan flute: set the two-voice beating and attack, then match each pitch's overtone peaks to the original (drum layer subtracted)
# usage: leadfix.py <mid> <drums.wav> <in.json> <out.json>
import sys, json, copy, numpy as np, soundfile as sf
sys.path.insert(0,'/home/user/sa/scripts'); import sl
from sl import SR,BAR,NB
mid,drums_path,inj,outj=sys.argv[1:5]
notes=sl.read_notes(mid); J=json.load(open(inj)); P=copy.deepcopy(sl.DEF); P.update(J['P']); gains=J['gains']
P.update(lead_beat=1.0,lead_v2=0.73,lead_vib=0.0,lead_trem=0.0,lead_att=0.012,lead_peak=6.0,lead_ptau=0.04,lead_delay=-660)
P['lead_h']=(list(P['lead_h'])+[-40]*10)[:10]
o,_=sf.read('/home/user/sa/audio/sabgm_t1.wav'); o=o.mean(1); d,_=sf.read(drums_path); d=d.mean(1); N=NB*BAR+SR
n=4096; w=np.hanning(n); f=np.fft.rfftfreq(2*n,1/SR)
lead=[(i,nt) for i,nt in enumerate(notes) if nt['ch']==2]
def spec(x,nt):
    a=nt['s']+int(0.05*SR); b=nt['s']+int((nt['d']-0.03)*SR); cs=list(range(a+n//2,b-n//2,n//4)) or [nt['s']+int(nt['d']*SR/2)]
    return np.mean([np.abs(np.fft.rfft(x[c-n//2:c+n//2]*w,2*n))**2 for c in cs],0)
def peaks(S,f0): return np.array([S[(f>h*f0*0.985)&(f<h*f0*1.015)].max() if h*f0<10500 else np.nan for h in range(1,11)])
TO={}; DR={}
for i,nt in lead:
    So,Sd=spec(o,nt),spec(d,nt); f0=sl.hz(nt['n']); TO.setdefault(nt['n'],[]).append(peaks(np.maximum(So-Sd,0),f0)); DR.setdefault(nt['n'],[]).append(peaks(Sd,f0))
for it in range(4):
    st=sl.mix_notes(notes,P,gains,N=N,only={2}); x=st[2].mean(1); tab=P.setdefault('lead_tab',{}); rep=[]
    for nn in TO:
        mine=np.nanmean([peaks(spec(x,nt),sl.hz(nn)) for i,nt in lead if nt['n']==nn],0); tg=np.nanmean(TO[nn],0); dr=np.nanmean(DR[nn],0)
        cur=tab.get(str(nn),[0.0]*10); new=[]
        for h in range(10):
            if np.isnan(tg[h]) or mine[h]<=0: new.append(cur[h]); continue
            t=tg[h] if tg[h]>0.5*dr[h] else min(tg[h],0.1*dr[h])       # buried under the drums: keep it well below them
            c=10*np.log10(max(t,1e-12)/mine[h]); new.append(float(np.clip(cur[h]+0.9*np.clip(c,-15,15),-40,30)))
        tab[str(nn)]=new
        if it==3: rep.append(f"  note {nn}: orig rel h1 "+" ".join(f"{10*np.log10(max(v,1e-12)/tg[0]):4.0f}" for v in tg[:8])+" | mine "+" ".join(f"{10*np.log10(v/mine[0]):4.0f}" for v in mine[:8]))
print("\n".join(rep)); json.dump(dict(P=P,gains=gains),open(outj,'w'))
