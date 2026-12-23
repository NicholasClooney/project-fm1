# v3.5: the bass run and the short low D on the low keyboard-like instrument.
# builds per-pitch overtone tables (measured from the original), sets each note's loudness from the original, writes the settings file.
# usage: keyriff.py <old fit.json> <old mid> <new mid> <out fit.json>
import sys, json, numpy as np
sys.path.insert(0,'/home/user/sa/scripts'); import sl
from bassdecay import lev, o, BAR, SR, BEAT
oldj,oldmid,newmid,outj=sys.argv[1:5]
J=json.load(open(oldj)); P=J['P']; old=sl.read_notes(oldmid); new=sl.read_notes(newmid)
og={(n['ch'],n['tick'],n['n']):g for n,g in zip(old,J['gains'])}
KD=P['key_dec']; slowdec=[9.1,8.5,5.6,6.4,15,15,16,16]
P['key_rel_short']=0.012
P['key_tab']={
 '33':dict(h=[0,-3.8,-11.4,-15.5,-20.9,-23.7,-30,-33],dec=slowdec,gl=-6.0,hold=0.010,gt=0.007,att=0.004),
 '35':dict(h=[0,-3.9,-10.5,-15.8,-21,-24,-30,-33],dec=slowdec,gl=-4.5,hold=0.010,gt=0.007,att=0.004),
 '38':dict(h=[0,-6,-14.5,-23.5,-22,-25,-32,-34],dec=[8,6,12,12,15,15,16,16],gl=-4.5,hold=0.010,gt=0.007,att=0.004),
 '43':dict(h=P['key_h'],dec=KD,gl=-1.5,hold=0.010,gt=0.007,att=0.004),
 '45':dict(h=[0,-8.8,-14.5,-10.2,-14.7,-20.9,-27,-27],dec=KD,gl=-1.5,hold=0.010,gt=0.007,att=0.004),
 '47':dict(h=[0,-6,-15,-25,-26,-27,-32,-34],dec=KD,gl=-1.5,hold=0.010,gt=0.007,att=0.004),
 '50':dict(h=[0,-9.5,-14,-20,-24,-31,-36,-38],dec=KD,gl=-1.5,hold=0.010,gt=0.007,att=0.004)}
F={33:55.0,35:61.74,38:73.42,43:98.0,45:110.0,47:123.47,50:146.83}
# measurement plan: (bars, start beat, pitch) -> (measure beat, overtones to trust, drum-only bars)
G=[((5,7,9,11),0.80,38,0.92,[1,2],(1,3)),((6,8,10,12),0.80,38,0.92,[1,2],(2,4)),((13,15,17,19),0.80,38,0.92,[1],(21,23,25,27)),((14,16,18,20),0.80,38,0.92,[1,3],(22,24,26)),
   ((13,15,17,19),2.31,33,2.42,[1,3],(21,23,25,27)),((13,15,17,19),2.50,35,2.66,[1,2,3,4],(21,23,25,27)),((13,15,17,19),2.80,33,2.92,[1,2,3],(21,23,25,27)),((13,15,17,19),3.00,38,3.17,[1],(21,23,25,27)),((13,15,17,19),3.31,33,3.62,[1,2,3,4],(21,23,25,27)),
   ((14,16,18),2.31,43,2.42,[2,3,4],(22,24,26)),((14,16,18),2.50,45,2.66,[1,2,3,4,5],(22,24,26)),((14,16,18),2.80,43,2.92,[2,3,4],(22,24,26)),((14,18),3.00,50,3.17,[3,4,5],(22,26)),((14,18),3.31,43,3.62,[1,2,3,4],(22,26)),
   ((16,),3.00,47,3.17,[2,4],(24,)),((16,),3.31,43,3.41,[2,3,4],(24,)),((16,),3.50,50,3.66,[3,5],(24,)),((16,),3.81,47,3.91,[2,3],(24,)),
   ((20,),2.57,43,2.85,[1],(24,))]
def group(nt):
    bar=nt['s']//BAR+1; b=(nt['s']%BAR)/BEAT
    for i,g in enumerate(G):
        if bar in g[0] and abs(b-g[1])<0.02 and nt['n']==g[2]: return i
    return None
gi=[group(n) if (n['ch']==8 and n['d']<1.0) else None for n in new]
assert all(g is not None for n,g in zip(new,gi) if n['ch']==8 and n['d']<1.0), "a short keyboard note has no group"
gdb=np.zeros(len(G))
def gains(): return [og.get((n['ch'],n['tick'],n['n']),1.0) if g is None else 10**(gdb[g]/20) for n,g in zip(new,gi)]
for it in range(3):
    k=sl.mix_notes(new,P,gains(),only=(8,))[8].mean(1); res=[]
    for i,(bars,b0,n,mb,hs,dbars) in enumerate(G):
        d=[]
        for h in hs:
            lo=10**(lev(o,h*F[n],bars,mb)/10); ld=10**(lev(o,h*F[n],dbars,mb)/10); net=10*np.log10(max(lo-ld,lo*0.1)); d.append(net-lev(k,h*F[n],bars,mb))
        gdb[i]+=np.median(d); res.append([round(float(x-np.median(d)),1) for x in d])
    print('pass',it,'loudness per group dB:',np.round(gdb,1).tolist())
print('leftover per trusted overtone (orig minus mine, dB):'); [print('  ',G[i][0],G[i][1],G[i][2],res[i]) for i in range(len(G))]
json.dump(dict(P=P,gains=gains()),open(outj,'w')); print('saved',outj,len(new),'notes')
