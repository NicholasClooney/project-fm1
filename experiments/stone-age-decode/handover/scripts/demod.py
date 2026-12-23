import sys, numpy as np, soundfile as sf, scipy.signal as ss
f0=float(sys.argv[1]); bar=int(sys.argv[2]); ch=sys.argv[3]; bw=float(sys.argv[4]); nb=float(sys.argv[5]) if len(sys.argv)>5 else 1
BAR=423232/4/44100
y,sr=sf.read('/home/user/sa/audio/sabgm_t1.wav')
x={'l':y[:,0],'r':y[:,1],'m':y.mean(1),'s':(y[:,0]-y[:,1])/2}[ch]
a=int(((bar-1)*BAR-0.1)*sr); a=max(a,0); b=int(((bar-1+nb)*BAR+0.1)*sr)
seg=x[a:b]; t=np.arange(len(seg))/sr
z=seg*np.exp(-2j*np.pi*f0*t)
sos=ss.butter(4,bw/(sr/2),output='sos'); zz=ss.sosfiltfilt(sos,z)
env=20*np.log10(np.abs(zz)+1e-6)
env-=env.max()
tt=a/sr+t-(bar-1)*BAR
# print onsets: local rises
step=int(0.005*sr); e=env[::step]; ts=tt[::step]
d=e[4:]-e[:-4]
on=[]
for i in range(1,len(d)-1):
    if d[i]>6 and d[i]>=d[i-1] and d[i]>d[i+1] and e[i+4:i+10].max()>-25:
        # refine: time of steepest slope
        on.append((ts[i+2],e[i+4:i+10].max()))
m=[]
for t0,l in on:
    if m and t0-m[-1][0]<0.04: 
        if l>m[-1][1]: m[-1]=(m[-1][0],l)
        continue
    m.append((t0,l))
print(" ".join(f"{t0:.3f}({l:.0f})" for t0,l in m))
