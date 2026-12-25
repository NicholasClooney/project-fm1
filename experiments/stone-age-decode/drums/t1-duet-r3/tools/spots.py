# M100: level at the nine spots of the Duet finding (bars 5-12), rebuild minus original, each sound's own band, 70 ms after the step.
# usage: python -I spots.py <kit.json> <original.wav> <name=render.wav> ...
import sys, json, numpy as np, soundfile as sf, scipy.signal as ss
SR=44100; BAR=105808; step=lambda s:(s//2)*13226+(s%2)*7938
kit=json.load(open(sys.argv[1])); orig=sf.read(sys.argv[2])[0].mean(1)
R=[(a.split('=')[0],sf.read(a.split('=')[1])[0].mean(1)) for a in sys.argv[3:]]
SP=[('tomd','even',2),('tomd','odd',14),('conga','even',6),('conga','odd',12),('slap','odd',15),('slap','even',1),('ringb','even',7),('ringb','odd',10)]
def lev(x,v,bar,s):
    lo,hi=kit['voices'][v]['band']; sos=ss.butter(4,[lo,min(hi,20000)],'bp',fs=SR,output='sos')
    a=(bar-1)*BAR+step(s); seg=ss.sosfiltfilt(sos,x[a-4410:a+8820])[4410:4410+int(0.07*SR)]; return 10*np.log10((seg**2).mean()+1e-20)
print('voice band parity step(0-based): '+' | '.join(n+' minus original, dB, mean over the four bars (min..max)' for n,_ in R))
for v,par,s in SP:
    bars=[b for b in range(5,13) if (b%2==0)==(par=='even')]; out=[]
    for n,x in R:
        d=[lev(x,v,b,s)-lev(orig,v,b,s) for b in bars]; out.append('%+5.1f (%+.1f..%+.1f)'%(np.mean(d),min(d),max(d)))
    print('%-6s %s %-4s s%-2d: '%(v,kit['voices'][v]['band'],par,s)+' | '.join(out))
