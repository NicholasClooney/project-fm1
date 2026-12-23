# analysis-by-synthesis: per-pitch partial corrections for mallet (ch1), pan flute (ch2), strings (ch3)
import sys, json, copy, numpy as np, soundfile as sf, librosa
sys.path.insert(0,'/home/user/sa/scripts'); import sl
from sl import SR,BAR,NB
mid,drums_path,fitj,outj=sys.argv[1:5]; iters=int(sys.argv[5]) if len(sys.argv)>5 else 4
notes=sl.read_notes(mid); J=json.load(open(fitj)); P=copy.deepcopy(sl.DEF); P.update(J['P']); gains=J['gains']
if 'mel_tab' not in J['P']: P['mel_hi_db']=0.0   # the earlier fit raised this for a model that has since changed
o,_=sf.read('/home/user/sa/audio/sabgm_t1.wav'); o=o.mean(1); N=NB*BAR+SR
drums,_=sf.read(drums_path); D=np.zeros((N,2)); D[:min(N,len(drums))]=drums[:N]
def stft(x,n,hop): return np.abs(librosa.stft(x,n_fft=n,hop_length=hop,center=True))**2
CFG={1:(2048,256),2:(4096,512),3:(4096,512)}
SO={c:stft(o,*CFG[c]) for c in (1,2,3)}
def partials(nt):
    f=sl.hz(nt['n'])
    if nt['ch']==1: return [f,3.04*f,float(np.interp(f,[587,659,740,831],[5.82,5.49,5.48,5.42]))*f]
    return [f*h for h in range(1,11)]
def frames(nt,n,hop,T):
    if nt['ch']==1:
        c=(nt['s']+441+int(0.012*SR)+n//2)//hop; return [min(c,T-1)]
    a=int(np.ceil((nt['s']+0.06*SR)/hop)); b=int((nt['s']+(nt['d']-0.03)*SR)/hop)
    if b<a: a=b=int((nt['s']+nt['d']*SR/2)/hop)
    return list(range(a,min(b,T-1)+1))
def measure(S,nt,n,hop):
    fr=frames(nt,n,hop,S.shape[1]); out=[]
    for pf in partials(nt):
        if pf>10500: out.append(np.nan); continue
        bw=max(pf*0.02,1.5*SR/n); k0=int(np.floor((pf-bw)*n/SR)); k1=int(np.ceil((pf+bw)*n/SR))
        out.append(S[k0:k1+1][:,fr].sum(0).mean())
    return np.array(out)
for it in range(iters):
    st=sl.mix_notes(notes,P,gains,N=N); send=st[1]*0.12+st[2]*0.12+st[3]*0.10+st[8]*0.08; rv=sl.reverb(send)
    mix=(D+st[0]+st[1]+st[2]+st[3]+st[8]+rv).mean(1)[:len(o)]
    tabs={1:'mel_tab',2:'lead_tab',3:'str_tab'}; rep=[]
    for c in (1,2,3):
        self_=st[c].mean(1)[:len(o)]; n,hop=CFG[c]; Ss=stft(self_,n,hop); Sx=stft(mix-self_,n,hop); corr={}
        for nt in notes:
            if nt['ch']!=c: continue
            mo,ms,mx=measure(SO[c],nt,n,hop),measure(Ss,nt,n,hop),measure(Sx,nt,n,hop)
            cr=10*np.log10(np.maximum(mo-mx,0.05*mo)/(ms+1e-20)); ok=(mx<0.6*mo)&(ms>0)
            corr.setdefault(nt['n'],[]).append(np.where(ok,cr,np.nan))
        tab=P.setdefault(tabs[c],{})
        for n_,rows in corr.items():
            A=np.array(rows); cur=tab.get(str(n_),[0.0]*A.shape[1]); new=[]
            for j in range(A.shape[1]):
                v=A[:,j][~np.isnan(A[:,j])]
                dlt=float(np.clip(0.8*np.median(v),-10,10)) if len(v) else 0.0
                new.append(float(np.clip(cur[j]+dlt,-30,30)))
            tab[str(n_)]=new; rep.append(f"ch{c} n{n_}: "+" ".join(f"{x:+.0f}" for x in new))
    print(f"iter {it}"); [print("  "+r) for r in rep] if it==iters-1 else None
    sys.stdout.flush()
J2=dict(P=P,gains=gains); json.dump(J2,open(outj,'w'))
