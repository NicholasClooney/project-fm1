import sys, mido, subprocess, numpy as np, soundfile as sf
sys.path.insert(0,'/home/user/sa/scripts'); from harm import profile
SF={'fluid':'/usr/share/sounds/sf2/FluidR3_GM.sf2','mus':'/usr/share/sounds/sf3/MuseScore_General_Lite.sf3','tim':'/usr/share/sounds/sf2/TimGM6mb.sf2'}
GMN={32:'AcBass',33:'FingerBass',34:'PickBass',35:'Fretless',36:'Slap1',37:'Slap2',38:'SynBass1',39:'SynBass2',43:'Contrabass',47:'Timpani',58:'Tuba',70:'Bassoon',71:'Clarinet',72:'Piccolo',73:'Flute',74:'Recorder',75:'PanFlute',76:'Bottle',77:'Shakuhachi',78:'Whistle',79:'Ocarina',80:'Square',82:'Calliope',16:'DrawOrgan',19:'ChurchOrg',20:'ReedOrg',48:'Strings1',49:'Strings2',50:'SynStr1',51:'SynStr2',52:'ChoirAah',53:'VoiceOoh',54:'SynVoice',89:'WarmPad',104:'Sitar',109:'Bagpipe',110:'Fiddle',111:'Shanai',68:'Oboe',69:'EngHorn',21:'Accordion',22:'Harmonica',42:'Cello',41:'Viola',66:'TenorSax',67:'BariSax',57:'Trombone',60:'FrHorn',87:'BassLead'}
def test(progs,note,target,nh,vel=100):
    f0=440*2**((note-69)/12)
    m=mido.MidiFile(ticks_per_beat=480); tr=mido.MidiTrack(); m.tracks.append(tr)
    tr.append(mido.MetaMessage('set_tempo',tempo=500000))
    for i,p in enumerate(progs):
        tr.append(mido.Message('program_change',channel=0,program=p,time=0 if i==0 else 240))
        tr.append(mido.Message('note_on',channel=0,note=note,velocity=vel,time=0))
        tr.append(mido.Message('note_off',channel=0,note=note,velocity=0,time=720))
    tr.append(mido.MetaMessage('end_of_track',time=480))
    m.save('/tmp/cand.mid'); res=[]
    for k,sfp in SF.items():
        subprocess.run(['fluidsynth','-ni','-g','1.0','-r','44100','-o','synth.reverb.active=0','-o','synth.chorus.active=0','-F','/tmp/cand.wav',sfp,'/tmp/cand.mid'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        y,sr=sf.read('/tmp/cand.wav'); y=y.mean(1)
        for i,p in enumerate(progs):
            t=i*1.0; x=y[int((t+0.2)*sr):int((t+0.6)*sr)]
            try: f0r,pr=profile(x,sr,f0,nh=nh)
            except Exception: continue
            w=np.array([1.0/(1+0.15*j) for j in range(nh)])
            d=float((np.abs(np.maximum(pr,-45)-np.maximum(np.array(target),-45))*w).sum()/w.sum())
            res.append((d,k,p,pr))
    res.sort(key=lambda r:r[0])
    for d,k,p,pr in res[:8]: print(f"   {d:5.1f} {k:5s} {p:3d} {GMN.get(p,''):10s} "+" ".join(f"{v:.0f}" for v in pr))
winds=[68,69,70,71,72,73,74,75,76,77,78,79,80,82,109,111,22,53,54]
print("mel1 D5 (target 0 -27 -33 -35 -32)"); test(winds,74,[0,-27,-33,-35,-32,-35],6)
print("mel1 B5 (0 -35 -34 -48)"); test(winds,83,[0,-35,-34,-48,-52],5)
print("lead2 A5 (0 -30 -7 -37 -23 -34)"); test(winds,81,[0,-30,-7,-37,-23,-34],6)
print("lead2 D5 (0 -31 -14 -38 -25 -39)"); test(winds,74,[0,-31,-14,-38,-25,-39],6)
print("lead2 C#6 (0 -23 -4 -24 -25 -30)"); test(winds,85,[0,-23,-4,-24,-25,-30],6)
print("bass E2 (0 -5 -9 -23 -21 -31 -35)"); test([32,33,34,35,36,37,38,39,43,47,58,87,57,67,42],40,[0,-5,-9,-23,-21,-31,-35],7)
print("drone D3 (0 -10 -8 -10 -15 -8 -23 -26)"); test([48,49,50,51,52,53,54,89,104,109,110,20,19,16,21,42,41,68,69,70,22,60],50,[0,-10,-10,-12,-15,-12,-23,-26],8)
