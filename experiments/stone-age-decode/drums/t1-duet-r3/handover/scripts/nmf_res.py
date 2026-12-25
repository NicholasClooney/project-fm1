# plain spectral NMF of what is left in bars 21-28 (200-3000 Hz): each component = one set of partials that sound together
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, soundfile as sf, pickle, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from dlib import *
r,_=sf.read('/home/user/work/d/GAME_AUDIO_resid_b.wav'); K=int(sys.argv[1]); NF=4096; HOP=128
a=int(pos(21,0))-2000; b=min(int(pos(29,0)),len(r)); seg=r[a:b]
f,t,Z=ss.stft(seg,SR,nperseg=NF,noverlap=NF-HOP,boundary='zeros'); k=(f>=200)&(f<=3000); V=np.abs(Z[k])+1e-7; fr=f[k]
rng=np.random.default_rng(int(sys.argv[2])); F,N=V.shape; W=rng.random((F,K))+0.1; H=rng.random((K,N))+0.1
for it in range(400):
    R=W@H+1e-9; H*=(W.T@(V/R))/(W.sum(0)[:,None]+0.02*1)
    R=W@H+1e-9; W*=((V/R)@H.T)/(H.sum(1)[None,:]+1e-9)
    s=W.sum(0); W/=s; H*=s[:,None]
R=W@H; print('KL',float((V*np.log(V/(R+1e-9))-V+R).sum()))
order=np.argsort(-H.sum(1)); W=W[:,order]; H=H[order]
tt=t*SR+a
for j in range(K):
    pk,_=ss.find_peaks(W[:,j],height=W[:,j].max()*0.12,distance=2); pk=pk[np.argsort(-W[pk,j])][:7]
    # onsets of the activation: where on the grid
    h=H[j]; d=np.diff(np.convolve(h,np.ones(3)/3,'same'),prepend=0); op,_=ss.find_peaks(d,height=d.max()*0.25,distance=int(0.07*SR/HOP))
    steps={}
    for o in op:
        bb,s_,off=barstep(tt[o]-900); steps.setdefault(('o' if bb%2 else 'e')+str(s_),[]).append(h[min(o+6,N-1)])
    print(f"c{j}: share {H[j].sum()/H.sum()*100:4.1f}% partials "+' '.join(f"{fr[p]:.0f}({20*np.log10(W[p,j]/W[:,j].max()):.0f})" for p in sorted(pk))+' | hits '+' '.join(f"{k_}x{len(v)}" for k_,v in sorted(steps.items(),key=lambda kv:(kv[0][0]!='o',int(kv[0][1:])))))
pickle.dump(dict(W=W,H=H,fr=fr,tt=tt),open('/home/user/work/d/nmf_res.pkl','wb'))
fig,ax=plt.subplots(K,1,figsize=(24,1.3*K),sharex=True)
for j in range(K):
    ax[j].plot(tt,H[j],lw=0.7); ax[j].set_ylabel(f'c{j}',rotation=0)
    for bar in range(21,25):
        for s_ in range(16): ax[j].axvline(pos(bar,s_),color='r' if s_==0 else 'gray',lw=0.6 if s_==0 else 0.25)
    ax[j].set_xlim(pos(21,0)-2000,pos(25,0))
plt.tight_layout(); plt.savefig('/home/user/work/d/nmf_res_H.png',dpi=55)
