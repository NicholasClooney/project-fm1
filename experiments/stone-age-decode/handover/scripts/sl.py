import numpy as np, soundfile as sf, mido, scipy.signal as ss, librosa
SR=44100; BAR=105808; NB=28
hz=lambda n: 440*2**((n-69)/12)
DEF=dict(bass_h=[0,-6,-9,-23,-22,-31,-33,-39], bass_gl=-5.8, bass_gt=0.075, bass_att=0.025, bass_rel=0.02, bass_low_h=[0,-6,-9,-23,-22,-31,-33,-39],
         mel_dec=150.0, mel_hi_db=0.0, mel_hi_dec=860.0, mel_h2=-40.0, mel_h3=-16.0, mel_h3_dec=355.0, mel_hi_f=[587,659,740,784,831,880,988,1109], mel_hi_tab=[1.6,12.5,7.6,1.6,11.6,3.5,9.5,-1.4], mel_hi_dtab=[280,500,450,740,870,870,950],
         lead_h=[0,-22,0,-29,-22,-31,-28,-32], lead_h3_off=0.0, lead_att=0.03, lead_peak=4.0, lead_vib=6.0, lead_trem=0.5, lead_rel=0.05,
         str_h=[0,-10,-13,-12,-16,-20,-28,-30,-34,-36], str_att=0.03, str_rel=0.05, str_det=7.0)
def read_notes(path):
    mid=mido.MidiFile(path); spt=BAR/(4*mid.ticks_per_beat); out=[]
    for tr in mid.tracks:
        t=0; on={}
        for m in tr:
            t+=m.time
            if m.type=='note_on' and m.velocity>0: on[(m.channel,m.note)]=(t,m.velocity)
            elif m.type in ('note_off','note_on') and (m.channel,m.note) in on:
                s,v=on.pop((m.channel,m.note))
                if m.channel in (0,1,2,3,8): out.append(dict(ch=m.channel,tick=s,s=int(round(s*spt)),d=(t-s)*spt/SR,n=m.note,v=v))
    return sorted(out,key=lambda x:(x['s'],x['ch'],x['n']))
def _harm(f0,dur,harm_db,attack,release,peak_db=0.0,peak_tau=0.04,vib=(0,0,0),trem=None,glide=None,voices=(0.0,),seed=0,vamps=None):
    rng=np.random.default_rng(seed)
    n=int((dur+release*6)*SR); t=np.arange(n)/SR; fc=np.zeros(n)
    if glide: fc+=glide[0]*100*np.exp(-t/glide[1])
    if vib[1]>0: fc+=vib[1]*np.sin(2*np.pi*vib[0]*t)*np.clip((t-vib[2])/0.15,0,1)
    x=np.zeros(n); vamps=vamps or [1.0]*len(voices)
    for dv,va in zip(voices,vamps):
        f=f0*2**((fc+dv)/1200); ph=2*np.pi*np.cumsum(f)/SR; p0=rng.uniform(0,2*np.pi)
        for h,db in enumerate(harm_db,1):
            if db<-60 or h*f0>18000: continue
            a=10**(db/20)
            if trem is not None and h>=trem[2]: a=a*(1+trem[1]*np.sin(2*np.pi*trem[0]*t+h))
            x+=va*a*np.sin(h*ph+h*p0)
    if len(voices)>1: x/=np.sqrt(sum(v*v for v in vamps))
    env=np.minimum(1,t/attack)*(1+(10**(peak_db/20)-1)*np.exp(-t/peak_tau))
    env=np.where(t>dur,env*np.exp(-(t-dur)/release),env)
    return x*env
def base_amp(nt):
    v=nt['v']; ch=nt['ch']
    if ch==0: return 0.20*(v/100)/1.12
    if ch==1: return 0.095*(v/100)**1.5
    if ch==2: return 0.045*(v/100)**1.5
    if ch==8: return 0.20*(v/100)
    return 0.22*(v/100)**2.0
PAN={0:0.0,1:0.0,2:0.12,3:0.0,8:0.0}
DELAY={0:0,1:441,2:0,3:0,8:0}
def delay(ch,P): return P.get('lead_delay',0) if ch==2 else DELAY[ch]
def render_note(nt,P):
    """unit note (before per-note gain), mono, already scaled by base_amp"""
    ch=nt['ch']; f=hz(nt['n']); d=nt['d']
    if ch==0:
        if nt['n']==40 or (nt['n']==43 and nt['tick']%1920<200): x=_harm(f,d,P['bass_h'],P['bass_att'],P['bass_rel'],glide=(P['bass_gl'],P['bass_gt']),seed=nt['s'])
        else: x=_harm(f,d,P['bass_low_h'] if nt['n']<38 else P['bass_h'],P['bass_att'],P['bass_rel'],seed=nt['s'])
    elif ch==8:   # low keyboard-like instrument: one voice, quick small scoop, overtones that fade slowly; short notes (the bass run) can have their own table per pitch
        K=P.get('key_tab',{}).get(str(nt['n']),{}) if d<1.0 else {}
        rel=K.get('rel',P.get('key_rel_short',0.05) if d<1.0 else 0.05)
        n_=int((d+max(0.3,7*rel))*SR); t=np.arange(n_)/SR; fc=K.get('gl',P.get('key_gl',-2.5))*100*(np.where(t<K['hold'],1.0,np.exp(-(t-K['hold'])/K.get('gt',0.007))) if 'hold' in K else np.exp(-t/K.get('gt',P.get('key_gt',0.015)))); ph=2*np.pi*np.cumsum(f*2**(fc/1200))/SR
        H=K.get('h',P.get('key_h',[0,-6,-11,-9,-15,-17,-24,-26])); D_=K.get('dec',P.get('key_dec',[13,8,7,6,7,7,7,7])); x=np.zeros(n_)
        for h,(db,dc) in enumerate(zip(H,D_),1): x+=10**(db/20)*np.sin(h*ph)*10**(-dc*t/20)
        x*=np.minimum(1,t/K.get('att',0.008))*np.where(t>d,np.exp(-(t-d)/rel),1.0)*P.get('key_gain',1.0)
    elif ch==1:
        t=np.arange(int(0.5*SR))/SR; r_=float(np.interp(f,[587,659,740,831],[5.82,5.49,5.48,5.42]))
        o1,o3,oh=P.get('mel_tab',{}).get(str(nt['n']),[0,0,0])
        hi_=10**((float(np.interp(f,P['mel_hi_f'],P['mel_hi_tab']))+P['mel_hi_db']+oh)/20)
        hd=float(np.interp(f,[587,659,740,831,880,988,1109],P['mel_hi_dtab']))*P['mel_hi_dec']/860.0
        hi_env=10**(-hd*t/20)
        if f<600 and P.get('mel_d5_two',1):   # the lowest bar (D5) rings with two bright partials about 65 Hz apart
            hi_sig=(np.sin(2*np.pi*5.835*f*t)+np.sin(2*np.pi*5.948*f*t+1.0))*10**(-3/20)
        else: hi_sig=np.sin(2*np.pi*r_*f*t)
        x=10**(o1/20)*(np.sin(2*np.pi*f*t)+10**(P['mel_h2']/20)*np.sin(2*np.pi*2*f*t))*10**(-P['mel_dec']*t/20)+10**((P['mel_h3']+o3)/20)*np.sin(2*np.pi*3.04*f*t)*10**(-P['mel_h3_dec']*t/20)+hi_*hi_sig*hi_env
        ta=P.get('mel_att',0.002); x=x*np.where(t<ta,0.5-0.5*np.cos(np.pi*t/ta),1.0)
    elif ch==2:
        h=list(P['lead_h'])+[-40]*(10-len(P['lead_h'])); h[2]=float(np.interp(f,[587,880,988,1175],[-15,-9,-5,-5]))+P['lead_h3_off']
        tb=P.get('lead_tab',{}).get(str(nt['n']))
        if tb: h=[a+b for a,b in zip(h,tb)]
        if P.get('lead_beat',0)>0:   # two voices a few Hz apart, as measured: slow beating on the fundamental, three times faster on the 3rd overtone
            df=(2.69+0.00109*f)*P['lead_beat']; x=_harm(f,d,h,P['lead_att'],P['lead_rel'],peak_db=P['lead_peak'],peak_tau=P.get('lead_ptau',0.05),vib=(5.0,P['lead_vib'],0.3),voices=(0.0,1200*np.log2(1+df/f)),vamps=[1.0,P.get('lead_v2',0.73)],seed=nt['s'])
        else: x=_harm(f,d,h,P['lead_att'],P['lead_rel'],peak_db=P['lead_peak'],peak_tau=0.05,vib=(5.0,P['lead_vib'],0.3),trem=(10.0,P['lead_trem'],3),seed=nt['s'])
    elif ch==3 and P.get('str_tab',{}).get(str(nt['n'])):
        h=[a+b for a,b in zip(P['str_h'],P['str_tab'][str(nt['n'])])]
        x=_harm(f,d,h,P['str_att'],P['str_rel'],voices=(0,P['str_det'],-P['str_det']),seed=nt['s'])
    else:
        x=_harm(f,d,P['str_h'],P['str_att'],P['str_rel'],voices=(0,P['str_det'],-P['str_det']),seed=nt['s'])
    return x*base_amp(nt)
def reverb(x,rt=1.3,pre=0.018,lp=5000,seed=7):
    rng=np.random.default_rng(seed); n=int(rt*1.3*SR); t=np.arange(n)/SR; out=np.zeros_like(x)
    for c in range(2):
        ir=rng.standard_normal(n)*10**(-3*t/rt); b,a=ss.butter(2,lp/(SR/2)); ir=ss.lfilter(b,a,ir); ir/=np.sqrt((ir**2).sum())
        y=ss.fftconvolve(x[:,c],ir)[:len(x)]; out[int(pre*SR):,c]=y[:len(x)-int(pre*SR)]
    return out
def mix_notes(notes,P,gains=None,N=NB*BAR+SR,only=None):
    stems={c:np.zeros((N,2)) for c in (0,1,2,3,8)}
    for i,nt in enumerate(notes):
        if only is not None and nt['ch'] not in only: continue
        x=render_note(nt,P)*(gains[i] if gains is not None else 1.0); s=nt['s']+delay(nt['ch'],P); e=min(N,s+len(x)); pan=PAN[nt['ch']]
        stems[nt['ch']][s:e,0]+=x[:e-s]*(1+pan); stems[nt['ch']][s:e,1]+=x[:e-s]*(1-pan)
    return stems
NFFT=2048; HOP=512
MEL=librosa.filters.mel(sr=SR,n_fft=NFFT,n_mels=80,fmin=30,fmax=11000)
def melpow(x,center=True):
    return MEL@(np.abs(librosa.stft(x,n_fft=NFFT,hop_length=HOP,center=center))**2)
