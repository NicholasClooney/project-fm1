import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, soundfile as sf, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from dlib import *
x=load(); m=x.mean(1); y,_=sf.read(sys.argv[1]); y=y if y.ndim==1 else y.mean(1)
bar=int(sys.argv[2]); fmax=float(sys.argv[3]); nfft=int(sys.argv[4]); out=sys.argv[5]
s0=max(int(pos(bar,0))-1000,0); s1=int(pos(bar+1,0))+1000
fig,ax=plt.subplots(2,1,figsize=(24,12.5))
ref=None
for a,sig,lab in ((ax[0],m,'original'),(ax[1],y,'synthesized')):
    seg=sig[s0:s1]; f,t,Z=ss.stft(seg,SR,nperseg=nfft,noverlap=nfft-64,boundary='zeros'); P=20*np.log10(np.abs(Z)+1e-7); k=f<=fmax
    if ref is None: ref=P[k].max()
    a.pcolormesh(t*SR+s0,f[k],P[k],vmin=ref-62,vmax=ref-2,cmap='magma',shading='auto')
    for s in range(16):
        p=pos(bar,s); a.axvline(p,color='c',lw=0.5,alpha=0.7); a.text(p+150,fmax*0.95,str(s),color='w',fontsize=12)
    a.set_xlim(s0,s1); a.set_ylabel(lab,fontsize=14)
    if fmax>3000: a.set_yscale('symlog',linthresh=1000); a.set_ylim(100,fmax)
plt.tight_layout(); plt.savefig(out,dpi=58)
