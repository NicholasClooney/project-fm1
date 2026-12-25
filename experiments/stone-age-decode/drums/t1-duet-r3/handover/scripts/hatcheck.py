import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss
from dlib import *
x=load(); m=x.mean(1)
lo=float(sys.argv[1]); hi=float(sys.argv[2]); win=float(sys.argv[3]); bars=[int(v) for v in sys.argv[4].split(',')]
H=bp(m,lo,hi); UP=8
hits=[]
for b in bars:
    for s in range(16):
        p=max(int(pos(b,s)),500); seg=H[p-500:p+int(win*SR)+700]
        env=np.convolve(np.abs(seg),np.ones(32)/32,'same'); k=np.argmax(np.diff(env[:1400]))  # onset
        a=p-500+k-60; cut=H[a:a+int(win*SR)]; lvl=10*np.log10((cut**2).mean()+1e-12)
        hits.append((b,s,a,cut,lvl))
lv=np.array([h[4] for h in hits]); print('levels dB by step (bar rows):')
for i,b in enumerate(bars): print(b,' '.join(f'{v:5.1f}' for v in lv[i*16:(i+1)*16]))
def xc(a,b):
    A=ss.resample(a*np.hanning(len(a))**0.25,len(a)*UP); B=ss.resample(b*np.hanning(len(b))**0.25,len(b)*UP)
    c=ss.correlate(A,B,'full'); mid=len(B)-1; c=c[mid-200*UP:mid+200*UP+1]; k=np.argmax(c)
    return c[k]/np.sqrt((A**2).sum()*(B**2).sum()), (k-200*UP)/UP
sel=[i for i in range(len(hits)) if lv[i]>lv.max()-float(sys.argv[5])]
print('selected',[(hits[i][0],hits[i][1]) for i in sel])
C=np.array([[xc(hits[i][3],hits[j][3])[0] for j in sel] for i in sel])
np.set_printoptions(linewidth=250,precision=2,suppress=True); print(C)
