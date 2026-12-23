# tone score for any track, built like t1's tone.py: mean absolute log-mel difference between original and recreation,
# scaled so that 100% = the original against its own repeats and 0% = the original against other tracks of the shortlist.
# usage: tone2.py <track> <bar samples> <repeat pairs a-b:c-d,...> <sections name=a-b,...> <recreation.wav> [more.wav]
import sys, numpy as np, librosa, soundfile as sf
def logmel(x,sr=44100):
    return 10*np.log10(librosa.filters.mel(sr=sr,n_fft=2048,n_mels=80,fmin=30,fmax=11000)@(np.abs(librosa.stft(x.astype(np.float32),n_fft=2048,hop_length=441))**2)+1e-7)
def load(p):
    y,sr=sf.read(p); y=y.mean(1) if y.ndim>1 else y; return y/(np.sqrt((y**2).mean())+1e-12)*0.1
def dist(A,B):
    n=min(A.shape[1],B.shape[1]); A=np.maximum(A[:,:n],-50); B=np.maximum(B[:,:n],-50); return float(np.abs(A-B).mean())
def calib(nm,BAR,pairs):
    o=load(f'/home/user/sa/audio/sabgm_{nm}.wav'); Lo=logmel(o); bars=lambda L,a,b: L[:,int((a-1)*BAR/441):int(b*BAR/441)]
    same=np.mean([dist(bars(Lo,a,b),bars(Lo,c,d)) for a,b,c,d in pairs])
    oth=[dist(Lo,logmel(load(f'/home/user/sa/audio/sabgm_{n}.wav'))) for n in ('t1','t0','b0','d1','f1') if n!=nm][:4]
    return Lo,bars,same,float(np.mean(oth)),o
def score(Lo,bars,same,diff,o,x,secs):
    # the recreation is scaled like the original was (same gain), so level errors count
    Lr=logmel(x); return {k:100*(diff-dist(bars(Lo,a,b),bars(Lr,a,b)))/(diff-same) for k,(a,b) in secs.items()}
if __name__=='__main__':
    nm=sys.argv[1]; BAR=int(sys.argv[2]); pairs=[tuple(int(v) for p in s.split(':') for v in p.split('-')) for s in sys.argv[3].split(',')]
    secs={s.split('=')[0]:tuple(int(v) for v in s.split('=')[1].split('-')) for s in sys.argv[4].split(',')}
    Lo,bars,same,diff,o=calib(nm,BAR,pairs); print(f"calibration: own repeat {same:.2f} dB (=100%), other tracks {diff:.2f} dB (=0%)")
    raw,_=sf.read(f'/home/user/sa/audio/sabgm_{nm}.wav'); g=0.1/np.sqrt((raw.mean(1)**2).mean())
    for p in sys.argv[5:]:
        y,_=sf.read(p); y=y.mean(1) if y.ndim>1 else y; sc=score(Lo,bars,same,diff,o,y*g,secs); print(p.split('/')[-1],' | '.join(f"{k}: {v:.0f}%" for k,v in sc.items()))
