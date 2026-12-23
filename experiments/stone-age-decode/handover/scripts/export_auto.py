# export an automatic build (autobuild.py) of a track: listening files, a MIDI file and the review-page files, in the same layout as t1's
# usage: export_auto.py <track> <out dir of autobuild> <label of the build> <version label e.g. v1> <bpm> <ab bars e.g. 1,5,13,21>
import sys, json, subprocess, os, shutil, glob, numpy as np, soundfile as sf, mido
nm,D,lab,ver,bpm,ab=sys.argv[1],sys.argv[2].rstrip('/')+'/',sys.argv[3],sys.argv[4],float(sys.argv[5]),[int(v) for v in sys.argv[6].split(',')]
SR=44100; J=json.load(open(D+f'{nm}_{lab}_notes.json')); BAR=J['bar']; NB=J['nbars']; N=NB*BAR
T=f'/mnt/project-files/stone-age-music/{nm}/'; R='/mnt/project-files/stone-age-music/review/'; os.makedirs(T,exist_ok=True); os.makedirs(R+f'{nm}_{ver}',exist_ok=True); W=D+'_tmp.wav'
def mp3(x,out,q='2'): sf.write(W,x,SR,subtype='PCM_16'); subprocess.run(['ffmpeg','-y','-loglevel','error','-i',W,'-codec:a','libmp3lame','-q:a',q,out],check=True)
def fade(x,n=441): x=x.copy(); x[:n]*=np.linspace(0,1,n)[:,None]; x[-n:]*=np.linspace(1,0,n)[:,None]; return x
o,_=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav'); o=np.vstack([o,np.zeros((max(0,N-len(o)),2))])[:N]; r,_=sf.read(D+f'{nm}_{lab}.wav'); gap=np.zeros((int(0.35*SR),2))
mp3(r,T+f'sabgm_{nm}_recreation_{ver}.mp3')
mp3(np.concatenate(sum([[fade(o[(a-1)*BAR:(a+3)*BAR]),gap,fade(r[(a-1)*BAR:(a+3)*BAR]),gap] for a in ab],[])),T+f'sabgm_{nm}_original_vs_recreation_{ver}.mp3')
# stems for the review page (the echo is shared between the pitched parts, so it goes with the full mix only)
parts=J['parts']; names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']; pn=lambda n:f"{names[n%12]}{n//12-1}"
for pid in ['drums']+[p['id'] for p in parts]: mp3(sf.read(D+f'{nm}_{lab}_{pid}.wav')[0][:N],R+f'{nm}_{pid}.mp3','4')
mp3(o,R+f'{nm}_original.mp3','4'); mp3(r,R+f'{nm}_full_mix.mp3','4')
keep=[n for n in J['notes'] if n['lvl']>=-22 and n['d']>=0.1 and (n['nh']>=2 or n['d']>=0.2 or n['lvl']>=-12)]   # the note list and MIDI carry only the clearer notes; the audio uses all of them
vel=lambda l:int(np.clip(round(104+2.2*(l+6)),8,127))
out=dict(track=f'sabgm_{nm}',version=ver,sample_rate=SR,length_seconds=round(N/SR,3),bpm=bpm,beats_per_bar=4,bar_starts_seconds=[round(i*BAR/SR,4) for i in range(NB+1)],original=f'{nm}_original.mp3',full_mix=f'{nm}_full_mix.mp3',
         notes_on_files="All audio files start at time zero and have the same length. This is an automatic first pass: pitched parts are split by pitch range, not yet by instrument, and only the clearer notes are listed. The drums stem is cut from the original's drum-only bars and has no note list yet. The full mix also carries a shared echo that is not in the stems.",
         parts=[dict(id='drums',name="Drums and percussion (cut from the original's drum-only bars)",audio=f'{nm}_drums.mp3',approximate=True,notes=[])])
for p in parts:
    ns=[dict(start=round(n['s']/SR,4),length=round(n['d'],4),pitch=int(round(n['midi'])),note=pn(int(round(n['midi']))),loudness=vel(n['lvl']),bar=n['bar'],beat=n['beat']) for n in keep if n['part']==p['id']]
    out['parts'].append(dict(id=p['id'],name=p['name'],audio=f"{nm}_{p['id']}.mp3",notes=ns))
json.dump(out,open(R+f'{nm}_notes.json','w'),indent=1)
for f in glob.glob(R+f'{nm}_*.*'): shutil.copy(f,R+f'{nm}_{ver}/')
# MIDI: one track per part, real note times (not snapped to the grid yet)
mid=mido.MidiFile(type=1,ticks_per_beat=480); t0=mido.MidiTrack(); mid.tracks.append(t0); tpb=480; spt=BAR/(4*tpb)
t0.append(mido.MetaMessage('track_name',name=f'Stone Age Online - sabgm_{nm} (automatic first-pass transcription from audio)',time=0)); t0.append(mido.MetaMessage('set_tempo',tempo=int(round(60e6/bpm)),time=0)); t0.append(mido.MetaMessage('time_signature',numerator=4,denominator=4,time=0))
for ch,p in enumerate(parts):
    tr=mido.MidiTrack(); mid.tracks.append(tr); tr.append(mido.MetaMessage('track_name',name=p['name']+' - instrument not yet identified',time=0)); ev=[]
    for n in keep:
        if n['part']!=p['id']: continue
        a=int(round(n['s']/spt)); b=max(a+10,int(round((n['s']+n['d']*SR)/spt))); m=int(round(n['midi'])); ev.append((a,1,m,vel(n['lvl']))); ev.append((b,0,m,0))
    ev.sort(); last=0
    for t,on,m,v in ev: tr.append(mido.Message('note_on' if on else 'note_off',channel=ch,note=m,velocity=v,time=t-last)); last=t
mid.save(T+f'sabgm_{nm}_transcription_{ver}.mid'); print('exported',ver,'notes in MIDI and notes file:',len(keep),{p['id']:len(p['notes']) for p in out['parts']})
