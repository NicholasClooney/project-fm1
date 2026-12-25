# shared helpers for the t1 drum work: grid, fractional-delay template model, joint least squares
import numpy as np, soundfile as sf, scipy.signal as ss, scipy.sparse as sp
SR=44100; BAR=105808; BARF=105812.0; BEAT=BARF/4; SUB=[0,0.30,0.5,0.80]; NBARS=28
WAV='/home/user/work/sa/audio/sabgm_t1.wav'
def load():
    x,sr=sf.read(WAV); assert sr==SR; return x
def pos(bar,step):
    "sample position of 0-based step in 1-based bar on the swing grid"
    return (bar-1)*BARF+(step//4+SUB[step%4])*BEAT
def barstep(p):
    bar=int(p//BARF)+1; best=None
    for b in (bar-1,bar,bar+1):
        for s in range(16):
            d=p-pos(b,s)
            if best is None or abs(d)<abs(best[2]): best=(b,s,d)
    return best
def bp(sig,lo,hi):
    if lo<=20: sos=ss.butter(4,hi,'lp',fs=SR,output='sos')
    elif hi>=11000: sos=ss.butter(4,lo,'hp',fs=SR,output='sos')
    else: sos=ss.butter(4,[lo,hi],'bp',fs=SR,output='sos')
    return ss.sosfiltfilt(sos,sig,axis=0)
NF=16; HT=24
_t=np.arange(-HT,HT+1)
FR=np.array([np.sinc(_t-f/NF)*np.kaiser(2*HT+1,9.0) for f in range(NF)])
def split(tau):
    i=int(np.floor(tau)); f=int(round((tau-i)*NF))
    if f==NF: i+=1; f=0
    return i,f
PRE=96
def cutwin(L,c,fade=220):
    w=np.ones(L); c=int(c)
    if c<L:
        e=min(L,c+fade); w[c:e]=0.5*(1+np.cos(np.pi*np.arange(e-c)/fade)); w[e:]=0
    return w
class Model:
    """x(t) ~ sum_e g_e * D(tau_e) w_k(e) on samples where mask is 1. A template starts PRE samples before its event time.
    events: list of [name, tau, gain, cut]; cut = samples after the event time at which the hit is choked, or None."""
    def __init__(self,n,mask):
        self.n=n; self.mask=mask; self.sounds={}; self.ev=[]
    def _index(self):
        idx=[]
        for name,tau,g,cut in (e[:4] for e in self.ev):
            i,f=split(tau-PRE); idx.append((name,f,i-HT,g,cut))
        return idx
    def render(self,W=None,ev=None,only=None,skip=None):
        W=self.sounds if W is None else W; y=np.zeros(self.n); cache={}
        for name,tau,g,cut in (e[:4] for e in (self.ev if ev is None else ev)):
            if g==0 or (only is not None and name not in only) or (skip is not None and name in skip): continue
            i,f=split(tau-PRE); a=i-HT
            if (name,f) not in cache: cache[(name,f)]=np.convolve(W[name],FR[f])
            seg=cache[(name,f)]
            if cut is not None: seg=seg*cutwin(len(seg),cut+PRE+HT)
            lo=max(a,0); hi=min(a+len(seg),self.n)
            if hi>lo: y[lo:hi]+=g*seg[lo-a:hi-a]
        return y
    def adjoint(self,r):
        acc={}
        for name,tau,g,cut in (e[:4] for e in self.ev):
            if g==0: continue
            L=len(self.sounds[name]); i,f=split(tau-PRE); a=i-HT; Ls=L+2*HT
            lo=max(a,0); hi=min(a+Ls,self.n)
            if hi<=lo: continue
            if (name,f) not in acc: acc[(name,f)]=np.zeros(Ls)
            if cut is None: acc[(name,f)][lo-a:hi-a]+=g*r[lo:hi]
            else:
                seg=np.zeros(Ls); seg[lo-a:hi-a]=r[lo:hi]; acc[(name,f)]+=g*seg*cutwin(Ls,cut+PRE+HT)
        out={k:np.zeros(len(v)) for k,v in self.sounds.items()}
        for (name,f),s in acc.items(): out[name]+=np.correlate(s,FR[f],'valid')
        return out
    def solve(self,x,iters=40,ridge=1e-3,names=None,verbose=False,proj=None):
        "conjugate gradient for the templates in names (default all), gains and times fixed; other sounds are held and subtracted"
        allnames=list(self.sounds); names=allnames if names is None else names; m=self.mask
        fixed=[k for k in allnames if k not in names]
        target=(x-(self.render(only=fixed) if fixed else 0))*m
        P_=(lambda k,v: v) if proj is None else (lambda k,v: proj[k](v) if k in proj else v)
        def A(W): return self.render({k:(P_(k,v) if k in names else v) for k,v in W.items()},only=names)*m
        def At(r):
            o=self.adjoint(r*m); return {k:P_(k,o[k]) for k in names}
        def dot(a,b): return sum((a[k]*b[k]).sum() for k in names)
        W={k:self.sounds[k].copy() for k in allnames}
        r=At(target-A(W))
        for k in names: r[k]-=ridge*W[k]
        p={k:r[k].copy() for k in names}; rs=dot(r,r)
        for it in range(iters):
            P=dict(W); P.update(p); Ap=At(A(P))
            for k in names: Ap[k]+=ridge*p[k]
            a=rs/max(dot(p,Ap),1e-30)
            for k in names: W[k]=W[k]+a*p[k]; r[k]-=a*Ap[k]
            rn=dot(r,r)
            if verbose and it%10==0: print('  cg',it,rn,flush=True)
            if rn<1e-9*rs: break
            for k in names: p[k]=r[k]+rn/rs*p[k]
            rs=rn
        for k in names: W[k]=P_(k,W[k])
        self.sounds=W
    def dictionary(self,ev=None):
        "sparse matrix with one column per event (unit gain), rows = samples (masked)"
        ev=self.ev if ev is None else ev; rows=[];cols=[];vals=[]; cache={}
        for j,(name,tau,g,cut) in enumerate(e[:4] for e in ev):
            i,f=split(tau-PRE); a=i-HT
            if (name,f) not in cache: cache[(name,f)]=np.convolve(self.sounds[name],FR[f]).astype(np.float32)
            seg=cache[(name,f)]
            if cut is not None: seg=(seg*cutwin(len(seg),cut+PRE+HT)).astype(np.float32)
            lo=max(a,0); hi=min(a+len(seg),self.n)
            if hi<=lo: continue
            v=seg[lo-a:hi-a]*self.mask[lo:hi]
            rows.append(np.arange(lo,hi,dtype=np.int32)); cols.append(np.full(hi-lo,j,dtype=np.int32)); vals.append(v.astype(np.float32))
        return sp.csc_matrix((np.concatenate(vals),(np.concatenate(rows),np.concatenate(cols))),shape=(self.n,len(ev)))
def nnls_fista(D,x,iters=300,g0=None,lam=0.0):
    "min ||D g - x||^2 + lam*sum(g), g>=0"
    E=D.shape[1]; x=x.astype(np.float32); DT=D.T.tocsr()
    v=np.random.default_rng(0).random(E).astype(np.float32)
    for _ in range(25):
        v=DT@(D@v); nv=np.linalg.norm(v); v/=nv
    Lc=nv*1.05
    g=np.zeros(E,np.float32) if g0 is None else g0.astype(np.float32); y=g.copy(); t=1.0
    for it in range(iters):
        grad=DT@(D@y-x)+lam/2
        gn=np.maximum(y-grad/Lc,0); tn=(1+np.sqrt(1+4*t*t))/2
        y=gn+(t-1)/tn*(gn-g); g=gn; t=tn
    return g
BANDS=[(30,110),(110,220),(220,450),(450,900),(900,1800),(1800,3600),(3600,7000),(7000,10800)]
def band_db(sig,mask):
    out=[]
    for lo,hi in BANDS:
        y=bp(sig,lo,hi); out.append(10*np.log10((y[mask>0]**2).mean()+1e-20))
    return np.array(out)

def bandproj(fmin,fmax,width=0.15):
    "self-adjoint band limiter for templates: raised-cosine edges in the FFT domain"
    def f(v):
        n=len(v); V=np.fft.rfft(v); fr=np.fft.rfftfreq(n,1/SR); g=np.ones(len(fr))
        if fmin>0:
            lo=fmin*(1-width); g*=np.clip((fr-lo)/(fmin-lo),0,1)
        if fmax<SR/2:
            hi=fmax*(1+width); g*=np.clip((hi-fr)/(hi-fmax),0,1)
        g=0.5-0.5*np.cos(np.pi*g); return np.fft.irfft(V*g,n)
    return f
