# grid-constrained convolutive NMF on the magnitude spectrogram of the drum-only bars.
# Each sound has one non-negative time-frequency template; it may only sound at listed events (grid steps), gains tied across pattern repeats.
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, pickle, time
from dlib import *
NFFT=1024; HOP=64; FMAXBIN=268
GROUPS={1:'A1',3:'A1',2:'A2',4:'A2',21:'B1',23:'B1',22:'B2',24:'B2',25:'C1',27:'C1',26:'C2',28:'C2'}
LIMITS={'low':(0,1500),'lowglide':(0,1500),'swoop':(0,1500),'kick':(0,1200),'tone240':(150,1500),'adrum':(120,4000),'cdrum':(150,4000),'tomd':(180,4000),
 'conga':(180,9000),'ringa':(250,9000),'ringb':(250,9000),'slap':(250,11500),'clave':(350,11500),'hat':(1200,11500),'hat2':(4000,11500),'shaker':(900,11500)}
LEN={'hat':0.08,'slap':0.10,'clave':0.10,'conga':0.28,'tomd':0.30,'ringa':0.30,'ringb':0.30,'low':0.62,'lowglide':0.72,'swoop':0.50,'kick':0.32,'hat2':0.18,'shaker':0.18,'cdrum':0.24,'adrum':0.32,'tone240':0.47}
CHOKE=('low','lowglide','swoop')
def spec(y):
    yp=np.concatenate([np.zeros(NFFT//2),y,np.zeros(NFFT)])
    nfr=1+(len(yp)-NFFT)//HOP; idx=np.arange(NFFT)[None,:]+HOP*np.arange(nfr)[:,None]
    return np.abs(np.fft.rfft(yp[idx]*np.hanning(NFFT),axis=1)).T[:FMAXBIN]     # frame j is centred on sample j*HOP
def run(src,dst,iters=200,lam=0.02):
    st=pickle.load(open(src,'rb')); S=st['S']; ev0=st['ev']
    x=load(); m=x.mean(1); n=len(m)
    V=spec(m)+1e-6; F,N=V.shape; fr=np.fft.rfftfreq(NFFT,1/SR)[:FMAXBIN]
    fmask=np.zeros(N); fmask[:4*BAR//HOP]=1; fmask[20*BAR//HOP:28*BAR//HOP]=1
    names=[k for k in S if k in LIMITS]
    # events: (name, frame, key, cutframes)
    ev=[]
    for e in ev0:
        name=e[0] if e[0] in LIMITS else ('hat' if e[0].startswith('hat_') else None)
        if name is None: continue
        b,s,off=barstep(e[1]-S[e[0]]['off'])
        if b not in GROUPS: continue
        ev.append(dict(name=name,tau=e[1],fr=int(round(e[1]/HOP)),key=(name,GROUPS[b],s),g0=e[2],bar=b,step=s))
    # one candidate per (name,bar,step): merge duplicates (hat layers) keeping the largest
    uniq={}
    for e in ev:
        k=(e['name'],e['bar'],e['step'])
        if k not in uniq or e['g0']>uniq[k]['g0']: uniq[k]=e
    ev=sorted(uniq.values(),key=lambda e:e['tau'])
    # choke: low-family hit is cut at the next low-family candidate that is active; decided from g0 of waveform stage (strong hits only)
    fam=[e for e in ev if e['name'] in CHOKE and e['g0']>0.35]
    for e in ev:
        e['L']=int(LEN[e['name']]*SR/HOP)
        if e['name'] in CHOKE:
            nxt=[f['fr'] for f in fam if f['fr']>e['fr']+4]
            if nxt: e['L']=min(e['L'],nxt[0]-e['fr']+2)
    keys=sorted({e['key'] for e in ev}); ki={k:i for i,k in enumerate(keys)}
    a=np.full(len(keys),1e-3)
    gmax={k:max([e['g0'] for e in ev if e['name']==k]+[1e-9]) for k in names}
    for e in ev: a[ki[e['key']]]=max(a[ki[e['key']]],e['g0']/gmax[e['name']])
    # templates: init from the mix at the strongest event of each sound, inside the allowed band and length
    W={}
    for k in names:
        L=int(LEN[k]*SR/HOP); E=[e for e in ev if e['name']==k]; best=max(E,key=lambda e:e['g0'])
        w=V[:,best['fr']:best['fr']+L].copy()
        if w.shape[1]<L: w=np.pad(w,((0,0),(0,L-w.shape[1])))
        lo,hi=LIMITS[k]; band=(fr>=lo*0.9)&(fr<=hi*1.1); w[~band]=0; w[band]+=1e-4*w.max()
        W[k]=w
    PREF=NFFT//HOP//2   # template frame 0 sits PREF frames before the event frame so the window's pre-echo belongs to the hit
    def recon():
        R=np.full((F,N),1e-6)
        for e in ev:
            g=a[ki[e['key']]]
            if g<=0: continue
            s0=e['fr']-PREF; L=min(e['L']+PREF,W[e['name']].shape[1]); lo=max(s0,0); hi=min(s0+L,N)
            if hi>lo: R[:,lo:hi]+=g*W[e['name']][:,lo-s0:hi-s0]
        return R
    t0=time.time()
    for it in range(iters):
        R=recon(); Q=(V/R)*fmask[None,:]
        num=np.zeros(len(keys)); den=np.zeros(len(keys))
        for e in ev:
            s0=e['fr']-PREF; w=W[e['name']]; L=min(e['L']+PREF,w.shape[1]); lo=max(s0,0); hi=min(s0+L,N)
            if hi<=lo: continue
            i=ki[e['key']]; num[i]+=(w[:,lo-s0:hi-s0]*Q[:,lo:hi]).sum(); den[i]+=(w[:,lo-s0:hi-s0]*fmask[None,lo:hi]).sum()
        a*=num/(den+lam*np.mean(den[den>0]))
        R=recon(); Q=(V/R)*fmask[None,:]
        numW={k:np.zeros_like(W[k]) for k in names}; denW={k:np.zeros_like(W[k]) for k in names}
        for e in ev:
            g=a[ki[e['key']]]
            if g<=1e-9: continue
            s0=e['fr']-PREF; w=W[e['name']]; L=min(e['L']+PREF,w.shape[1]); lo=max(s0,0); hi=min(s0+L,N)
            if hi<=lo: continue
            numW[e['name']][:,lo-s0:hi-s0]+=g*Q[:,lo:hi]; denW[e['name']][:,lo-s0:hi-s0]+=g*fmask[None,lo:hi]
        for k in names:
            W[k]*=numW[k]/(denW[k]+1e-9)
            mx=max([a[ki[e['key']]] for e in ev if e['name']==k]+[1e-12])
            W[k]*=mx
            for kk in keys:
                if kk[0]==k: a[ki[kk]]/=mx
        if it%20==0 or it==iters-1:
            R=recon(); d=((V*np.log(V/R)-V+R)*fmask[None,:]).sum(); print(it,round(float(d),1),round(time.time()-t0),flush=True)
    for e in ev: e['g']=float(a[ki[e['key']]])
    pickle.dump(dict(W=W,ev=ev,keys=keys,a=a,names=names,PREF=PREF,NFFT=NFFT,HOP=HOP),open(dst,'wb'))
    # report
    R=recon(); print('fit: mean |20log10(V/R)| over drum-only frames where V is within 40 dB of max: %.2f dB'%(np.abs(20*np.log10(V/R))[:,fmask>0][V[:,fmask>0]>V.max()*0.01].mean()))
    for k in names:
        line=[]
        for grp in ('A1','A2','B1','B2','C1','C2'):
            rows={kk[2]:20*np.log10(a[ki[kk]]+1e-9) for kk in keys if kk[0]==k and kk[1]==grp}
            line.append(grp+' '+' '.join(f'{s}:{v:.0f}' for s,v in sorted(rows.items()) if v>-26))
        print(k,'|',' | '.join(line))
if __name__=='__main__': run(sys.argv[1],sys.argv[2],int(sys.argv[3]))
