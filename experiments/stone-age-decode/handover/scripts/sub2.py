import numpy as np, soundfile as sf
y, sr = sf.read('/home/user/sa/audio/sabgm_t1.wav')
BAR=423232/4
def seg(b0,nb,off=0):
    a=int(round((b0-1)*BAR))+off; return y[a:a+int(round(nb*BAR))]
def best(a,b0,nb):
    out=[]
    for off in range(-40,41):
        if int(round((b0-1)*BAR))+off<0: continue
        b=seg(b0,nb,off); n=min(len(a),len(b)); aa=a[:n]; bb=b[:n]
        g=(aa*bb).sum()/(aa*aa).sum(); r=bb-g*aa
        out.append((10*np.log10((r**2).sum()/(bb**2).sum()),off,g))
    return min(out)
for (x,nb,z) in [(1,1,2),(1,1,3),(2,1,4),(1,2,3),(1,1,4),(2,1,3)]:
    print(f"bars {x}(+{nb}) vs {z}: resid dB, off, gain =", best(seg(x,nb),z,nb))
