# export a hand-built t0 version (t0try.py output): listening files, MIDI and review-page files in the same layout as t1's
# usage: t0export.py <prefix of t0try output, e.g. out/t0/t0_c7> <version label, e.g. v2>
import sys, json, subprocess, os, shutil, glob, numpy as np, soundfile as sf, mido
sys.path.insert(0,'/home/user/sa/scripts'); import t0lib as L, t0notes
pre,ver=sys.argv[1],sys.argv[2]; SR=L.SR; BAR=L.BAR; N=L.N; nm='t0'
T='/mnt/project-files/stone-age-music/t0/'; R='/mnt/project-files/stone-age-music/review/'; os.makedirs(R+f'{nm}_{ver}',exist_ok=True); W=pre+'_tmp.wav'
def mp3(x,out,q='2'): sf.write(W,x,SR,subtype='PCM_16'); subprocess.run(['ffmpeg','-y','-loglevel','error','-i',W,'-codec:a','libmp3lame','-q:a',q,out],check=True)
def fade(x,n=441): x=x.copy(); x[:n]*=np.linspace(0,1,n)[:,None]; x[-n:]*=np.linspace(1,0,n)[:,None]; return x
o=L.OS[:N]; r,_=sf.read(pre+'.wav'); gap=np.zeros((int(0.35*SR),2))
mp3(r,T+f'sabgm_t0_recreation_{ver}.mp3')
mp3(np.concatenate(sum([[fade(o[(a-1)*BAR:(a+3)*BAR]),gap,fade(r[(a-1)*BAR:(a+3)*BAR]),gap] for a in (5,13,17,25)],[])),T+f'sabgm_t0_original_vs_recreation_{ver}.mp3')
PARTS=[('lead','Lead: flute-like voice, sounds an octave up, vibrato after about 0.6 s'),('mallet','Marimba-like struck instrument (melody and quieter notes behind it)'),('bell','High struck notes, C#6 and up (same voice for now; some may be percussion overtones)')]
names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']; pn=lambda n:f"{names[n%12]}{n//12-1}"; notes=t0notes.all_notes()
for f in glob.glob(R+'t0_*.mp3')+glob.glob(R+'t0_notes.json'): os.remove(f)     # the earlier automatic version's files stay in review/t0_v1/
for pid in ['drums','reverb']+[p[0] for p in PARTS]: mp3(sf.read(pre+f'_{pid}.wav')[0][:N],R+f't0_{pid}.mp3','4')
mp3(o,R+'t0_original.mp3','4'); mp3(r,R+'t0_full_mix.mp3','4')
vel=lambda n: int(np.clip(round((100+2*n['lvl']) if n['part']=='lead' else (112+3.2*n['lvl'])),10,127))
ln=lambda n: n['len'] if n['part']=='lead' else 0.25
out=dict(track='sabgm_t0',version=ver,sample_rate=SR,length_seconds=round(N/SR,3),bpm=round(L.BPM,2),beats_per_bar=4,bar_starts_seconds=[round(i*BAR/SR,4) for i in range(L.NB+1)],original='t0_original.mp3',full_mix='t0_full_mix.mp3',
  notes_on_files="All audio files start at time zero and have the same length. The drums stem is cut from the original's percussion-only bars (bars 1-4 for bars 1-20, bars 21-24 for bars 21-28, and bars 21-24 above 3 kHz for bars 13-20) and has no note list yet. The echo is its own stem (t0_reverb.mp3). Bars 13-20: the loud marimba-like notes are the melody; the many quiet ones are an approximation of detail not yet identified.",
  parts=[dict(id='drums',name="Drums and percussion (cut from the original's percussion-only bars)",audio='t0_drums.mp3',approximate=True,notes=[]),dict(id='reverb',name='Echo of the pitched parts',audio='t0_reverb.mp3',notes=[])])
for pid,name in PARTS:
    ns=[dict(start=round(L.pos(n['bar'],n['beat'])/SR,4),length=round(ln(n)*L.BEAT/SR,4),pitch=n['midi'],note=pn(n['midi']),loudness=vel(n),bar=int(L.pos(n['bar'],n['beat'])//BAR+1),beat=round((L.pos(n['bar'],n['beat'])%BAR)/L.BEAT+1,3)) for n in notes if n['part']==pid]
    out['parts'].append(dict(id=pid,name=name,audio=f't0_{pid}.mp3',notes=sorted(ns,key=lambda q:q['start'])))
json.dump(out,open(R+'t0_notes.json','w'),indent=1)
for f in glob.glob(R+'t0_*.mp3')+[R+'t0_notes.json']: shutil.copy(f,R+f't0_{ver}/')
mid=mido.MidiFile(type=1,ticks_per_beat=480); t0=mido.MidiTrack(); mid.tracks.append(t0)
t0.append(mido.MetaMessage('track_name',name='Stone Age Online - sabgm_t0 (transcription from audio)',time=0)); t0.append(mido.MetaMessage('set_tempo',tempo=int(round(60e6/L.BPM)),time=0)); t0.append(mido.MetaMessage('time_signature',numerator=4,denominator=4,time=0))
PROG={'lead':73,'mallet':12,'bell':12}
for ch,(pid,name) in enumerate(PARTS):
    tr=mido.MidiTrack(); mid.tracks.append(tr); tr.append(mido.MetaMessage('track_name',name=name,time=0)); tr.append(mido.Message('program_change',channel=ch,program=PROG[pid],time=0)); ev=[]
    for n in notes:
        if n['part']!=pid: continue
        a=int(round(((n['bar']-1)*4+n['beat']-1)*480)); b=a+max(20,int(round(ln(n)*480))); ev.append((a,1,n['midi'],vel(n))); ev.append((b,0,n['midi'],0))
    ev.sort(); last=0
    for t,on,m,v in ev: tr.append(mido.Message('note_on' if on else 'note_off',channel=ch,note=m,velocity=v,time=t-last)); last=t
mid.save(T+f'sabgm_t0_transcription_{ver}.mid'); print('exported',ver,{p['id']:len(p['notes']) for p in out['parts']})
