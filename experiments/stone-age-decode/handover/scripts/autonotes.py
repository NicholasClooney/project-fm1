# automatic note finder for a track that has drum-only bars:
#  1) follow every steady spectral peak ("partial") through time, 2) drop partials that the drum-only bars also have at the same place in the bar,
#  3) group partials that start together at whole-number ratios into notes, 4) save the notes with pitch, start, length, level, overtone levels and fade rate.
# usage: autonotes.py <track> <bar samples> <n bars> <drum-only bars e.g. 1,2,3,4> <out.json> [min level dB re track rms, default -34]
import sys, json, numpy as np, soundfile as sf, librosa
nm=sys.argv[1]; BAR=int(sys.argv[2]); NB=int(sys.argv[3]); DB=[int(v) for v in sys.argv[4].split(',')]; outp=sys.argv[5]; minl=float(sys.argv[6]) if len(sys.argv)>6 else -34
SR=44100; x=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); ref=np.sqrt((x**2).mean()); BEAT=BAR/4
def partials(n_fft,hop,fmin,fmax,minfr):
    S=np.abs(librosa.stft(x.astype(np.float32),n_fft=n_fft,hop_length=hop))/(n_fft/4)/ref; fr=librosa.fft_frequencies(sr=SR,n_fft=n_fft); lo=np.searchsorted(fr,fmin); hi=np.searchsorted(fr,fmax)
    thr=10**(minl/20); live=[]; done=[]
    for t in range(S.shape[1]):
        s=S[:,t]; idx=np.where((s[lo+1:hi-1]>s[lo:hi-2])&(s[lo+1:hi-1]>=s[lo+2:hi])&(s[lo+1:hi-1]>thr))[0]+lo+1; used=set(); nxt=[]
        fs=fr[idx]+0.5*(s[idx-1]-s[idx+1])/(s[idx-1]-2*s[idx]+s[idx+1]+1e-12)*(fr[1]-fr[0]); order=np.argsort(-s[idx])
        for tr in live:
            best=None
            for j in order:
                if j in used: continue
                if abs(1200*np.log2(fs[j]/tr['f']))<30: best=j; break
            if best is not None:
                used.add(best); tr['a'].append(float(s[idx[best]])); tr['f']=0.7*tr['f']+0.3*float(fs[best]); tr['fs'].append(float(fs[best])); tr['gap']=0; nxt.append(tr)
            elif tr['gap']<2: tr['gap']+=1; tr['a'].append(0.0); nxt.append(tr)
            else: done.append(tr)
        for j in order:
            if j not in used: nxt.append(dict(t0=t,f=float(fs[j]),fs=[float(fs[j])],a=[float(s[idx[j]])],gap=0))
        live=nxt
    done+=live; out=[]
    for tr in done:
        a=np.array(tr['a']); 
        while len(a) and a[-1]==0: a=a[:-1]
        if len(a)<minfr: continue
        out.append(dict(s=tr['t0']*hop,d=len(a)*hop,f=float(np.median(tr['fs'])),pk=float(a.max()),a=a,hop=hop))
    return out
P=partials(4096,441,240,6000,6)+partials(8192,882,45,240,5)
# drop drum partials: same place in the bar, same pitch, similar level as in a drum-only bar
drum=[(p['s']%BAR,p['f'],p['pk']) for p in P if p['s']//BAR+1 in DB]
def isdrum(p):
    ph=p['s']%BAR
    return any(abs(ph-q)<0.03*SR and abs(1200*np.log2(p['f']/f))<40 and p['pk']<2.5*k for q,f,k in drum)
T=[p for p in P if not isdrum(p)]
print(len(P),'partials,',len(T),'left after removing drum tones')
# group into notes
T.sort(key=lambda p:p['f']); usedp=set(); notes=[]
for i,p in enumerate(T):
    if i in usedp: continue
    grp={1:p}; usedp.add(i)
    for j in range(i+1,len(T)):
        if j in usedp: continue
        q=T[j]; r=q['f']/p['f']; k=int(round(r))
        if 2<=k<=10 and abs(1200*np.log2(r/k))<28 and abs(q['s']-p['s'])<0.035*SR and k not in grp: grp[k]=q; usedp.add(j)
    lv=[20*np.log10(grp[k]['pk']) if k in grp else -99 for k in range(1,9)]
    lead=max(grp.values(),key=lambda q:q['pk']); a=lead['a']; hop=lead['hop']; dur=max(q['d'] for q in grp.values())
    i0=int(np.argmax(a)); tail=a[i0:]; tail=tail[tail>0]
    fade=float(-np.polyfit(np.arange(len(tail))*hop/SR,20*np.log10(tail),1)[0]) if len(tail)>=5 else 0.0
    notes.append(dict(s=int(p['s']),t=round(p['s']/SR,4),d=round(dur/SR,4),f=round(p['f'],2),midi=round(float(69+12*np.log2(p['f']/440)),2),lvl=round(max(lv),1),h=[round(v,1) for v in lv],fade=round(fade,1),att=round(i0*hop/SR,3),nh=len(grp),bar=int(p['s']//BAR+1),beat=round((p['s']%BAR)/BEAT+1,2)))
notes.sort(key=lambda n:n['s']); json.dump(dict(track=nm,bar=BAR,notes=notes),open(outp,'w'))
N=[n for n in notes if n['bar'] not in DB]
print(len(notes),'notes;',len(N),'outside the drum-only bars')
reg=[('below C3',0,48),('C3-B3',48,60),('C4-B4',60,72),('C5-B5',72,84),('C6+',84,200)]
for a,b,lab in ((5,12,'bars 5-12'),(13,20,'bars 13-20'),(21,28,'bars 21-28')):
    M=[n for n in N if a<=n['bar']<=b]
    print(lab+': '+' | '.join(f"{r[0]} {sum(1 for n in M if r[1]<=n['midi']<r[2])} notes, median {np.median([n['d'] for n in M if r[1]<=n['midi']<r[2]] or [0]):.2f}s, lvl {np.median([n['lvl'] for n in M if r[1]<=n['midi']<r[2]] or [0]):.0f}" for r in reg))
