import sys, numpy as np, librosa, soundfile as sf
BAR=105808
def logmel(x,sr=44100):
    S=np.abs(librosa.stft(x,n_fft=2048,hop_length=441))**2
    M=librosa.filters.mel(sr=sr,n_fft=2048,n_mels=80,fmin=30,fmax=11000)@S
    return 10*np.log10(M+1e-7)
def load(p):
    y,sr=sf.read(p); y=y.mean(1) if y.ndim>1 else y; return y/ (np.sqrt((y**2).mean())+1e-12)*0.1
def dist(A,B):
    n=min(A.shape[1],B.shape[1]); A=np.maximum(A[:,:n],-50); B=np.maximum(B[:,:n],-50)
    return float(np.abs(A-B).mean())
def bars(L,b0,b1): 
    return L[:,int((b0-1)*BAR/441):int(b1*BAR/441)]
if __name__=='__main__':
    o=load('/home/user/sa/audio/sabgm_t1.wav'); Lo=logmel(o)
    # ceiling: the original against its own repeats (bars 1-2 vs 3-4, 5-6 vs 7-8, 21-22 vs 23-24)
    same=np.mean([dist(bars(Lo,a,a+1),bars(Lo,a+2,a+3)) for a in (1,5,21,23)])
    # floor: original against other tracks of the set (same length window)
    oth=[]
    for n in ('t0','b0','d1','f1'):
        x=load(f'/home/user/sa/audio/sabgm_{n}.wav'); Lx=logmel(x); oth.append(dist(Lo,Lx))
    diff=np.mean(oth)
    print(f"calibration: same-music repeat distance {same:.2f} dB (=100%), different track {diff:.2f} dB (=0%)")
    secs=[('1-4',1,4),('5-8',5,8),('9-12',9,12),('13-20',13,20),('21-28',21,28),('all',1,28)]
    for p in sys.argv[1:]:
        r=load(p); Lr=logmel(r)
        out=[]
        for nm,a,b in secs:
            # per-section loudness re-match
            d=dist(bars(Lo,a,b),bars(Lr,a,b)); out.append(f"{nm}: {100*(diff-d)/(diff-same):.0f}%")
        # tone-only: long-term average mel spectrum difference (ignores timing)
        n=min(Lo.shape[1],Lr.shape[1]); lt=np.abs(10*np.log10((10**(Lo[:,:n]/10)).mean(1))-10*np.log10((10**(Lr[:,:n]/10)).mean(1))).mean()
        print(p.split('/')[-1], ' | '.join(out), f"| long-term spectrum diff {lt:.1f} dB")
