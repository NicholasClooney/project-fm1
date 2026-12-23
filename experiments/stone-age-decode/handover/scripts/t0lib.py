# t0 rebuilt the t1 way: each part is one instrument with its own voice; notes are written by hand from measurements.
import sys, json, numpy as np, soundfile as sf, scipy.signal as ss
sys.path.insert(0,'/home/user/sa/scripts'); import sl, tone2
SR=44100; BAR=107980; BEAT=BAR/4; NB=29; N=NB*BAR; BPM=60*SR/BEAT
hz=lambda m: 440*2**((m-69)/12)
OS,_=sf.read('/home/user/sa/audio/sabgm_t0.wav'); OS=np.vstack([OS,np.zeros((N+SR-len(OS),2))]); OM=OS.mean(1); REF=float(np.sqrt((OM[:N]**2).mean()))
DR,_=sf.read('/home/user/sa/out/t0/t0_b2_drums.wav'); DR=np.vstack([DR,np.zeros((N+SR-len(DR),2))])
# bars 21-24 of the original are percussion only (drums plus a rattle and an extra low drum), so they serve as the drum layer for bars 21-28
_f=int(0.004*SR)
for _b in range(21,29):
    _src=21+(_b-21)%4; _seg=OS[(_src-1)*BAR:_src*BAR+_f].copy(); _seg[-_f:]*=np.linspace(1,0,_f)[:,None]; _seg[:_f]*=np.linspace(0,1,_f)[:,None]
    if _b==21: DR[(_b-1)*BAR:(_b-1)*BAR+_f]*=np.linspace(1,0,_f)[:,None]; DR[(_b-1)*BAR+_f:_b*BAR+_f]=0
    else: DR[(_b-1)*BAR+_f:_b*BAR+_f]=0
    DR[(_b-1)*BAR:(_b-1)*BAR+len(_seg)]+=_seg
DR[28*BAR+_f:]=0; DR[28*BAR:28*BAR+BAR]+=OS[0:BAR]*1.0   # bar 29 repeats bar 1
# bars 13-20 have a treble percussion on every beat that the intro bars lack; the percussion-only bars 21-24 have the same one (envelope match 0.9 above 5.6 kHz),
# so above 5 kHz the drum layer of bars 13-20 is taken from bars 21-24
_sos=ss.butter(4,3000,'lp',fs=SR,output='sos'); _lo=ss.sosfiltfilt(_sos,DR[12*BAR:20*BAR],axis=0); _src=np.vstack([OS[20*BAR:24*BAR]]*2); _hi=_src-ss.sosfiltfilt(_sos,_src,axis=0)
DR[12*BAR:20*BAR]=_lo+_hi
NAME={'C':0,'C#':1,'D':2,'Eb':3,'E':4,'F':5,'F#':6,'G':7,'Ab':8,'A':9,'Bb':10,'B':11}
def m(s): return NAME[s[:-1]]+12*(int(s[-1])+1)
def pos(bar,beat): return int(round((bar-1)*BAR+(beat-1)*BEAT))
# ---------------- instruments (each returns a mono note at unit loudness; loudness in dB re the track's RMS is applied by render)
def lead(n,P):
    """flute-like lead: 2nd overtone dominant, vibrato that starts late, optional short fall from a semitone above at a phrase start"""
    d=n['len']*BEAT/SR; L=int((d+0.25)*SR); t=np.arange(L)/SR; f0=hz(n['midi'])*2**(P.get('lead_tune',4)/1200)
    vd=P.get('lead_vib_delay',0.58); vib=P.get('lead_vib_depth',30)*np.sin(2*np.pi*P.get('lead_vib_rate',4.8)*(t-vd))*np.clip((t-vd)/P.get('lead_vib_ramp',0.15),0,1)
    cents=vib.copy()
    if n.get('fall'): cents+=100*np.clip(1-(t-n['fall'])/0.012,0,1)          # starts a semitone high for n['fall'] seconds, then drops
    if n.get('from') is not None: cents+=(n['from']-n['midi'])*100*np.clip(1-t/P.get('lead_glide',0.03),0,1)   # legato: slide from the previous note
    ph=2*np.pi*np.cumsum(f0*2**(cents/1200))/SR; H=P['lead_h'].get(str(n['midi']),P['lead_h']['default']); y=np.zeros(L)
    for k,db in enumerate(H,1): y+=10**(db/20)*np.sin(k*ph+0.7*k)
    att=P.get('lead_att',0.02) if n.get('from') is None else 0.004; rel=P.get('lead_rel',0.05)
    return y*np.minimum(1,t/att)*np.where(t>d,np.exp(-(t-d)/rel),1.0)
def mallet(n,P):
    """marimba-like struck bar: a fundamental, a 4th overtone and a little 2nd; rings and fades by itself"""
    f0=hz(n['midi']); fade=float(np.clip(n.get('fade',30)*P.get('mal_fade_scale',1.0),10,90)); L=int(min(3.0,55/fade+0.05)*SR); t=np.arange(L)/SR; y=np.zeros(L)
    for ratio,db,fs_ in P.get('mal_partials',[[1,0,1.0],[4,-18,2.0],[2,-20,1.5],[10,-34,3.0]]):
        if ratio*f0<16000: y+=10**(db/20)*np.sin(2*np.pi*ratio*f0*t)*10**(-fade*fs_*t/20)
    return y*np.minimum(1,t/P.get('mal_att',0.003))
INSTR={'lead':lead,'mallet':mallet,'bell':mallet}
SEND={'lead':'lead_send'}
def render(notes,P,only=None):
    stems={}
    for n in notes:
        if only and n['part'] not in only: continue
        y=INSTR[n['part']](n,P)*REF*10**((n['lvl']+P.get(n['part']+'_gain',0))/20); s=pos(n['bar'],n['beat']); st=stems.setdefault(n['part'],np.zeros((N+SR,2)))
        e=min(N+SR,s+len(y)); pan=n.get('pan',P.get(n['part']+'_pan',0.0)); st[s:e,0]+=y[:e-s]*(1-pan); st[s:e,1]+=y[:e-s]*(1+pan)
    return stems
def mixdown(stems,P,drums=True):
    mix=DR.copy() if drums else np.zeros((N+SR,2)); send=np.zeros((N+SR,2))
    for k,s in stems.items(): mix+=s; send+=s*P.get(SEND.get(k,k+'_send'),0.1)
    rv=sl.reverb(send,rt=P.get('rt',1.3),lp=P.get('rv_lp',5000),pre=P.get('rv_pre',0.018)); mix+=rv
    th=0.9; a=np.abs(mix); mk=a>th; mix[mk]=np.sign(mix[mk])*(th+(0.999-th)*np.tanh((a[mk]-th)/(0.999-th)))
    return mix[:N],rv[:N]
_cal=None
def score(mix,secs):
    global _cal
    if _cal is None: _cal=tone2.calib('t0',BAR,[(5,8,9,12),(13,16,17,20),(21,24,25,28)])
    Lo,bars,same,diff,o=_cal; g=0.1/REF; return tone2.score(Lo,bars,same,diff,o,mix.mean(1)*g,secs)
