import sys, numpy as np, librosa, soundfile as sf
# narrowband onset pattern: hits.py flo fhi chan(l/r/m) b0 b1 thr
flo=float(sys.argv[1]); fhi=float(sys.argv[2]); ch=sys.argv[3]; b0=int(sys.argv[4]); b1=int(sys.argv[5]); thr=float(sys.argv[6])
BAR=423232/4/44100; sw=0.18
y,sr=sf.read('/home/user/sa/audio/sabgm_t1.wav')
x={'l':y[:,0],'r':y[:,1],'m':y.mean(1),'s':(y[:,0]-y[:,1])/2,'R':y[:,1]-0.2*y[:,0]}[ch]
nfft=2048; hop=128
S=np.abs(librosa.stft(x,n_fft=nfft,hop_length=hop)); f=librosa.fft_frequencies(sr=sr,n_fft=nfft)
e=S[(f>=flo)&(f<=fhi)].max(0); ref=np.percentile(e,99.5)
db=20*np.log10(e/ref+1e-6)
d=np.diff(np.maximum(db,-50)); 
def pos(t):
    bb=int(t//BAR); r=t-bb*BAR; q=int(r//0.3); xx=r-q*0.3
    return bb+1, q*2+(xx/sw if xx<sw else 1+(xx-sw)/(0.3-sw))
# onset: rise of >thr dB within 5 frames
rise=db[5:]-db[:-5]
pk=[i for i in range(1,len(rise)-1) if rise[i]>thr and rise[i]>=rise[i-1] and rise[i]>rise[i+1]]
# merge within 40ms
out=[]; last=-1
for i in pk:
    t=(i+3)*hop/sr - 0.012
    if out and t-out[-1][0]<0.05:
        if rise[i]>out[-1][2]: out[-1]=(t,db[i+5:i+12].max(),rise[i])
        continue
    out.append((t,db[i+5:i+12].max(),rise[i]))
cur=None
for t,lv,r in out:
    bb,s=pos(t)
    if bb<b0 or bb>b1 or lv<-30: continue
    if bb!=cur: print(f"\nbar {bb}:",end=' '); cur=bb
    print(f"{s:.1f}({lv:.0f})",end=' ')
print()
