# round 3: drum MIDI (approximate General MIDI mapping) and listening files
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, json, soundfile as sf, subprocess, mido, os
SR=44100; BAR=105808; OUT=sys.argv[1]; os.makedirs(OUT+'/listen',exist_ok=True)
kit=json.load(open(OUT+'/t1_drum_kit_r3.json')); notes=json.load(open(OUT+'/t1_drum_notes_r3.json')); BARF=notes['bar_samples']
# ---------- MIDI
GM={'slap':62,'conga':63,'congaT':64,'tomd':45,'ringa':65,'ringb':66,'hat':42}
def hit_note(nm):
    v=kit['voices'][nm]
    if nm in GM: return GM[nm],None
    if nm.startswith('thud'): return None,None
    lv=10*np.log10(sum(10**(max(b['db'])/10) for b in v['noise'])+sum(10**(max(q['a_db'])/10)*400 for q in v['modes'])+1e-30)
    if nm[0]=='D': return 70,lv                                   # highs of bars 7-8: shaker
    strong=[q for q in v['modes'] if max(q['a_db'])>-40]
    if not strong: return 69,lv                                   # noise only: second shaker / hat
    f=float(np.mean(max(strong,key=lambda q:max(q['a_db']))['f']))
    return (47 if f<300 else 77 if f<700 else 76 if f<1500 else 75),lv
ev=[]   # (sample, note, velocity)
lvs=[hit_note(n)[1] for n in kit['voices'] if hit_note(n)[1] is not None]; med=float(np.median(lvs))
def add_bar_events(src_bar,dst_bar,what):
    sh=(dst_bar-src_bar)*BARF
    inb=lambda e: e['bar']==src_bar
    if 'kit' in what or 'new' in what or 'hf' in what:
        for h in notes['hits']:
            if not inb(h): continue
            nm=h['voice']; k=nm[0] in 'BCD' and nm[1:].isdigit(); isd=k and nm[0]=='D'
            if (isd and 'hf' not in what) or (k and not isd and 'new' not in what) or (not k and 'kit' not in what): continue
            n_,lv=hit_note(nm)
            if n_ is None: continue
            vel=96+3*h['level_db'] if lv is None else 84+2.5*(lv-med)
            ev.append((h['sample']+sh,n_,int(np.clip(round(vel),8,127))))
    if 'low' in what:
        for q in notes['low_drum_notes']:
            if inb(q): ev.append((q['sample']+sh,41,int(np.clip(round(100+2*(max(q['partials'][0]['a_db'])+12)),30,127))))
    if 'kick' in what:
        for q in notes['kick_notes']:
            if inb(q): ev.append((q['sample']+sh,36,int(np.clip(round(100+2*(max(q['partials'][0]['a_db'])+16)),30,127))))
for b in (1,2,3,4): add_bar_events(b,b,('kit','low'))
for b in range(21,29): add_bar_events(b,b,('kit','new','low','kick'))
for b in range(13,21): add_bar_events(23+(b-13)%2,b,('kit','new','low','kick'))
for b in range(5,13):
    add_bar_events(3+(b-5)%2,b,('low',)); add_bar_events(23+(b-5)%2,b,('new',)); add_bar_events(7+(b-5)%2,b,('hf',)); add_bar_events(b,b,('kit',))
ev=[e for e in ev if not (e[1]==42 and False)]
TPB=480; tick=lambda s: max(0,int(round(s/BARF*4*TPB)))
mid=mido.MidiFile(ticks_per_beat=TPB); tr=mido.MidiTrack(); mid.tracks.append(tr)
tr.append(mido.MetaMessage('track_name',name='t1 drums (synthesized layer, round 3)',time=0)); tr.append(mido.MetaMessage('set_tempo',tempo=int(round(BARF/4/SR*1e6)),time=0)); tr.append(mido.MetaMessage('time_signature',numerator=4,denominator=4,time=0))
msgs=[]
for s,n_,v in ev: t=tick(s); msgs.append((t,1,n_,v)); msgs.append((t+50,0,n_,0))
msgs.sort(); last=0
for t,on,n_,v in msgs:
    tr.append(mido.Message('note_on' if on else 'note_off',channel=9,note=n_,velocity=v,time=t-last)); last=t
mid.save(OUT+'/t1_drums_r3.mid')
import collections; cnt=collections.Counter(e[1] for e in ev); print('midi notes:',len(ev),dict(sorted(cnt.items())))
# ---------- listening files
def mp3(sig,path,br='192k'):
    tmp='/home/user/work/d/_tmp.wav'; sf.write(tmp,np.clip(sig,-1,1),SR,subtype='PCM_16'); subprocess.run(['ffmpeg','-y','-loglevel','error','-i',tmp,'-b:a',br,path],check=True)
fade=lambda s,k=600: s*np.minimum(1,np.minimum(np.arange(len(s))/k,(len(s)-1-np.arange(len(s)))/k))[:,None]
orig,_=sf.read('/home/user/work/sa/audio/sabgm_t1.wav'); mix,_=sf.read('/home/user/work/sa/out/v/t1_v35_syn_r3.wav'); dr,_=sf.read('/home/user/work/sa/out/v/drums_syn_r3.wav')
L=min(len(orig),len(mix)); g=np.sqrt((orig[:L]**2).mean()/(mix[:L]**2).mean()); print('mix gain to match the original loudness: %.2f dB'%(20*np.log10(g)))
g=min(g,0.99/np.abs(mix).max()); mixg=mix*g
gap=np.zeros((int(0.8*SR),2)); parts=[]
for b0 in (21,5,13):
    a=(b0-1)*BAR; e=a+4*BAR+int(0.2*SR); parts+=[fade(orig[a:e].copy()),gap,fade(mixg[a:e].copy()),gap]
mp3(np.vstack(parts[:-1]),OUT+'/listen/t1_bars_21-24_5-8_13-16_original_then_synth_r3.mp3')
mp3(mixg,OUT+'/listen/t1_whole_track_synth_drums_r3.mp3')
# bar by bar, drums only in the original here: bars 23, 24, 25, 26, each as original then synthesized, with a longer pause between bars
parts=[]; g1=np.zeros((int(0.45*SR),2)); g2=np.zeros((int(1.3*SR),2)); drg=dr*g
for b in (23,24,25,26):
    a=(b-1)*BAR-300; e=a+BAR+int(0.12*SR); parts+=[fade(orig[a:e].copy()),g1,fade(drg[a:e].copy()),g2]
mp3(np.vstack(parts[:-1]),OUT+'/listen/t1_bars_23_24_25_26_one_by_one_original_then_synth_r3.mp3')
for f in sorted(os.listdir(OUT+'/listen')):
    if '_r3' in f: print(f, os.path.getsize(OUT+'/listen/'+f)//1024,'kB')
