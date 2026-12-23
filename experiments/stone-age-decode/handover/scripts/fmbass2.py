# refit the FM1 bass voice: overtone tracks of bars 5-8 plus the overtone balance of E2, D2, A1 and G2 measured in bars 13-20
import sys, json, pickle, numpy as np, time
sys.path.insert(0,'/home/user/sa/scripts'); from fmlib import *
T=pickle.load(open('/home/user/sa/out/v/basstgt.pkl','rb')); R=T['R']; ref=T['ref']; Pd=T['Pd']; Po=T['P']
tgt=10*np.log10(R/ref); FLOOR=-45; last=int(0.66*SR/HOPS)
wh=np.array([1,1,0.25,0.5,0.5,0.35,0.2,0.2])[:,None]*np.ones((1,NFR)); wh[Pd>Po*0.25]*=0.15; wh[:,last:]=0; wh[:,:2]*=0.5
tg=np.maximum(tgt,FLOOR); PE=json.load(open('/home/user/sa/out/v/fm_pitch.json'))
BEAT=105808/4/SR
STAT=[('E2',[(0.0,'on',40,100),(0.47,'off',40,0)],0.55*BEAT,82.41,[-5.0,-17.1,-23.5,-24.1],True),
      ('D2',[(0.0,'on',40,100),(0.47,'off',40,0),(0.48,'on',38,100),(0.62,'off',38,0)],0.98*BEAT,73.42,[-3.5,-12.6,-21.1,-22.9],False),
      ('A1',[(0.0,'on',33,100),(0.37,'off',33,0)],0.35*BEAT,55.0,[-3.5,-10.8,-13.7,-21.1],False),
      ('G2',[(0.075,'on',43,100),(0.48,'off',43,0)],0.45*BEAT,98.0,[-2.8,-11.6,-19.8,-21.1],True)]
NB=8192; FB=np.fft.rfftfreq(4*NB,1/SR); WB=np.hanning(NB); WS=np.array([1,1,0.7,0.5])
def build(p,scoop=True):
    cR=(p['ca'],p['cd'],99,p['cr']); cL=(99,p['cs'],p['cs'],0); mR=(p['ma'],p['md'],99,p['mr']); mL=(99,p['ms'],p['ms'],0)
    ops=[op(p['o1'],p['r1'],r=cR,l=cL), op(p['o2'],p['r2'],r=mR,l=mL,ks=p['k2']), op(p['o3'],p['r3'],r=cR,l=cL,ks=p['k3']), op(p['o4'],p['r4'],r=mR,l=mL,ks=p['k4']), op(p['o5'],p['r5'],r=cR,l=cL,ks=p['k5']), op(p['o6'],p['r6'],r=mR,l=mL,ks=p['k6'])]
    return voice(ops,5,fb=p['fb'],pr=tuple(PE['pr']) if scoop else (99,99,99,99),pl=tuple(PE['pl']) if scoop else (50,50,50,50))
def track_loss(p):
    x=emu.render([dict(voice=build(p,True),channel=0,events=BASS_EV[:2]),dict(voice=build(p,False),channel=1,events=BASS_EV[2:])],0.9)[:,0].astype(float)
    P=feats(x); s0,s1=int(0.2*SR/HOPS),int(0.4*SR/HOPS); g=1.0/(P[:, s0:s1].sum(0).mean()+1e-20)
    L=np.maximum(10*np.log10(P*g+1e-20),FLOOR); return float((np.abs(L-tg)*wh).sum()/wh.sum())
def stat(p):
    out=[]
    for nm,ev,tc,f0,tg_,sc in STAT:
        parts=[dict(voice=build(p,sc),channel=0,events=ev[:2])]+([dict(voice=build(p,False),channel=1,events=ev[2:])] if len(ev)>2 else [])
        x=np.concatenate([np.zeros(NB),emu.render(parts,1.0)[:,0].astype(float),np.zeros(NB)]); c=NB+int(tc*SR)
        S=np.abs(np.fft.rfft(x[c-NB//2:c+NB//2]*WB,4*NB))**2
        lv=[10*np.log10(S[(FB>h*f0*0.97)&(FB<h*f0*1.03)].max()+1e-20) for h in range(1,6)]
        out.append([l-lv[0] for l in lv[1:]])
    return out
def ev(p):
    st=stat(p); sl_=np.mean([ (np.abs(np.clip(np.array(a),-40,5)-np.array(t[4]))*WS).sum()/WS.sum() for a,t in zip(st,STAT)])
    return track_loss(p)*0.5+sl_*0.5
SPACE=dict(o1=(80,99),o2=(40,90),o3=(0,95),o4=(0,90),o5=(0,95),o6=(0,90),r1=(1,1),r2=(1,3),r3=(1,6),r4=(1,6),r5=(1,8),r6=(1,8),fb=(0,7),
           ca=(60,99),cd=(20,99),cs=(70,99),cr=(50,99),ma=(60,99),md=(20,99),ms=(50,99),mr=(50,99),k2=(0,50),k3=(0,50),k4=(0,50),k5=(0,50),k6=(0,50))
if __name__=='__main__':
    seed=int(sys.argv[1]); rng=np.random.default_rng(seed)
    p=json.load(open(f'/home/user/sa/out/v/fm_bass_{seed}.json'))['p']; p.update(k2=0,k3=0,k4=0,k5=0,k6=0)
    e=ev(p); print('start',round(e,3),'track',round(track_loss(p),2),flush=True); t0=time.time()
    for rd in range(8):
        imp=False
        for k in rng.permutation(list(SPACE)):
            a,b=SPACE[k]
            if a==b: continue
            for s in ([-1,1] if k[0]=='r' or k=='fb' else [-10,-4,-1,1,4,10]):
                q=dict(p); q[k]=int(np.clip(p[k]+s,a,b))
                if q[k]==p[k]: continue
                eq=ev(q)
                if eq<e-1e-4: p,e,imp=q,eq,True
        print('round',rd,round(e,3),'track',round(track_loss(p),2),round(time.time()-t0),'s',flush=True)
        if not imp: break
    print('final',p); print('static profiles (h2..h5 rel h1):',[(t[0],[round(v,1) for v in a],t[4]) for a,t in zip(stat(p),STAT)])
    json.dump(dict(p=p,loss=e,track=track_loss(p)),open(f'/home/user/sa/out/v/fm_bass2_{seed}.json','w'))
