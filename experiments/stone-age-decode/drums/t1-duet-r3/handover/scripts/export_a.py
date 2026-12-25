# pattern A: stereo placement, synthesized stereo layer, listening files, score against the original
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, scipy.signal as ss, pickle, json, soundfile as sf, subprocess, os
from dlib import *
import synth, kit, lf
from kit import REF, m, n, x
d=pickle.load(open('/home/user/work/d/kitA.pkl','rb')); REFON=d['REFON']; SN=d['SN']
s2=pickle.load(open('/home/user/work/d/A_stage2.pkl','rb')); ev=s2['ev']; notes=s2['notes']; K=s2['K']
A1=int(pos(5,0)); OUT='/mnt/project-files/fm1-t1-drums'; os.makedirs(OUT+'/listen',exist_ok=True)
def pan_of(lo,hi,on,dur=0.06):
    a=int(on); b=a+int(dur*SR); L=bp(x[a-2000:b+2000,0],lo,hi)[2000:-2000]; R=bp(x[a-2000:b+2000,1],lo,hi)[2000:-2000]; M=(L+R)/2
    rm=np.sqrt((M**2).mean())+1e-12; return float(np.sqrt((L**2).mean())/rm), float(np.sqrt((R**2).mean())/rm)
CORE={'slap':(650,2600),'conga':(320,420),'congaT':(265,1500),'tomd':(250,1250),'ringa':(480,1100),'ringb':(480,1100),'hat':(3500,11500),'thud_plain':(300,1500),'thud_swoop':(300,1500),'thud_glide':(300,1500)}
PAN={k:pan_of(*CORE[k],REFON[k]) for k in CORE}
ref_plain=min(notes,key=lambda q:abs(q['tau']-REFON['thud_plain']))
PAN['low']=pan_of(60,215,notes[8]['tau']+400,0.1); PAN['tone245']=pan_of(228,262,notes[7]['tau']+3000,0.15)
print('left/right gain per sound:',{k:(round(a,2),round(b,2)) for k,(a,b) in PAN.items()})
wav={}
def voice_wave(name):
    if name not in wav: wav[name]=synth.synth(K[name],n=K[name]['length'],seed=abs(hash(name))%1000+1)
    return wav[name]
import zlib
def voice_wave(name):
    if name not in wav: wav[name]=synth.synth(K[name],n=K[name]['length'],seed=zlib.crc32(name.encode())%1000+1)
    return wav[name]
Y=np.zeros((n,2))
def place(w,tau,g,pan):
    a=int(round(tau)); e=min(a+len(w),n)
    if e>a>=0:
        Y[a:e,0]+=g*pan[0]*w[:e-a]; Y[a:e,1]+=g*pan[1]*w[:e-a]
for e in ev: place(voice_wave(e['sound']),e['tau'],e['gain'],PAN[e['sound']])
for q in notes:
    nn=int(q['dur']*SR)-int(0.004*SR); f_=int(0.004*SR)
    for i,p in enumerate(q['partials']):
        yy=synth.synth_mode(p,nn); yy[-f_:]*=0.5*(1+np.cos(np.pi*np.arange(f_)/f_)); place(yy,q['tau'],1.0,PAN['low'] if i==0 else PAN['tone245'])
mk=np.zeros(n); mk[1000:A1-2000]=1
for c,lab in ((0,'left'),(1,'right')):
    print(lab,'synth minus original dB per band, bars 1-4:',np.round(band_db(Y[:,c],mk)-band_db(x[:,c],mk),1))
pickle.dump(dict(Y=Y[:A1+SR],PAN=PAN),open('/home/user/work/d/A_stereo.pkl','wb'))
# ---- listening files
def mp3(sig,path,br='192k'):
    tmp='/home/user/work/d/_tmp.wav'; sf.write(tmp,np.clip(sig,-1,1),SR,subtype='PCM_16'); subprocess.run(['ffmpeg','-y','-loglevel','error','-i',tmp,'-b:a',br,path],check=True)
fade=lambda s,k=400: s*np.minimum(1,np.minimum(np.arange(len(s))/k,(len(s)-1-np.arange(len(s)))/k))[:,None]
gap=np.zeros((int(0.7*SR),2)); end=A1+int(0.25*SR)
o=fade(x[:end].copy()); s=fade(Y[:end].copy())
mp3(np.vstack([o,gap,s,gap,o,gap,s]),OUT+'/listen/t1_drums_bars_1-4_original_then_synth_x2_r1.mp3')
mp3(s,OUT+'/listen/t1_drums_bars_1-4_synth_only_r1.mp3')
# sound by sound: original hit (cut from the mix in the sound's band), then the synthesized hit
order=['slap','conga','congaT','tomd','ringa','ringb','hat']; parts=[]; g2=np.zeros((int(0.3*SR),2)); g3=np.zeros((int(0.8*SR),2))
for name in order:
    lo,hi=REF[name][2:4]; on=REFON[name]; L=int(max(REF[name][4],0.12)*SR)+int(0.15*SR)
    oh=np.stack([bp(x[on-3000:on+L+3000,c],lo,hi)[3000-PRE:3000+L] for c in (0,1)],1)
    w=voice_wave(name)[:L]; sh=np.zeros((L+PRE,2)); sh[PRE:PRE+len(w),0]=PAN[name][0]*w; sh[PRE:PRE+len(w),1]=PAN[name][1]*w
    pk=max(np.abs(oh).max(),np.abs(sh).max()); k=0.5/pk
    parts+=[fade(oh*k,200),g2,fade(sh*k,200),g2,fade(oh*k,200),g2,fade(sh*k,200),g3]
# low drum: one bar of the low band, original then synthesized
a=int(pos(2,0))-300; b=int(pos(3,0))-300
ol=np.stack([bp(x[a-3000:b+3000,c],0,290)[3000:-3000] for c in (0,1)],1); sl=np.stack([bp(Y[a-3000:b+3000,c],0,290)[3000:-3000] for c in (0,1)],1)
parts+=[fade(ol),g2,fade(sl),g3]
mp3(np.vstack(parts),OUT+'/listen/t1_drums_sound_by_sound_original_then_synth_r1.mp3')
print('listening files written')
# ---- swap into the v3.5 drum layer for the tone score
dr,_=sf.read('/home/user/work/sa/out/v/drums4.wav'); dn=dr.copy(); e=min(A1,len(dn)); XF=2000
dn[:e]=Y[:e]; dn[e-XF:e]=Y[e-XF:e]*np.linspace(1,0,XF)[:,None]+dr[e-XF:e]*np.linspace(0,1,XF)[:,None]
sf.write('/home/user/work/sa/out/v/drums_synA.wav',dn,SR,subtype='PCM_16')
