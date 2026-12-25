import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, pickle, json, time
from dlib import *
ST='/home/user/work/d/state.pkl'
x=load(); m=x.mean(1); n=len(m)
DBARS=[1,2,3,4]+list(range(21,29))
mask=np.zeros(n); mask[:4*BAR]=1; mask[20*BAR:28*BAR]=1
SEEDS={ # name: (bar, step0, lo, hi, seed win s, template length s)
 'low':(1,7,30,300,0.20,0.6),'lowglide':(2,0,30,300,0.25,0.7),'swoop':(1,4,30,400,0.20,0.5),'conga':(1,6,250,3000,0.14,0.35),'slap':(1,1,500,10900,0.07,0.15),
 'tomd':(1,14,250,3000,0.12,0.3),'ringa':(1,9,330,3300,0.10,0.3),'ringb':(2,7,330,3300,0.12,0.3),'hat':(1,8,3000,10900,0.05,0.12),'tone240':(1,1,180,330,0.2,0.5),
 'kick':(21,0,30,200,0.15,0.4),'cdrum':(21,5,200,800,0.12,0.3),'adrum':(21,8,180,520,0.14,0.35),'clave':(25,3,480,4200,0.06,0.15),'hat2':(23,2,6500,10900,0.10,0.25),'shaker':(21,4,1500,10900,0.10,0.25)}
def init():
    S={}
    for name,(bar,st,lo,hi,win,L) in SEEDS.items():
        y=bp(m,lo,hi); p=int(round(pos(bar,st)))
        env=np.abs(ss.hilbert(y[p-1500:p+3000])); sm=np.convolve(env,np.ones(64)/64,'same'); d=np.diff(sm); k=np.argmax(d[900:2100])+900
        pe=p-1500+k; nw=int(win*SR); tpl=np.zeros(int(L*SR)); tpl[:nw]=y[pe-PRE:pe-PRE+nw]*np.hanning(2*nw)[nw:]**0.3
        S[name]=dict(lo=lo,hi=hi,off=pe-pos(bar,st),tpl=tpl,first=1 if bar<5 else 21)
    pickle.dump(dict(S=S,ev=[],round=0),open(ST,'wb'))
def candidates(S,extra=()):
    ev=[]
    for name,s in S.items():
        for b in DBARS:
            if b<s['first']: continue
            for st in range(16): ev.append([name,pos(b,st)+s['off'],0.0,None])
    return ev
def refine(S,ev,R=200,thr=0.35):
    mod=Model(n,mask); mod.sounds={k:s['tpl'] for k,s in S.items()}; mod.ev=ev
    full=mod.render()
    for name,s in S.items():
        own=mod.render(only=[name]); tgt=bp((m-full+own)*mask,s['lo'],s['hi']); w=bp(np.concatenate([np.zeros(2000),s['tpl'],np.zeros(2000)]),s['lo'],s['hi'])[2000:-2000]
        nz=np.nonzero(np.abs(w)>1e-4*np.abs(w).max())[0]; wl=nz[-1]+1 if len(nz) else len(w); w=w[:wl]
        c=ss.fftconvolve(tgt,w[::-1],'full')[len(w)-1:]          # c[p] = sum tgt[p+i] w[i]
        e2=ss.fftconvolve(tgt**2,np.ones(len(w)),'full')[len(w)-1:]
        for e in ev:
            if e[0]!=name: continue
            p=int(round(e[1]-PRE)); a=max(p-R,0); seg=c[a:p+R+1]
            if len(seg)<2*R: continue
            k=np.argmax(seg); q=a+k; nccv=seg[k]/np.sqrt(max(e2[q],1e-12)*(w**2).sum())
            if nccv>=thr and 8<k<len(seg)-8:
                loc=c[q-32:q+32]; up=ss.resample(loc,64*16); kk=np.argmax(up[(32-2)*16:(32+2)*16])+(32-2)*16
                e[1]=q-32+kk/16+PRE
            e.append(float(nccv)) if len(e)==4 else e.__setitem__(4,float(nccv))
    return ev
def report(S,ev,tag=''):
    mod=Model(n,mask); mod.sounds={k:s['tpl'] for k,s in S.items()}; mod.ev=ev
    res=(m-mod.render())*mask; a=band_db(m*mask,mask); b=band_db(res,mask)
    print(tag,'residual minus original, dB per band',[f'{lo}-{hi}' for lo,hi in BANDS]); print('   ',np.round(b-a,1), ' total',round(10*np.log10((res**2).sum()/((m*mask)**2).sum()),2))
    for name in S:
        E=[e for e in ev if e[0]==name and e[2]>0]
        if not E: print(name,'no events'); continue
        gmax=max(e[2] for e in E); pk=np.abs(S[name]['tpl']).max()
        print(f"{name}: {len(E)} events, template peak {pk:.4f}, max gain {gmax:.3f}")
        for lab,rng in (('1-4',(1,2,3,4)),('21-24',(21,22,23,24)),('25-28',(25,26,27,28))):
            rows={}
            for e in E:
                b,st,off=barstep(e[1]-S[name]['off'])
                if b in rng and e[2]>0.05*gmax: rows.setdefault(('o' if b%2 else 'e')+str(st),[]).append(20*np.log10(e[2]/gmax))
            if rows: print('   ',lab,' '.join(f"{k}:{'/'.join(f'{v:.0f}' for v in vs)}" for k,vs in sorted(rows.items(),key=lambda kv:(kv[0][0]!='o',int(kv[0][1:])))))
def rnd(prune=0.05,cg=30):
    st=pickle.load(open(ST,'rb')); S=st['S']; ev=st['ev']
    t0=time.time()
    if not ev: ev=candidates(S)
    else:
        # re-open all candidates: keep refined times for active events, add zero candidates elsewhere
        have={(e[0],barstep(e[1]-S[e[0]]['off'])[:2]) for e in ev}
        for c in candidates(S):
            if (c[0],barstep(c[1]-S[c[0]]['off'])[:2]) not in have: ev.append(c)
    ev=refine(S,ev); print('refined',round(time.time()-t0),flush=True)
    mod=Model(n,mask); mod.sounds={k:s['tpl'] for k,s in S.items()}; mod.ev=ev
    D=mod.dictionary(); g=nnls_fista(D,(m*mask),iters=250); print('nnls',round(time.time()-t0),flush=True)
    for e,gi in zip(ev,g): e[2]=float(gi)
    gm={k:max([e[2] for e in ev if e[0]==k]+[1e-9]) for k in S}
    for e in ev:
        if e[2]<prune*gm[e[0]]: e[2]=0.0
    report(S,ev,'after gains:')
    mod.ev=[e[:4] for e in ev]; mod.solve(m,iters=cg); print('ls',round(time.time()-t0),flush=True)
    for k in S:
        t=mod.sounds[k]; S[k]['tpl']=t
    # normalise: template scaled so the largest gain is 1
    for k in S:
        if gm[k]>1e-8:
            S[k]['tpl']=S[k]['tpl']*gm[k]
            for e in ev:
                if e[0]==k: e[2]/=gm[k]
    report(S,ev,'after templates:')
    st['S']=S; st['ev']=ev; st['round']+=1; pickle.dump(st,open(ST,'wb'))
if __name__=='__main__':
    if sys.argv[1]=='init': init()
    else: rnd()
