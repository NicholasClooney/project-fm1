import sys, numpy as np, librosa, soundfile as sf
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
p=sys.argv[1]; t0=float(sys.argv[2]); t1=float(sys.argv[3]); out=sys.argv[4]; fmax=float(sys.argv[5]); nfft=int(sys.argv[6]); chan=sys.argv[7] if len(sys.argv)>7 else 'm'
bar=423232/4/44100; sw=0.18
y, sr = sf.read(p)
if y.ndim>1: y={'m':y.mean(1),'l':y[:,0],'r':y[:,1],'s':(y[:,0]-y[:,1])/2}[chan]
a=max(0,int((t0-0.3)*sr)); b=min(len(y),int((t1+0.3)*sr)); seg=y[a:b]
hop=nfft//16
S=np.abs(librosa.stft(seg,n_fft=nfft,hop_length=hop,window='hann'))
f=librosa.fft_frequencies(sr=sr,n_fft=nfft); k=f<=fmax
D=librosa.amplitude_to_db(S[k],ref=S.max())
tt=a/sr+np.arange(S.shape[1])*hop/sr
fig,ax=plt.subplots(figsize=(24,10))
ax.imshow(D,origin='lower',aspect='auto',extent=[tt[0],tt[-1],0,f[k][-1]],vmin=-60,vmax=0,cmap='magma')
ax.set_xlim(t0,t1)
for bi in range(int(t0//bar), int(t1//bar)+1):
    for s in range(16):
        x=bi*bar+(s//2)*0.3+(s%2)*sw
        ax.axvline(x,color='cyan',lw=1.0 if s==0 else (0.6 if s%4==0 else 0.3),alpha=0.8)
        ax.text(x,f[k][-1]*1.005,f"{bi+1}.{s}" ,fontsize=7,rotation=90)
ax.set_yticks(np.linspace(0,fmax,41)); ax.tick_params(labelright=True,right=True,labelsize=7)
ax.grid(axis='y',color='w',alpha=0.15,lw=0.3)
fig.tight_layout(); fig.savefig(out,dpi=75); plt.close(fig)
