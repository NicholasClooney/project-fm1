# bars 21-28, second pass: (1) trim each new hit per band so known + new adds up to the original,
# (2) give every partial, noise band and kick note its left/right placement, (3) render bars 21-28 in stereo and compare.
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, pickle, soundfile as sf, zlib, copy
from dlib import *
import synth, build_b
x=load(); m=x.mean(1); n=len(m)
resS,_=sf.read('/home/user/work/d/GAME_AUDIO_resid_b_st.wav')
d=pickle.load(open('/home/user/work/d/kitA.pkl','rb')); REFON=d['REFON']
sA2=pickle.load(open('/home/user/work/d/A_stage2.pkl','rb')); K=sA2['K']; notesA=sA2['notes']
PAN=pickle.load(open('/home/user/work/d/A_stereo.pkl','rb'))['PAN']
kn=pickle.load(open('/home/user/work/d/B_known.pkl','rb')); new=pickle.load(open('/home/user/work/d/B_new.pkl','rb'))
wav={}; SEEDS=pickle.load(open('/home/user/work/d/A_seeds.pkl','rb'))
def vw(name):
    if name not in wav: wav[name]=synth.synth(K[name],n=K[name]['length'],seed=SEEDS[name])
    return wav[name]
def place(Y,w,tau,g,pan=(1.0,1.0)):
    a=int(round(tau)); e=min(a+len(w),len(Y))
    if e>a>=0:
        if Y.ndim==1: Y[a:e]+=g*w[:e-a]
        else: Y[a:e,0]+=g*pan[0]*w[:e-a]; Y[a:e,1]+=g*pan[1]*w[:e-a]
def known_layer(stereo=True):
    Y=np.zeros((n,2)) if stereo else np.zeros(n)
    for e in kn['ev']: place(Y,vw(e['sound']),e['tau'],e['gain'],PAN[e['sound']])
    refn={(q['bar'],q['step']):q for q in notesA}
    for q in kn['lownotes']:
        r=refn[tuple(q['ref'])]; nn=int(r['dur']*SR)-int(0.004*SR); f_=int(0.004*SR); yy=np.zeros(nn)
        for p in r['partials']: yy+=synth.synth_mode(p,nn)
        yy[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_)); place(Y,yy,q['tau'],1.0,PAN['low'])
        name='thud_'+r['type']; rn=min(notesA,key=lambda z:abs(z['tau']-REFON[name])); place(Y,vw(name),q['tau']+(REFON[name]-rn['tau']),1.0,PAN[name])
    return Y
def note_wave(q):
    nn=int(q['dur']*SR)-int(0.004*SR); f_=int(0.004*SR); yy=np.zeros(nn)
    for p in q['partials']: yy+=synth.synth_mode(p,nn)
    yy[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_)); return yy
def render_new(P,shift=0.0,seed0=11):
    Y=np.zeros((n,2))
    for i,h in enumerate(P['hits']):
        v=h['voice']; w=synth.synth_stereo(v,n=v['length'],seed=seed0+i); a=int(round(h['tau']+shift)); e=min(a+len(w),n)
        if e>a>=0: Y[a:e]+=w[:e-a]
    for q in P['kick']: place(Y,note_wave(q),q['tau']+shift,1.0,q.get('pan',(1.0,1.0)))
    return Y
def amp2pan(aL,aR):
    s=aL+aR
    if s<=0: return (1.0,1.0)
    p=float(np.clip(2*aL/s,0.15,1.85)); return (p,2.0-p)
if __name__=='__main__':
    base=known_layer(stereo=False)
    for lab in ('B','C'):
        P=new[lab]; bars=P['bars']; a0=int(pos(bars[0],0))-150; b0=int(pos(bars[-1]+1,0))-150
        hits=P['hits']
        # ---- (1) per-hit, per-band level trim
        kick=build_b.render_notes(P['kick']); ynew=build_b.render_hits(hits)
        sl=slice(a0-8000,b0+8000)
        fo=[bp(m[sl],lo,hi) for lo,hi in BANDS]; fb=[bp((base+kick)[sl],lo,hi) for lo,hi in BANDS]; fn=[bp(ynew[sl],lo,hi) for lo,hi in BANDS]
        trims=[]
        for i,h in enumerate(hits):
            t0=int(h['tau'])-PRE-sl.start; t1=(int(hits[i+1]['tau']) if i+1<len(hits) else b0)-PRE-sl.start
            for bi,(lo,hi) in enumerate(BANDS):
                if hi<=220: continue
                Eo=(fo[bi][t0:t1]**2).sum(); Eb=(fb[bi][t0:t1]**2).sum(); En=(fn[bi][t0:t1]**2).sum()
                if En<=1e-9*max(Eo,1e-12): continue
                g=10*np.log10(np.clip((Eo-Eb)/En,0.1,2.5)); g=float(np.clip(0.8*g,-8,3)); trims.append(g)
                for q in h['voice']['modes']:
                    if lo<=np.mean(q['f'])<hi: q['a_db']=[v+g for v in q['a_db']]
                for nb in h['voice']['noise']:
                    if lo<=np.sqrt(nb['lo']*nb['hi'])<hi: nb['db']=[v+g for v in nb['db']]
        print(lab,'level trims dB: median %.1f, 10%%..90%% %.1f..%.1f'%(np.median(trims),np.percentile(trims,10),np.percentile(trims,90)))
        # ---- (2) left/right placement from what is left in each channel
        R=resS[sl]
        fbands={}
        for h in hits:
            for nb in h['voice']['noise']:
                key=(nb['lo'],nb['hi'])
                if key not in fbands: fbands[key]=np.stack([bp(R[:,c],nb['lo'],nb['hi']) for c in (0,1)],1)
        pans=[]
        for i,h in enumerate(hits):
            v=h['voice']; t0=int(h['tau'])-sl.start
            for q in v['modes']:
                L=int(min(0.15,q['t'][-1]+0.05)*SR); y=synth.synth_mode(q,L); q2=dict(q,ph=q['ph']+np.pi/2); yq=synth.synth_mode(q2,L)
                amp=[np.hypot(R[t0:t0+L,c]@y,R[t0:t0+L,c]@yq) for c in (0,1)]; q['pan']=amp2pan(*amp); pans.append(q['pan'][0])
            L=v['noise_len']
            for nb in v['noise']:
                F=fbands[(nb['lo'],nb['hi'])][t0:t0+L]; nb['pan']=amp2pan(np.sqrt((F[:,0]**2).sum()),np.sqrt((F[:,1]**2).sum()))
        Rl=np.stack([bp(R[:,c],30,150) for c in (0,1)],1)
        for q in P['kick']:
            t0=int(q['tau'])-sl.start; L=int(q['dur']*SR); q['pan']=amp2pan(np.sqrt((Rl[t0:t0+L,0]**2).sum()),np.sqrt((Rl[t0:t0+L,1]**2).sum()))
        print(lab,'partial left gains: median %.2f, 10%%..90%% %.2f..%.2f | kick left gains'%(np.median(pans),np.percentile(pans,10),np.percentile(pans,90)),[round(q['pan'][0],2) for q in P['kick']])
    pickle.dump(new,open('/home/user/work/d/B_new2.pkl','wb'))
    # ---- (3) stereo render of bars 21-28
    Y=known_layer(stereo=True)
    for lab,tl in (('B',([23,24],[21,22])),('C',([25,26],[27,28]))):
        for bars in tl: Y+=render_new(new[lab],shift=(bars[0]-new[lab]['bars'][0])*BARF)
    print('bands',[f'{lo}-{hi}' for lo,hi in BANDS])
    ym=Y.mean(1)
    for b in range(21,29):
        k=np.zeros(n); k[int(pos(b,0)):min(int(pos(b+1,0))-2000,n)]=1
        print(' bar',b,'mono',np.round(band_db(ym,k)-band_db(m,k),1),'| L',np.round(band_db(Y[:,0],k)-band_db(x[:,0],k),1),'| R',np.round(band_db(Y[:,1],k)-band_db(x[:,1],k),1))
    a=int(pos(21,0)); b=min(int(pos(29,0)),n)
    print('mel distance bars 21-28: mono %.2f dB | L %.2f | R %.2f | original 21-22 vs 23-24 %.2f'%(synth.distance(m[a:b],ym[a:b]),synth.distance(x[a:b,0],Y[a:b,0]),synth.distance(x[a:b,1],Y[a:b,1]),synth.distance(m[a:a+int(2*BARF)],m[a+int(2*BARF):a+int(4*BARF)])))
    sf.write('/home/user/work/d/B_syn_st.wav',Y,SR,subtype='FLOAT')
