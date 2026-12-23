# render t1's bass part on the FM1 simulator, note by note, with the fitted voice and per-note loudness
# usage: fmbass_render.py <voice.json> <mid> <fit.json> <ref_bass_stem.wav> <out.wav> [extra_gain_dB]
import sys, json, numpy as np, soundfile as sf
sys.path.insert(0,'/home/user/sa/scripts'); import sl; from fmlib import *
from sl import BAR,NB
vj,mid,fitj,ref,out=sys.argv[1:6]; gdb=float(sys.argv[6]) if len(sys.argv)>6 else 0.0
src=open('/home/user/sa/scripts/fmbass2.py').read(); PE=json.load(open('/home/user/sa/out/v/fm_pitch.json'))
exec("def build"+src.split("def build")[1].split("def track_loss")[0])
p=json.load(open(vj))['p']; [p.setdefault(k,0) for k in ('k2','k3','k4','k5','k6')]; allnotes=sl.read_notes(mid); gains=json.load(open(fitj))['gains']
N=NB*BAR+SR; x=np.zeros(N); xs=np.zeros(N); SCOOPONLY=len(sys.argv)>8 and sys.argv[8]=='scooponly';   # scooponly: write only the bar-start notes, at the loudness they have in the full bass line
V={True:build(p,True),False:build(p,False)}
if len(sys.argv)>7 and sys.argv[7]=='small':      # every other note starts about a semitone flat and reaches pitch in ~90 ms
    vb=bytearray(V[False]); vb[126:130]=bytes((44,99,99,0)); vb[130:134]=bytes((50,50,50,46)); V[False]=bytes(vb)
for nt,g in zip(allnotes,gains):
    if nt['ch']!=0: continue
    sc=(nt['n']==40) or (nt['n']==43 and nt['tick']%1920<200)
    y=emu.render([dict(voice=V[sc],channel=0,events=[(0.0,'on',nt['n'],100),(nt['d'],'off',nt['n'],0)])],nt['d']+0.4)[:,0].astype(float)
    e=min(N,nt['s']+len(y)); x[nt['s']:e]+=g*y[:e-nt['s']]
    if sc: xs[nt['s']:e]+=g*y[:e-nt['s']]
r,_=sf.read(ref); r=r.mean(1); a,b=4*BAR,20*BAR
gg=np.sqrt((r[a:b]**2).mean()/(x[a:b]**2).mean())*10**(gdb/20); x*=gg
if SCOOPONLY: x=xs*gg
sf.write(out,np.stack([x,x],1),SR,subtype='PCM_16'); print('gain applied dB',round(20*np.log10(gg),1),'peak',round(float(np.abs(x).max()),3))
open(out.replace('.wav','_scoop.vced'),'wb').write(V[True]); open(out.replace('.wav','_plain.vced'),'wb').write(V[False])   # with 'small' this is the small-slide voice
