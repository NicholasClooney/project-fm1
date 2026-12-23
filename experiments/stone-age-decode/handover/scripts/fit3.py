import sys, json, copy, numpy as np, soundfile as sf
sys.path.insert(0,'/home/user/sa/scripts'); import sl
from sl import SR,BAR,HOP,NFFT
orig,_=sf.read('/home/user/sa/audio/sabgm_t1.wav'); drums,_=sf.read('/home/user/sa/out/v/r2_h_drums.wav')
notes=sl.read_notes(sys.argv[1]); out=sys.argv[2]
F0=4*BAR//HOP; F1=20*BAR//HOP      # frames of bars 5-20
V=sl.melpow(orig.mean(1))[:,F0:F1]; D=sl.melpow(drums.mean(1))[:,F0:F1]*float(sys.argv[3]) if len(sys.argv)>3 else sl.melpow(drums.mean(1))[:,F0:F1]
EPS=1e-9
def patterns(P,idx=None,old=None):
    W=old if old is not None else [None]*len(notes)
    for i,nt in enumerate(notes):
        if idx is not None and nt['ch'] not in idx: continue
        x=sl.render_note(nt,P); s=nt['s']+sl.delay(nt['ch'],P)
        b0=(s//HOP-3)*HOP; buf=np.zeros(((s-b0+len(x))//HOP+6)*HOP+NFFT); buf[s-b0:s-b0+len(x)]=x
        M=sl.melpow(buf,center=False); k0=b0//HOP+2-F0
        a=max(0,-k0); b=min(M.shape[1],V.shape[1]-k0)
        W[i]=(k0+a,M[:,a:b]) if b>a else (0,np.zeros((80,0)))
    return W
def model(W,g):
    R=D.copy()
    for (k,M),gi in zip(W,g):
        if M.shape[1]: R[:,k:k+M.shape[1]]+=gi*M
    return R
def fit(W,g0,iters=60,lim=12.0):
    g=np.array(g0,float); lo=10**(-lim/10); hi=10**(lim/10)
    for _ in range(iters):
        R=model(W,g)+EPS; Q=V/R
        for i,(k,M) in enumerate(W):
            if not M.shape[1]: continue
            num=(M*Q[:,k:k+M.shape[1]]).sum(); den=M.sum()+EPS
            g[i]=np.clip(g[i]*num/den,lo,hi)
    return g
def obj(W,g):
    R=model(W,g); a=np.maximum(10*np.log10(V+1e-7),-50+10*np.log10(V.max())-40); b=np.maximum(10*np.log10(R+1e-7),-50+10*np.log10(V.max())-40)
    return float(np.abs(a-b).mean())
P=copy.deepcopy(sl.DEF)
W=patterns(P); g=np.ones(len(notes))
print('start obj (dB L1, bars 5-20):',round(obj(W,g),3))
g=fit(W,g); best=obj(W,g); print('after per-note gain fit:',round(best,3))
CH={'bass':[0],'mel':[1],'lead':[2],'str':[3]}
cands=[('mel_dec',[110,130,170,200]),('mel_hi_db',[-6,-3,3,6]),('mel_hi_dec',[500,650,1100,1500]),('mel_h2',[-30,-24,-18]),
       ('bass_gl',[-4.5,-7.0]),('bass_gt',[0.05,0.1,0.13]),('bass_att',[0.01,0.04]),('bass_rel',[0.04,0.08]),
       ('lead_h3_off',[-6,-3,3,6]),('lead_att',[0.015,0.05,0.08]),('lead_peak',[0,8]),('lead_trem',[0.0,0.25,0.8]),('lead_rel',[0.02,0.1,0.2]),
       ('str_att',[0.01,0.06,0.1]),('str_rel',[0.02,0.1,0.2]),('str_det',[0.0,3.0,12.0])]
vec=[('bass_h',range(1,6)),('bass_low_h',range(1,6)),('lead_h',[1,3,4,5]),('str_h',range(1,8))]
for rnd in range(2):
    for name,vals in cands:
        ch=CH[name.split('_')[0]]
        for v in vals:
            P2=copy.deepcopy(P); P2[name]=v; W2=patterns(P2,idx=ch,old=list(W)); g2=fit(W2,g,iters=12); o=obj(W2,g2)
            if o<best-0.003: best=o; P=P2; W=W2; g=g2; print(f'  {name} -> {v}: {best:.3f}',flush=True)
    for name,idxs in vec:
        ch=CH[name.split('_')[0]]
        for k in idxs:
            for dv in (-5,5,-10,10):
                P2=copy.deepcopy(P); P2[name]=list(P[name]); P2[name][k]=P[name][k]+dv
                if P2[name][k]>3 or P2[name][k]<-60: continue
                W2=patterns(P2,idx=ch,old=list(W)); g2=fit(W2,g,iters=12); o=obj(W2,g2)
                if o<best-0.003: best=o; P=P2; W=W2; g=g2; print(f'  {name}[{k+1}] -> {P[name][k]}: {best:.3f}',flush=True)
    g=fit(W,g,iters=40); best=obj(W,g); print('round',rnd,'obj',round(best,3),flush=True)
json.dump(dict(P=P,gains=[float(np.sqrt(x)) for x in g],obj=best),open(out,'w'))
for c,nm in ((0,'bass'),(1,'mallet'),(2,'lead'),(3,'strings')):
    gg=[10*np.log10(x) for x,nt in zip(g,notes) if nt['ch']==c]; print(nm,'per-note gain dB: median %.1f, min %.1f, max %.1f, n=%d'%(np.median(gg),min(gg),max(gg),len(gg)))
