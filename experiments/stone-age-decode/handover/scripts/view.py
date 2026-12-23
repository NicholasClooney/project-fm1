import sys, numpy as np, librosa, soundfile as sf
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
# usage: view.py wavpath t0 t1 out.png [lo_midi hi_midi] [bar_len] [chan]
p=sys.argv[1]; t0=float(sys.argv[2]); t1=float(sys.argv[3]); out=sys.argv[4]
lo=int(sys.argv[5]) if len(sys.argv)>5 else 24; hi=int(sys.argv[6]) if len(sys.argv)>6 else 108
bar=423232/4/44100
chan=sys.argv[8] if len(sys.argv)>8 else 'm'
y, sr = sf.read(p)
if y.ndim>1:
    y = {'m':y.mean(1),'l':y[:,0],'r':y[:,1],'s':(y[:,0]-y[:,1])/2}[chan]
pad=0.5
a=max(0,int((t0-pad)*sr)); b=min(len(y),int((t1+pad)*sr))
seg=y[a:b]
bpo=36; hop=256
fmin=librosa.midi_to_hz(lo-0.5+1/6)  # center bins on semitones: 3 bins per semitone, middle bin on pitch
fmin=librosa.midi_to_hz(lo)*2**(-1/36)
nb=(hi-lo+1)*3
C=np.abs(librosa.cqt(seg, sr=sr, hop_length=hop, fmin=fmin, n_bins=nb, bins_per_octave=bpo, filter_scale=1.0))
D=librosa.amplitude_to_db(C, ref=np.max(C))
tt=a/sr+np.arange(C.shape[1])*hop/sr
fig,ax=plt.subplots(figsize=(24,11))
ax.imshow(D, origin='lower', aspect='auto', extent=[tt[0],tt[-1],lo-0.5,hi+0.5], vmin=-55, vmax=0, cmap='magma', interpolation='nearest')
ax.set_xlim(t0,t1)
names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
ax.set_yticks(range(lo,hi+1)); ax.set_yticklabels([f"{names[m%12]}{m//12-1}" for m in range(lo,hi+1)], fontsize=7)
for m in range(lo,hi+1):
    if m%12==0: ax.axhline(m-0.5,color='w',lw=0.4,alpha=0.5)
k0=int(np.floor(t0/(bar/16))); 
for k in range(k0, int(t1/(bar/16))+2):
    x=k*bar/16
    if k%16==0: ax.axvline(x,color='cyan',lw=1.0,alpha=0.9); ax.text(x,hi+0.6,f"bar{k//16+1}",color='k',fontsize=8)
    elif k%4==0: ax.axvline(x,color='cyan',lw=0.5,alpha=0.6)
    elif k%2==0: ax.axvline(x,color='cyan',lw=0.25,alpha=0.4)
ax.tick_params(labelright=True, right=True)
fig.tight_layout(); fig.savefig(out,dpi=75); plt.close(fig)
