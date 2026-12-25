import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from dlib import *
x=load(); m=x.mean(1)
import os, soundfile as sf
if os.environ.get('SRC'): m=sf.read(os.environ['SRC'])[0]
bars=[int(v) for v in sys.argv[1].split(',')]; fmax=float(sys.argv[2]); nfft=int(sys.argv[3]); out=sys.argv[4]
fig,ax=plt.subplots(len(bars),1,figsize=(24,6.2*len(bars)))
ax=np.atleast_1d(ax)
for a,b in zip(ax,bars):
    s0=int(pos(b,0))-2000; s1=int(pos(b+1,0))+2000; seg=m[max(s0,0):s1]
    f,t,Z=ss.stft(seg,SR,nperseg=nfft,noverlap=nfft-64,boundary='zeros'); P=20*np.log10(np.abs(Z)+1e-7)
    k=f<=fmax
    a.pcolormesh(t*SR+max(s0,0),f[k],P[k],vmin=P[k].max()-62,vmax=P[k].max()-2,cmap='magma',shading='auto')
    for s in range(16):
        p=pos(b,s); a.axvline(p,color='c',lw=0.6,alpha=0.8); a.text(p+150,fmax*0.96,str(s),color='w',fontsize=12)
    a.set_xlim(max(s0,0),s1); a.set_ylabel(f'bar {b}')
    a.set_yticks(np.arange(0,fmax+1,fmax/15))
    a.grid(axis='y',color='w',alpha=0.15,lw=0.4)
plt.tight_layout(); plt.savefig(out,dpi=60)
