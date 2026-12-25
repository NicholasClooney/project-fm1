# bars 21-28: the sounds that bars 1-4 do not have. Measured from what is left after the known sounds are taken out,
# hit by hit along one 2-bar pattern: kick as notes with a pitch curve; everything else as partials plus noise bands per hit.
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, pickle, soundfile as sf
from dlib import *
import synth, lf
x=load(); m=x.mean(1); n=len(m)
res,_=sf.read('/home/user/work/d/GAME_AUDIO_resid_b.wav')
def smooth_env(y,ms=2.0):
    k=int(ms/1000*SR); return np.convolve(np.abs(y),np.ones(k)/k,'same')
def onsets_broad(sig,a,b,thr=0.12,mind=0.045):
    "hits: summed positive log-level rises in five bands"
    tot=np.zeros(b-a)
    for lo,hi in ((200,450),(450,900),(900,1800),(1800,3600),(3600,11000)):
        e=smooth_env(bp(sig[a-4000:b+4000],lo,hi))[4000:-4000]; e=np.convolve(e,np.ones(220)/220,'same'); l=np.log(e+3e-5); d=l[441:]-l[:-441]; d=np.concatenate([np.zeros(441),d]); tot+=np.maximum(d,0)
    pk,_=ss.find_peaks(tot,height=thr*tot.max(),distance=int(mind*SR))
    out=[]
    for k in pk:   # the rise is measured over 10 ms ending at k: the strike is where it starts
        out.append(a+int(k)-441+int(np.argmax(np.diff(tot[max(k-441,0):k+1]))) if k>441 else a+int(k))
    return sorted(set(out))
def kick_notes(bars):
    y=bp(res,30,150); notes=[]
    ons=[]
    for b in bars:
        for st in (0,4,8,12):
            p=int(pos(b,st)); e=smooth_env(y[p-600:p+2600],4.0); k=int(np.argmax(np.diff(np.convolve(e,np.ones(200)/200,'same')))); ons.append((b,st,p-600+k-100))
    ons.append((bars[-1]+1,0,int(pos(bars[-1]+1,0))+100))
    tc,ftr,atr=lf.track(y[:ons[-1][2]+20000],fmin=40,fmax=125)
    KN=np.array([0,2,4,6,8,10,13,16,20,25,32,40,50,64,80,100,125,160,200,250,320,400,500])/1000.0
    for i,(b,st,p) in enumerate(ons[:-1]):
        nxt=ons[i+1][2]; seg=y[p-PRE:nxt-int(0.004*SR)].copy(); nn=len(seg)
        fg=np.interp(np.arange(p-PRE,p-PRE+nn),tc,ftr); kn=KN[KN<(nn-PRE)/SR-0.001]
        md,y1=lf.analyse_note(seg,fg,bw=28.0,kn=kn)
        c_=float(np.clip(10*np.log10((seg[PRE:]**2).sum()/((y1[PRE:]**2).sum()+1e-20)),-3,3)); md['a_db']=[v+c_ for v in md['a_db']]
        notes.append(dict(tau=float(p),bar=b,step=st,dur=float((nxt-p)/SR),partials=[md],type='kick'))
    return notes
def peel(bars,verbose=True):
    a=int(pos(bars[0],0))-150; b=int(pos(bars[-1]+1,0))-150
    work=bp(res,200,11500); ons=[o for o in onsets_broad(work,a,b)]
    hits=[]; 
    for i,on in enumerate(ons):
        nxt=ons[i+1] if i+1<len(ons) else b
        La=min(nxt-on+int(0.010*SR),int(0.35*SR)); snip=work[on-PRE:on+La].copy(); f_=int(0.010*SR); snip[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_)); snip[:PRE//2]*=np.linspace(0,1,PRE//2)
        nm=int(np.clip((La/SR)/0.012,3,12))
        v=synth.analyse(snip,nmodes=nm,fmin=205,fmax=3000,min_rel_db=-30,band=(200,11500))
        # only keep partials that are worth it, and let them ring on past the next hit at their own rate (at most 0.5 s)
        v['modes']=[q for q in v['modes'] if max(q['a_db'])>-62]
        v['length']=int(0.5*SR); v['noise_len']=La
        ym=np.zeros(v['length'])
        for q in v['modes']: ym+=synth.synth_mode(q,v['length'])
        e=min(on+len(ym),len(work)); work[on:e]-=ym[:e-on]
        bb,s_,off=barstep(on-300); hits.append(dict(tau=float(on),bar=bb,step=s_,off=float(off),voice=v))
    return hits
def render_hits(hits,shift=0.0,seed0=11):
    y=np.zeros(n)
    for i,h in enumerate(hits):
        v=h['voice']; w=synth.synth(v,n=v['length'],seed=seed0+i); a=int(round(h['tau']+shift)); e=min(a+len(w),n)
        if e>a>=0: y[a:e]+=w[:e-a]
    return y
def render_notes(notes,shift=0.0):
    y=np.zeros(n)
    for q in notes:
        nn=int(q['dur']*SR)-int(0.004*SR); f_=int(0.004*SR); yy=np.zeros(nn)
        for p in q['partials']: yy+=synth.synth_mode(p,nn)
        yy[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_)); a=int(round(q['tau']+shift)); e=min(a+nn,n); y[a:e]+=yy[:e-a]
    return y
if __name__=='__main__':
    out={}
    for lab,bars in (('B',[23,24]),('C',[25,26])):
        kn=kick_notes(bars); hits=peel(bars)
        ys=render_hits(hits)+render_notes(kn); mk=np.zeros(n); mk[int(pos(bars[0],0)):int(pos(bars[-1]+1,0))-2000]=1
        print(lab,'bars',bars,':',len(hits),'hits,',sum(len(h['voice']['modes']) for h in hits),'partials; kick notes:',' '.join(f"s{q['step']}:{q['partials'][0]['f'][1]:.0f}>{q['partials'][0]['f'][min(12,len(q['partials'][0]['f'])-1)]:.0f}Hz/{max(q['partials'][0]['a_db']):.0f}dB" for q in kn[:4]))
        print('   synthesized new sounds minus what was left, dB per band:',np.round(band_db(ys,mk)-band_db(res,mk),1))
        print('   hits per bar/step:',' '.join(f"b{h['bar']}s{h['step']}{h['off']/SR*1000:+.0f}" for h in hits))
        out[lab]=dict(bars=bars,kick=kn,hits=hits)
    pickle.dump(out,open('/home/user/work/d/B_new.pkl','wb'))
