# is the mallet's pulse two detuned voices? high-resolution spectrum of long notes, and the pulse per stereo channel
import sys; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
O=orig(); o=O.mean(1); ref=20*np.log10(np.sqrt((o[:N]**2).mean()))
for bar,beat,m,ln in [(13,1.0,84,2.0),(17,1.0,84,2.0),(14,1.0,72,1.6),(19,1.0,72,1.9),(15,1.0,76,1.9),(18,1.3,76,1.6)]:
    s=pos(bar,beat)+int(0.06*SR); L=int(ln*BEAT); 
    print(f'== bar {bar} {nn(m)} {ln} beats')
    for nm,x in (('mid',o),('left',O[:,0]),('right',O[:,1])):
        seg=x[s:s+L]; n=1<<20; X=20*np.log10(np.abs(np.fft.rfft(seg*np.hanning(L),n))/(L/4)+1e-9)-ref; fr=np.fft.rfftfreq(n,1/SR); sel=(fr>hz(m-0.6))&(fr<hz(m+0.6)); Xs=X[sel]; f=fr[sel]
        idx=[i for i in range(1,len(Xs)-1) if Xs[i]>Xs[i-1] and Xs[i]>=Xs[i+1] and Xs[i]>Xs.max()-12]; 
        e=db(het(x[s-SR//2:s+L+SR//2],hz(m)*2**(4/1200),14))[SR//2:-SR//2:int(0.04*SR)]-ref
        print(f'  {nm:5s} peaks: '+', '.join(f'{f[i]:.1f} Hz ({1200*np.log2(f[i]/hz(m)):+.0f} c) {Xs[i]:.0f} dB' for i in idx)+f'   (resolution {2*SR/L:.1f} Hz)')
        if nm=='mid': print('        level every 40 ms: '+' '.join(f'{v:.0f}' for v in e))
