import sys, numpy as np
sys.path.insert(0,'/home/user/sa/scripts'); import tone
BAR=105808
o=tone.load('/home/user/sa/audio/sabgm_t1.wav'); Lo=np.maximum(tone.logmel(o),-50)
import librosa
mf=librosa.mel_frequencies(n_mels=80,fmin=30,fmax=11000)
for p in sys.argv[3:]:
    r=tone.load(p); Lr=np.maximum(tone.logmel(r),-50)
    for a,b in [tuple(map(int,x.split('-'))) for x in sys.argv[1].split(',')]:
        A=tone.bars(Lo,a,b); B=tone.bars(Lr,a,b); n=min(A.shape[1],B.shape[1]); E=B[:,:n]-A[:,:n]
        print(f"{p.split('/')[-1]} bars {a}-{b}: mean|err| {np.abs(E).mean():.2f} dB;  by band (Hz: |err| / signed):")
        print("   "+"  ".join(f"{int(mf[i])}:{np.abs(E[i:i+8]).mean():.1f}/{E[i:i+8].mean():+.1f}" for i in range(0,80,8)))
        if sys.argv[2]=='t':
            nb=b-a+1; spb=n/nb/16
            for bi in range(nb):
                print(f"   bar {a+bi} per step |err|: "+" ".join(f"{np.abs(E[:,int((bi*16+s)*spb):int((bi*16+s+1)*spb)]).mean():.1f}" for s in range(16)))
