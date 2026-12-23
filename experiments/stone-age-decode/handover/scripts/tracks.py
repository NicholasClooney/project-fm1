import sys, numpy as np, librosa, soundfile as sf, pickle
wav=sys.argv[1]; out=sys.argv[2]
y, sr = sf.read(wav); L=y[:,0]; R=y[:,1]; M=y.mean(1)
nfft=8192; hop=441
w='hann'
SM=librosa.stft(M,n_fft=nfft,hop_length=hop,window=w); SL=np.abs(librosa.stft(L,n_fft=nfft,hop_length=hop,window=w)); SR=np.abs(librosa.stft(R,n_fft=nfft,hop_length=hop,window=w))
A=np.abs(SM); ref=np.percentile(A,99.99)
f=librosa.fft_frequencies(sr=sr,n_fft=nfft)
kmin=int(60/(sr/nfft)); kmax=int(9000/(sr/nfft))
thr_db=float(sys.argv[3]) if len(sys.argv)>3 else -52
tracks=[]; active=[]
for t in range(A.shape[1]):
    a=A[:,t]
    pk=np.where((a[1:-1]>a[:-2])&(a[1:-1]>=a[2:]))[0]+1
    pk=pk[(pk>=kmin)&(pk<=kmax)]
    db=20*np.log10(a[pk]/ref+1e-12)
    # local prominence: must exceed median of neighbourhood by 12 dB
    keep=[]
    for k,d in zip(pk,db):
        if d<thr_db: continue
        lo=max(0,k-12); hi=k+13
        if a[k] < 4*np.median(a[lo:hi]): continue
        keep.append(k)
    peaks=[]
    for k in keep:
        al,ac,ar=np.log(a[k-1]+1e-12),np.log(a[k]+1e-12),np.log(a[k+1]+1e-12)
        p=0.5*(al-ar)/(al-2*ac+ar)
        fr=(k+p)*sr/nfft; amp=np.exp(ac-0.25*(al-ar)*p)
        pan=(SL[k,t]-SR[k,t])/(SL[k,t]+SR[k,t]+1e-12)
        peaks.append((fr,amp,pan))
    used=set(); new_active=[]
    for tr in active:
        lf=tr['f'][-1]; best=None; bd=1e9
        for i,(fr,amp,pan) in enumerate(peaks):
            if i in used: continue
            d=abs(1200*np.log2(fr/lf))
            if d<35 and d<bd: bd=d; best=i
        if best is not None:
            used.add(best); fr,amp,pan=peaks[best]
            tr['f'].append(fr); tr['a'].append(amp); tr['p'].append(pan); tr['gap']=0; new_active.append(tr)
        else:
            tr['gap']+=1
            if tr['gap']<=2: new_active.append(tr)
            else: tracks.append(tr)
    for i,(fr,amp,pan) in enumerate(peaks):
        if i not in used:
            new_active.append({'t0':t,'f':[fr],'a':[amp],'p':[pan],'gap':0})
    active=new_active
tracks+=active
res=[]
for tr in tracks:
    n=len(tr['f'])
    if n<8: continue
    fa=np.array(tr['f']); aa=np.array(tr['a']); pa=np.array(tr['p'])
    res.append(dict(t0=tr['t0']*hop/sr, t1=(tr['t0']+n)*hop/sr, f=float(np.median(fa)), fstd=float(np.std(1200*np.log2(fa/np.median(fa)))), a=float(20*np.log10(np.percentile(aa,80)/ref)), pan=float(np.average(pa,weights=aa)), env=aa/ref, fa=fa))
pickle.dump(res,open(out,'wb')); print(len(res),'tracks')
