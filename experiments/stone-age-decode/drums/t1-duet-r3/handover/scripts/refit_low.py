# bars 23-26, below 270 Hz: the low hand drum notes were copied from bars 1-4 and the kick was measured on what was left.
# Here both are measured again on the original itself, each against the original minus everything else that sounds down there.
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, pickle, json, copy
from dlib import *
import synth, lf
x=load(); m=x.mean(1); n=len(m)
D='/home/user/work/d/'
notesA=pickle.load(open(D+'A_stage2.pkl','rb'))['notes']; kn=pickle.load(open(D+'B_known.pkl','rb')); new=pickle.load(open(D+'B_new2.pkl','rb'))
refn={(q['bar'],q['step']):q for q in notesA}
a0=int(pos(23,0))-4000; b0=int(pos(27,0))+4000; sl=slice(a0,b0); LO,HI=30,270
olf=bp(m[a0-8000:b0+8000],LO,HI)[8000:-8000]
f4=int(0.004*SR); fade=0.5*(1+np.cos(np.pi*np.arange(f4)/f4))
def wave(q):
    nn=int(q['dur']*SR)-f4; yy=np.zeros(nn)
    for p in q['partials']: yy+=synth.synth_mode(p,nn)
    yy[-f4:]*=fade; return yy
def put(y,w,tau,sign=1.0):
    a=int(round(tau))-a0; e=min(a+len(w),len(y))
    if e>a>=0: y[a:e]+=sign*w[:e-a]
low=[]
for q in kn['lownotes']:
    if q['bar'] in (23,24,25,26):
        r=refn[tuple(q['ref'])]; low.append(dict(bar=q['bar'],step=q['step'],tau=q['tau'],dur=r['dur'],type=r['type'],partials=copy.deepcopy(r['partials'])))
kick=[dict(q,partials=copy.deepcopy(q['partials'])) for lab in ('B','C') for q in new[lab]['kick']]
other=np.zeros(b0-a0)     # partials of the per-hit voices that reach below 270 Hz
for lab in ('B','C'):
    for h in new[lab]['hits']:
        for p in h['voice']['modes']:
            if np.mean(p['f'])<HI+40: put(other,synth.synth_mode(p,h['voice']['length']),h['tau'])
other=bp(np.concatenate([np.zeros(4000),other,np.zeros(4000)]),LO,HI)[4000:-4000]
def total():
    y=other.copy()
    for q in low+kick: put(y,wave(q),q['tau'])
    return y
def err(y,lab):
    out=[]
    for b in (23,24,25,26):
        a=int(pos(b,0))-a0; e=int(pos(b+1,0))-a0; out.append(10*np.log10(((olf[a:e]-y[a:e])**2).sum()/(olf[a:e]**2).sum()))
    print(lab,'what is left below 270 Hz, relative to the original, dB per bar 23..26:',np.round(out,1)); return float(np.mean(out))
y=total(); e_prev=err(y,'before:')
for it in range(3):
    for q in sorted(low+kick,key=lambda z:z['tau']):
        cur=wave(q); put(y,cur,q['tau'],-1.0)                       # take this note out; the target is the original minus the rest
        a=int(round(q['tau']))-a0; nn=len(cur); seg=(olf-y)[a-PRE:a+nn].copy()
        p0=q['partials'][0]; tt=(np.arange(-PRE,nn))/SR; fg=np.interp(tt,p0['t'],p0['f'])
        kt=np.array(p0['t']); kt=kt[kt<nn/SR-0.001]
        try:
            md,y1=lf.analyse_note(seg,fg,bw=28.0,kn=kt)
            trial=dict(q,partials=[md]+q['partials'][1:]); w2=wave(trial)
            tgt=seg[PRE:PRE+nn]; rest=np.zeros(nn)
            for p in q['partials'][1:]: rest+=synth.synth_mode(p,nn)
            e_old=((tgt-cur[:nn])**2).sum(); e_new=((tgt-w2[:nn])**2).sum()
            if e_new<e_old: q['partials']=trial['partials']; cur=w2
        except Exception as ex: print('skip',q['bar'],q['step'],ex)
        put(y,cur,q['tau'])
    e_now=err(y,'pass %d:'%(it+1))
# what is still left: up to three more gliding partials per beat (the window of each kick note), strongest first, kept only if they pay
added=0
for rnd in range(3):
    for q in kick:
        a=int(round(q['tau']))-a0; nn=int(q['dur']*SR)-f4; r=(olf-y)[a-PRE:a+nn].copy()
        if a-3000<0 or a+nn+3000>len(y): continue
        tc,ftr,atr=lf.track((olf-y)[a-3000:a+nn+3000],fmin=38,fmax=262)
        fg=np.interp(np.arange(a-PRE,a+nn),tc+a-3000,ftr); kt=synth.TK[synth.TK<nn/SR-0.001]
        try: md,y1=lf.analyse_note(r,fg,bw=24.0,kn=kt)
        except Exception as ex: continue
        w=synth.synth_mode(md,nn); w[-f4:]*=fade; tgt=r[PRE:PRE+nn]; e0=(tgt**2).sum(); e1=((tgt-w)**2).sum()
        if e1<0.85*e0: q['partials'].append(md); put(y,w,q['tau']); added+=1
    err(y,'extra partials round %d (%d added so far):'%(rnd+1,added))
pickle.dump(dict(low=low,kick=kick),open(D+'B_low2.pkl','wb'))
