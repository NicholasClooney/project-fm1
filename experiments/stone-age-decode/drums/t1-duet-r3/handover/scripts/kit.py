# t1 drum kit, built sound by sound from the cleanest hit of each sound in the drum-only bars.
# Everything written to the kit file is parameters (partials, noise bands, levels, times): no audio.
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, json, pickle
from dlib import *
import synth
x=load(); m=x.mean(1); n=len(m)
def onset_near(y,p,before=700,after=700,sm=48):
    a=max(int(p)-before,0); seg=np.abs(y[a:int(p)+after+sm]); env=np.convolve(seg,np.ones(sm)/sm,'same'); return a+int(np.argmax(np.diff(env[:before+after])))
def snippet(y,on,length,fade=0.012):
    L=int(length*SR)+PRE; s=y[on-PRE:on-PRE+L].copy(); f=int(fade*SR); s[-f:]*=0.5*(1+np.cos(np.pi*np.arange(f)/f)); s[:PRE//2]*=np.linspace(0,1,PRE//2); return s
# reference hits: name -> (bar, step, band lo, hi, free length s before the next hit in that band, max partials, partial fmax)
CORE={'slap':(650,2600),'conga':(320,420),'congaT':(265,1500),'tomd':(250,1250),'ringa':(480,1100),'ringb':(480,1100),'hat':(3500,11500)}
REF={
 'slap':  (1,1, 300,11500,0.10,8,3000),
 'conga': (1,6, 265,3000,0.165,6,1600),
 'congaT':(2,14,265,3000,0.068,6,1600),
 'tomd':  (1,14,265,3000,0.165,8,1600),
 'ringa': (1,9, 300,11500,0.112,10,3000),
 'ringb': (2,7, 440,11500,0.27,8,3000),
 'hat':   (1,2, 1500,11500,0.075,24,11000),
 'thud_plain':(1,11,300,3000,0.10,0,0),
 'thud_swoop':(1,4,300,3000,0.12,0,0),
 'thud_glide':(2,0,300,3000,0.12,0,0),
}
def build_voice(name,verbose=True):
    bar,st,lo,hi,length,nm,fmx=REF[name]; y=bp(m,lo,hi); on=onset_near(bp(m,lo,hi if name in('slap','hat') else min(hi,3000)),pos(bar,st)); s=snippet(y,on,length)
    v=synth.analyse(s,nmodes=nm,fmin=lo*1.08,fmax=fmx,min_rel_db=-36,band=(lo,hi))
    v['band']=[lo,hi]; v['ref']=[bar,st]; v['ref_onset']=int(on)
    # the hit rings on past the analysed stretch: let each partial keep its last decay rate, and the voice last long enough to get 60 dB down
    v['length']=int(max(len(s)-PRE,0.6*SR if name in('conga','congaT','tomd','ringa','ringb') else len(s)-PRE))
    yv=np.zeros(len(s)); yv[PRE:]=synth.synth(v,n=len(s)-PRE)
    if verbose: print(f"{name}: ref bar {bar} step {st} onset {on} ({on-pos(bar,st):+.0f} from grid), {len(v['modes'])} partials at "+' '.join(f"{np.median(md['f']):.0f}" for md in sorted(v['modes'],key=lambda q:np.median(q['f'])))+f" Hz | distance {synth.distance(s,yv):.2f} dB (silence {synth.distance(s,np.zeros(len(s))):.1f}) | energy synth/hit {10*np.log10((yv**2).sum()/(s**2).sum()):+.2f} dB, partials alone {10*np.log10(sum((synth.synth_mode(q,len(s)-PRE)**2).sum() for q in v['modes'])/(s**2).sum()+1e-9):+.1f} dB")
    return v,s,yv
def noise_sub(v,other,gain_db,shift=0.0):
    "remove another voice's noise share from this voice's noise bands (power domain)"
    ob={(b['lo'],b['hi']):b for b in other['noise']}
    for b in v['noise']:
        o=ob.get((b['lo'],b['hi']))
        if o is None: continue
        od=np.interp(np.array(b['t'])-shift,o['t'],o['db'],left=-140,right=-140)+gain_db
        p=10**(np.array(b['db'])/10)-10**(od/10); b['db']=[float(v_) for v_ in 10*np.log10(np.maximum(p,10**(np.array(b['db'])/10)*0.02))]
def match(name,snip,bars,steps=range(16),lead=0.06,thr=0.5,extra=()):
    "find the reference hit elsewhere: normalised correlation of its first 60 ms (in its band) around each grid step; returns events with time and gain"
    bar,st,lo,hi=REF[name][:4]; y=bp(m,lo,hi); L=PRE+int(lead*SR); w=snip[:L]*np.concatenate([np.ones(L-200),0.5*(1+np.cos(np.pi*np.arange(200)/200))]); out=[]
    off=REFON[name]-pos(bar,st)
    cands=[(b,s,pos(b,s)+off) for b in bars for s in steps]+[(b,s,p) for b,s,p in extra]
    for b,s,p in cands:
        a=int(p)-PRE-260; seg=y[a:a+L+520]
        if a<0 or len(seg)<L+520: continue
        c=ss.correlate(seg,w,'valid'); e=np.sqrt(np.maximum(ss.correlate(seg**2,np.ones(L),'valid'),1e-14)*(w**2).sum()); nc=c/e; k=int(np.argmax(nc))
        if nc[k]>=thr:
            g=c[k]/(w**2).sum()
            # sub-sample time by parabola on the correlation
            if 0<k<len(c)-1: d=0.5*(c[k-1]-c[k+1])/(c[k-1]-2*c[k]+c[k+1]+1e-20)
            else: d=0
            out.append(dict(sound=name,bar=b,step=s,tau=float(a+k+d+PRE),gain=float(g),ncc=float(nc[k])))
    return out
if __name__=='__main__':
    K={}; SN={}; REFON={}
    for name in REF:
        v,s,yv=build_voice(name); K[name]=v; SN[name]=s; REFON[name]=v['ref_onset']
    noise_sub(K['ringa'],K['thud_plain'],0.0); noise_sub(K['ringb'],K['thud_plain'],0.0)
    yh=bp(m,3500,11500); offh=REFON['hat']-pos(*REF['hat'][:2])
    for nm_,lv in (('ringa',-7.9),('ringb',-7.9)):
        ho=onset_near(yh,pos(*REF[nm_][:2])+offh,before=300,after=300,sm=32); sh=(ho-REFON[nm_])/SR
        print('  hi-hat under',nm_,'starts %+.1f ms from it'%(sh*1000)); noise_sub(K[nm_],K['hat'],lv,shift=sh)
    pickle.dump(dict(K=K,SN=SN,REFON=REFON),open('/home/user/work/d/kitA.pkl','wb'))
