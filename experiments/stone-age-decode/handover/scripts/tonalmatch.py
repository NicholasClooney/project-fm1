# do other tracks use t1's pitched instruments? three signature detectors, each checked on t1 itself first
#  pan flute : a held note whose loudness pulses at the rate t1's two-voice flute does (about 3.3-3.8 Hz, rising with pitch)
#  mallet    : a struck note with an overtone at 3.04x (not 3.00x) and a quick fade
#  low keys  : a low note that starts below pitch and snaps up within ~40 ms (t1's bass line and low keyboard)
import sys, numpy as np, soundfile as sf, scipy.signal as ss, json
SR=44100
names=sys.argv[1:] or ['t1','t0','s1','b0','b1','f0','f1','d0','d1','d2']
def kern(sig):
    k=np.arange(-int(4*sig*SR),int(4*sig*SR)+1); g=np.exp(-0.5*(k/(sig*SR))**2); return g/g.sum()
def demod(x,f,g,dec):
    t=np.arange(len(x))/SR; return ss.fftconvolve(x*np.exp(-2j*np.pi*f*t),g,'same')[::dec]
hz=lambda n: 440*2**((n-69)/12)
NN=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']; pn=lambda n:f"{NN[n%12]}{n//12-1}"
res={}
for nm in names:
    x=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); dur=len(x)/SR; ref=np.sqrt((x**2).mean())
    # ---------- pan flute
    g=kern(0.012); dec=441; fs=SR/dec; fl_sec=0; fl_notes={}; T=dict(fl=[],mal=[],sc=[])
    for n in range(67,89):
        f=hz(n); e=np.abs(demod(x,f,g,dec)); thr=0.04*ref
        on=e>thr; d=np.diff(np.concatenate([[0],on.astype(int),[0]])); st=np.where(d==1)[0]; en=np.where(d==-1)[0]
        for a,b in zip(st,en):
            if (b-a)/fs<0.45: continue
            seg=20*np.log10(e[a:b]+1e-9); seg=seg[int(0.06*fs):]          # skip the attack
            if len(seg)<int(0.4*fs): continue
            seg=seg-np.polyval(np.polyfit(np.arange(len(seg)),seg,1),np.arange(len(seg)))
            S=np.abs(np.fft.rfft(seg*np.hanning(len(seg)),4096)); fr=np.fft.rfftfreq(4096,1/fs)
            band=(fr>2.0)&(fr<6.0); k=np.argmax(S[band])+np.argmax(band); rate=fr[k]; depth=np.percentile(seg,95)-np.percentile(seg,5)
            exp_=2.69+0.00109*f
            if abs(rate-exp_)<0.45 and depth>5 and S[k]>2.5*np.median(S[(fr>1)&(fr<12)]):
                fl_sec+=(b-a)/fs; fl_notes[pn(n)]=fl_notes.get(pn(n),0)+1; T['fl'].append(a/fs)
    # ---------- mallet
    import librosa
    n_fft=4096; hop=512; S=np.abs(librosa.stft(x.astype(np.float32),n_fft=n_fft,hop_length=hop)); fr=librosa.fft_frequencies(sr=SR,n_fft=n_fft)
    flux=np.maximum(0,np.diff(np.log1p(200*S[(fr>450)&(fr<1400)]/ref),axis=1)).sum(0); pk,_=ss.find_peaks(flux,height=np.percentile(flux,90),distance=4)
    mal=0; mal_notes={}
    for p in pk:
        if p+12>=S.shape[1] or p<3: continue
        post=S[:,p+1:p+4].mean(1); pre=S[:,p-3:p-1].mean(1); late=S[:,p+9:p+12].mean(1); d=np.maximum(post-pre,0)
        band=(fr>560)&(fr<1350); i=int(np.argmax(np.where(band,d,0))); f0=fr[i]
        if d[i]<0.03*ref*n_fft/8: continue
        def amp(lo,hi): j=(fr>lo)&(fr<hi); return d[j].max(), fr[j][np.argmax(d[j])]
        a3,f3=amp(2.9*f0,3.2*f0); a2,_=amp(1.95*f0,2.05*f0); a5,f5=amp(5.2*f0,6.1*f0)
        # t1's mallet: overtone at 3.00-3.06x, a strong bright overtone at 5.36-5.86x, almost no 2nd overtone (t1's drums fail at least one of these)
        if 3.0<=f3/f0<=3.06 and a3>10**(-25/20)*d[i] and 5.36<=f5/f0<=5.86 and a5>10**(-12/20)*d[i] and a2<10**(-14/20)*d[i]:
            mal+=1; T['mal'].append(p*hop/SR); n_=int(round(69+12*np.log2(f0/440))); mal_notes[pn(n_)]=mal_notes.get(pn(n_),0)+1
    # ---------- low keys / bass with a snap up into pitch (watch each note's 2nd overtone)
    g=kern(0.010); dec=147; fs=SR/dec; sc=0; sc_big=0; sc_notes={}; lows=0
    for n in range(28,52):
        f=2*hz(n); z=demod(x,f,g,dec); e=np.abs(z); thr=max(0.05*ref,0.25*np.percentile(e,99))
        cents=1200*np.log2(np.maximum(f+np.angle(z[1:]*np.conj(z[:-1]))*fs/(2*np.pi),1)/f)
        up=np.where((e[1:]>thr)&(e[:-1]<=thr))[0]
        last=-1e9
        for u in up:
            if u-last<0.09*fs or u+int(0.2*fs)>=len(cents): continue
            if e[max(0,u-int(0.03*fs))]>0.5*thr: continue                     # must rise from quiet in this band
            if e[u+int(0.08*fs)]<thr: continue                                # must hold
            last=u; lows+=1
            early=cents[u:u+int(0.035*fs)].min(); lateC=np.median(cents[u+int(0.07*fs):u+int(0.12*fs)])
            if abs(lateC)<25 and early<-70:
                sc+=1; sc_notes[pn(n)]=sc_notes.get(pn(n),0)+1; T['sc'].append(u/fs)
    if nm=='t1':
        for k_ in T: print('   t1 check,',k_,'detections per bar 1..28:',np.histogram(np.array(T[k_])/2.39927,bins=np.arange(0,29))[0].tolist())
    res[nm]=dict(dur=dur,flute_s=round(fl_sec,1),flute=fl_notes,mallet=mal,mallet_notes=mal_notes,low_onsets=lows,snap=sc,snap_notes=sc_notes)
    print(f"{nm} ({dur:.0f} s): pan-flute-like {fl_sec:5.1f} s {dict(sorted(fl_notes.items(),key=lambda kv:-kv[1])[:6])} | mallet-like strikes {mal} ({mal/dur*60:.0f}/min) {dict(sorted(mal_notes.items(),key=lambda kv:-kv[1])[:6])} | low notes {lows}, snapping up {sc} ({sc/dur*60:.0f}/min) {dict(sorted(sc_notes.items(),key=lambda kv:-kv[1])[:6])}",flush=True)
json.dump(res,open('/home/user/sa/out/v/tonalmatch.json','w'))
