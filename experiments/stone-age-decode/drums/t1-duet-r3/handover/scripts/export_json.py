# Writes the whole-track drum data as two JSON files (numbers only, no audio):
#   kit   : every voice (partials + noise bands + left/right placement + noise sequence number)
#   notes : every hit and note in the bars that were measured (1-4, 7-8 highs, 21-28), the arrangement of bars 5-20, the bars 9-20 trims
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, pickle, json
from dlib import *
D='/home/user/work/d/'; OUT=sys.argv[1] if len(sys.argv)>1 else '/home/user/work/out'
K=pickle.load(open(D+'A_stage2.pkl','rb'))['K']; sA=pickle.load(open(D+'A_stage2.pkl','rb')); evA=sA['ev']; notesA=sA['notes']
REFON=pickle.load(open(D+'kitA.pkl','rb'))['REFON']; PAN=pickle.load(open(D+'A_stereo.pkl','rb'))['PAN']; SEEDS=pickle.load(open(D+'A_seeds.pkl','rb'))
kn=pickle.load(open(D+'B_known.pkl','rb')); new=pickle.load(open(D+'B_new2.pkl','rb')); Dn=pickle.load(open(D+'D_new.pkl','rb'))
def clean(o):
    if isinstance(o,dict): return {k:clean(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [clean(v) for v in o]
    if isinstance(o,np.ndarray): return [clean(v) for v in o.tolist()]
    if isinstance(o,(np.floating,float)): return round(float(o),4)
    if isinstance(o,(np.integer,)): return int(o)
    return o
voices={}; hits=[]; low=[]; kick=[]
for name,v in K.items(): voices[name]=dict(v,pan=PAN[name],seed=SEEDS[name],kind='kit')
lvl=lambda g: round(float(20*np.log10(max(g,1e-6))),1)
for e in evA: hits.append(dict(voice=e['sound'],bar=e['bar'],step=e['step'],sample=e['tau'],gain=e['gain'],level_db=lvl(e['gain']),section='bars 1-4'))
def low_note(q,tau,bar,step):
    ps=[dict(p,pan=PAN['low'] if i==0 else PAN['tone245']) for i,p in enumerate(q['partials'])]
    return dict(bar=bar,step=step,sample=tau,dur=q['dur'],type=q['type'],partials=ps)
for q in notesA: low.append(low_note(q,q['tau'],q['bar'],q['step']))
for e in kn['ev']: hits.append(dict(voice=e['sound'],bar=e['bar'],step=e['step'],sample=e['tau'],gain=e['gain'],level_db=lvl(e['gain']),section='bars 21-28'))
refn={(q['bar'],q['step']):q for q in notesA}
L2=pickle.load(open(D+'B_low2.pkl','rb'))     # bars 23-26 lows, measured again on the original (refit_low.py); 21-22 and 27-28 repeat them
for q in kn['lownotes']:
    r=refn[tuple(q['ref'])]
    name='thud_'+r['type']; rn=min(notesA,key=lambda z:abs(z['tau']-REFON[name]))
    hits.append(dict(voice=name,bar=q['bar'],step=q['step'],sample=q['tau']+(REFON[name]-rn['tau']),gain=1.0,level_db=0.0,section='bars 21-28'))
for q in L2['low']:
    for dst in ((q['bar'],) if q['bar'] in (25,26) else (q['bar'],q['bar']-2)) if q['bar'] in (23,24) else (q['bar'],q['bar']+2):
        low.append(low_note(q,q['tau']+(dst-q['bar'])*BARF,dst,q['step']))
for q in L2['kick']:
    pan=next((k.get('pan',(1.0,1.0)) for lab in ('B','C') for k in new[lab]['kick'] if k['bar']==q['bar'] and k['step']==q['step']),(1.0,1.0))
    for dst in ((q['bar'],q['bar']-2) if q['bar'] in (23,24) else (q['bar'],q['bar']+2)):
        kick.append(dict(bar=dst,step=q['step'],sample=q['tau']+(dst-q['bar'])*BARF,dur=q['dur'],partials=[dict(p,pan=pan) for p in q['partials']]))
for lab,tl in (('B',([23,24],[21,22])),('C',([25,26],[27,28]))):
    P=new[lab]
    for i,h in enumerate(P['hits']):
        nm=f"{lab}{i:02d}"; voices[nm]=dict(h['voice'],seed=11+i,kind='one hit of pattern '+lab,measured_at=dict(bar=h['bar'],step=h['step']))
        for bars in tl:
            sh=(bars[0]-P['bars'][0])*BARF; bb,st,_=barstep(h['tau']+sh-300+600)
            hits.append(dict(voice=nm,bar=h['bar']+bars[0]-P['bars'][0],step=h['step'],sample=h['tau']+sh,gain=1.0,level_db=0.0,section='bars 21-28'))
# bars 5-12: the six kit sounds are placed where they were found under the pitched parts (detect_mid.py), at the level found there.
# A step that pattern B has but that could not be found reliably keeps pattern B's level.
MD=pickle.load(open(D+'mid_detect.pkl','rb')); SIX=('slap','tomd','conga','ringa','ringb','congaT')
evB={}
for e in kn['ev']:
    if e['bar'] in (23,24): evB.setdefault((e['sound'],e['bar']%2,e['step']),[]).append(e)
for (name,sec,par,st),r in sorted(MD.items()):
    if sec!='5-12': continue
    good=r['ok'] and r['g'] is not None and r['g']>-8 and r['ncc']>=0.8
    if not good and r['B'] is None: continue
    g_db,off,src=(r['g'],r['off'],'found in bars 5-12') if good else (r['B'][0],r['B'][1],'pattern B level, not confirmed')
    for b in range(5,13):
        if b%2!=par: continue
        t0=pos(b,st)+off; hits.append(dict(voice=name,bar=b,step=st,sample=t0,gain=10**(g_db/20),level_db=round(g_db,1),section='bars 5-12 kit',basis=src))
        mains=[e for e in evB.get((name,par,st),[]) if e.get('note')!='ruff']; ruffs=[e for e in evB.get((name,par,st),[]) if e.get('note')=='ruff']
        if mains:
            for e in ruffs:      # grace strokes keep their timing and level relative to the main hit
                gg=e['gain']/mains[0]['gain']*10**(g_db/20); hits.append(dict(voice=name,bar=b,step=st,sample=t0+(e['tau']-mains[0]['tau']),gain=gg,level_db=lvl(gg),section='bars 5-12 kit',basis=src+', grace stroke'))
for i,h in enumerate(Dn['hits']):
    nm=f"D{i:02d}"; voices[nm]=dict(h['voice'],seed=501+i,kind='one hit of bars 7-8, above 900 Hz only',measured_at=dict(bar=h['bar'],step=h['step']))
    hits.append(dict(voice=nm,bar=h['bar'],step=h['step'],sample=h['tau'],gain=1.0,level_db=0.0,section='bars 7-8 highs'))
hits.sort(key=lambda e:e['sample']); low.sort(key=lambda e:e['sample']); kick.sort(key=lambda e:e['sample'])
import os
tab=np.load(D+'trim_table_r3.npy') if os.path.exists(D+'trim_table_r3.npy') else np.zeros((12,16,10))
kitj=dict(what="t1 drum and percussion voices, synthesis parameters only (no audio). A voice is a set of partials (frequency and level on knot times t, start phase, ring-out rate) plus noise bands (level on knot times), each with left/right gains; 'seed' picks the noise sequence. Ten kit voices are reused at fixed levels; the B/C/D voices are single hits measured one by one and are not yet grouped into named instruments.",sample_rate=SR,voices=voices)
notesj=dict(what="t1 drum notes for the synthesized drum layer. 'sample' is the position in 44.1 kHz samples from the start of the track; steps are 0-15 per bar on the swung grid. Bars 1-4, the highs of bars 7-8 and bars 21-28 are written out hit by hit. Bars 5-20 are arranged from those bars as 'arrangement' says, the way the v3.5 recreation arranged its slices.",
  sample_rate=SR,bar_samples=BARF,slice_grid=dict(bar_samples=105808,step_offsets_in_beat=[0,7938],beat_samples=13226,pre=220,crossfade=220),
  arrangement=dict(bars_1_4="as written (bars 3-4 are cut per step and laid over bars 1-4, as v3.5 did)",
    bars_5_12="below 140 Hz: the steps of bars 3-4; 140 Hz to 1 kHz: the steps of bars 23-24 without their six kit sounds (slap, tomd, conga, congaT, ringa, ringb), with steps 13 of the first bar and 5 of the second taken from bars 3-4 and everything above 700 Hz on the beats 6 dB softer, plus the hits of section 'bars 5-12 kit', which were found in the original under the pitched parts; above 1 kHz: the steps of bars 7-8",
    bars_13_20="the steps of bars 23-24, 4 dB softer above 7 kHz",bars_21_24="the steps of bars 23-24",bars_25_28="the steps of bars 25-26",
    trims="bars 9-20 then get the per-step, per-band trims in trim_bars_9_20 (dB): the ones v3.5 applied to its slices under the pitched parts, except 180 Hz to 2.8 kHz in bars 9-12, left untrimmed because the kit hits there now sit at the levels found in the original"),
  trim_bars_9_20=dict(band_edges_hz=[0,90,180,350,700,1400,2800,4000,5600,8000,22051],db_by_bar_step_band=tab),
  hits=hits,low_drum_notes=low,kick_notes=kick)
json.dump(clean(kitj),open(OUT+'/t1_drum_kit_r3.json','w'),separators=(',',':')); json.dump(clean(notesj),open(OUT+'/t1_drum_notes_r3.json','w'),separators=(',',':'))
import os; print(len(voices),'voices,',len(hits),'hits,',len(low),'low drum notes,',len(kick),'kick notes;',{f:os.path.getsize(OUT+'/'+f)//1024 for f in ('t1_drum_kit_r3.json','t1_drum_notes_r3.json')},'kB')
