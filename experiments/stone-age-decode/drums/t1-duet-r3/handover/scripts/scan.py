import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, pickle
from dlib import *
import kit
from kit import REF, m
d=pickle.load(open('/home/user/work/d/kitA.pkl','rb')); SN=d['SN']; REFON=d['REFON']
CORE={'slap':(650,2600),'conga':(320,420),'congaT':(265,1500),'tomd':(250,1250),'ringa':(480,1100),'ringb':(480,1100)}
def scan(name,a,b,lead=0.05,thr=0.6,core=True):
    lo,hi=CORE[name] if core else REF[name][2:4]; y=bp(m,lo,hi)
    bar,st=REF[name][:2]; on=REFON[name]; L=PRE+int(lead*SR); w=y[on-PRE:on-PRE+L].copy(); w[-200:]*=0.5*(1+np.cos(np.pi*np.arange(200)/200))
    seg=y[a:b+L]; c=ss.correlate(seg,w,'valid'); e=np.sqrt(np.maximum(ss.correlate(seg**2,np.ones(L),'valid'),1e-14)*(w**2).sum()); nc=c/e
    pk,_=ss.find_peaks(nc,height=thr,distance=int(0.02*SR)); out=[]
    off=on-pos(bar,st)
    for k in pk:
        g=c[k]/(w**2).sum(); d_=0.5*(c[k-1]-c[k+1])/(c[k-1]-2*c[k]+c[k+1]+1e-20); tau=a+k+d_+PRE
        bb,s_,o_=barstep(tau-off); out.append(dict(sound=name,bar=bb,step=s_,off=float(o_),tau=float(tau),gain=float(g),ncc=float(nc[k])))
    return out
if __name__=='__main__':
    bars=[int(v) for v in sys.argv[1].split(',')]; thr=float(sys.argv[2])
    for name in CORE:
        E=scan(name,int(pos(bars[0],0)),int(pos(bars[-1]+1,0)),thr=thr)
        print(name,'|',' '.join(f"b{e['bar']}s{e['step']}{e['off']/SR*1000:+.0f}ms:{20*np.log10(max(e['gain'],1e-6)):+.1f}/{e['ncc']:.2f}" for e in E))
