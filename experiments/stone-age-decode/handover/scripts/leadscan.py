# follow one melody line through a range of bars by tracking the strongest spectral peak inside a frequency window (here the lead's 2nd overtone),
# split it into notes where the pitch moves by more than half a semitone, and print the notes with timing, level, overtone levels and vibrato.
# usage: leadscan.py <track> <bar samples> <first bar> <last bar> <fmin> <fmax> <which overtone the window follows, e.g. 2> [min level dB]
import sys, numpy as np, soundfile as sf, librosa, json
nm=sys.argv[1]; BAR=int(sys.argv[2]); b0=int(sys.argv[3]); b1=int(sys.argv[4]); fmin=float(sys.argv[5]); fmax=float(sys.argv[6]); K=int(sys.argv[7]); minl=float(sys.argv[8]) if len(sys.argv)>8 else -22
SR=44100; BEAT=BAR/4; x=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); ref=np.sqrt((x**2).mean())
n_fft=2048; hop=220; pad=8; S=np.abs(librosa.stft(x.astype(np.float32),n_fft=n_fft*pad,hop_length=hop,win_length=n_fft))/(n_fft/4)/ref; fr=librosa.fft_frequencies(sr=SR,n_fft=n_fft*pad)
lo=np.searchsorted(fr,fmin); hi=np.searchsorted(fr,fmax); a=int((b0-1)*BAR/hop); e=int(b1*BAR/hop)
idx=np.argmax(S[lo:hi,a:e],0)+lo; f=fr[idx]; lv=20*np.log10(S[idx,np.arange(a,e)]+1e-9); midi=69+12*np.log2(f/K/440)
NN=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']; pn=lambda m:f"{NN[int(round(m))%12]}{int(round(m))//12-1}"
notes=[]; cur=None
for i in range(len(f)):
    on=lv[i]>minl
    if on and cur is not None and abs(midi[i]-np.median(midi[cur:i][-12:]))<0.6: continue
    if cur is not None and (i-cur)*hop/SR>0.07: notes.append((cur,i))
    cur=i if on else None
if cur is not None: notes.append((cur,len(f)))
out=[]
def lev_at(freq,i): j=np.searchsorted(fr,freq); return 20*np.log10(S[j-6:j+7,a+i].max()+1e-9)
for s,t in notes:
    m=float(np.median(midi[s:t])); f0=440*2**((m-69)/12); L=(t-s)*hop/SR; mid=slice(s+int(0.08*SR/hop),max(s+int(0.08*SR/hop)+2,min(t,s+int(0.5*SR/hop))))
    H=[float(np.median([lev_at(k*f0,i) for i in range(mid.start,mid.stop)])) for k in range(1,9)]
    c=(midi[s:t]-m)*100; vib=''
    if L>0.6:
        seg=c[int(0.1*SR/hop):]; early=np.std(c[int(0.08*SR/hop):int(0.4*SR/hop)]); late=seg[int(0.5*SR/hop):]
        if len(late)>20:
            sp=np.abs(np.fft.rfft((late-late.mean())*np.hanning(len(late)),2048)); ff=np.fft.rfftfreq(2048,hop/SR); b=(ff>3)&(ff<10); kq=np.argmax(sp[b])+np.argmax(b)
            dev=np.abs(c-np.median(c[:int(0.3*SR/hop)])); st=np.argmax(dev>12)*hop/SR if (dev>12).any() else -1
            vib=f" vib {ff[kq]:.1f}Hz depth±{(np.percentile(late,95)-np.percentile(late,5))/2:.0f}c from {st:.2f}s (early wobble {early:.0f}c)"
    att=np.argmax(lv[s:t]>np.median(lv[mid])-3)*hop/SR
    bar=(a+s)*hop//BAR+1; beat=((a+s)*hop%BAR)/BEAT+1
    out.append(dict(bar=int(bar),beat=round(float(beat),2),len_beats=round(L*SR/BEAT,2),midi=round(m,2),lvl=round(float(np.median(lv[mid])),1),h=[round(v,1) for v in H]))
    print(f"bar {bar:2d} beat {beat:4.2f} {pn(m):4s}{(m-round(m))*100:+4.0f}c len {L*SR/BEAT:4.2f}b lvl {np.median(lv[mid]):5.1f} att {att*1000:3.0f}ms h1-6 rel h{K}: "+" ".join(f"{v-H[K-1]:4.0f}" for v in H[:6])+vib)
json.dump(out,open(f'/home/user/sa/out/{nm}/leadscan_{b0}_{b1}.json','w'))
