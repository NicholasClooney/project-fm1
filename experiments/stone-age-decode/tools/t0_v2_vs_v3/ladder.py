# section x band comparison and the score ladder for t0 v2 and v3
import sys, json; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
sys.path.insert(0,str(S/'m91w/tools')); import t0_v3 as T, t0_v3_notes as N3, t0_v3_score as SC
import tone2
NOTE='higher is closer, 100% = original against its own repeat'
P=T.load_settings(); O,ref=T.load_original(str(S/'orig/sabgm_t0.wav'))
cal=SC.calibrate(str(S/'m91w/scratch/work/audio'))
SECS={'1-4':(1,4),'5-12':(5,12),'13-20':(13,20),'21-24':(21,24),'25-28':(25,28),'all':(1,29)}
def mix(drums,parts,rt=1.3,lp=8000):
    m=drums.copy() if drums is not None else np.zeros((N+SR,2)); send=np.zeros((N+SR,2))
    for st,sd in parts: m+=st; send+=st*sd
    m+=T.reverb(send,rt=rt,lp=lp,pre=0.018); th=0.9; a=np.abs(m); mk=a>th; m[mk]=np.sign(m[mk])*(th+(0.999-th)*np.tanh((a[mk]-th)/(0.999-th))); return m[:N]
# v3 pieces
st3=T.render(N3.all_notes(),P,ref); d3=T.drum_layer(O,P); P0=dict(P); P0['deep_drum_synth']=False; d3full=T.drum_layer(O,P0)
L3=(st3['lead'],P['lead_send']); M3=(st3['mallet'],P['mallet_send']); K3=(st3['pluck'],P['pluck_send']); D3=(st3['deep'],0.0)
# v2 pieces
d2=v2('drums'); L2=(v2('lead'),0.3); M2=(v2('mallet'),0.0); B2=(v2('bell'),0.1)
chk2=mix(d2,[L2,M2,B2]); chk3=mix(d3,[L3,M3,K3,D3])
print('rebuild check, max sample difference: v2',float(np.abs(chk2-v2()[:N]).max()),' v3',float(np.abs(chk3-v3()[:N]).max()))
hp=lambda x: ss.sosfiltfilt(ss.butter(6,165,'hp',fs=SR,output='sos'),x,axis=0)
LADDER=[
 ('v2 ladder',[('v2 drum layer alone',mix(d2,[])),('+ lead',mix(d2,[L2])),('+ mallet and bell = v2',mix(d2,[L2,M2,B2]))]),
 ('v3 ladder',[('v3 drum layer alone (high-passed at 165 Hz)',mix(d3,[])),('+ synthesized deep drum',mix(d3,[D3])),('+ lead',mix(d3,[D3,L3])),('+ mallet',mix(d3,[D3,L3,M3])),('+ plucked string = v3',mix(d3,[D3,L3,M3,K3]))]),
 ('one v3 change at a time, on top of v2',[('v2',mix(d2,[L2,M2,B2])),
   ('drum layer: v3\'s (bars 1-4 only, not high-passed), v2 parts',mix(d3full,[L2,M2,B2])),
   ('deep drum: v2 drum layer high-passed at 165 Hz + v3 deep drum',mix(hp(d2),[D3,L2,M2,B2])),
   ('drum layer and deep drum both v3\'s, v2 parts',mix(d3,[D3,L2,M2,B2])),
   ('lead: v3\'s (2 dB lower, plus the held C5)',mix(d2,[L3,M2,B2])),
   ('mallet: v3\'s instead of v2\'s mallet and bell',mix(d2,[L2,M3])),
   ('mallet and plucked string: v3\'s instead of v2\'s mallet and bell',mix(d2,[L2,M3,K3])),
   ('plucked string: v3\'s added to all of v2',mix(d2,[L2,M2,B2,K3]))]),
 ('one v2 part at a time, on top of v3',[('v3',chk3),
   ('v2 drum layer instead of v3 drum layer + deep drum',mix(d2,[L3,M3,K3])),
   ('v2 mallet and bell instead of v3 mallet and plucked string',mix(d3,[D3,L3,M2,B2]))]),
]
res={}
for title,rows in LADDER:
    print(f'\n## {title}   ({NOTE})'); print(f"{'':66s}"+' '.join(f'{k:>7s}' for k in SECS))
    for name,m in rows:
        sc=SC.score(cal,m,SECS); res[f'{title} | {name}']={k:round(float(v),1) for k,v in sc.items()}
        print(f'{name:66s}'+' '.join(f'{sc[k]:6.1f}%' for k in SECS))
json.dump(dict(note=NOTE,scores=res),open(str(S/'m911')+'/ladder.json','w'),indent=1)
# save the mixes used later
# ---- section x band: level difference and band-limited log-mel distance
BANDS=[('30-165 Hz (deep drum)',30,165),('165-430 Hz (hand drums, plucked string)',165,430),('430-1150 Hz (mallet, lead)',430,1150),('1.15-3 kHz',1150,3000),('3-6 kHz',3000,6000),('6-11 kHz (shaker)',6000,11000)]
import librosa
melf=librosa.mel_frequencies(n_mels=80,fmin=30,fmax=11000)
g=cal['gain']; Lo=cal['Lo']; L2m=tone2.logmel(chk2.mean(1)*g); L3m=tone2.logmel(chk3.mean(1)*g)
bars=lambda L,a,b: L[:,int((a-1)*BAR/441):int(b*BAR/441)]
SEC2={'1-4':(1,4),'5-12':(5,12),'13-20':(13,20),'21-24':(21,24),'25-28':(25,28)}
out={}
print('\n## per section and band: level against the original (dB, + = louder than the original) and mean |log-mel difference| (dB, lower is closer; "own repeat" = the original against its own repeat of that section, where it has one)')
for sec,(a,b) in SEC2.items():
    print(f'bars {sec}')
    rep={'5-12':((5,8),(9,12)),'13-20':((13,16),(17,20))}.get(sec)
    for bn,lo,hi in BANDS:
        sel=(melf>=lo)&(melf<hi); row={}
        A=np.maximum(bars(Lo,a,b)[sel],-50)
        for nm,Lm in (('v2',L2m),('v3',L3m)):
            Bm=np.maximum(bars(Lm,a,b)[sel],-50); n=min(A.shape[1],Bm.shape[1])
            lvl=10*np.log10((10**(Bm[:,:n]/10)).mean())-10*np.log10((10**(A[:,:n]/10)).mean()); row[nm]=(round(float(lvl),1),round(float(np.abs(A[:,:n]-Bm[:,:n]).mean()),2))
        own=None
        if rep:
            A1=np.maximum(bars(Lo,*rep[0])[sel],-50); A2=np.maximum(bars(Lo,*rep[1])[sel],-50); n=min(A1.shape[1],A2.shape[1]); own=round(float(np.abs(A1[:,:n]-A2[:,:n]).mean()),2)
        out[f'{sec}|{bn}']=dict(v2=row['v2'],v3=row['v3'],own=own)
        print(f"   {bn:42s} v2 level {row['v2'][0]:+5.1f} dB, distance {row['v2'][1]:5.2f} | v3 level {row['v3'][0]:+5.1f} dB, distance {row['v3'][1]:5.2f} | own repeat {own}")
json.dump(out,open(str(S/'m911')+'/bands.json','w'),indent=1)
