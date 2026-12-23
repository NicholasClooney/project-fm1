import sys, numpy as np, librosa, soundfile as sf, glob, os, pickle
sr=44100; nfft=2048; hop=256
mel=librosa.filters.mel(sr=sr,n_fft=nfft,n_mels=64,fmin=40,fmax=11000)
segs=[(0,3),(3,8),(8,16),(16,30)]
def feat(y,t,pan_ch=None):
    a=int((t-0.06)*sr); 
    if a<0: a=0
    x=y[a:a+int(0.45*sr)]
    S=np.abs(librosa.stft(x,n_fft=nfft,hop_length=hop,center=False))
    P=mel@(S**2)
    # onset frame: max flux near 0.06s
    fl=np.maximum(0,np.diff(np.log1p(1e4*P),axis=1)).sum(0)
    lo=int(0.02*sr/hop); hi=int(0.10*sr/hop)
    o=lo+np.argmax(fl[lo:hi])+1
    pre=P[:,max(0,o-3):o-1].mean(1) if o>=2 else 0
    v=[]
    for s0,s1 in segs:
        v.append(np.maximum(P[:,o+s0:o+s1].mean(1)-pre,0))
    v=np.array(v)
    D=10*np.log10(v/v.max()+1e-6); D=np.maximum(D,-40)
    return D
def dist(a,b):
    w=np.array([1.0,1.0,0.8,0.6])[:,None]
    return float((np.abs(a-b)*w).sum()/(w.sum()*a.shape[1]))
if __name__=='__main__':
    y,_=sf.read('/home/user/sa/audio/sabgm_t1.wav'); ym=y.mean(1)
    BAR=423232/4/44100
    T={'lowdrum_s3':0.473,'kick65_s11':1.672,'glide_s4':0.589,'congaB3_s1':0.174,'congaF#4_s6':0.885,'d4drum_s14':2.084,'hit818_s15':2.270,'slap_s9':1.373,'hat_s2':0.290,'shaker_s5':0.778}
    for extra in sys.argv[1:]:
        k,v=extra.split('='); T[k]=float(v)
    cands={}
    for w in sorted(glob.glob('/home/user/sa/out/kits/*.wav')):
        yy,_=sf.read(w); yy=yy.mean(1) if yy.ndim>1 else yy
        base=os.path.basename(w)[:-4]
        rng=range(27,88) if base.startswith('kit') else range(28,85)
        for i,n in enumerate(rng):
            t=0.5+i*0.5
            if (t+0.45)*sr>len(yy): break
            try: cands[(base,n)]=feat(yy,t)
            except Exception as e: pass
    pickle.dump(cands,open('/home/user/sa/out/kits/cands.pkl','wb'))
    for name,t in T.items():
        f=feat(ym,t)
        r=sorted((dist(f,c),k) for k,c in cands.items())
        print(f"{name:14s} @ {t:.3f}: "+"  ".join(f"{k[0]}:{k[1]}({d:.1f})" for d,k in r[:8]))
