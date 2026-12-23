# loudness of every candidate note by a non-negative fit against the original (as t1's fit3.py did):
# original's mel power ~ drum layer + sum of each note's own mel pattern times a gain; notes whose gain falls away are dropped.
# usage: t0fitnotes.py <candidates.json> <first bar> <last bar> <out.json> [min level dB to keep, default -24]
import sys, json, numpy as np
sys.path.insert(0,'/home/user/sa/scripts'); import t0lib as T, sl, os
cand=json.load(open(sys.argv[1])); b0=int(sys.argv[2]); b1=int(sys.argv[3]); outp=sys.argv[4]; keepl=float(sys.argv[5]) if len(sys.argv)>5 else -24
P=json.load(open('/home/user/sa/out/t0/P.json')) if os.path.exists('/home/user/sa/out/t0/P.json') else {}
HOP=sl.HOP; NF=sl.NFFT; F0=(b0-1)*T.BAR//HOP; F1=b1*T.BAR//HOP
fixed=T.DR.mean(1).copy()
if len(sys.argv)>6:       # other already-settled notes that sound in these bars
    import t0notes; st=T.render([n for n in t0notes.all_notes() if n['part'] in sys.argv[6].split(',')],P)
    for k in st: fixed+=st[k].mean(1)
V=sl.melpow(T.OM)[:,F0:F1]; D=sl.melpow(fixed)[:,F0:F1]; W=[]
for n in cand:
    y=T.INSTR[n['part']](n,P)*T.REF*10**(n['lvl']/20); s=T.pos(n['bar'],n['beat']); a=(s//HOP)*HOP-NF; buf=np.zeros(((len(y)+2*NF)//HOP+1)*HOP+NF); buf[s-a:s-a+len(y)]=y
    M=sl.melpow(buf,center=False); k0=a//HOP+NF//HOP//2-F0; W.append((k0,M))
g=np.ones(len(cand))
def model(g):
    Vh=D.copy()+1e-12
    for (k0,M),gi in zip(W,g):
        a=max(k0,0); b=min(k0+M.shape[1],Vh.shape[1])
        if b>a: Vh[:,a:b]+=gi*M[:,a-k0:b-k0]
    return Vh
for it in range(80):
    Vh=model(g); R=V/Vh
    for i,(k0,M) in enumerate(W):
        a=max(k0,0); b=min(k0+M.shape[1],Vh.shape[1])
        if b<=a: continue
        m=M[:,a-k0:b-k0]; g[i]=np.clip(g[i]*(m*R[:,a:b]).sum()/(m.sum()+1e-20),1e-5,40)
out=[]
for n,gi in zip(cand,g):
    lvl=n['lvl']+10*np.log10(gi)
    if lvl>=keepl: q=dict(n); q['lvl']=round(float(lvl),1); out.append(q)
kl=lambda Vh: float((V*np.log((V+1e-12)/Vh)-V+Vh).sum()/V.sum())
print(f"{len(cand)} candidates -> {len(out)} kept; fit error {kl(model(np.zeros(len(cand)))):.3f} (drums only) -> {kl(model(g)):.3f}")
json.dump(out,open(outp,'w'))
