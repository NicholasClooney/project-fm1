# bars 21-28, mono check: known kit voices + low drum notes + strike noise + kick + the new hits, against the original
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, pickle, soundfile as sf, zlib
from dlib import *
import synth, build_b
from kit import REF
x=load(); m=x.mean(1); n=len(m)
d=pickle.load(open('/home/user/work/d/kitA.pkl','rb')); REFON=d['REFON']
sA2=pickle.load(open('/home/user/work/d/A_stage2.pkl','rb')); K=sA2['K']; notesA=sA2['notes']
kn=pickle.load(open('/home/user/work/d/B_known.pkl','rb')); new=pickle.load(open('/home/user/work/d/B_new.pkl','rb'))
wav={}
def vw(name):
    if name not in wav: wav[name]=synth.synth(K[name],n=K[name]['length'],seed=zlib.crc32(name.encode())%1000+1)
    return wav[name]
def place(y,w,tau,g):
    a=int(round(tau)); e=min(a+len(w),len(y))
    if e>a>=0: y[a:e]+=g*w[:e-a]
y=np.zeros(n)
for e in kn['ev']: place(y,vw(e['sound']),e['tau'],e['gain'])
refn={(q['bar'],q['step']):q for q in notesA}
for q in kn['lownotes']:
    r=refn[tuple(q['ref'])]; nn=int(r['dur']*SR)-int(0.004*SR); f_=int(0.004*SR); yy=np.zeros(nn)
    for p in r['partials']: yy+=synth.synth_mode(p,nn)
    yy[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_)); place(y,yy,q['tau'],1.0)
    name='thud_'+r['type']; rn=min(notesA,key=lambda z:abs(z['tau']-REFON[name])); place(y,vw(name),q['tau']+(REFON[name]-rn['tau']),1.0)
for lab,bars_list in (('B',([23,24],[21,22])),('C',([25,26],[27,28]))):
    P=new[lab]
    for bars in bars_list:
        sh=(bars[0]-P['bars'][0])*BARF
        y+=build_b.render_hits(P['hits'],shift=sh)+build_b.render_notes(P['kick'],shift=sh)
print('bands',[f'{lo}-{hi}' for lo,hi in BANDS])
for b in range(21,29):
    k=np.zeros(n); k[int(pos(b,0)):min(int(pos(b+1,0))-2000,n)]=1
    print(' bar',b,'synth minus original dB',np.round(band_db(y,k)-band_db(m,k),1))
a=int(pos(21,0)); b=min(int(pos(29,0)),n)
print('mel distance bars 21-28: synth vs original %.2f dB | original 21-22 vs 23-24 %.2f | silence %.2f'%(synth.distance(m[a:b],y[a:b]),synth.distance(m[a:a+int(2*BARF)],m[a+int(2*BARF):a+int(4*BARF)]),synth.distance(m[a:b],np.zeros(b-a))))
sf.write('/home/user/work/d/B_syn_mono.wav',y,SR)
