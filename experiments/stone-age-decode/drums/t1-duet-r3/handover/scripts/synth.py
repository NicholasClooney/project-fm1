# additive-plus-noise drum voice: analysis of a clean single hit into parameters, and synthesis from the parameters alone
import numpy as np, scipy.signal as ss
SR=44100
TK=np.array([0,1,2,3,4,5,6,8,10,13,16,20,25,32,40,50,64,80,100,125,160,200,250,320,400,500,640,800])/1000.0   # envelope knot times, s
def _lp(z,bw):
    sos=ss.butter(3,bw,'lp',fs=SR,output='sos'); return ss.sosfiltfilt(sos,z)
def synth_mode(md,n,pitch=None):
    t=np.arange(n)/SR; k=md['t']
    f=np.interp(t,k,md['f']); 
    if pitch is not None: f=f*pitch(t)
    a=10**(np.interp(t,k,md['a_db'],right=-200)/20)
    last=k[-1]; tail=t>last
    a[tail]=10**((md['a_db'][-1]-md['decay_db_s']*(t[tail]-last))/20)
    ph=md['ph']+2*np.pi*np.cumsum(f)/SR-2*np.pi*f[0]/SR
    # a partial cannot start at full level in zero time: quarter-period rise (0.5 to 4 ms), or it clicks
    nr=int(np.clip(0.25/max(f[0],1.0),0.0005,0.004)*SR)
    if 1<nr<n: a[:nr]*=0.5-0.5*np.cos(np.pi*np.arange(nr)/nr)
    return a*np.cos(ph)
def find_peaks_spec(w,pre,fmin,fmax,nmax,min_rel_db,t0=0.005):
    seg=w[pre+int(t0*SR):]; N=1<<(int(np.ceil(np.log2(len(seg))))+2)
    S=np.abs(np.fft.rfft(seg*np.hanning(len(seg)),N)); fr=np.fft.rfftfreq(N,1/SR); S[(fr<fmin)|(fr>fmax)]=0
    pk,_=ss.find_peaks(S,height=S.max()*10**(min_rel_db/20)); pk=pk[np.argsort(-S[pk])]; out=[]
    for k in pk:
        f=fr[k]
        if all(abs(f-g)>max(28,0.045*g) for g,_ in out):
            # parabolic refinement
            a_,b_,c_=np.log(S[k-1]+1e-12),np.log(S[k]+1e-12),np.log(S[k+1]+1e-12); d=0.5*(a_-c_)/(a_-2*b_+c_+1e-12); out.append((f+d*(fr[1]-fr[0]),S[k]))
        if len(out)>=nmax: break
    return out
def analyse_modes(w,nmodes=8,fmin=30,fmax=6000,min_rel_db=-34,pre=96,verbose=False):
    """ringing partials of one hit. Each partial: frequency and level against time on fixed knots, measured by heterodyning the hit
    at the partial's frequency. The attack is taken as instantaneous: the level before the filter has settled is extrapolated back from the decay."""
    n=len(w); t=np.arange(n)/SR; peaks=find_peaks_spec(w,pre,fmin,fmax,nmodes,min_rel_db); modes=[]; res=w.copy()
    fl=sorted(f for f,_ in peaks)
    for f0,_ in peaks:
        others=[abs(f0-g) for g in fl if g!=f0]; sp=min(others) if others else 1e9
        bw=float(np.clip(min(sp/2.2,f0/4),12,300))
        z=_lp(w*np.exp(-2j*np.pi*f0*t),bw); amp=2*np.abs(z); ph=np.unwrap(np.angle(z))
        dph=np.gradient(ph)*SR/(2*np.pi); k_=int(SR*0.004)|1; fi=f0+ss.medfilt(dph,k_)
        kt=TK[TK<(n-pre)/SR-0.002]; idx=(pre+kt*SR).astype(int)
        a_db=20*np.log10(np.maximum(amp[idx],1e-7)); fk=fi[idx].copy()
        # settle time of the filter, then extrapolate the decay back to the strike
        ts=0.55/bw; i1=np.searchsorted(kt,ts); i2=min(len(kt)-1,max(i1+2,np.searchsorted(kt,2.2*ts)))
        if i1<len(kt)-2 and i2>i1:
            slope=(a_db[i2]-a_db[i1])/(kt[i2]-kt[i1]); slope=min(slope,0.0)
            a_db[:i1]=a_db[i1]+slope*(kt[:i1]-kt[i1]); fk[:i1]=fk[i1]
        pk=a_db.max(); weak=a_db<pk-50; good=np.nonzero(~weak)[0]
        if len(good)<3: continue
        fk=np.interp(np.arange(len(kt)),good,fk[good])
        # how fast it dies away after the measured stretch: straight-line fit of level over the settled part
        j0=max(i1,np.searchsorted(kt,0.02)); 
        dec=-np.polyfit(kt[j0:],a_db[j0:],1)[0] if len(kt)-j0>=3 else 100.0
        md=dict(t=[float(v) for v in kt],f=[float(v) for v in fk],a_db=[float(v) for v in a_db],ph=0.0,decay_db_s=float(np.clip(dec,60+0.15*f0,2000)),bw=bw)
        c=np.zeros(n); c[pre:]=synth_mode(md,n-pre); md0=dict(md); md0['ph']=np.pi/2; s_=np.zeros(n); s_[pre:]=synth_mode(md0,n-pre)
        # phase and overall level by projection on the hit after the first 3 ms (the click is left to the noise part)
        wgt=np.ones(n); wgt[:pre+int(0.003*SR)]=0.3
        A=np.stack([c*wgt,s_*wgt],1); co=np.linalg.lstsq(A,res*wgt,rcond=None)[0]
        g=float(np.hypot(co[0],co[1])); md['ph']=float(np.arctan2(co[1],co[0]))
        g=float(np.clip(g,0.5,2.0)); md['a_db']=[float(v+20*np.log10(g)) for v in md['a_db']]
        y=np.zeros(n); y[pre:]=synth_mode(md,n-pre); before=(res**2).sum(); after=((res-y)**2).sum()
        if verbose: print(f'  partial {f0:7.1f} Hz bw {bw:5.1f} peak {max(md["a_db"]):6.1f} dB explains {10*np.log10(before/max(after,1e-12)):.2f} dB')
        if after<before*0.998: modes.append(md); res=res-y
    return modes,res
NB_EDGES=np.array([60,120,200,300,420,560,720,900,1120,1400,1750,2200,2750,3450,4300,5400,6800,8500,11000])
NK=np.array([0,1,2,3,4,5,6,8,10,13,16,20,25,32,40,50,64,80,100,125,160,200,250,320,400])/1000.0
RES=[(512,64),(256,32)]      # (window, hop): bands that end at or below 1400 Hz use the longer window
def _res(hi): return RES[0] if hi<=1400 else RES[1]
def _stft(y,nf,hp):
    f,tt,Z=ss.stft(y,SR,nperseg=nf,noverlap=nf-hp,window='hann',boundary=None,padded=False); return f,Z
def analyse_noise(res,pre=96):
    "band envelopes of what the partials leave (click, rattle, hiss)"
    bands=[]; cache={}
    for lo,hi in zip(NB_EDGES[:-1],NB_EDGES[1:]):
        nf,hp=_res(hi)
        if nf not in cache:
            pad=np.concatenate([np.zeros(nf),res,np.zeros(nf)]); f,Z=_stft(pad,nf,hp); cache[nf]=(f,np.abs(Z)**2/ (nf*nf/16.0))
        f,P=cache[nf]; tc=(np.arange(P.shape[1])*hp+nf/2-nf)/SR-pre/SR
        k=(f>=lo)&(f<hi)
        if k.sum()==0: continue
        e=P[k].mean(0); kt=NK[NK<tc[-1]]
        lv=10*np.log10(np.maximum(np.interp(kt,tc,e),1e-16))
        bands.append(dict(lo=float(lo),hi=float(hi),t=[float(v) for v in kt],db=[float(v) for v in lv]))
    return bands
def _noise_raw(bands,n,seed=1):
    y=np.zeros(n)
    for gi,(nf,hp) in enumerate(RES):
        bs=[b for b in bands if _res(b['hi'])==(nf,hp)]
        if not bs: continue
        rng=np.random.default_rng(seed*7+gi); L=n+4*nf; wn=rng.standard_normal(L); f,Z=_stft(wn,nf,hp)
        Z=Z/np.sqrt((np.abs(Z)**2).mean())*(nf/4.0)       # so that |Z|^2/(nf^2/16) has unit mean, matching the analysis scale
        tc=(np.arange(Z.shape[1])*hp+nf/2-nf)/SR; G=np.zeros(Z.shape)
        for b in bs:
            k=(f>=b['lo'])&(f<b['hi']); g=10**(np.interp(tc,b['t'],b['db'],left=-160,right=-160)/20); G[k]=g[None,:]
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore'); _,yy=ss.istft(Z*G,SR,nperseg=nf,noverlap=nf-hp,window='hann',boundary=None)
        y+=yy[nf:nf+n]
    return y
def _band_energy(y):
    env=band_env(y,0); return {k:float(np.trapezoid(p,kt)) for k,(kt,p) in env.items()}
def synth_noise(bands,n,seed=1):
    "band levels were calibrated on the noise sequence of seed 3: any other seed is brought to the same energy per band"
    if seed==3 or not bands: return _noise_raw(bands,n,seed)
    tgt=_band_energy(_noise_raw(bands,n,3)); cur=[dict(b,db=list(b['db'])) for b in bands]
    for _ in range(2):
        have=_band_energy(_noise_raw(cur,n,seed))
        for b in cur:
            k=(b['lo'],b['hi'])
            if k in tgt and tgt[k]>0 and have.get(k,0)>0:
                c=float(np.clip(10*np.log10(tgt[k]/have[k]),-6,6)); b['db']=[q+c for q in b['db']]
    return _noise_raw(cur,n,seed)
def band_env(sig,pre=96):
    "power per noise band on the knot times: dict (lo,hi) -> (knots, power)"
    out={}; cache={}
    for lo,hi in zip(NB_EDGES[:-1],NB_EDGES[1:]):
        nf,hp=_res(hi)
        if nf not in cache:
            pad=np.concatenate([np.zeros(nf),sig,np.zeros(nf)]); f,Z=_stft(pad,nf,hp); cache[nf]=(f,np.abs(Z)**2/(nf*nf/16.0))
        f,P=cache[nf]; tc=(np.arange(P.shape[1])*hp+nf/2-nf)/SR-pre/SR; k=(f>=lo)&(f<hi)
        if k.sum()==0: continue
        kt=NK[NK<tc[-1]]; out[(float(lo),float(hi))]=(kt,np.interp(kt,tc,P[k].mean(0)))
    return out
def analyse(w,pre=96,nmodes=8,fmin=30,fmax=6000,min_rel_db=-34,verbose=False,band=(0,1e9)):
    """partials first; the noise part is whatever power the hit has in each band beyond the partials' own power there"""
    modes,res=analyse_modes(w,nmodes=nmodes,fmin=fmin,fmax=fmax,min_rel_db=min_rel_db,pre=pre,verbose=verbose) if nmodes>0 else ([],w)
    ref=band_env(w,pre); ym=np.zeros(len(w))
    for md in modes: ym[pre:]+=synth_mode(md,len(w)-pre)
    pm=band_env(ym,pre); bands=[]
    tot=sum(p.sum() for kt,p in ref.values())
    for (lo,hi),(kt,p) in ref.items():
        if hi<=band[0] or lo>=band[1] or p.sum()<1e-4*tot: continue
        q=np.maximum(p-pm[(lo,hi)][1],0.003*p); bands.append(dict(lo=lo,hi=hi,t=[float(v) for v in kt],db=[float(v) for v in 10*np.log10(np.maximum(q,1e-16))]))
    v=dict(modes=modes,noise=bands,length=len(w)-pre)
    # level check per band: the synthesized hit must carry the same energy as the hit it was measured from
    for _ in range(4):
        yn=np.zeros(len(w)); yn[pre:]=synth_noise(v['noise'],len(w)-pre,seed=3); pn=band_env(yn,pre)
        for b in v['noise']:
            key=(b['lo'],b['hi']); kt_=ref[key][0]; I=lambda p_: float(np.trapezoid(p_,kt_))
            need=max(I(ref[key][1])-I(pm[key][1]),0.003*I(ref[key][1])); have=I(pn[key][1])+1e-20
            c=float(np.clip(10*np.log10(need/have),-8,8)); b['db']=[q+c for q in b['db']]
    return v
def synth(v,n=None,seed=1,noise=True,pitch=None):
    n=v['length'] if n is None else n; y=np.zeros(n)
    for md in v['modes']: y+=synth_mode(md,n,pitch)
    if noise and v['noise']: y+=synth_noise(v['noise'],n,seed)
    return y
def melspec_db(y,n_fft=1024,hop=128,nb=48):
    f,t,Z=ss.stft(np.concatenate([np.zeros(n_fft//2),y,np.zeros(n_fft)]),SR,nperseg=n_fft,noverlap=n_fft-hop,boundary=None,padded=False)
    P=np.abs(Z)**2; edges=np.geomspace(50,11000,nb+2); M=np.zeros((nb,P.shape[1]))
    for i in range(nb):
        lo,c,hi=edges[i],edges[i+1],edges[i+2]; wgt=np.clip(np.minimum((f-lo)/(c-lo),(hi-f)/(hi-c)),0,None)
        if wgt.sum()==0: wgt[np.argmin(abs(f-c))]=1
        M[i]=wgt@P
    return 10*np.log10(M+1e-12)
def distance(a,b,floor_rel=-50):
    "mean absolute log-mel difference in dB over cells where either is within 50 dB of the louder one's peak"
    A=melspec_db(a); B=melspec_db(b); pk=max(A.max(),B.max()); k=(A>pk+floor_rel)|(B>pk+floor_rel)
    return float(np.abs(np.maximum(A,pk+floor_rel)-np.maximum(B,pk+floor_rel))[k].mean())

def synth_stereo(v,n=None,seed=1):
    "like synth, but each partial and each noise band may carry pan=(left,right) gains; returns (n,2)"
    n=v['length'] if n is None else n; Y=np.zeros((n,2))
    vp=v.get('pan',(1.0,1.0))
    for md in v['modes']:
        y=synth_mode(md,n); p=md.get('pan',vp); Y[:,0]+=p[0]*y; Y[:,1]+=p[1]*y
    if v['noise']:
        for c in (0,1):
            bands=[dict(b,db=[q+20*np.log10(max(b.get('pan',vp)[c],1e-3)) for q in b['db']]) for b in v['noise']]
            Y[:,c]+=synth_noise(bands,n,seed)
    return Y
