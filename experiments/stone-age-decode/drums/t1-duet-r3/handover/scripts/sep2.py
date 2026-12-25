# joint drum separation, second stage: tied gains across pattern repeats, wideband timing refinement, sparse gains
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, scipy.sparse as sp, pickle, time
from dlib import *
x=load(); m=x.mean(1); n=len(m)
mask=np.zeros(n); mask[:4*BAR]=1; mask[20*BAR:28*BAR]=1
GROUPS={1:'A1',3:'A1',2:'A2',4:'A2',21:'B1',23:'B1',22:'B2',24:'B2',25:'C1',27:'C1',26:'C2',28:'C2'}
def key(S,e):
    b,s,off=barstep(e[1]-S[e[0]]['off']); return (e[0],GROUPS.get(b,'x'),s) if len(e)<6 or e[5] is None else (e[0],GROUPS.get(b,'x'),e[5])
LIMITS={'low':(0,1500),'lowglide':(0,1500),'swoop':(0,1500),'kick':(0,1200),'tone240':(120,1500),'adrum':(100,4000),'cdrum':(120,4000),'tomd':(150,4000),
 'conga':(150,7000),'ringa':(200,7000),'ringb':(200,7000),'slap':(250,11500),'clave':(350,11500),'hat':(1200,11500),'hat_m':(1200,11500),'hat_s':(1200,11500),'hat2':(4000,11500),'shaker':(900,11500)}
PROJ={k:bandproj(*v) for k,v in LIMITS.items()}
def deriv(w):
    W=np.fft.rfft(w); k=np.fft.rfftfreq(len(w))*2*np.pi; return np.fft.irfft(1j*k*W,len(w))
def preemph(y): return np.diff(y,prepend=0.0)
def gn_tau(S,ev,iters=2,clip=1.5):
    mod=Model(n,mask); mod.sounds={k:s['tpl'] for k,s in S.items()}; mod.ev=ev
    dm=Model(n,mask); dm.sounds={k:deriv(s['tpl']) for k,s in S.items()}
    for it in range(iters):
        act=[e for e in ev if e[2]>0]
        r=preemph((m-mod.render())*mask)
        dm.ev=[[e[0],e[1],1.0,e[3]] for e in act]; Dd=dm.dictionary()
        # pre-emphasise columns: apply first difference along rows -> cheaper: correlate pre-emphasised residual with pre-emphasised derivative = use second difference on r instead
        r2=-np.diff(r,append=0.0)       # adjoint of the first difference
        num=Dd.T@r2.astype(np.float32)
        Dp=Dd-sp.vstack([sp.csr_matrix((1,Dd.shape[1]),dtype=np.float32),Dd[:-1]]).tocsc()   # pre-emphasised derivative columns
        den=np.asarray(Dp.multiply(Dp).sum(0)).ravel()+1e-12
        tot=0
        for e,nu,de in zip(act,num,den):
            d=float(np.clip(-nu/(e[2]*de),-clip,clip)); e[1]+=d; tot+=abs(d)
        print(f'   timing pass {it}: mean |shift| {tot/max(len(act),1):.3f} samples',flush=True)
def tied_nnls(S,ev,lam=0.0,iters=300):
    mod=Model(n,mask); mod.sounds={k:s['tpl'] for k,s in S.items()}; mod.ev=ev
    D=mod.dictionary([[e[0],e[1],1.0,e[3]] for e in ev])
    keys=[key(S,e) for e in ev]; uk=sorted(set(keys)); ki={k:i for i,k in enumerate(uk)}
    T=sp.csc_matrix((np.ones(len(ev),np.float32),(np.arange(len(ev)),[ki[k] for k in keys])),shape=(len(ev),len(uk)))
    DT=(D@T).tocsc(); g0=np.zeros(len(uk),np.float32)
    for e,k in zip(ev,keys): g0[ki[k]]=max(g0[ki[k]],e[2])
    g=nnls_fista(DT,m*mask,iters=iters,g0=g0,lam=lam)
    for e,k in zip(ev,keys): e[2]=float(g[ki[k]])
def table(S,ev,minrel=-30):
    for name in S:
        E=[e for e in ev if e[0]==name and e[2]>0]
        if not E: print(name,'no events'); continue
        gmax=max(e[2] for e in E); line=[]
        for grp in ('A1','A2','B1','B2','C1','C2'):
            rows={}
            for e in E:
                k=key(S,e)
                if k[1]==grp: rows[k[2]]=20*np.log10(e[2]/gmax)
            line.append(grp+' '+' '.join(f"{s}:{v:.0f}" for s,v in sorted(rows.items(),key=lambda kv:(isinstance(kv[0],str),kv[0])) if v>minrel))
        print(f"{name} ({len(E)} events) | "+' | '.join(line))
def resid(S,ev,tag):
    mod=Model(n,np.ones(n)); mod.sounds={k:s['tpl'] for k,s in S.items()}; mod.ev=ev; res=m-mod.render()
    print(tag,[f'{lo}-{hi}' for lo,hi in BANDS])
    for lab,(a,b) in (('bars 1-4',(0,4)),('bars 21-24',(20,24)),('bars 25-28',(24,28))):
        mk=np.zeros(n); mk[a*BAR:b*BAR-4000]=1
        print('  ',lab,np.round(band_db(res,mk)-band_db(m,mk),1),'total %.1f'%(10*np.log10((res*mk).var()/(m*mk).var())))
    return res
def rnd(st,lam=2e-4,prune_db=-22,cg=120,only_ls=None):
    S=st['S']; ev=st['ev']; t0=time.time()
    tied_nnls(S,ev,lam=lam); print('gains',round(time.time()-t0),flush=True)
    gm={k:max([e[2] for e in ev if e[0]==k]+[1e-9]) for k in S}
    for e in ev:
        if e[2]<10**(prune_db/20)*gm[e[0]]: e[2]=0.0
    gn_tau(S,ev); print('timing',round(time.time()-t0),flush=True)
    mod=Model(n,mask); mod.sounds={k:s['tpl'] for k,s in S.items()}; mod.ev=[e[:4] for e in ev]; mod.solve(m,iters=cg,names=only_ls,proj=PROJ)
    for k in S:
        S[k]['tpl']=mod.sounds[k]*gm[k]
    for e in ev: e[2]/=gm[e[0]]
    print('templates',round(time.time()-t0),flush=True)
    resid(S,ev,'residual minus original:'); table(S,ev)
    st['round']=st.get('round',0)+1
if __name__=='__main__':
    src,dst,nr=sys.argv[1],sys.argv[2],int(sys.argv[3])
    st=pickle.load(open(src,'rb'))
    for e in st['ev']:
        while len(e)<6: e.append(None)
    S=st['S']
    LEN={'hat':0.07,'slap':0.08,'clave':0.09,'conga':0.25,'tomd':0.28,'ringa':0.28,'ringb':0.28,'low':0.6,'lowglide':0.7,'swoop':0.5,'kick':0.3,'hat2':0.16,'shaker':0.16,'cdrum':0.22,'adrum':0.3,'tone240':0.45}
    if '--trim' in sys.argv:
        for k,L in LEN.items():
            if k in S:
                nL=int(L*SR)+PRE; w=S[k]['tpl'][:nL].copy(); f=min(400,nL//4); w[-f:]*=0.5*(1+np.cos(np.pi*np.arange(f)/f)); S[k]['tpl']=w
    if 'hat_m' not in S and '--split-hat' in sys.argv:
        import copy
        for k in ('hat_m','hat_s'): S[k]=copy.deepcopy(S['hat'])
        gm=max(e[2] for e in st['ev'] if e[0]=='hat')
        for e in st['ev']:
            if e[0]=='hat' and e[2]>0:
                d=20*np.log10(e[2]/gm)
                if d<-16: e[0]='hat_s'
                elif d<-9: e[0]='hat_m'
        # every hat candidate exists for every layer
        extra=[]
        for e in st['ev']:
            if e[0] in ('hat','hat_m','hat_s'):
                for k in ('hat','hat_m','hat_s'):
                    if k!=e[0]: extra.append([k,e[1],0.0,None,None,None])
        st['ev']+=extra
    for i in range(nr):
        print('=== round',i,flush=True); rnd(st); pickle.dump(st,open(dst,'wb'))
