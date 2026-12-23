# note starts per pitch: for every semitone, follow the level of its fundamental with a narrow filter and mark sudden rises.
# hits that the drum-only bars also show at the same place in the bar are dropped. Prints a text roll on the swung 16th grid and saves the notes.
# usage: onsets.py <track> <bar samples> <first bar> <last bar> <drum-only bars> <lowest midi> <highest midi> <min level dB> <out.json> [phrase length in bars, to keep only hits that repeat]
import sys, json, numpy as np, soundfile as sf, scipy.signal as ss
nm=sys.argv[1]; BAR=int(sys.argv[2]); b0=int(sys.argv[3]); b1=int(sys.argv[4]); DB=[int(v) for v in sys.argv[5].split(',')]; lo=int(sys.argv[6]); hi=int(sys.argv[7]); minl=float(sys.argv[8]); outp=sys.argv[9]; PH=int(sys.argv[10]) if len(sys.argv)>10 else 0
SR=44100; BEAT=BAR/4; x=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav')[0].mean(1); ref=np.sqrt((x**2).mean()); dec=110; fs=SR/dec
hz=lambda m: 440*2**((m-69)/12); NN=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
def env(m):
    f=hz(m); sf_=0.33*f*(2**(1/12)-1); sig=max(0.004,1/(2*np.pi*sf_)); k=np.arange(-int(4*sig*SR),int(4*sig*SR)+1); g=np.exp(-0.5*(k/(sig*SR))**2); g/=g.sum()
    t=np.arange(len(x))/SR; return 2*np.abs(ss.fftconvolve(x*np.exp(-2j*np.pi*f*t),g,'same')[::dec])/ref, sig
def hits(m,bars):
    e,sig=env(m); L=20*np.log10(e+1e-6); w=max(2,int(2.2*sig*fs)); out=[]
    rise=L[w:]-L[:-w]; cand=ss.find_peaks(rise,height=7,distance=int(0.08*fs))[0]
    for c in cand:
        pk=c+w+np.argmax(L[c+w:c+w+int(0.06*fs)+1]); bar=int(pk*dec//BAR+1)
        if bar not in bars or L[pk]<minl: continue
        t0=c+w//2; tail=L[pk:pk+int(0.25*fs)]; fade=-np.polyfit(np.arange(len(tail))/fs,tail,1)[0] if len(tail)>10 else 0
        hold=np.argmax(L[pk:pk+int(3*fs)]<L[pk]-12)/fs if (L[pk:pk+int(3*fs)]<L[pk]-12).any() else 3.0
        out.append(dict(midi=m,s=int(t0*dec),bar=int(t0*dec//BAR+1),ph=float((t0*dec)%BAR/BEAT),lvl=float(L[pk]),fade=float(fade),hold=float(hold)))
    return out
allb=list(range(b0,b1+1)); H=[]; D=[]
for m in range(lo,hi+1):
    hh=hits(m,set(allb)|set(DB)); H+=[h for h in hh if h['bar'] in allb]; D+=[h for h in hh if h['bar'] in DB]
def isdrum(h): return any(d['midi']==h['midi'] and abs(d['ph']-h['ph'])<0.06 and h['lvl']<d['lvl']+5 for d in D)
H=[h for h in H if not isdrum(h)]
if PH:   # keep a hit only if another phrase repeat has the same pitch at the same place (or it is loud)
    key=lambda h:(h['midi'],round(((h['bar']-b0)%PH*4+h['ph'])*10))
    cnt={}
    for h in H: cnt.setdefault(key(h),set()).add((h['bar']-b0)//PH)
    H=[h for h in H if len(cnt[key(h)]|cnt.get((key(h)[0],key(h)[1]-1),set())|cnt.get((key(h)[0],key(h)[1]+1),set()))>=2 or h['lvl']>minl+10]
json.dump(H,open(outp,'w')); print(len(H),'note starts kept')
SW=[0,0.30,0.50,0.80]; grid=np.array([b+s for b in range(4) for s in SW]+[4.0])
rows={}
for h in H:
    st=int(np.argmin(np.abs(grid-h['ph']))); bar=h['bar']
    if st==16: st=0; bar+=1
    if bar>b1: continue
    r=rows.setdefault(h['midi'],[' ']*(16*len(allb))); sym='#' if h['lvl']>=-6 else 'O' if h['lvl']>=-12 else 'o' if h['lvl']>=-18 else '.'
    c=(bar-b0)*16+st; r[c]=sym
    if h['hold']>0.35 and c+1<len(r) and r[c+1]==' ': r[c+1]='~'      # ~ = rings on
print("# loud  O  o  . quiet   ~ rings on      "+''.join(f"|{b:<15d}" for b in allb))
for m in sorted(rows,reverse=True): print(f"{NN[m%12]:2s}{m//12-1} "+''.join(('|' if i%16==0 else '')+c for i,c in enumerate(rows[m])))
