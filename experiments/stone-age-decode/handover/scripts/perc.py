import sys, numpy as np, librosa, soundfile as sf, pickle
from scipy.cluster.hierarchy import linkage, fcluster
wav=sys.argv[1]; b0=int(sys.argv[2]); b1=int(sys.argv[3]); thr=float(sys.argv[4]); delta=float(sys.argv[5])
BAR=423232/4/44100; sw=0.18
y, sr = sf.read(wav); M=y.mean(1); L=y[:,0]; R=y[:,1]
a=int((b0-1)*BAR*sr); b=int(b1*BAR*sr)
hop=128; nfft=1024
def st(x): return np.abs(librosa.stft(x[a:b+sr//2],n_fft=nfft,hop_length=hop))
S=st(M); SL=st(L); SR=st(R)
mel=librosa.filters.mel(sr=sr,n_fft=nfft,n_mels=48,fmin=40,fmax=11000)
ML=np.log1p(200*(mel@S)); 
flux=np.maximum(0,np.diff(ML,axis=1)).sum(0)
pk=librosa.util.peak_pick(flux,pre_max=5,post_max=5,pre_avg=25,post_avg=25,delta=delta,wait=6)
feats=[]; info=[]
melL=mel@SL; melR=mel@SR; melM=mel@S
for p in [q for q in pk if 1<=q<S.shape[1]-31]:
    pre=melM[:,max(0,p-4):max(p,1)].mean(1)
    e1=np.maximum(melM[:,p+1:p+12].mean(1)-pre,0); e2=np.maximum(melM[:,p+12:p+30].mean(1)-pre,0)
    v=np.concatenate([np.log1p(300*e1),0.7*np.log1p(300*e2)])
    preL=melL[:,max(0,p-4):max(p,1)].mean(1); preR=melR[:,max(0,p-4):max(p,1)].mean(1)
    dl=np.maximum(melL[:,p+1:p+12].mean(1)-preL,0); dr=np.maximum(melR[:,p+1:p+12].mean(1)-preR,0)
    pan=(dl.sum()-dr.sum())/(dl.sum()+dr.sum()+1e-9)
    t=a/sr+(p+1)*hop/sr
    if not np.isfinite(v).all() or np.linalg.norm(v)<1e-6: continue
    feats.append(v/ (np.linalg.norm(v)+1e-9)); info.append((t,float(np.log1p(300*e1).sum()),pan,e1))
F=np.array(feats)
Z=linkage(F,'average',metric='cosine'); lab=fcluster(Z,thr,'distance')
# order labels by frequency centroid
cent={}
mf=librosa.mel_frequencies(n_mels=48,fmin=40,fmax=11000)
for l in set(lab):
    e=np.mean([info[i][3] for i in range(len(lab)) if lab[i]==l],axis=0); cent[l]=(e*mf).sum()/e.sum()
order=sorted(cent,key=cent.get); name={l:chr(65+i) if i<26 else chr(97+i-26) for i,l in enumerate(order)}
def pos(t):
    bb=int(t//BAR); r=t-bb*BAR; e=int(r//0.3); x=r-e*0.3
    return bb+1, e*2+(x/sw if x<sw else 1+(x-sw)/(0.3-sw))
print("clusters (label: n, centroid Hz, mean pan, mean strength, top mel peaks Hz):")
for l in order:
    idx=[i for i in range(len(lab)) if lab[i]==l]
    e=np.mean([info[i][3] for i in idx],axis=0); top=np.argsort(e)[::-1][:4]
    print(f"  {name[l]}: n={len(idx)} cent={cent[l]:.0f} pan={np.mean([info[i][2] for i in idx]):+.2f} str={np.mean([info[i][1] for i in idx]):.0f} peaks={[int(mf[k]) for k in top]}")
cur=None
for i,(t,s,pan,_) in enumerate(info):
    bb,stp=pos(t+0.008)
    if bb!=cur: print(f"\nbar {bb}:",end=' '); cur=bb
    print(f"{stp:.1f}{name[lab[i]]}{int(s/10)}",end=' ')
print()
pickle.dump(dict(info=[(t,s,p) for t,s,p,_ in info],lab=[name[l] for l in lab]),open('/home/user/sa/out/t1/perc.pkl','wb'))
