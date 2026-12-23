import numpy as np, librosa, soundfile as sf
y,sr=sf.read('/home/user/sa/audio/sabgm_t1.wav'); BAR=105808
nfft=2048; hop=128
def P(x): return np.abs(librosa.stft(x,n_fft=nfft,hop_length=hop,center=False))**2
f=librosa.fft_frequencies(sr=sr,n_fft=nfft)
def barP(ch,b,nb=2):
    x=y[:,ch] if ch<2 else y.mean(1)
    a=(b-1)*BAR-nfft//2; a=max(a,0); return P(x[a:a+nb*BAR+nfft])
def step_frame(s):  # frame index of swung step s (0..31 over two bars)
    b=s//16; q=s%16; t=b*BAR+(q//2)*13226+(q%2)*7938; return int(t/hop)
bands=[(40,80),(80,160),(160,315),(315,630),(630,1250),(1250,2500),(2500,5000),(5000,8000),(8000,11000)]
def resid(ch,bars,basebar=3):
    B=barP(ch,basebar); R=np.mean([barP(ch,b) for b in bars],axis=0); n=min(B.shape[1],R.shape[1]); return np.maximum(R[:,:n]-B[:,:n],0), R[:,:n], B[:,:n]
def describe(name,Rs,steps,ch=2):
    fr=[max(step_frame(s),2) for s in steps]
    seg=np.mean([Rs[:,i-2:i+60] for i in fr if i+60<=Rs.shape[1]],axis=0)   # 62 frames = 180ms
    e=[]; 
    for lo,hi in bands:
        k=(f>=lo)&(f<hi); band=seg[k].sum(0)
        w=[band[2:10].mean(),band[10:20].mean(),band[20:34].mean(),band[34:60].mean()]   # 0-23ms,23-52,52-93,93-168ms
        e.append(w)
    e=10*np.log10(np.array(e)+1e-12)
    print(f"{name}: band dB at 0-23ms | 23-52 | 52-93 | 93-168ms")
    for (lo,hi),w in zip(bands,e): print(f"   {lo:5d}-{hi:<5d} "+" ".join(f"{v:5.0f}" for v in w))
for nm,bars in (('bars 5,7 (odd)',[5,7]),):
    Rm,_,_=resid(2,bars); describe('beat shaker s4,s8,s12 in '+nm,Rm,[4,8,12,20,24,28])
Rm,_,_=resid(2,[13,15,17,19]); describe('beat shaker s4,s8,s12 in bars 13-20',Rm,[4,8,12,20,24,28])
Rm,_,_=resid(2,[21,23]); describe('beat hit s4,s8,s12 in bars 21-24',Rm,[4,8,12,20,24,28]); describe('offbeat hat s2,s6.. in bars 21-24',Rm,[2,6,10,14,18,22,26,30]); describe('thump s0 in 21-24',Rm,[0,16])
Rm,_,_=resid(2,[25]); describe('maracas steps (odd 16ths) in 25-28',Rm,[1,3,5,7,9,11,13,15,17,19,21,23,25,27,29,31])
# C4 drum modal analysis: right channel residual, hits at 1.00s and 1.81s within bars 21..28
x=y[:,1]; hits=[]
for b in range(21,29):
    for t in (1.00,1.81,0.61): hits.append((b-1)*BAR+int(t*sr))
N=8192; S0=[];S1=[];S2=[]
for h in hits:
    for S,off in ((S0,0.005),(S1,0.065),(S2,0.125)):
        s=x[h+int(off*sr):h+int(off*sr)+N//2]; S.append(np.abs(np.fft.rfft(s*np.hanning(len(s)),N*2))**2)
# base at same positions (bars 3/4)
B0=[]
for b in (3,4,3,4):
    for t in (1.00,1.81,0.61):
        h=(b-1)*BAR+int(t*sr); s=x[h+int(0.005*sr):h+int(0.005*sr)+N//2]; B0.append(np.abs(np.fft.rfft(s*np.hanning(len(s)),N*2))**2)
S0=np.mean(S0,0);S1=np.mean(S1,0);S2=np.mean(S2,0);B0=np.mean(B0,0); ff=np.fft.rfftfreq(N*2,1/sr)
R0=np.maximum(S0-B0,0)
k=(ff>150)&(ff<3000); idx=np.where(k)[0]
pk=[i for i in idx if R0[i]>R0[i-1] and R0[i]>=R0[i+1] and R0[i]>R0[idx].max()*0.01]
pk=sorted(pk,key=lambda i:-R0[i])[:10]
print("C4 drum partials: freq Hz, level dB rel strongest, decay dB per 60 ms (1st, 2nd interval)")
for i in sorted(pk):
    l0=10*np.log10(S0[i-2:i+3].sum()); l1=10*np.log10(S1[i-2:i+3].sum()); l2=10*np.log10(S2[i-2:i+3].sum())
    print(f"   {ff[i]:7.1f}  {10*np.log10(R0[i]/R0[pk[0]]):5.1f}   {l0-l1:5.1f} {l1-l2:5.1f}")
