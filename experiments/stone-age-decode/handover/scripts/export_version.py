# export one t1 version: listening files into t1/, and per-part stems + notes JSON into review/ for the review page
# usage: export_version.py <label e.g. v3_4> <mix.wav prefix e.g. out/v/t1_v34> <mid> <fit.json> [ab_first_bar]
import sys, json, subprocess, numpy as np, soundfile as sf, mido
sys.path.insert(0,'/home/user/sa/scripts'); import sl
BAR=105808; SR=44100; NB=28
label,prefix,midp,fitj=sys.argv[1:5]; ab0=int(sys.argv[5]) if len(sys.argv)>5 else None
T='/mnt/project-files/stone-age-music/t1/'; R='/mnt/project-files/stone-age-music/review/'; W='/home/user/sa/out/v/'
subprocess.run(['mkdir','-p',R],check=True)
def mp3(wav,out,q='2'): subprocess.run(['ffmpeg','-y','-loglevel','error','-i',wav,'-codec:a','libmp3lame','-q:a',q,out],check=True)
def fade(x,n=int(0.01*SR)):
    x=x.copy(); x[:n]*=np.linspace(0,1,n)[:,None]; x[-n:]*=np.linspace(1,0,n)[:,None]; return x
o,_=sf.read('/home/user/sa/audio/sabgm_t1.wav'); r,_=sf.read(prefix+'.wav'); gap=np.zeros((int(0.35*SR),2))
mp3(prefix+'.wav',T+f'sabgm_t1_recreation_{label}.mp3')
sf.write(W+'_ab.wav',np.concatenate(sum([[fade(o[(a-1)*BAR:(a+3)*BAR]),gap,fade(r[(a-1)*BAR:(a+3)*BAR]),gap] for a in (5,9,13,17)],[])),SR,subtype='PCM_16'); mp3(W+'_ab.wav',T+f'sabgm_t1_original_vs_recreation_{label}_bars_5-20.mp3')
if ab0:
    sf.write(W+'_ab2.wav',np.concatenate([fade(o[(ab0-1)*BAR:(ab0+3)*BAR]),gap,fade(r[(ab0-1)*BAR:(ab0+3)*BAR])]),SR,subtype='PCM_16'); mp3(W+'_ab2.wav',T+f'sabgm_t1_original_vs_{label}_bars_{ab0}-{ab0+3}.mp3')
# MIDI with fitted loudness as velocities
notes=sl.read_notes(midp); J=json.load(open(fitj)); gains=J['gains']; assert len(notes)==len(gains)
expo={0:1.0,1:1.5,2:1.5,3:2.0,8:1.0}; newv={}
for nt,g in zip(notes,gains):
    if nt['ch']==1 and nt['n']==74: g=g*10**(J['P'].get('mel_tab',{}).get('74',[0])[0]/20) if False else g*10**(-3/20)
    if nt['ch']==8: g=g*0.45      # one fixed scale for the whole keyboard part, so its loudest notes stay under 127
    newv[(nt['ch'],nt['tick'],nt['n'])]=int(np.clip(round(nt['v']*g**(1/expo[nt['ch']])),1,127))
mid=mido.MidiFile(midp)
for tr in mid.tracks:
    t=0
    for i,m in enumerate(tr):
        t+=m.time
        if m.type=='note_on' and m.velocity>0 and (m.channel,t,m.note) in newv: tr[i]=m.copy(velocity=newv[(m.channel,t,m.note)])
        if m.type=='track_name' and m.name.startswith('Bass'): tr[i]=m.copy(name='Bass (FM1 voice SA BASS; bar-start notes with a wide upward scoop)')
        if m.type=='track_name' and m.name.startswith('Low key'): tr[i]=m.copy(name='Low keyboard (bass run, short low D and long low G; each note dips in pitch at its start)')
        if m.type=='track_name' and m.name.startswith('Melody 2'): tr[i]=m.copy(name='Melody 2 (Pan Flute, two voices about 3.5 Hz apart)')
mid.save(T+f'sabgm_t1_transcription_{label}.mid')
# ---- review export: stems (each with its own share of the echo), original, notes JSON
N=NB*BAR; sends={'melody1':0.12,'melody2':0.12,'strings':0.10,'keys':0.08}
parts=[('drums','Drums and percussion (cut from the original)',None),('bass','Bass: bar-start notes (FM1 voice)',0),('keys','Low keyboard: bass run and long notes',8),('melody1','Melody 1: mallet',1),('melody2','Melody 2: pan flute',2),('strings','Strings',3)]
for key,_,_ in parts:
    x,_sr=sf.read(f'{prefix}_{key}.wav'); x=x[:N]
    if key in sends: x=x+sl.reverb(np.vstack([x,np.zeros((SR,2))])*sends[key])[:N]
    sf.write(W+'_stem.wav',x,SR,subtype='PCM_16'); mp3(W+'_stem.wav',R+f't1_{key}.mp3','4')
sf.write(W+'_stem.wav',o[:N],SR,subtype='PCM_16'); mp3(W+'_stem.wav',R+'t1_original.mp3','4')
sf.write(W+'_stem.wav',r[:N],SR,subtype='PCM_16'); mp3(W+'_stem.wav',R+'t1_full_mix.mp3','4')
names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']; pn=lambda n:f"{names[n%12]}{n//12-1}"
out=dict(track='sabgm_t1',version=label.replace('_','.'),sample_rate=SR,length_seconds=round(N/SR,3),bpm=100.03,beats_per_bar=4,
         bar_starts_seconds=[round(i*BAR/SR,4) for i in range(NB+1)],original='t1_original.mp3',full_mix='t1_full_mix.mp3',parts=[],
         notes_on_files="All audio files start at time zero and have the same length. Each tonal stem includes its own share of the echo. The stems add up to the full mix apart from a soft limiter on the loudest peaks. Drums are slices of the original recording, so their note list is only an approximate guide.")
for key,name,ch in parts:
    if ch is None: continue
    ns=[dict(start=round(nt['s']/SR,4),length=round(nt['d'],4),pitch=nt['n'],note=pn(nt['n']),loudness=newv[(nt['ch'],nt['tick'],nt['n'])],bar=int(nt['s']//BAR)+1,beat=round((nt['s']%BAR)/(BAR/4)+1,3)) for nt in notes if nt['ch']==ch]
    out['parts'].append(dict(id=key,name=name,audio=f't1_{key}.mp3',notes=ns))
# approximate drum hits from the MIDI drum tracks
spt=BAR/(4*mid.ticks_per_beat); dn=[]
dnames={4:'Low hand drum',5:'Swooping drum',6:'Ringing drum (C)',7:'High conga (F#)',9:'Percussion kit'}
GM={35:'Low thump (bass drum)',36:'Kick',41:'Low floor tom',42:'Closed hi-hat',44:'Pedal hi-hat',60:'High bongo',61:'Low bongo',62:'Muted high conga',63:'Open high conga / timbale',64:'Low conga',70:'Maracas'}
def dname(ch,n): return GM.get(n,'Percussion %d'%n) if ch==9 else dnames[ch]
for tr in mid.tracks:
    t=0
    for m in tr:
        t+=m.time
        if m.type=='note_on' and m.velocity>0 and m.channel in dnames: dn.append(dict(start=round(t*spt/SR,4),length=0.1,pitch=m.note,drum=dname(m.channel,m.note),channel=m.channel+1,loudness=m.velocity,bar=int(t*spt//BAR)+1,beat=round((t*spt%BAR)/(BAR/4)+1,3)))
out['parts'].insert(0,dict(id='drums',name='Drums and percussion (cut from the original)',audio='t1_drums.mp3',approximate=True,notes=sorted(dn,key=lambda d:d['start'])))
out['drum_note_names']=dict(note='In the drums part, each note has a drum name. Channel 10 uses the General MIDI drum numbers below; channels 5 to 8 are single pitched drums, where the pitch number is only the tuning.',channel_10={str(k):v for k,v in GM.items()},other_channels={str(k+1):v for k,v in dnames.items() if k!=9})
json.dump(out,open(R+'t1_notes.json','w'),indent=1)
import shutil, os, glob
os.makedirs(R+label,exist_ok=True)
for fpath in glob.glob(R+'t1_*'): shutil.copy(fpath,R+label+'/')      # the same files again in a folder per version, so older versions stay available
print('review export:',[(p['id'],len(p['notes'])) for p in out['parts']])
