import sys, numpy as np, librosa, soundfile as sf
# track strongest peak within freq band over time (short window): glide.py t0 t1 flo fhi [nfft]
t0=float(sys.argv[1]); t1=float(sys.argv[2]); flo=float(sys.argv[3]); fhi=float(sys.argv[4]); nfft=int(sys.argv[5]) if len(sys.argv)>5 else 4096
y,sr=sf.read('/home/user/sa/audio/sabgm_t1.wav'); m=y.mean(1)
pad=16384
out=[]
for t in np.arange(t0,t1,0.02):
    a=int(t*sr)-nfft//2
    if a<0: continue
    x=m[a:a+nfft]*np.hanning(nfft)
    S=np.abs(np.fft.rfft(x,pad)); f=np.fft.rfftfreq(pad,1/sr)
    k=(f>=flo)&(f<=fhi); i=np.argmax(S[k]); out.append((t,f[k][i],20*np.log10(S[k][i]+1e-9)))
print(" ".join(f"{t:.2f}:{fr:.0f}({a:.0f})" for t,fr,a in out))
