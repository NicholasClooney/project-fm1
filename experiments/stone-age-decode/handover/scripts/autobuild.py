# automatic first version of a track that has drum-only bars (used for t0):
#  drums  = slices of the original's drum-only bars, the best-matching one for every bar
#  notes  = steady spectral peaks left after subtracting the drum layer's spectrum, grouped into notes (see autonotes.py)
#  parts  = notes split by register; each part gets an overtone table per pitch (medians over its notes), each note keeps its own loudness, length, attack and fade
# usage: autobuild.py <track> <bar samples> <n bars> <drum-only bars> <out dir> <label>
import sys, json, numpy as np, soundfile as sf, librosa, scipy.signal as ss
nm=sys.argv[1]; BAR=int(sys.argv[2]); NB=int(sys.argv[3]); DB=[int(v) for v in sys.argv[4].split(',')]; OUT=sys.argv[5].rstrip('/')+'/'; label=sys.argv[6]
SR=44100; BEAT=BAR/4; X,_=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav'); x=X.mean(1); ref=np.sqrt((x**2).mean()); N=NB*BAR
X=np.vstack([X,np.zeros((max(0,N+SR-len(X)),2))]); x=np.concatenate([x,np.zeros(max(0,N+SR-len(x)))])
rng=np.random.default_rng(1)
# ---------- 1. drum layer
def bandenv(sig,lo,hi):
    sos=ss.butter(4,[lo,hi],'bp',fs=SR,output='sos'); e=np.abs(ss.sosfiltfilt(sos,sig)); k=int(0.01*SR); return np.convolve(e,np.ones(k)/k,'same')[::k]
EL=bandenv(x,30,250); EH=bandenv(x,5000,11000); kk=int(0.01*SR)
def barseg(E,b): return E[int((b-1)*BAR/kk):int((b-1)*BAR/kk)+int(BAR/kk)-1]
choice=[]
for b in range(1,NB+1):
    if b in DB: choice.append(b); continue
    sc=[(np.corrcoef(barseg(EL,b),barseg(EL,d))[0,1]+0.5*np.corrcoef(barseg(EH,b),barseg(EH,d))[0,1],d) for d in DB if d*BAR<=len(x)]
    choice.append(max(sc)[1])
print('drum bar used for each bar:',choice)
drums=np.zeros((N+SR,2)); f=int(0.004*SR)
for b,d in enumerate(choice,1):
    seg=X[(d-1)*BAR:(d-1)*BAR+BAR+f].copy(); seg[-f:]*=np.linspace(1,0,f)[:,None]
    if b>1 and choice[b-2]!=d-1: seg[:f]*=np.linspace(0,1,f)[:,None]
    drums[(b-1)*BAR:(b-1)*BAR+len(seg)]+=seg
dm=drums.mean(1)
# ---------- 2. partials of (original minus drum layer)
def partials(n_fft,hop,fmin,fmax,minfr,minl):
    S=np.abs(librosa.stft(x[:N].astype(np.float32),n_fft=n_fft,hop_length=hop))/(n_fft/4)/ref; D=np.abs(librosa.stft(dm[:N].astype(np.float32),n_fft=n_fft,hop_length=hop))/(n_fft/4)/ref
    Dm=np.maximum(D,np.maximum(np.roll(D,1,1),np.roll(D,-1,1))); R=np.maximum(S-1.5*Dm,0); k5=np.ones((5,1)); A2=np.sqrt(np.maximum(ss.convolve2d(S**2,k5,'same')-ss.convolve2d(D**2,k5,'same'),0)/1.5)   # a partial's amplitude from the energy of its whole spectral peak (5 bins), original minus drum layer
    fr=librosa.fft_frequencies(sr=SR,n_fft=n_fft); lo=np.searchsorted(fr,fmin); hi=np.searchsorted(fr,fmax); thr=10**(minl/20); live=[]; done=[]
    for t in range(R.shape[1]):
        s=R[:,t]; idx=np.where((s[lo+1:hi-1]>s[lo:hi-2])&(s[lo+1:hi-1]>=s[lo+2:hi])&(s[lo+1:hi-1]>thr))[0]+lo+1; used=set(); nxt=[]
        fs=fr[idx]+0.5*(s[idx-1]-s[idx+1])/(s[idx-1]-2*s[idx]+s[idx+1]+1e-12)*(fr[1]-fr[0]); order=np.argsort(-s[idx])
        for tr in live:
            best=None
            for j in order:
                if j not in used and abs(1200*np.log2(fs[j]/tr['f']))<30: best=j; break
            if best is not None: used.add(best); tr['a'].append(float(A2[idx[best],t])); tr['f']=0.7*tr['f']+0.3*float(fs[best]); tr['fs'].append(float(fs[best])); tr['gap']=0; nxt.append(tr)
            elif tr['gap']<3: tr['gap']+=1; tr['a'].append(0.0); nxt.append(tr)
            else: done.append(tr)
        for j in order:
            if j not in used: nxt.append(dict(t0=t,f=float(fs[j]),fs=[float(fs[j])],a=[float(A2[idx[j],t])],gap=0))
        live=nxt
    out=[]
    for tr in done+live:
        a=np.array(tr['a'])
        while len(a) and a[-1]==0: a=a[:-1]
        if len(a)<minfr: continue
        out.append(dict(s=tr['t0']*hop,d=len(a)*hop,f=float(np.median(tr['fs'])),pk=float(a.max()),a=a,hop=hop))
    return out
import os; ML=float(os.environ.get('MINL','-36')); RV=float(os.environ.get('REVERB','0'))
T=partials(4096,441,230,7000,8,ML)+partials(8192,882,45,230,6,-30)
T=[p for p in T if p['s']//BAR+1 not in DB]
# ---------- 3. notes
T.sort(key=lambda p:p['f']); usedp=set(); notes=[]
for i,p in enumerate(T):
    if i in usedp: continue
    grp={1:p}; usedp.add(i)
    for j in range(i+1,len(T)):
        if j in usedp: continue
        q=T[j]; r=q['f']/p['f']; k=int(round(r))
        if 2<=k<=10 and abs(1200*np.log2(r/k))<28 and abs(q['s']-p['s'])<0.04*SR and k not in grp: grp[k]=q; usedp.add(j)
    lv=[20*np.log10(grp[k]['pk']) if k in grp else -99.0 for k in range(1,11)]; lead=max(grp.values(),key=lambda q:q['pk']); a=lead['a']; hop=lead['hop']; dur=max(q['d'] for q in grp.values())
    if max(lv)<ML+6 or dur<0.07*SR or (len(grp)<2 and max(lv)<ML+14 and dur<0.25*SR): continue
    i0=int(np.argmax(a)); tail=a[i0:]; tail=tail[tail>0]; fade=float(-np.polyfit(np.arange(len(tail))*hop/SR,20*np.log10(tail),1)[0]) if len(tail)>=6 else 0.0
    pulse=0.0; depth=0.0
    if dur>0.45*SR:
        e=20*np.log10(np.maximum(a[int(0.06*SR/hop):],a.max()*1e-3)); e=e-np.polyval(np.polyfit(np.arange(len(e)),e,1),np.arange(len(e))); Sp=np.abs(np.fft.rfft(e*np.hanning(len(e)),4096)); ff=np.fft.rfftfreq(4096,hop/SR); bnd=(ff>2)&(ff<6)
        kq=np.argmax(Sp[bnd])+np.argmax(bnd); depth=float(np.percentile(e,95)-np.percentile(e,5))
        if depth>5 and Sp[kq]>3*np.median(Sp[(ff>1)&(ff<15)]): pulse=float(ff[kq])
    aa=np.array(a,float); z=np.where(aa>0)[0]; aa=np.interp(np.arange(len(aa)),z,aa[z]) if len(z) else aa
    notes.append(dict(env=[round(float(v/max(aa.max(),1e-9)),3) for v in aa],envhop=hop,s=int(p['s']),d=float(dur/SR),f=p['f'],midi=float(69+12*np.log2(p['f']/440)),lvl=float(max(lv)),h=lv,fade=float(np.clip(fade,0,80)),att=float(np.clip(i0*hop/SR,0.004,0.25)),nh=len(grp),pulse=pulse,depth=depth))
notes.sort(key=lambda n:n['s'])
# ---------- 4. parts by register, overtone table per part and pitch
PARTS=[('bass','Bass and low notes (below C3)',0,48),('lowmid','Low-middle notes (C3 to B3)',48,60),('middle','Middle notes (C4 to B4)',60,72),('upper','Upper notes and lead (C5 to B5)',72,84),('high','High notes (C6 and up)',84,200)]
for n in notes: n['part']=next(pid for pid,_,lo,hi in PARTS if lo<=round(n['midi'])<hi)
tab={}
for pid,_,lo,hi in PARTS:
    for m in sorted(set(round(n['midi']) for n in notes if n['part']==pid)):
        H=np.array([np.array(n['h'])-n['lvl'] for n in notes if n['part']==pid and round(n['midi'])==m and n['nh']>=2] or [[0]+[-99]*9])
        tab[(pid,m)]=np.where((H>-90).mean(0)>=0.34,np.median(np.where(H>-90,H,-45),0),-99)
# ---------- 5. render
def render(n):
    L=int((n['d']+0.12)*SR); t=np.arange(L)/SR; H=tab[(n['part'],round(n['midi']))]; A=ref*10**((n['lvl']-max(H.max(),-0.001))/20)
    te=(np.arange(len(n['env']))+0.5)*n['envhop']/SR; env=np.interp(t,np.concatenate([[0],te,[te[-1]+0.04]]),np.concatenate([[0],n['env'],[0]])); y=np.zeros(L)   # the note's measured loudness curve
    if n['pulse']: env=np.minimum(1,t/n['att'])*10**(-n['fade']*np.maximum(t-n['att'],0)/20)*np.where(t>n['d'],np.exp(-(t-n['d'])/0.03),1.0)   # two-voice notes pulse by themselves
    voices=[(0.0,1.0)] if n['pulse']==0 else [(0.0,1.0),(n['pulse'],0.73)]
    for df,va in voices:
        for k,db in enumerate(H,1):
            if db<-60 or k*n['f']>15000: continue
            y+=va*10**(db/20)*np.sin(2*np.pi*(k*(n['f']+df))*t+rng.uniform(0,6.283))
    if len(voices)>1: y/=1.3
    return A*y*env
stems={pid:np.zeros(N+SR) for pid,_,_,_ in PARTS}
for n in notes:
    y=render(n); e=min(N+SR,n['s']+len(y)); stems[n['part']][n['s']:e]+=y[:e-n['s']]
mix=drums.copy()
for pid in stems: mix+=stems[pid][:,None]
if RV>0:
    sys.path.insert(0,'/home/user/sa/scripts'); import sl
    send=sum(stems[pid] for pid in stems if pid!='bass')*RV; rv=sl.reverb(np.stack([send,send],1)); mix[:len(rv)]+=rv[:len(mix)]; sf.write(OUT+f'{nm}_{label}_reverb.wav',rv[:N],SR,subtype='PCM_16')
pk=np.abs(mix).max(); print('notes',len(notes),{pid:sum(1 for n in notes if n['part']==pid) for pid,_,_,_ in PARTS},'peak',round(float(pk),3))
th_=0.85; a_=np.abs(mix); m_=a_>th_; mix[m_]=np.sign(mix[m_])*(th_+(0.999-th_)*np.tanh((a_[m_]-th_)/(0.999-th_)))   # soft limiter on the loudest peaks only
sf.write(OUT+f'{nm}_{label}.wav',mix[:N],SR,subtype='PCM_16'); sf.write(OUT+f'{nm}_{label}_drums.wav',drums[:N],SR,subtype='PCM_16')
for pid in stems: sf.write(OUT+f'{nm}_{label}_{pid}.wav',np.stack([stems[pid][:N]]*2,1),SR,subtype='PCM_16')
for n in notes: n['h']=[round(float(v),1) for v in n['h']]; n['bar']=int(n['s']//BAR+1); n['beat']=round((n['s']%BAR)/BEAT+1,3)
json.dump(dict(track=nm,bar=BAR,nbars=NB,label=label,drum_bar_for_each_bar=choice,parts=[dict(id=p[0],name=p[1]) for p in PARTS],tables={f"{k[0]}:{k[1]}":[round(float(v),1) for v in tab[k]] for k in tab},notes=notes),open(OUT+f'{nm}_{label}_notes.json','w'))
