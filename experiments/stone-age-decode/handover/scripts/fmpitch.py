# fit the DX7 pitch envelope to the measured scoop (-5.8 semitones, tau 75 ms)
import sys, numpy as np, itertools
sys.path.insert(0,'/home/user/sa/scripts'); from fmlib import *
sine=[op(99)]+[op(0)]*5
t=np.arange(int(0.45*SR))/SR; tgt=-5.8*np.exp(-t/0.075)
def curve(pr,pl):
    x=play(voice(sine,32,pr=pr,pl=pl),[(0.0,'on',40,100)],0.5)[:len(t)]
    fi,_=inst_freq(x,35,120); return 12*np.log2(np.maximum(fi,20)/82.41)
m=(t>0.02)&(t<0.40)
# 1) what start level gives about -5.8 semitones?
for l4 in (30,34,36,38,40,42,44):
    c=curve((99,99,99,99),(50,50,50,l4)); c0=curve((0,99,99,99),(50,50,50,l4)); print('L4',l4,'start pitch (st)',round(float(np.median(c0[int(0.1*SR):int(0.3*SR)])),2))
best=None
for l4 in range(34,45):
    for r1 in range(60,99,2):
        for l1 in range(l4+1,51):
            for r2 in (range(40,99,3) if l1<50 else [99]):
                c=curve((r1,r2,99,0),(l1,50,50,l4)); e=np.abs(c[m]-tgt[m]).mean()
                if best is None or e<best[0]: best=(e,(r1,r2,99,0),(l1,50,50,l4)); 
print('best mean |err| semitones',round(best[0],3),best[1],best[2])
c=curve(best[1],best[2])
for ms in (10,20,30,50,75,100,150,200,300): print(ms,'ms: sim',round(float(c[int(ms/1000*SR)]),2),'target',round(float(tgt[int(ms/1000*SR)]),2))
import json; json.dump(dict(pr=best[1],pl=best[2]),open('/home/user/sa/out/v/fm_pitch.json','w'))
