import mido, subprocess, os, sys
SF={'fluid':'/usr/share/sounds/sf2/FluidR3_GM.sf2','fluidgs':'/usr/share/sounds/sf2/FluidR3_GS.sf2','tim':'/usr/share/sounds/sf2/TimGM6mb.sf2','mus':'/usr/share/sounds/sf3/MuseScore_General_Lite.sf3'}
out='/home/user/sa/out/kits'; os.makedirs(out,exist_ok=True)
def render(mid,sf,wav):
    subprocess.run(['fluidsynth','-ni','-g','1.0','-r','44100','-o','synth.reverb.active=0','-o','synth.chorus.active=0','-F',wav,sf,mid],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
# drum kits: program numbers on ch10
for kit in [0,8,16,24,25,32,40,48]:
    m=mido.MidiFile(ticks_per_beat=480); tr=mido.MidiTrack(); m.tracks.append(tr)
    tr.append(mido.MetaMessage('set_tempo',tempo=500000))
    tr.append(mido.Message('program_change',channel=9,program=kit,time=0))
    first=True
    for n in range(27,88):
        tr.append(mido.Message('note_on',channel=9,note=n,velocity=100,time=480 if first else 240)); first=False
        tr.append(mido.Message('note_off',channel=9,note=n,velocity=0,time=240))
    tr.append(mido.MetaMessage('end_of_track',time=960))
    mp=f'{out}/kit{kit}.mid'; m.save(mp)
    for k,sf in SF.items():
        if k=='fluidgs' and kit==0: continue
        render(mp,sf,f'{out}/kit{kit}_{k}.wav')
# pitched percussion programs: notes 36..84 each 0.5s
for prog in [47,108,112,113,114,115,116,117,118,12,13]:
    m=mido.MidiFile(ticks_per_beat=480); tr=mido.MidiTrack(); m.tracks.append(tr)
    tr.append(mido.MetaMessage('set_tempo',tempo=500000))
    tr.append(mido.Message('program_change',channel=0,program=prog,time=0))
    first=True
    for n in range(28,85):
        tr.append(mido.Message('note_on',channel=0,note=n,velocity=100,time=480 if first else 240)); first=False
        tr.append(mido.Message('note_off',channel=0,note=n,velocity=0,time=240))
    tr.append(mido.MetaMessage('end_of_track',time=960))
    mp=f'{out}/prog{prog}.mid'; m.save(mp)
    for k,sf in SF.items():
        if k=='fluidgs': continue
        render(mp,sf,f'{out}/prog{prog}_{k}.wav')
print(len(os.listdir(out)))
