# Renders the whole-track t1 drum layer from the two JSON files alone (no original audio is read).
#   python3 -I render_drums.py t1_drum_kit_r2.json t1_drum_notes_r2.json out.wav
import sys, os, json, numpy as np, soundfile as sf, scipy.signal as ss, librosa, scipy.ndimage as ndi
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import synth
SR=44100
SIX=('slap','tomd','conga','ringa','ringb','congaT')
def measured_bars(kit,notes,n):
    """the bars that are written out hit by hit, in stereo. Returns three layers:
    everything measured except the six kit sounds of bars 23-24; those six sounds of bars 23-24; the kit hits of bars 5-12"""
    Y=[np.zeros((n,2)) for _ in range(3)]; cache={}
    def put(k,w,s,g=1.0):
        a=int(round(s)); e=min(a+len(w),n)
        if e>a>=0: Y[k][a:e]+=g*w[:e-a]
    for h in notes['hits']:
        nm=h['voice']
        if nm not in cache: v=kit['voices'][nm]; cache[nm]=synth.synth_stereo(v,n=v['length'],seed=v['seed'])
        k=2 if h['section']=='bars 5-12 kit' else 1 if (nm in SIX and h['bar'] in (23,24) and h['section']=='bars 21-28') else 0
        put(k,cache[nm],h['sample'],h['gain'])
    f_=int(0.004*SR); fade=0.5*(1+np.cos(np.pi*np.arange(f_)/f_))
    for q in notes['low_drum_notes']+notes['kick_notes']:
        nn=int(q['dur']*SR)-f_
        for p in q['partials']:
            yy=synth.synth_mode(p,nn); yy[-f_:]*=fade; pan=p.get('pan',(1.0,1.0)); put(0,np.stack([pan[0]*yy,pan[1]*yy],1),q['sample'])
    return Y
def arrange(src,src_nokit,kit512,N,BAR=105808,xo=140,b5_beat=-6.0,hf_xo=1000):
    "bars 5-20 from the measured bars, per step, exactly as v3.5 arranged its slices"
    step=lambda s:(s//2)*13226+(s%2)*7938; PRE=220; XF=220
    pos=[b*BAR+step(s) for b in range(2) for s in range(16)]+[2*BAR]; fi=np.linspace(0,1,XF)[:,None]
    def kit(first_bar,src=src):
        s0=(first_bar-1)*BAR; out=[]
        for i in range(32):
            sl=src[s0+pos[i]-PRE:min(len(src),s0+pos[i+1]-PRE+XF)].copy()
            if len(sl)<pos[i+1]-pos[i]+XF: sl=np.vstack([sl,np.zeros((pos[i+1]-pos[i]+XF-len(sl),2))])
            sl[:XF]*=fi; sl[-XF:]*=fi[::-1]; out.append(sl)
        return out
    def tile(k,bars):
        out=np.zeros((N,2))
        for bar in bars:
            for i,sl in enumerate(k):
                s=bar*BAR+pos[i]-PRE; sl2=sl[-s:] if s<0 else sl; s=max(s,0); e=min(N,s+len(sl2)); out[s:e]+=sl2[:e-s]
        return out
    lp=lambda f,x,o=4: ss.sosfiltfilt(ss.butter(o,f/(SR/2),output='sos'),x,axis=0); hp=lambda f,x,o=4: ss.sosfiltfilt(ss.butter(o,f/(SR/2),btype='high',output='sos'),x,axis=0)
    KA,KB,KC,KD=kit(3),kit(23),kit(25),kit(7)
    KB5=kit(23,src_nokit); KB5[13]=KA[13]; KB5[21]=KA[21]
    for i in (0,4,8,12,16,20,24,28): KB5[i]=KB5[i]+(10**(b5_beat/20)-1)*hp(700,KB5[i],2)
    B13=tile(KB,[12,14,16,18]); B13=B13+(10**(-4/20)-1)*hp(7000,B13,2)
    mid=lp(xo,tile(KA,[4,6,8,10]))+hp(xo,tile(KB5,[4,6,8,10])+kit512[:N]); mid=lp(hf_xo,mid)+hp(hf_xo,tile(KD,[4,6,8,10]))
    return tile(KA,[0,2])+mid+B13+tile(KB,[20,22])+tile(KC,[24,26])
def trim(D,tr,BAR=105808):
    n=2048; hop=256; L=len(D); S=lambda x: librosa.stft(x,n_fft=n,hop_length=hop,center=True); f=librosa.fft_frequencies(sr=SR,n_fft=n)
    S0=S(D[:,0]); G=np.ones(S0.shape); ed=tr['band_edges_hz']; tab=np.array(tr['db_by_bar_step_band'])
    for b in range(9,21):
        for stp in range(16):
            a=int(round(((b-1)*BAR+stp*BAR/16)/hop)); e=int(round(((b-1)*BAR+(stp+1)*BAR/16)/hop))
            for bi,(lo,hi) in enumerate(zip(ed[:-1],ed[1:])): G[np.ix_((f>=lo)&(f<hi),range(a,e))]=10**(tab[b-9,stp,bi]/20)
    G=ndi.uniform_filter1d(G,5,axis=1)
    return np.stack([librosa.istft(S(D[:,c])*G,hop_length=hop,n_fft=n,length=L) for c in (0,1)],1)
def render(kit,notes,NB=28,BAR=105808,trimmed=True):
    L=NB*BAR+1; N=NB*BAR+SR
    Y=measured_bars(kit,notes,N+SR); src=Y[0]+Y[1]; out=arrange(src,Y[0],Y[2],N)[:L]
    if trimmed: out=trim(out,notes['trim_bars_9_20'])
    return src[:L],out
if __name__=='__main__':
    kit=json.load(open(sys.argv[1])); notes=json.load(open(sys.argv[2])); src,out=render(kit,notes,trimmed=os.environ.get('NO_TRIM')!='1')
    print('peak',round(float(np.abs(out).max()),3)); sf.write(sys.argv[3],out,SR,subtype='PCM_16')
    if len(sys.argv)>4: sf.write(sys.argv[4],src,SR,subtype='FLOAT')
