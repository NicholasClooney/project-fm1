# the low hand drum (one drum head, played with pitch bends, each hit cut by the next): note list with per-note pitch and level curves
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, pickle
from dlib import *
import synth
x=load(); m=x.mean(1); n=len(m)
LO,HI=35,270
def track(y,fmin=60,fmax=235,nfft=2048,hop=64,pad=8192):
    "frequency of the strongest low partial against time, with continuity: stay within 25 Hz of the last frame unless that partial has faded"
    nfr=(len(y)-nfft)//hop; idx=np.arange(nfft)[None,:]+hop*np.arange(nfr)[:,None]
    S=np.abs(np.fft.rfft(y[idx]*np.hanning(nfft),pad,axis=1)); fr=np.fft.rfftfreq(pad,1/SR); k=(fr>=fmin)&(fr<=fmax); S=S[:,k]; fr=fr[k]
    f=np.zeros(nfr); a=np.zeros(nfr); prev=None; w=int(25/(fr[1]-fr[0]))
    for i in range(nfr):
        j=int(np.argmax(S[i]))
        if prev is not None:
            lo=max(prev-w,0); hi=min(prev+w+1,len(fr)); jl=lo+int(np.argmax(S[i,lo:hi]))
            if S[i,jl]>=0.4*S[i,j]: j=jl
        f[i]=fr[j]; a[i]=S[i,j]; prev=j
    tc=(np.arange(nfr)*hop+nfft/2)
    return tc,ss.medfilt(f,5),a
def lp(z,bw):
    sos=ss.butter(3,bw,'lp',fs=SR,output='sos'); return ss.sosfiltfilt(sos,z)
def analyse_note(seg,fguess,pre=PRE,bw=32.0,kn=None):
    "one partial that may glide: heterodyne along a guessed frequency curve, then correct the curve from the phase"
    nn=len(seg); t=np.arange(nn)/SR; phi=2*np.pi*np.cumsum(fguess)/SR
    z=lp(seg*np.exp(-1j*phi),bw); amp=2*np.abs(z); dph=np.gradient(np.unwrap(np.angle(z)))*SR/(2*np.pi); f=fguess+np.clip(ss.medfilt(dph,int(SR*0.006)|1),-30,30)
    kt=synth.TK[synth.TK<(nn-pre)/SR-0.001] if kn is None else kn; idx=np.minimum((pre+kt*SR).astype(int),nn-1)
    a_db=20*np.log10(np.maximum(amp[idx],1e-7)); fk=f[idx].copy()
    ts=0.55/bw; i1=np.searchsorted(kt,ts); i2=min(len(kt)-1,max(i1+2,np.searchsorted(kt,2.0*ts)))
    if i1<len(kt)-2:
        slope=min((a_db[i2]-a_db[i1])/(kt[i2]-kt[i1]),0.0); a_db[:i1]=a_db[i1]+slope*(kt[:i1]-kt[i1])
        fs=(fk[i2]-fk[i1])/(kt[i2]-kt[i1]); fk[:i1]=fk[i1]+fs*(kt[:i1]-kt[i1])
    # the end of the note is cut by the next hit: do not let the filter's smear of the next hit in
    e1=np.searchsorted(kt,(nn-pre)/SR-ts)
    if e1>i1+2 and e1<len(kt):
        sl=(a_db[e1-1]-a_db[e1-2])/(kt[e1-1]-kt[e1-2]); a_db[e1:]=a_db[e1-1]+sl*(kt[e1:]-kt[e1-1]); fk[e1:]=fk[e1-1]
    # once the note is 34 dB under its peak it is over: let it fall away instead of following whatever else is down there
    ipk=int(np.argmax(a_db)); low=np.nonzero(a_db[ipk:]<a_db[ipk]-34)[0]
    if len(low):
        j=ipk+low[0]; a_db[j:]=a_db[j]-400*(kt[j:]-kt[j]); fk[j:]=fk[j]
    md=dict(t=[float(v) for v in kt],f=[float(v) for v in fk],a_db=[float(v) for v in a_db],ph=0.0,decay_db_s=60.0)
    c=np.zeros(nn); c[pre:]=synth.synth_mode(md,nn-pre); md0=dict(md); md0['ph']=np.pi/2; s_=np.zeros(nn); s_[pre:]=synth.synth_mode(md0,nn-pre)
    co=np.linalg.lstsq(np.stack([c,s_],1),seg,rcond=None)[0]; g=float(np.clip(np.hypot(co[0],co[1]),0.5,2.0)); md['ph']=float(np.arctan2(co[1],co[0])); md['a_db']=[float(v+20*np.log10(g)) for v in md['a_db']]
    y=np.zeros(nn); y[pre:]=synth.synth_mode(md,nn-pre); return md,y
def onsets_lf(y,a,b):
    "hits of the low drum: sharp rises of the low-band level"
    env=np.abs(ss.hilbert(y[a:b])); sm=lp(env,60); d=np.gradient(sm); d[d<0]=0
    pk,pr=ss.find_peaks(d,height=d.max()*0.06,distance=int(0.06*SR)); return [(a+int(k),float(d[k]/d.max())) for k in pk]
if __name__=='__main__':
    bars=[int(v) for v in sys.argv[1].split(',')]; a=max(int(pos(bars[0],0))-2000,0); b=int(pos(bars[-1]+1,0))+3000
    y=bp(m,LO,HI); on=onsets_lf(y,a,b)
    print('low-band onsets:',' '.join(f"b{barstep(p)[0]}s{barstep(p)[1]}{barstep(p)[2]/SR*1000:+.0f}ms({s:.2f})" for p,s in on))
