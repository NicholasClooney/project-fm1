import sys, numpy as np, librosa, soundfile as sf
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
p1,p2=sys.argv[1],sys.argv[2]; b0=float(sys.argv[3]); b1=float(sys.argv[4]); out=sys.argv[5]; fmax=float(sys.argv[6]); nfft=int(sys.argv[7]); logf=len(sys.argv)>8
BAR=423232/4/44100; sw=0.18; t0=(b0-1)*BAR; t1=b1*BAR
fig,axs=plt.subplots(2,1,figsize=(22,12))
ref=None
for ax,p in zip(axs,(p1,p2)):
    y,sr=sf.read(p); y=y.mean(1)
    a=max(0,int((t0-0.3)*sr)); b=min(len(y),int((t1+0.3)*sr)); seg=y[a:b]; hop=nfft//16
    S=np.abs(librosa.stft(seg,n_fft=nfft,hop_length=hop)); f=librosa.fft_frequencies(sr=sr,n_fft=nfft); k=f<=fmax
    if ref is None: ref=S.max()
    D=librosa.amplitude_to_db(S[k],ref=ref); tt=a/sr+np.arange(S.shape[1])*hop/sr
    ax.imshow(D,origin='lower',aspect='auto',extent=[tt[0],tt[-1],0,f[k][-1]],vmin=-60,vmax=0,cmap='magma'); ax.set_xlim(t0,t1)
    for bi in range(int(b0),int(b1)+1):
        for s in range(16):
            x=(bi-1)*BAR+(s//2)*0.3+(s%2)*sw
            if t0<=x<=t1:
                ax.axvline(x,color='cyan',lw=0.9 if s==0 else (0.5 if s%4==0 else 0.25),alpha=0.8); ax.text(x,f[k][-1]*1.005,f"{bi}.{s}",fontsize=7,rotation=90)
    ax.set_yticks(np.linspace(0,fmax,25)); ax.tick_params(labelsize=7)
    ax.set_ylabel(p.split('/')[-1])
fig.tight_layout(); fig.savefig(out,dpi=70); plt.close(fig)
