import sys, numpy as np, librosa, soundfile as sf
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
p1,p2=sys.argv[1],sys.argv[2]; b0=int(sys.argv[3]); b1=int(sys.argv[4]); out=sys.argv[5]; lo=int(sys.argv[6]); hi=int(sys.argv[7]); chan=sys.argv[8] if len(sys.argv)>8 else 'm'
BAR=423232/4/44100; sw=0.18; t0=(b0-1)*BAR; t1=b1*BAR
names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
fig,axs=plt.subplots(2,1,figsize=(22,15)); ref=None
for ax,p in zip(axs,(p1,p2)):
    y,sr=sf.read(p); y={'m':y.mean(1),'s':(y[:,0]-y[:,1])/2}[chan]
    a=max(0,int((t0-0.5)*sr)); b=min(len(y),int((t1+0.5)*sr)); seg=y[a:b]; hop=256
    C=np.abs(librosa.cqt(seg,sr=sr,hop_length=hop,fmin=librosa.midi_to_hz(lo)*2**(-1/36),n_bins=(hi-lo+1)*3,bins_per_octave=36,filter_scale=1.0))
    if ref is None: ref=C.max()
    D=librosa.amplitude_to_db(C,ref=ref); tt=a/sr+np.arange(C.shape[1])*hop/sr
    ax.imshow(D,origin='lower',aspect='auto',extent=[tt[0],tt[-1],lo-0.5,hi+0.5],vmin=-55,vmax=0,cmap='magma',interpolation='nearest'); ax.set_xlim(t0,t1)
    ax.set_yticks(range(lo,hi+1)); ax.set_yticklabels([f"{names[m%12]}{m//12-1}" for m in range(lo,hi+1)],fontsize=6); ax.tick_params(labelright=True,right=True)
    for bi in range(b0,b1+1):
        for s in range(0,16,2):
            x=(bi-1)*BAR+(s//2)*0.3
            ax.axvline(x,color='cyan',lw=0.9 if s==0 else (0.5 if s%4==0 else 0.2),alpha=0.8)
        ax.text((bi-1)*BAR,hi+0.7,f"bar{bi}",fontsize=8)
    ax.set_ylabel(p.split('/')[-1])
fig.tight_layout(); fig.savefig(out,dpi=68); plt.close(fig)
