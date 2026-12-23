# closer look at pan-flute-like held notes: t1's flute is two voices a few Hz apart, so the note's loudness pulses at about (2.69 + 0.00109 f) Hz
# and its 3rd overtone pulses three times as fast. List every held note 440-1200 Hz with its pulse rate, depth and the 3rd overtone's rate.
import sys, numpy as np, soundfile as sf, scipy.signal as ss
SR=44100
def kern(sig):
    k=np.arange(-int(4*sig*SR),int(4*sig*SR)+1); g=np.exp(-0.5*(k/(sig*SR))**2); return g/g.sum()
def demod(x,f,g,dec):
    t=np.arange(len(x))/SR; return ss.fftconvolve(x*np.exp(-2j*np.pi*f*t),g,'same')[::dec]
hz=lambda n: 440*2**((n-69)/12); NN=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']; pn=lambda n:f"{NN[n%12]}{n//12-1}"
def rate(e,fs,lo=1.5,hi=14):
    seg=20*np.log10(e+1e-9); seg=seg-np.polyval(np.polyfit(np.arange(len(seg)),seg,1),np.arange(len(seg)))
    S=np.abs(np.fft.rfft(seg*np.hanning(len(seg)),8192)); fr=np.fft.rfftfreq(8192,1/fs); b=(fr>lo)&(fr<hi); k=np.argmax(S[b])+np.argmax(b)
    return fr[k], np.percentile(seg,95)-np.percentile(seg,5), S[k]/np.median(S[(fr>1)&(fr<20)])
for nm in sys.argv[1:]:
    x=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); ref=np.sqrt((x**2).mean()); g=kern(0.012); dec=441; fs=SR/dec; rows=[]
    E={n:np.abs(demod(x,hz(n),g,dec)) for n in range(66,90)}
    for n in range(67,89):
        e=E[n]; on=(e>0.04*ref)&(e>E[n-1])&(e>E[n+1]); d=np.diff(np.concatenate([[0],on.astype(int),[0]])); st=np.where(d==1)[0]; en=np.where(d==-1)[0]
        for a,b in zip(st,en):
            if (b-a)/fs<0.6: continue
            a2=a+int(0.06*fs); r1,dp,q1=rate(e[a2:b],fs,1.5,7); e3=np.abs(demod(x[int(a2*dec):int(b*dec)],3*hz(n),g,dec)); r3,dp3,q3=rate(e3,fs,4,16)
            exp_=2.69+0.00109*hz(n); ok=abs(r1-exp_)<0.45 and dp>5 and q1>4; ok3=abs(r3-3*r1)<0.8 and dp3>5
            rows.append((a/fs,(b-a)/fs,pn(n),r1,exp_,dp,r3,dp3,20*np.log10(np.median(e[a2:b])/ref),ok,ok3))
    rows.sort(); tot=sum(r[1] for r in rows); both=sum(r[1] for r in rows if r[9] and r[10]); one=sum(r[1] for r in rows if r[9])
    print(f"\n{nm}: held notes 440-1200 Hz total {tot:.1f} s; pulsing at the flute's rate {one:.1f} s; and with the 3rd overtone at 3x that rate {both:.1f} s")
    for r in rows:
        if r[9] or '-v' in sys.argv: print(f"   {r[0]:6.2f}s {r[1]:4.2f}s {r[2]:4s} pulse {r[3]:4.2f} Hz (flute would be {r[4]:4.2f}) depth {r[5]:4.1f} dB | 3rd overtone {r[6]:5.2f} Hz depth {r[7]:4.1f} | level {r[8]:5.1f} dB {'FLUTE-LIKE' if r[9] and r[10] else ''}")
