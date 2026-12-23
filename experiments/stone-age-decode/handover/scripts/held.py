# list held tones in a track: spectral peaks that stay put for at least ~0.2 s, per bar, as note names with start beat, length and level
# usage: held.py <track> <bar samples> <first bar> <last bar> [min level dB re track rms] [fmin] [fmax]
import sys, numpy as np, soundfile as sf, librosa
nm=sys.argv[1]; BAR=int(sys.argv[2]); b0=int(sys.argv[3]); b1=int(sys.argv[4]); minl=float(sys.argv[5]) if len(sys.argv)>5 else -30
fmin=float(sys.argv[6]) if len(sys.argv)>6 else 60; fmax=float(sys.argv[7]) if len(sys.argv)>7 else 5000
minfr=int(sys.argv[8]) if len(sys.argv)>8 else 8; drumbars=[int(v) for v in sys.argv[9].split(',')] if len(sys.argv)>9 else []   # tones also present at the same beat in these drum-only bars are dropped
SR=44100; x=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); ref=np.sqrt((x**2).mean())
n_fft=8192; hop=1024; S=np.abs(librosa.stft(x.astype(np.float32),n_fft=n_fft,hop_length=hop,window='hann'))/(n_fft/4)/ref; fr=librosa.fft_frequencies(sr=SR,n_fft=n_fft)
NN=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
def pn(f): n=69+12*np.log2(f/440); r=int(round(n)); return f"{NN[r%12]}{r//12-1}{'+' if n-r>0.2 else '-' if n-r<-0.2 else ''}"
DR=[]
def scan(b):
    a=int((b-1)*BAR/hop); e=int(b*BAR/hop); tracks=[]   # (bin freq, start frame, last frame, sum level)
    for t in range(a,e):
        s=S[:,t]; pk=[i for i in range(2,len(s)-2) if s[i]>s[i-1] and s[i]>=s[i+1] and fmin<fr[i]<fmax and 20*np.log10(s[i]+1e-12)>minl]
        for i in pk:
            f=fr[i]+0.5*(s[i-1]-s[i+1])/(s[i-1]-2*s[i]+s[i+1])*(fr[1]-fr[0])
            for tr in tracks:
                if tr[2]==t-1 and abs(1200*np.log2(f/tr[0]))<35: tr[2]=t; tr[3]+=s[i]; tr[4]+=1; tr[0]=0.8*tr[0]+0.2*f; break
            else: tracks.append([f,t,t,s[i],1])
    return a,[tr for tr in tracks if tr[4]>=min(minfr,8)]
for db in drumbars:
    a,o=scan(db); DR+=[(tr[0],(tr[1]-a)*hop/(BAR/4)) for tr in o]
for b in range(b0,b1+1):
    a,out=scan(b); out=[tr for tr in out if tr[4]>=minfr and not any(abs(1200*np.log2(tr[0]/f))<45 and abs((tr[1]-a)*hop/(BAR/4)-bt)<0.2 for f,bt in DR)]
    out.sort(key=lambda tr:(tr[1],tr[0]))
    print(f"bar {b}: "+"  ".join(f"{pn(tr[0])}@{(tr[1]-a)*hop/(BAR/4)+1:.2f}+{tr[4]*hop/(BAR/4):.1f}({20*np.log10(tr[3]/tr[4]):.0f})" for tr in out))
