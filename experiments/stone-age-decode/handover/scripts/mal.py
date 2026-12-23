import sys, numpy as np, soundfile as sf
BAR=105808; sr=44100; N=2048; PAD=16384; f=np.fft.rfftfreq(PAD,1/sr)
hz=lambda n:440*2**((n-69)/12)
strikes=[('B5',83,0.0,5.42),('C#6',85,0.2,5.42),('A5',81,0.6,5.42),('G#5',80,0.8,5.42),('B5c',83,1.0,5.42),('A5b',81,1.2,5.42),('F#5',78,1.4,5.48),('E5',76,1.6,5.49),('D5roll',74,1.8,5.82),('D5roll2',74,2.1,5.82)]
def meas(path):
    o,_=sf.read(path); o=o.mean(1); out={}
    def P(b,t):
        a=(b-1)*BAR+int(t*sr); s=o[a:a+N]; return np.abs(np.fft.rfft(s*np.hanning(N),PAD))**2
    for nm,n,t,r in strikes:
        t0=t+0.012; R0=np.maximum((P(9,t0)+P(11,t0))/2-(P(5,t0)+P(7,t0))/2,0); f0=hz(n)
        lv=lambda x: 10*np.log10(R0[(f>f0*x*0.985)&(f<f0*x*1.015)].max()+1e-12)
        out[nm]=(lv(1.0),lv(3.04),lv(r))
    return out
A=meas('/home/user/sa/audio/sabgm_t1.wav'); B=meas(sys.argv[1])
print("strike: fundamental render-orig dB | 3.04x partial | bright partial")
for k in A: print(f"  {k:8s} {B[k][0]-A[k][0]:+5.1f} | {B[k][1]-A[k][1]:+5.1f} | {B[k][2]-A[k][2]:+5.1f}")
