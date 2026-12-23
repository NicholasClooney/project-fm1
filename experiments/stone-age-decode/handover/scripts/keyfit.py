# fit the low keyboard-like G (bars 6,8,10,12): overtone levels and fade rates from the original minus the drum-only bar 4
import sys, json, copy, numpy as np, soundfile as sf
sys.path.insert(0,'/home/user/sa/scripts'); import sl
from sl import SR,BAR
BEAT=BAR/4; N=8192; f=np.fft.rfftfreq(4*N,1/SR); w=np.hanning(N)
o,_=sf.read('/home/user/sa/audio/sabgm_t1.wav'); o=o.mean(1)
def P_(x,b,bt):
    c=int((b-1)*BAR+bt*BEAT); return np.abs(np.fft.rfft(x[c-N//2:c+N//2]*w,4*N))**2
BT=(1.8,2.1,2.4,2.7,3.0,3.3,3.6); H=8
def prof(x,sub):
    out=np.zeros((len(BT),H))
    for i,bt in enumerate(BT):
        for b in (6,8,10,12):
            S=np.maximum(P_(x,b,bt)-(P_(o,4,bt) if sub else 0),0)
            for h in range(H): out[i,h]+=S[(f>(h+1)*98.0*0.975)&(f<(h+1)*98.0*1.025)].max()/4
    return 10*np.log10(out+1e-12)
T=prof(o,True)
T[:,7]=np.minimum(T[:,7],T[:,6]+3)     # 8th overtone (784 Hz) is where the mallet's G5 sits in bar 12; don't trust it above the 7th
tsec=np.array(BT)*BEAT/SR-1.5*BEAT/SR
notes=[n for n in sl.read_notes(sys.argv[1]) if n['ch']==8]; Pm=copy.deepcopy(sl.DEF); Pm.update(key_h=[0,-6,-11,-9,-15,-17,-24,-26],key_dec=[13,8,7,6,7,7,7,7])
for it in range(5):
    st=sl.mix_notes(notes,Pm,None,only={8}); M=prof(st[8].mean(1),False)
    for h in range(H):
        so=np.polyfit(tsec,T[:,h],1); sm=np.polyfit(tsec,M[:,h],1)      # level at note start and fade rate (dB/s)
        Pm['key_dec'][h]=float(np.clip(Pm['key_dec'][h]+0.8*(sm[0]-so[0]),0,40)); Pm['key_h'][h]=float(Pm['key_h'][h]+0.8*(so[1]-sm[1]))
ref=Pm['key_h'][0]; g=10**(ref/20); Pm['key_h']=[round(v-ref,1) for v in Pm['key_h']]; Pm['key_dec']=[round(v,1) for v in Pm['key_dec']]
print('overtone levels dB:',Pm['key_h']); print('fade rates dB/s:',Pm['key_dec']); print('level factor for the note:',round(g,3))
print('orig vs fitted, level per overtone at beats',BT); st=sl.mix_notes(notes,Pm,[g]*len(notes),only={8}); M=prof(st[8].mean(1),False)
for i in range(len(BT)): print("  ",np.round(T[i],0),"|",np.round(M[i],0))
json.dump(dict(key_h=Pm['key_h'],key_dec=Pm['key_dec'],key_gain=g),open(sys.argv[2],'w'))
