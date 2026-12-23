import mido, sys, json
PPQ=480; BPM=100.03
SW=[0,144,240,384]            # swung 16ths inside a beat (60% swing)
def st(s): return (s//4)*PPQ+SW[s%4]          # swung-16th step -> ticks in bar
def bt(b): return int(round(b*PPQ))           # beats (float) -> ticks
BAR=4*PPQ
ev=[]   # (abs_tick, order, msg)
def add(t,msg,order=1): ev.append((int(t),order,msg))
def note(ch,bar,t,dur,n,vel):
    if ch==3: vel=vel*PADV.get(n,0.6)
    if ch==9 and n not in (42,44): vel=vel*DRS
    T=(bar-1)*BAR+t; add(T,mido.Message('note_on',channel=ch,note=n,velocity=max(1,min(127,int(vel)))),2); add(T+max(10,int(dur)),mido.Message('note_off',channel=ch,note=n,velocity=0),0)
def bend(ch,bar,t,semis,rng=12):
    v=int(round(max(-8192,min(8191,semis/rng*8192)))); add((bar-1)*BAR+t,mido.Message('pitchwheel',channel=ch,pitch=v),1)
def ramp(ch,bar,t0,t1,s0,s1,n=10):
    for i in range(n+1): bend(ch,bar,t0+(t1-t0)*i/n,s0+(s1-s0)*i/n)
P=json.load(open(sys.argv[2])) if len(sys.argv)>2 else {}
g=lambda k,d: P.get(k,d)
BASS,MEL,LEAD,PAD,LOW,GLD,C4P,DR=0,1,2,3,4,5,6,9
KEY=8
PADV={43:1.0,45:1.0,50:0.8,57:0.84,59:0.96,69:0.32,71:0.48}
DRS=g('drs',0.62)
setup=[(KEY,5,64,100),(BASS,g('bass_prog',38),64,g('bass_vol',123)),(MEL,13,64,g('mel_vol',60)),(LEAD,75,56,g('lead_vol',28)),(PAD,g('pad_prog',50),64,g('pad_vol',93)),(LOW,g('tom_prog',116),95,g('low_vol',80)),(GLD,g('tom_prog',116),96,g('gld_vol',39)),(C4P,g('tom_prog',116),106,g('c4_vol',40)),(7,g('tom_prog',116),46,g('fc_vol',60))]
for ch,prog,pan,vol in setup:
    add(0,mido.Message('program_change',channel=ch,program=prog),0)
    add(0,mido.Message('control_change',channel=ch,control=10,value=pan),0)
    add(0,mido.Message('control_change',channel=ch,control=7,value=vol),0)
    add(0,mido.Message('control_change',channel=ch,control=91,value=(0 if ch in (LOW,GLD,BASS) else g('rev',30))),0)
    for c,v in ((101,0),(100,0),(6,12),(38,0)): add(0,mido.Message('control_change',channel=ch,control=c,value=v),0)
add(0,mido.Message('control_change',channel=DR,control=7,value=g('dr_vol',104)),0)
add(0,mido.Message('control_change',channel=DR,control=91,value=g('rev',30)),0)
add(0,mido.Message('control_change',channel=PAD,control=93,value=60),0)
KICK,LOBONGO,HIBONGO,MUTECONGA,HICONGA,LOCONGA,TIMB,HAT=36,61,60,62,63,64,63,44
FC=7   # F#4 conga on a tuned tom channel
LOWN=g('low_note',62); GLDN=g('gld_note',85); LB=g('low_base',1.35); C4N=g('c4_note',84); FCN=g('fc_note',96); GB=g('gld_base',2.8)
def expr(ch,bar,t,v): add((bar-1)*BAR+t,mido.Message('control_change',channel=ch,control=11,value=int(v)),1)
def fade(ch,bar,t0,t1,n=6):
    for i in range(1,n+1): expr(ch,bar,t0+(t1-t0)*i/n,127*(1-i/n))
def perc(bar):
    odd=bar%2==1
    k=g('perc_vel',1.0)
    # low drum (tabla-bayan-like): s0 with slow upward glide, s3, s7, s9, s11
    expr(LOW,bar,0,127); bend(LOW,bar,0,LB); note(LOW,bar,0,360,LOWN,120*k)
    ramp(LOW,bar,bt(0.33),bt(0.74),LB,LB+6.5,12); fade(LOW,bar,bt(0.45),bt(0.76))
    bend(LOW,bar,st(3)-6,LB); expr(LOW,bar,st(3)-4,127)
    note(LOW,bar,st(3),90,LOWN,100*k); fade(LOW,bar,st(4)-10,st(4)+40,3)
    expr(LOW,bar,st(7)-4,127)
    note(LOW,bar,st(7),200,LOWN,110*k); note(LOW,bar,st(9),200,LOWN,105*k); note(LOW,bar,st(11),150,LOWN,100*k); fade(LOW,bar,st(12)-10,st(12)+50,3)
    for s,v in ((9,95),(11,85)): note(DR,bar,st(s),60,KICK,v*k)
    # glide drum: 121 -> 202 Hz in ~0.1 s at s4 and s12
    for s in (4,12):
        expr(GLD,bar,st(s)-5,127); bend(GLD,bar,st(s)-4,GB-8.9); note(GLD,bar,st(s),150,GLDN,105*k); ramp(GLD,bar,st(s),st(s)+85,GB-8.9,GB,10); fade(GLD,bar,st(s)+90,st(s)+200,5)
    # hats: 8th offbeats strong, soft ticks
    for s,v in ((2,88),(6,94),(10,88),(14,94),(5,52),(13,52),(8,60),(3,57),(9,57),(11,57),(7,57 if bar<5 else 78),(15,57 if bar<5 else 78)): note(DR,bar,st(s),40,HAT,v*g('hat_vel',1.0))
    expr(FC,bar,st(6)-4,127); note(FC,bar,st(6),90,FCN,100*k); fade(FC,bar,st(6)+70,st(6)+150,4)
    if odd:
        note(DR,bar,st(1),120,LOCONGA,98*k)
        if bar>=5: note(DR,bar,st(1),60,MUTECONGA,96*k)
        if bar>=21: note(DR,bar,st(13),60,HIBONGO,84*k)
        note(DR,bar,st(9),80,LOBONGO,75*k)
        note(DR,bar,st(10),60,HIBONGO,66*k)
        note(DR,bar,st(14),90,TIMB,50*k)
        note(DR,bar,st(15),60,MUTECONGA,74*k)
        expr(FC,bar,st(12)-4,127); note(FC,bar,st(12),60,FCN,50*k); fade(FC,bar,st(12)+60,st(12)+130,4)
    else:
        note(DR,bar,st(1),120,LOCONGA,70*k); note(DR,bar,st(1),60,MUTECONGA,(74 if bar<5 else 96)*k)
        if bar>=21: note(DR,bar,st(5),60,HIBONGO,84*k)
        note(DR,bar,st(2),90,TIMB,58*k)
        for dt,v in ((30,62),(56,118)): note(DR,bar,st(9)+dt,25,LOBONGO,v*k)      # two-stroke ruff just after s9
        expr(FC,bar,st(12)-4,127); note(FC,bar,st(12),90,FCN,88*k); fade(FC,bar,st(12)+70,st(12)+150,4)
        expr(FC,bar,st(14)-4,127)
        for dt,v in ((0,100),(80,96),(160,80)): note(FC,bar,st(14)+dt,60,FCN,v*k)      # sextuplet roll into the next bar
def c4(bar,scale=1.0):
    odd=bar%2==1
    hits=[(0,96),(1/3,52),(2/3,96),(1.0,102),(4/3,70),(5/3,112),(2.0,54),(2.5,84),(3.0,108)]
    hits+= [(3.53,62),(3.8,112)] if odd else [(10/3,110),(3.85,92)]
    for b,v in hits: note(C4P,bar,bt(b),110,C4N,v*scale*g('c4_vel',1.0))
def bassA(bar):
    bend(BASS,bar,0,-4); note(BASS,bar,0,st(3)-8,40,112); ramp(BASS,bar,0,bt(0.25),-4,0,10)
    note(KEY,bar,bt(0.80),bt(0.24),38,100)     # short low D: same keyboard-like instrument as the long G (v3.5; was on the bass voice)
    if bar%2==0:
        note(KEY,bar,st(6),BAR-st(6)-20,43,100)   # one long, smoothly fading low G on its own keyboard-like part (was three string notes up to v3.2)
def riff(bar,seq):
    for a,b,n,v in seq: note(KEY,bar,bt(a),bt(b-a),n,100)      # v3.5: the run is the low keyboard-like instrument, each note held until the next
def mel1(bar,hold):
    # struck mallet instrument (xylophone-like): single strikes in 8th-note triplets, then a 32nd-note roll on D5
    seq=[(0,83),(1/3,85),(2/3,83),(1,81),(4/3,80),(5/3,83),(2,81),(7/3,78),(8/3,76)]
    for i,(b,n) in enumerate(seq): note(MEL,bar,bt(b),g('stacc',64),n,[100,86,90,96,92,90,92,90,96][i])
    for i in range(int(round(hold/0.125))): note(MEL,bar,bt(3)+i*60,50,74,56 if i%2==0 else 50)
for bar in range(1,29): perc(bar)
QV=g('qv',[90,118,127]); 
for bar in range(5,29):
    v=QV[0] if bar<13 else (QV[1] if bar<21 else QV[2])
    for s in (0,4,8,12): note(DR,bar,st(s),40,42,v)
    if bar>=21:
        for s in (2,6,10,14): note(DR,bar,st(s),40,42,g('hat21',100))
    if bar>=25:
        for s in range(16):
            if s%4!=0 and s%4!=2: note(DR,bar,st(s),30,70,g('mar',70))
bend(C4P,1,0,g('c4_bend',7.9)); bend(FC,1,0,g('fc_bend',7.7))
for bar in range(5,29): c4(bar,0.45 if 13<=bar<=20 else 1.0)
for bar in range(5,13): bassA(bar)
mel1(9,2.67); mel1(11,2.5)
for i in range(20): note(MEL,12,st(6)+i*60,50,79,96 if i%2==0 else 84)   # G5 in rapid 32nd repeats
# ---- section B (bars 13-20): pan flute lead, string drone, bass, low thump
for bar in range(13,29): note(DR,bar,0,80,35,g('thump_vel',120)); note(DR,bar,0,200,41,g('thump_vel',120))
for bar in range(13,21):
    odd=bar%2==1
    note(PAD,bar,0,BAR-10,50,46)
    if odd:
        note(PAD,bar,0,BAR-10,57,43); note(PAD,bar,0,BAR-10,69,28); note(PAD,bar,0,BAR-10,74,18); note(PAD,bar,0,BAR-10,76,18)
        bend(BASS,bar,0,-4); note(BASS,bar,0,st(3)-8,40,112); ramp(BASS,bar,0,bt(0.25),-4,0,10); note(KEY,bar,bt(0.80),bt(0.24),38,100)
        riff(bar,[(2.31,2.50,33,127),(2.50,2.80,35,105),(2.80,3.00,33,120),(3.00,3.31,38,108),(3.31,3.99,33,120)])   # A1 B1 A1 D2 A1
    else:
        note(PAD,bar,0,BAR-10,59,32); note(PAD,bar,0,BAR-10,71,27); note(PAD,bar,0,BAR-10,66,24); note(PAD,bar,0,BAR-10,74,18); note(PAD,bar,0,BAR-10,78,20)
        # bass in even bars: G2 (scooped) then D2, then the same riff a seventh higher
        bend(BASS,bar,0,-4); note(BASS,bar,60,st(3)-60,43,100); ramp(BASS,bar,0,bt(0.25),-4,0,10); note(KEY,bar,bt(0.80),bt(0.24),38,100)
        if bar in (14,18): riff(bar,[(2.31,2.50,43,115),(2.50,2.80,45,100),(2.80,3.00,43,112),(3.00,3.31,50,100),(3.31,3.99,43,110)])       # G2 A2 G2 D3 G2
        elif bar==16: riff(bar,[(2.31,2.50,43,115),(2.50,2.80,45,100),(2.80,3.00,43,112),(3.00,3.31,47,105),(3.31,3.50,43,100),(3.50,3.81,50,105),(3.81,3.99,47,105)])   # G2 A2 G2 B2 G2 D3 B2
        else: riff(bar,[(2.57,3.10,43,112)])   # bar 20: one G2, then the section ends (the earlier 'G2' at 2.3 is a drum, already in the drum layer)
LV={81:80,74:110,78:85,79:85,83:66,85:66,86:66}
def L(bar,b0,b1,n,v=100): note(LEAD,bar,bt(b0),bt(b1-b0)-8,n,LV.get(n,v))
for a in (13,17):
    L(a,0.33 if a==13 else 0.0,3.85,81,104)
    L(a+1,1.0,1.5,83,98); L(a+1,1.5,2.0,85,104); L(a+1,2.0,2.5,86,108); L(a+1,2.5,3.0,85,102); L(a+1,3.0,3.5,83,98); L(a+1,3.5,4.0,85,104)
    L(a+2,0.0,0.17,83,96); L(a+2,0.17,0.36,85,98)
    if a==13: L(a+2,0.4,3.4,81,104)
    else: L(a+2,0.4,2.3,81,104); L(a+2,2.5,3.4,81,100)
    L(a+2,3.5,3.75,78,100); L(a+2,3.75,4.0,79,100)
    L(a+3,0.0,4.0 if a==13 else 3.6,74,104)
mid=mido.MidiFile(ticks_per_beat=PPQ,type=1)
t0=mido.MidiTrack(); mid.tracks.append(t0)
t0.append(mido.MetaMessage('track_name',name='Stone Age Online - sabgm_t1 (transcription from audio)',time=0))
t0.append(mido.MetaMessage('set_tempo',tempo=int(round(60e6/BPM)),time=0))
t0.append(mido.MetaMessage('time_signature',numerator=4,denominator=4,time=0))
t0.append(mido.MetaMessage('end_of_track',time=28*BAR))
NAMES={KEY:'Low keyboard note (electric-piano-like, fades)',BASS:'Bass (Synth Bass 1)',MEL:'Melody 1 (Xylophone-like mallet)',LEAD:'Melody 2 (Pan Flute)',PAD:'Strings (Synth Strings 1)',LOW:'Low hand drum (Taiko, pitch-bent)',GLD:'Swooping drum (Taiko, pitch-bent)',C4P:'Ringing drum C4 (Taiko, tuned)',7:'High conga F#4 (Taiko, tuned)',DR:'Percussion kit'}
ev.sort(key=lambda e:(e[0],e[1]))
for ch,name in NAMES.items():
    tr=mido.MidiTrack(); mid.tracks.append(tr); tr.append(mido.MetaMessage('track_name',name=name,time=0)); last=0
    for t,o,m in ev:
        if m.channel!=ch: continue
        tr.append(m.copy(time=t-last)); last=t
    tr.append(mido.MetaMessage('end_of_track',time=max(0,28*BAR-last)))
mid.save(sys.argv[1]); print('saved',sys.argv[1],len(ev),'events',round(mid.length,2),'s')
