# pattern A, stage 2: hi-hat and strike-noise levels, full synthesized layer, comparison
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, pickle, copy
from dlib import *
import synth, kit, lf
from kit import REF, m, n
d=pickle.load(open('/home/user/work/d/kitA.pkl','rb')); K=copy.deepcopy(d['K']); REFON=d['REFON']
s1=pickle.load(open('/home/user/work/d/A_stage1.pkl','rb')); ev=s1['ev']; notes=s1['notes']; lf_syn=s1['lf_syn']
A1=int(pos(5,0)); BARS=[1,2,3,4]
def voice_wave(name,cache={}):
    if name not in cache:
        v=K[name]; cache[name]=synth.synth(v,n=v['length'],seed=abs(hash(name))%1000+1)
    return cache[name]
def place(y,w,tau,g):
    a=int(round(tau)); e=min(a+len(w),len(y))
    if e>a>=0: y[a:e]+=g*w[:e-a]
# ---- hi-hat: one voice, level per step from the 3.5-11 kHz energy of the first 45 ms, after taking off what the slap puts there
yh=bp(m,3500,11500); W=int(0.045*SR)
def e_hf(sig,p): return float((sig[int(p):int(p)+W]**2).sum())
hat_on=REFON['hat']; hat_ref=e_hf(yh,hat_on); off_h=hat_on-pos(*REF['hat'][:2])
mid=np.zeros(n)
for e in ev: place(mid,voice_wave(e['sound']),e['tau'],e['gain'])
mid_h=bp(mid,3500,11500)
hat_ev=[]
for b in BARS:
    for s in range(16):
        p0=pos(b,s)+off_h
        if p0<300: p0=300
        p=kit.onset_near(yh,p0,before=250,after=250,sm=32); 
        eo=e_hf(yh,p); em=e_hf(mid_h,p); g2=(eo-em)/hat_ref
        if g2>10**(-22/10): hat_ev.append(dict(sound='hat',bar=b,step=s,tau=float(p),gain=float(np.sqrt(g2)),off=float(p-p0),measured_db=float(10*np.log10(g2))))
# three fixed levels (0, -7.9, -12.2 dB), as the measured values cluster: steps 2,6,10,14 loud; 0,4,8,12 soft; 3,7,9,11,15 middle; none on 1,5,13
HATLV={2:0.0,6:0.0,10:0.0,14:0.0,0:-12.2,4:-12.2,8:-12.2,12:-12.2,3:-7.9,7:-7.9,9:-7.9,11:-7.9,15:-7.9}
hat_ev=[h for h in hat_ev if h['step'] in HATLV]
HAT_TRIM=1.5   # dB: the voice comes out a little under the hits it was measured from above 3.5 kHz
for h in hat_ev: h['gain']=10**((HATLV[h['step']]+HAT_TRIM)/20)
print('hat: measured minus snapped level, dB:',' '.join(f"{h['measured_db']-HATLV[h['step']]:+.1f}" for h in hat_ev))
print('hat levels dB by step:')
for b in BARS: print(' bar',b,' '.join((f"{20*np.log10(h['gain']):+5.1f}" if h else '   . ') for h in [next((q for q in hat_ev if q['bar']==b and q['step']==s),None) for s in range(16)]))
# ---- strike noise of the low drum: one noise voice per way of playing it, at the same level on every hit of that kind
thud_ev=[]
for q in notes:
    name='thud_'+q['type']; offt=REFON[name]-pos(*REF[name][:2])
    ref_note=min(notes,key=lambda z:abs(z['tau']-REFON[name])); dt=REFON[name]-ref_note['tau']
    thud_ev.append(dict(sound=name,bar=q['bar'],step=q['step'],tau=float(q['tau']+dt),gain=1.0))
allev=sorted(ev+hat_ev+thud_ev,key=lambda e:e['tau'])
y=lf_syn.copy()
for e in allev: place(y,voice_wave(e['sound']),e['tau'],e['gain'])
mk=np.zeros(n); mk[1000:A1-2000]=1
print('bands',[f'{lo}-{hi}' for lo,hi in BANDS])
for b in BARS:
    k=np.zeros(n); k[max(int(pos(b,0)),1000):int(pos(b+1,0))-2000]=1
    print(' bar',b,'synth minus original dB',np.round(band_db(y,k)-band_db(m,k),1))
a=m[:A1]; s_=y[:A1]
print('mel distance over bars 1-4: synth vs original %.2f dB | original bars 1-2 vs bars 3-4 %.2f dB | silence %.2f dB'%(synth.distance(a,s_),synth.distance(m[int(pos(1,0)):int(pos(3,0))],m[int(pos(3,0)):int(pos(3,0))+int(pos(3,0))-int(pos(1,0))]),synth.distance(a,np.zeros(len(a)))))
pickle.dump(dict(ev=allev,notes=notes,y=y,K=K),open('/home/user/work/d/A_stage2.pkl','wb'))
import soundfile as sf; sf.write('/home/user/work/d/A_syn_mono.wav',y[:A1]*1.0,SR)
