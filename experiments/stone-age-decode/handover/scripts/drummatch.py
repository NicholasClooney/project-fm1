# do other tracks use t1's drum samples? cut every distinct hit from t1's drum-only bars and slide it over each track (normalised cross-correlation of the waveform)
import sys, numpy as np, soundfile as sf, librosa, scipy.signal as ss, json
BAR=105808; SR=44100
names=['t1','t0','s1','b0','b1','f0','f1','d0','d1','d2']
sos=ss.butter(4,300,'hp',fs=SR,output='sos')   # compare above 300 Hz only: low drums look like any bass note to a waveform match
X={n:ss.sosfiltfilt(sos,sf.read(f'/home/user/sa/audio/sabgm_{n}.wav')[0].mean(1)) for n in names}
t1=X['t1']
def ncc(x,tpl):
    tpl=tpl-tpl.mean(); c=ss.fftconvolve(x,tpl[::-1],'valid'); e=np.sqrt(np.maximum(ss.fftconvolve(x**2,np.ones(len(tpl)),'valid'),1e-9)*(tpl**2).sum())
    return c/e
# onsets in drum-only bars 1-4 and 21-28
L=int(0.14*SR); pre=int(0.004*SR); tpls=[]
for a,b in ((0,4),(20,28)):
    seg=t1[a*BAR:b*BAR]; on=librosa.onset.onset_detect(y=seg.astype(np.float32),sr=SR,hop_length=128,units='samples',backtrack=True,delta=0.12)
    for s in on:
        s0=a*BAR+s-pre
        if s0<0 or s0+L>len(t1): continue
        t=t1[s0:s0+L].copy()
        if np.sqrt((t**2).mean())<0.004: continue
        tpls.append((s0,t*np.hanning(2*L)[L:]**0.5))
# cluster
reps=[]
for s0,t in tpls:
    for r in reps:
        c=ncc(np.concatenate([np.zeros(200),t,np.zeros(200)]),r['t'][:L-400]) if False else np.abs(np.corrcoef(t,r['t'])[0,1])
        if c>0.75: r['n']+=1; break
    else: reps.append(dict(s0=s0,t=t,n=1))
reps.sort(key=lambda r:-r['n']); print(len(tpls),'hits cut,',len(reps),'distinct')
def centroid(t):
    S=np.abs(np.fft.rfft(t))**2; f=np.fft.rfftfreq(len(t),1/SR); return (S*f).sum()/S.sum()
out={}
print("tpl  where(bar,beat)  n  centroid | per track: max correlation / hits per minute above 0.55")
for i,r in enumerate(reps[:36]):
    row=[]
    for n in names:
        c=ncc(X[n],r['t']); pk,_=ss.find_peaks(c,height=0.55,distance=int(0.05*SR)); row.append((float(c.max()),len(pk)/(len(X[n])/SR/60)))
        out.setdefault(n,[]).append((float(c.max()),len(pk)))
    print(f"{i:2d}  bar {r['s0']//BAR+1:2d} beat {(r['s0']%BAR)/(BAR/4)+1:4.2f}  x{r['n']:2d}  {centroid(r['t']):6.0f} Hz | "+"  ".join(f"{n} {a:.2f}/{b:4.0f}" for n,(a,b) in zip(names,row)))
print('\nsummary per track: drum sounds of t1 found (templates with at least 4 hits), and total hits per minute'); [print(' ',n,sum(1 for a,b in out[n] if b>=4),'sounds,',round(sum(b for a,b in out[n])/(len(X[n])/SR/60)),'hits/min, best match',round(max(a for a,b in out[n]),2)) for n in names]
json.dump(out,open('/home/user/sa/out/v/drummatch.json','w'))
