# fit an FM1/DX7 bass voice to the measured harmonic tracks of t1's bass (E2 with scoop, then D2)
import sys, json, pickle, numpy as np, time
sys.path.insert(0,'/home/user/sa/scripts'); from fmlib import *
T=pickle.load(open('/home/user/sa/out/v/basstgt.pkl','rb')); R=T['R']; ref=T['ref']; Pd=T['Pd']; Po=T['P']
tgt=10*np.log10(R/ref); FLOOR=-45
last=int(0.66*SR/HOPS)
wh=np.array([1,1,0.8,0.5,0.5,0.35,0.2,0.2])[:,None]*np.ones((1,NFR))
wh[Pd>Po*0.25]*=0.15; wh[:,last:]=0; wh[:,:2]*=0.5
tg=np.maximum(tgt,FLOOR)
PE=json.load(open('/home/user/sa/out/v/fm_pitch.json'))
def loss_sig(x):
    P=feats(x); s0,s1=int(0.2*SR/HOPS),int(0.4*SR/HOPS)
    g=1.0/(P[:, s0:s1].sum(0).mean()+1e-20)   # free overall gain: match sustain power
    L=np.maximum(10*np.log10(P*g+1e-20),FLOOR)
    return float((np.abs(L-tg)*wh).sum()/wh.sum()), L
# parameter vector -> voice.  algorithm 5: stacks 2>1, 4>3, 6>5 (feedback on 6)
RAT=[1,2,3,4,5,6,7,8]
def build(p,scoop=True):
    cR=(p['ca'],p['cd'],99,p['cr']); cL=(99,p['cs'],p['cs'],0); mR=(p['ma'],p['md'],99,p['mr']); mL=(99,p['ms'],p['ms'],0)
    ops=[op(p['o1'],p['r1'],r=cR,l=cL), op(p['o2'],p['r2'],r=mR,l=mL), op(p['o3'],p['r3'],r=cR,l=cL), op(p['o4'],p['r4'],r=mR,l=mL), op(p['o5'],p['r5'],r=cR,l=cL), op(p['o6'],p['r6'],r=mR,l=mL)]
    return voice(ops,5,fb=p['fb'],pr=tuple(PE['pr']) if scoop else (99,99,99,99),pl=tuple(PE['pl']) if scoop else (50,50,50,50))
def render_pair(p):
    # E2 on the scooping voice, D2 on the same voice without the pitch envelope (two parts)
    a=emu.render([dict(voice=build(p,True),channel=0,events=BASS_EV[:2]),dict(voice=build(p,False),channel=1,events=BASS_EV[2:])],0.9)[:,0].astype(float)
    return a
def ev(p): return loss_sig(render_pair(p))[0]
rng=np.random.default_rng(int(sys.argv[1]) if len(sys.argv)>1 else 0)
SPACE=dict(o1=(80,99),o2=(40,90),o3=(0,95),o4=(0,90),o5=(0,95),o6=(0,90),r1=(1,1),r2=(1,3),r3=(1,6),r4=(1,6),r5=(1,8),r6=(1,8),fb=(0,7),
           ca=(60,99),cd=(20,99),cs=(70,99),cr=(50,99),ma=(60,99),md=(20,99),ms=(50,99),mr=(50,99))
def rand():
    p={k:int(rng.integers(a,b+1)) for k,(a,b) in SPACE.items()}; p['o1']=99; return p
def climb(p,e,rounds=6):
    for rd in range(rounds):
        imp=False
        for k in rng.permutation(list(SPACE)):
            a,b=SPACE[k]
            if a==b: continue
            steps=[-1,1] if k[0]=='r' or k=='fb' else [-8,-3,-1,1,3,8]
            for s in steps:
                q=dict(p); q[k]=int(np.clip(p[k]+s,a,b))
                if q[k]==p[k]: continue
                eq=ev(q)
                if eq<e-1e-4: p,e,imp=q,eq,True
        if not imp: break
    return p,e
t0=time.time(); pool=[]
n0=int(sys.argv[2]) if len(sys.argv)>2 else 400
cands=sorted(((ev(p),i,p) for i,p in enumerate(rand() for _ in range(n0))),key=lambda z:z[0])[:6]
print('random best',[round(c[0],2) for c in cands],round(time.time()-t0),'s',flush=True)
for e,_,p in cands:
    p,e=climb(p,e); pool.append((e,p)); print('climbed',round(e,3),p,round(time.time()-t0),'s',flush=True)
e,p=min(pool,key=lambda z:z[0])
json.dump(dict(p=p,loss=e,pitch=PE),open(f'/home/user/sa/out/v/fm_bass_{sys.argv[1] if len(sys.argv)>1 else 0}.json','w'))
