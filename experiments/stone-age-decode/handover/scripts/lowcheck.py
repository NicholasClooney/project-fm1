# closer look at low notes (E1-D3): for each held low note, how far below pitch does it start, and how fast does it fade?
# t1's bass line / low keyboard: starts 1.5-6 semitones low for ~10-30 ms, then fades slowly (6-20 dB/s).
import sys, numpy as np, soundfile as sf, scipy.signal as ss
SR=44100
def kern(sig):
    k=np.arange(-int(4*sig*SR),int(4*sig*SR)+1); g=np.exp(-0.5*(k/(sig*SR))**2); return g/g.sum()
def demod(x,f,g,dec):
    t=np.arange(len(x))/SR; return ss.fftconvolve(x*np.exp(-2j*np.pi*f*t),g,'same')[::dec]
hz=lambda n: 440*2**((n-69)/12); NN=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']; pn=lambda n:f"{NN[n%12]}{n//12-1}"
for nm in sys.argv[1:]:
    x=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); ref=np.sqrt((x**2).mean()); g=kern(0.010); dec=147; fs=SR/dec
    Z={n:demod(x,2*hz(n),g,dec) for n in range(27,53)}; E={n:np.abs(Z[n]) for n in Z}; rows=[]
    top=np.max([np.percentile(E[n],99.5) for n in E])
    for n in range(28,52):
        e=E[n]; thr=0.2*top; on=(e>thr)&(e>=E[n-1])&(e>=E[n+1]); d=np.diff(np.concatenate([[0],on.astype(int),[0]])); st=np.where(d==1)[0]; en=np.where(d==-1)[0]
        f=2*hz(n); cents=1200*np.log2(np.maximum(f+np.angle(Z[n][1:]*np.conj(Z[n][:-1]))*fs/(2*np.pi),1)/f)
        for a,b in zip(st,en):
            L=(b-a)/fs
            if L<0.16 or a<int(0.05*fs): continue
            if e[a-int(0.03*fs)]>0.6*thr: continue           # must start from quiet in this band
            early=cents[a:a+int(0.03*fs)].min(); settle=np.median(cents[a+int(0.07*fs):a+int(0.14*fs)])
            seg=20*np.log10(e[a+int(0.06*fs):b-int(0.02*fs)]+1e-9); rate=-np.polyfit(np.arange(len(seg))/fs,seg,1)[0] if len(seg)>20 else np.nan
            rows.append((a/fs,L,pn(n),early,settle,rate))
    rows.sort(); R=np.array([(r[1],r[3],r[4],r[5]) for r in rows]) if rows else np.zeros((0,4))
    good=R[np.abs(R[:,2])<30] if len(R) else R
    dip=(good[:,1]<-60).mean()*100 if len(good) else 0
    print(f"{nm}: {len(rows)} held low notes ({len(rows)/(len(x)/SR)*60:.0f}/min); settle on pitch: {len(good)}; of those, start >60 cents low: {dip:.0f}% ; median start {np.median(good[:,1]) if len(good) else 0:.0f} cents; median fade {np.nanmedian(good[:,3]) if len(good) else 0:.0f} dB/s (quartiles {np.nanpercentile(good[:,3],25) if len(good) else 0:.0f}..{np.nanpercentile(good[:,3],75) if len(good) else 0:.0f}); median length {np.median(good[:,0]) if len(good) else 0:.2f} s; pitches {sorted(set(r[2] for r in rows))[:14]}")
    if '-v' in sys.argv: [print("    %6.2fs %.2fs %-4s start %5.0f settle %4.0f fade %5.1f"%r) for r in rows[:60]]
