import sys, json, numpy as np, soundfile as sf, mido, scipy.signal as ss
SR=44100; BAR=105808; NB=28; N=NB*BAR+SR
P=json.load(open(sys.argv[3])) if len(sys.argv)>3 else {}
g=lambda k,d: P.get(k,d)
orig,_=sf.read('/home/user/sa/audio/sabgm_t1.wav')
rng=np.random.default_rng(7)
dry=np.zeros((N,2)); wet_in=np.zeros((N,2)); stems={}
def add(buf,x,start,pan=0.0,gain=1.0):
    # pan in [-1 (right) .. +1 (left)] as (L-R)/(L+R)
    l=(1+pan)/2; r=(1-pan)/2; k=np.sqrt(2)  # centre => 0.707 each, so mono mix = 0.707*x ... keep mono-mix amplitude = x
    l,r=l*2,r*2
    s=int(start); 
    if s<0: x=x[-s:]; s=0
    e=min(N,s+len(x)); 
    if e<=s: return
    buf[s:e,0]+=x[:e-s]*l*gain; buf[s:e,1]+=x[:e-s]*r*gain
def step(s): return (s//2)*13226+(s%2)*7938
def beat(b): return int(round(b*BAR/4))
# ---------- 1. percussion: per-step slices cut from the original's own drum-only bars
#   kit A = bars 3-4 (opening pattern), kit B = bars 23-24 (full pattern), kit C = bars 25-26 (full pattern + shaker)
PRE=220; XF=220
pos=[b*BAR+step(s) for b in range(2) for s in range(16)]+[2*BAR]
fi=np.linspace(0,1,XF)[:,None]
def kit(first_bar):
    src0=(first_bar-1)*BAR; out=[]
    for i in range(32):
        sl=orig[src0+pos[i]-PRE: min(len(orig),src0+pos[i+1]-PRE+XF)].copy()
        if len(sl)<pos[i+1]-pos[i]+XF: sl=np.vstack([sl,np.zeros((pos[i+1]-pos[i]+XF-len(sl),2))])
        sl[:XF]*=fi; sl[-XF:]*=fi[::-1]; out.append(sl)
    return out
KA,KB,KC=kit(3),kit(23),kit(25)
def tile(k,bars):
    out=np.zeros((N,2))
    for bar in bars:
        for i,sl in enumerate(k):
            s=bar*BAR+pos[i]-PRE
            sl2=sl[-s:] if s<0 else sl; s=max(s,0); e=min(N,s+len(sl2)); out[s:e]+=sl2[:e-s]
    return out
MODE=g('perc_mode','kits')
if MODE=='kits':
    sosl=ss.butter(4,g('xo',140)/(SR/2),output='sos'); sosh=ss.butter(4,g('xo',140)/(SR/2),btype='high',output='sos')
    KB5=[s.copy() for s in KB]; KB5[13]=KA[13]; KB5[21]=KA[21]          # bars 5-12 lack the two extra hits of the full pattern
    sosb=ss.butter(2,700/(SR/2),btype='high',output='sos')
    for i in (0,4,8,12,16,20,24,28):                                       # beat shaker is about 6 dB softer in bars 5-12
        hi=ss.sosfiltfilt(sosb,KB5[i],axis=0); KB5[i]=KB5[i]+(10**(g('b5_beat',-6.0)/20)-1)*hi
    A=tile(KA,[0,2]); A2=tile(KA,[4,6,8,10]); B1=tile(KB5,[4,6,8,10]); B13=tile(KB,[12,14,16,18]); sosk=ss.butter(2,7000/(SR/2),btype='high',output='sos'); B13=B13+(10**(-4/20)-1)*ss.sosfiltfilt(sosk,B13,axis=0)   # hats are a little softer in bars 13-20
    B=B13+tile(KB,[20,22]); C=tile(KC,[24,26])
    if g('low_mode','A_all')=='A_all':
        mid=ss.sosfiltfilt(sosl,A2,axis=0)+ss.sosfiltfilt(sosh,B1,axis=0)     # bars 5-12: no low thump yet
    else:                                                                    # only the first three steps of each bar take their lows from kit A
        KBx=[s.copy() for s in KB5]
        for i in (0,1,2,16,17,18):
            n_=min(len(KA[i]),len(KBx[i])); KBx[i]=ss.sosfiltfilt(sosl,KA[i][:n_],axis=0)+ss.sosfiltfilt(sosh,KBx[i][:n_],axis=0)
        mid=tile(KBx,[4,6,8,10])
    if g('hf_from_78',True):          # bars 5-12: everything above 1 kHz is cut straight from bars 7-8, where nothing but percussion sounds up there
        KD=kit(7); Dt=tile(KD,[4,6,8,10]); sx=ss.butter(4,g('hf_xo',1000)/(SR/2),output='sos'); sxh=ss.butter(4,g('hf_xo',1000)/(SR/2),btype='high',output='sos')
        mid=ss.sosfiltfilt(sx,mid,axis=0)+ss.sosfiltfilt(sxh,Dt,axis=0)
    elif g('b5_shelf',-1.0)!=0:
        soss=ss.butter(2,4000/(SR/2),btype='high',output='sos'); hi=ss.sosfiltfilt(soss,mid,axis=0); mid=mid+(10**(g('b5_shelf',-1.0)/20)-1)*hi
    stems['drums']=A+mid+B+C
else:
    stems['drums_base']=tile(KA,range(0,NB,2))
# ---------- helpers
def noise_burst(dur,lo,hi,hold,tau,tilt=0.0):
    n=int(dur*SR); x=rng.standard_normal(n); X=np.fft.rfft(x); f=np.fft.rfftfreq(n,1/SR)
    H=1/(1+(lo/np.maximum(f,1))**6)/(1+(f/hi)**8); H*= (np.maximum(f,100)/3000)**tilt
    x=np.fft.irfft(X*np.sqrt(H),n); t=np.arange(n)/SR
    env=np.where(t<hold,1.0,np.exp(-(t-hold)/tau))*np.minimum(1,t/0.002)
    x=x*env; return x/np.sqrt((x[:int(max(hold,0.02)*SR)]**2).mean())
def modal(freqs,amps,decays_db_s,dur,click=0.0):
    t=np.arange(int(dur*SR))/SR; x=np.zeros(len(t))
    for f,a,d in zip(freqs,amps,decays_db_s): x+=a*np.sin(2*np.pi*f*t)*10**(-d*t/20)
    x*=np.minimum(1,t/0.003)
    if click>0:
        c=noise_burst(0.03,300,4000,0.004,0.006); x[:len(c)]+=click*c
    return x
def harm_note(f0,dur,harm_db,amp,attack=0.02,release=0.05,peak_db=0.0,peak_tau=0.04,vib=(0,0,0),trem=None,glide=None,voices=(0.0,),nh_max=None):
    n=int((dur+release*6)*SR); t=np.arange(n)/SR
    fc=np.zeros(n)   # cents offset over time
    if glide: fc+=glide[0]*100*np.exp(-t/glide[1])
    if vib[1]>0: fc+=vib[1]*np.sin(2*np.pi*vib[0]*t)*np.clip((t-vib[2])/0.15,0,1)
    x=np.zeros(n)
    for dv in voices:
        f=f0*2**((fc+dv)/1200); ph=2*np.pi*np.cumsum(f)/SR; p0=rng.uniform(0,2*np.pi)
        for h,db in enumerate(harm_db,1):
            if db<-60 or h*f0>18000: continue
            a=10**(db/20)
            if trem is not None and h>=trem[2]: a=a*(1+trem[1]*np.sin(2*np.pi*trem[0]*t+h))
            x+=a*np.sin(h*ph+h*p0)
    x/=len(voices)**0.5 if len(voices)>1 else 1
    env=np.minimum(1,t/attack)*(1+(10**(peak_db/20)-1)*np.exp(-t/peak_tau))
    env=np.where(t>dur,env*np.exp(-(t-dur)/release),env)
    return amp*x*env
# ---------- 2. read the notes from the MIDI
mid=mido.MidiFile(sys.argv[1]); TPB=mid.ticks_per_beat; spt=BAR/(4*TPB)
notes={}
for tr in mid.tracks:
    t=0; on={}
    for m in tr:
        t+=m.time
        if m.type=='note_on' and m.velocity>0: on[(m.channel,m.note)]=(t,m.velocity)
        elif m.type in ('note_off','note_on') and (m.channel,m.note) in on:
            s,v=on.pop((m.channel,m.note)); notes.setdefault(m.channel,[]).append((s*spt,(t-s)*spt/SR,m.note,v))
hz=lambda n: 440*2**((n-69)/12)
va=lambda v,e=1.5: (v/100)**e
# ---------- 3. tonal instruments (additive synthesis fitted to the original's measured harmonics)
ton=np.zeros((N,2)); rev=np.zeros((N,2))
def put(x,s,pan,send):
    add(ton,x,s,pan); add(rev,x,s,pan,send)
# bass: E2 scoops up ~6 semitones over ~0.15 s
B=np.zeros((N,2))
for s,d,n,v in notes.get(0,[]):
    gl=(-5.8,0.075) if n==40 else None
    x=harm_note(hz(n),d,[0,-6,-9,-23,-22,-31,-33,-39],g('bass_amp',0.20)*va(v,1.0)/1.12,attack=0.025,release=0.02,glide=gl)
    add(B,x,s,0.0)
stems['bass']=B
# melody 1: struck mallet bar (xylophone-like): decaying pure tone plus a short bright partial near 5.4 x the pitch
M=np.zeros((N,2))
def strike(f,amp):
    t=np.arange(int(0.5*SR))/SR; r_=float(np.interp(f,[587,659,740,831],[5.90,5.48,5.48,5.42]))
    hi_=float(np.interp(f,[587,659,740,784,831,880,988,1109],[1.2,4.2,2.4,1.2,3.8,1.5,3.0,0.85]))
    x=np.sin(2*np.pi*f*t)*10**(-g('mel_dec',150)*t/20)+hi_*np.sin(2*np.pi*r_*f*t)*10**(-g('mel_hi_dec',860)*t/20)
    return amp*x*np.minimum(1,t/0.002)
for s,d,n,v in notes.get(1,[]): add(M,strike(hz(n),g('mel_amp',0.095)*va(v)),s+g('mel_delay',441),0.0)
stems['melody1']=M
# melody 2 (pan-flute-like: strong 3rd harmonic that flutters at ~10 Hz)
Lb=np.zeros((N,2))
def h3rel(f): return float(np.interp(f,[587,880,988,1175],[-15,-9,-5,-5]))
for s,d,n,v in notes.get(2,[]):
    f=hz(n); x=harm_note(f,d,[0,-22,h3rel(f),-29,-22,-31,-28,-32],g('lead_amp',0.045)*va(v),attack=0.03,release=0.05,peak_db=4,peak_tau=0.05,vib=(5.0,g('lead_vib',6),0.3),trem=(10.0,g('lead_trem',0.5),3))
    add(Lb,x,s,g('lead_pan',0.12))
stems['melody2']=Lb
# strings (bright, saw-like, three slightly detuned voices)
S=np.zeros((N,2))
for s,d,n,v in notes.get(3,[]):
    x=harm_note(hz(n),d,[0,-10,-13,-12,-16,-20,-28,-30,-34,-36],g('str_amp',0.22)*va(v,2.0),attack=0.03,release=0.05,voices=(0,7,-7))
    add(S,x,s,g('str_pan',0.0))
stems['strings']=S
# ---------- 4. added percussion layers (synthesized to measurements)
Cd=np.zeros((N,2)); c4=modal([261.1,454.9,629.8,366],[1,0.18,0.2,0.0],[100,100,95,200],0.6,click=g('c4_click',0.15))
for s,d,n,v in notes.get(6,[]): add(Cd,c4*g('c4_amp',0.06)*va(v,1.3),s,-0.65)
if MODE!='kits': stems['ringing_drum']=Cd
Sh=np.zeros((N,2))
shk=noise_burst(0.2,2200,11000,0.045,0.014); hat=noise_burst(0.3,4500,11000,0.05,0.05); mar=noise_burst(0.15,2200,11000,0.035,0.012)
for bar in range(4,NB):
    lv=g('shk_lv',[0.010,0.020,0.022])[0 if bar<12 else (1 if bar<20 else 2)]
    for s in (0,4,8,12): add(Sh,shk*lv,bar*BAR+step(s)-60,0.0)
    if bar>=20:
        for s in (2,6,10,14): add(Sh,hat*g('hat_lv',0.010),bar*BAR+step(s)-60,-0.1)
    if bar>=24:
        for s in range(1,16,2): add(Sh,mar*g('mar_lv',0.008),bar*BAR+step(s)-60,0.0)
if MODE!='kits': stems['shakers']=Sh
T=np.zeros((N,2)); th=modal([62.4,124.8],[1,0.15],[35,80],0.5)*np.minimum(1,np.arange(int(0.5*SR))/SR/0.015)
for bar in range(12,NB): add(T,th*g('thump_amp',0.2),bar*BAR,0.0)
if MODE!='kits': stems['thump']=T
# ---------- 5. reverb (exponentially decaying stereo noise)
def reverb(x,rt=1.3,pre=0.018,lp=5000):
    n=int(rt*1.3*SR); t=np.arange(n)/SR; out=np.zeros_like(x)
    for ch in range(2):
        ir=rng.standard_normal(n)*10**(-3*t/rt); b,a=ss.butter(2,lp/(SR/2)); ir=ss.lfilter(b,a,ir); ir/=np.sqrt((ir**2).sum())
        y=ss.fftconvolve(x[:,ch],ir)[:len(x)]; out[int(pre*SR):,ch]=y[:len(x)-int(pre*SR)]
    return out
send=stems['melody1']*g('rev_mel',0.12)+stems['melody2']*g('rev_lead',0.12)+stems['strings']*g('rev_str',0.10)+(stems['ringing_drum']*0.15+stems['shakers']*0.1 if MODE!='kits' else 0)
stems['reverb']=reverb(send,g('rt',1.3))
mix=sum(stems.values())[:NB*BAR+int(0.6*SR)]
fl=int(0.5*SR); mix[-fl:]*=np.linspace(1,0,fl)[:,None]
pk=np.abs(mix).max(); print('peak',round(float(pk),3))
if pk>0.999: 
    th_=0.85; a=np.abs(mix); m=a>th_; mix[m]=np.sign(mix[m])*(th_+(0.999-th_)*np.tanh((a[m]-th_)/(0.999-th_)))
sf.write(sys.argv[2],mix,SR,subtype='PCM_16')
if g('stems',False):
    for k,v in stems.items(): sf.write(sys.argv[2].replace('.wav',f'_{k}.wav'),v[:NB*BAR],SR,subtype='PCM_16')
