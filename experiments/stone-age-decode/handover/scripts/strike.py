# what does one struck note consist of? spectrum just after the strike minus just before it: lists the new peaks as ratios of the note's fundamental, with level and fade
# usage: strike.py <track> <bar samples> <bar> <beat> <note name e.g. C5> [more bar beat note ...]
import sys, numpy as np, soundfile as sf
nm=sys.argv[1]; BAR=int(sys.argv[2]); SR=44100; BEAT=BAR/4; x=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); ref=np.sqrt((x**2).mean())
NAME={'C':0,'C#':1,'D':2,'Eb':3,'E':4,'F':5,'F#':6,'G':7,'Ab':8,'A':9,'Bb':10,'B':11}
NF=4096; PAD=4; w=np.hanning(NF); fr=np.fft.rfftfreq(NF*PAD,1/SR)
def spec(s): return np.abs(np.fft.rfft(x[s:s+NF]*w,NF*PAD))/(NF/4)/ref
args=sys.argv[3:]
for i in range(0,len(args),3):
    bar=int(args[i]); beat=float(args[i+1]); name=args[i+2]; f0=440*2**((NAME[name[:-1]]+12*(int(name[-1])+1)-69)/12); s=int((bar-1)*BAR+(beat-1)*BEAT)
    post=spec(s+int(0.012*SR)); pre=spec(s-NF-int(0.01*SR)); late=spec(s+int(0.012*SR)+int(0.15*SR)); d=np.maximum(post-pre,0)
    pk=[j for j in range(3,len(d)-3) if d[j]>d[j-1] and d[j]>=d[j+1] and 150<fr[j]<9000 and d[j]>10**(-34/20)]
    pk.sort(key=lambda j:-d[j]); pk=sorted(pk[:14],key=lambda j:fr[j])
    print(f"{name} bar {bar} beat {beat}: (ratio to {f0:.0f} Hz, level dB re track rms, fade dB/s) "+"  ".join(f"{fr[j]/f0:.2f}x {20*np.log10(d[j]):.0f} f{-(20*np.log10(late[j]+1e-9)-20*np.log10(post[j]+1e-9))/0.15:.0f}" for j in pk))
