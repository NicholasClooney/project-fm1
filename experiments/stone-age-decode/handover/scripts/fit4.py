# per-note loudness fit only (tone settings fixed): fit4.py <mid> <drums.wav> <P.json> <out.json>
import sys, json, copy, numpy as np
mid,drums_path,pj,out=sys.argv[1:5]
src=open('/home/user/sa/scripts/fit3.py').read().split("P=copy.deepcopy(sl.DEF)")[0].replace("/home/user/sa/out/v/r2_h_drums.wav",drums_path)
sys.argv=['fit3',mid,out]; exec(src)
P=copy.deepcopy(sl.DEF); P.update(json.load(open(pj))['P'])
W=patterns(P); g=np.ones(len(notes)); print('start obj',round(obj(W,g),3)); g=fit(W,g,iters=80,lim=9.0); print('after per-note fit',round(obj(W,g),3))
json.dump(dict(P=P,gains=[float(np.sqrt(x)) for x in g]),open(out,'w'))
for c,nm in ((0,'bass'),(1,'mallet'),(2,'lead'),(3,'strings')):
    gg=[10*np.log10(x) for x,nt in zip(g,notes) if nt['ch']==c]; print(nm,'per-note gain dB: median %.1f, min %.1f, max %.1f, n=%d'%(np.median(gg),min(gg),max(gg),len(gg)))
print('section-B bass notes gain dB:', [(nt['n'],round(float(10*np.log10(x)),1)) for x,nt in zip(g,notes) if nt['ch']==0 and 12*sl.BAR<=nt['s']<14*sl.BAR])
