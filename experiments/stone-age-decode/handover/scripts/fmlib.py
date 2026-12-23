# DX7/FM1 voice builder + bass-note feature extraction, shared by the FM fitting scripts
import sys, numpy as np, pickle, scipy.signal as ss
sys.path.insert(0,'/home/user/sa/fm1sim'); sys.path.insert(0,'/home/user/sa/scripts')
import emu
SR=44100; N=4096; HOPS=256; NFR=int(0.75*SR/HOPS); H=8
F=np.fft.rfftfreq(4*N,1/SR); W=np.hanning(N)
def f0fn(t): return 82.41*2**(-5.8*np.exp(-max(t,0)/0.075)/12) if t<0.48 else 73.42
BANDS=[[ (F>h*f0fn(i*HOPS/SR)*0.965)&(F<h*f0fn(i*HOPS/SR)*1.035) for h in range(1,H+1)] for i in range(NFR)]
BIDX=[[np.where(m)[0][[0,-1]] for m in row] for row in BANDS]
def feats(x):
    """x: mono signal whose sample 0 is the bar start. returns power (H, NFR)"""
    x=np.concatenate([np.zeros(N),x,np.zeros(N)]); P=np.zeros((H,NFR))
    for i in range(NFR):
        S=np.abs(np.fft.rfft(x[N+i*HOPS-N//2:N+i*HOPS+N//2]*W,4*N))**2
        for h in range(H):
            a,b=BIDX[i][h]; P[h,i]=S[a:b+1].max()
    return P
def op(ol=0,coarse=1,fine=0,det=7,r=(99,99,99,99),l=(99,99,99,0),vel=0,krs=0,ks=0,bp=28):
    # ks: extra level for notes below the break point (MIDI note bp+17), linear
    return bytes([*r,*l,bp,ks,0,3,0,krs,0,vel,ol,0,coarse,fine,det])
def voice(ops,alg,fb=0,pr=(99,99,99,99),pl=(50,50,50,50),name='SA BASS   ',transpose=24):
    """ops: list of 6 op byte blocks in order op1..op6; alg 1-32"""
    v=bytearray()
    for o in reversed(ops): v+=o
    v+=bytes([*pr,*pl,alg-1,fb,1,35,0,0,0,1,0,3,transpose]); v+=name.encode()[:10].ljust(10)
    assert len(v)==155; return bytes(v)
def play(v,events,seconds):
    return emu.render([dict(voice=v,channel=0,events=events)],seconds)[:,0].astype(float)
BASS_EV=[(0.0,'on',40,112),(0.47,'off',40,0),(0.48,'on',38,108),(0.48+0.14,'off',38,0)]
def inst_freq(x,lo=40,hi=110):
    sos=ss.butter(4,[lo/(SR/2),hi/(SR/2)],btype='band',output='sos'); y=ss.sosfiltfilt(sos,x); a=ss.hilbert(y)
    ph=np.unwrap(np.angle(a)); return np.gradient(ph)*SR/(2*np.pi), np.abs(a)
