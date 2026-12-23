import numpy as np, soundfile as sf, scipy.signal as ss
y, sr = sf.read('/home/user/sa/audio/sabgm_t1.wav')
N=int(round(9.6*sr))
A=y[:N]
for k in range(1,7):
    B=y[k*N:(k+1)*N]
    if len(B)<N: A2=A[:len(B)]
    else: A2=A
    # fine lag search via xcorr on mono
    a=A2.mean(1); b=B.mean(1)
    n=len(a); 
    X=np.fft.rfft(a, 2*n); Y=np.fft.rfft(b,2*n)
    c=np.fft.irfft(np.conj(X)*Y)
    lag=np.argmax(c); 
    if lag>n: lag-=2*n
    # high freq only residual (drums hf) for alignment check
    def resid(lag):
        if lag>=0: aa=A2[:len(A2)-lag]; bb=B[lag:]
        else: aa=A2[-lag:]; bb=B[:len(B)+lag]
        g=(aa*bb).sum()/(aa*aa).sum()
        r=bb-g*aa
        return g, 10*np.log10((r**2).sum()/(bb**2).sum())
    g,rdb=resid(lag)
    print(f"loop {k}: lag={lag} samples gain={g:.3f} residual={rdb:.1f} dB rel to segment; corr peak={c[lag]/np.sqrt((a*a).sum()*(b*b).sum()):.3f}")
# also bar-level: is bar 3 == bar 1?
M=int(round(2.4*sr))
for i,j in [(0,1),(0,2),(1,3),(0,4)]:
    a=y[i*M:(i+1)*M]; b=y[j*M:(j+1)*M]; g=(a*b).sum()/(a*a).sum(); r=b-g*a
    print(f"bar{i+1} vs bar{j+1}: gain {g:.3f} resid {10*np.log10((r**2).sum()/(b**2).sum()):.1f} dB")
