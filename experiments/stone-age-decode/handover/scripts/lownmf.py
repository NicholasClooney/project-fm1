# Which low notes sound when? Fixed-template NMF on 40-420 Hz with the drum layer as a fixed background.
# usage: lownmf.py <wav> <drums.wav> b0 b1   -> prints a roll of activations per 16th step (G1..E3)
import sys, numpy as np, soundfile as sf, librosa
BAR=105808; SR=44100; n=8192; hop=512
def spec(path,b0,b1):
    x,_=sf.read(path); x=x.mean(1); a=(b0-1)*BAR; b=b1*BAR
    return np.abs(librosa.stft(x[a:b],n_fft=n,hop_length=hop,center=True))
f=librosa.fft_frequencies(sr=SR,n_fft=n); k=(f>=40)&(f<=420); fk=f[k]
def run(path,dr,b0,b1,iters=150):
    V=spec(path,b0,b1)[k]**2; D=spec(dr,b0,b1)[k]**2
    pitches=list(range(31,53)); W=np.zeros((len(fk),len(pitches)))
    for j,p in enumerate(pitches):
        f0=440*2**((p-69)/12)
        for h,a in ((1,1.0),(2,0.5),(3,0.32),(4,0.07),(5,0.08)):
            if h*f0<430: W[:,j]+=a**2*np.exp(-0.5*((fk-h*f0)/4.0)**2)
    H=np.ones((len(pitches),V.shape[1]))*V.mean()/W.sum(0).mean(); g=np.ones((1,V.shape[1]))
    for _ in range(iters):
        M=g*D+W@H+1e-12
        H*= (W.T@(V/M))/(W.sum(0)[:,None]+1e-12+0.3)      # KL update with a little sparsity
        M=g*D+W@H+1e-12
        g*= ((D*(V/M)).sum(0,keepdims=True))/(D.sum(0,keepdims=True)+1e-12); g=np.clip(g,0.5,2.0)
    return pitches,H*W.sum(0)[:,None]
if __name__=='__main__':
    path,dr,b0,b1=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])
    pitches,A=run(path,dr,b0,b1); T=A.shape[1]; nb=b1-b0+1
    names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']; chars=" .:-=+*#%@"
    ref=float(sys.argv[5]) if len(sys.argv)>5 else np.percentile(A,99.5); print('ref',ref)
    print("     "+"".join(("|"+str(b)).ljust(16) for b in range(b0,b1+1)))
    for j in range(len(pitches)-1,-1,-1):
        row=""
        for c in range(nb*16):
            v=np.median(A[j,int(c*T/(nb*16)):max(int((c+1)*T/(nb*16)),int(c*T/(nb*16))+1)]); d=10*np.log10(v/ref+1e-9)
            row+=chars[int(np.clip((d+27)/27*9,0,9))]
        print(f"{names[pitches[j]%12]:2s}{pitches[j]//12-1}  "+row)
