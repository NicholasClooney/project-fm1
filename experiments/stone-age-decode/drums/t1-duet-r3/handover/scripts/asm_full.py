# Whole-track drum layer. Mirrors the v3.5 recipe (render2.py) but can cut its per-step pieces from any source:
# the original (to check the recipe against v3.5's own drum file) or the synthesized bars (the stand-in).
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, soundfile as sf, scipy.signal as ss
SR=44100; BAR=105808; NB=28; N=NB*BAR+SR
def step(s): return (s//2)*13226+(s%2)*7938
PRE=220; XF=220
pos=[b*BAR+step(s) for b in range(2) for s in range(16)]+[2*BAR]
fi=np.linspace(0,1,XF)[:,None]
def drums_from(orig,low_mode='A_all',xo=140,b5_beat=-6.0,hf_from_78=True,hf_xo=1000):
    def kit(first_bar):
        src0=(first_bar-1)*BAR; out=[]
        for i in range(32):
            sl=orig[src0+pos[i]-PRE: min(len(orig),src0+pos[i+1]-PRE+XF)].copy()
            if len(sl)<pos[i+1]-pos[i]+XF: sl=np.vstack([sl,np.zeros((pos[i+1]-pos[i]+XF-len(sl),2))])
            sl[:XF]*=fi; sl[-XF:]*=fi[::-1]; out.append(sl)
        return out
    def tile(k,bars):
        out=np.zeros((N,2))
        for bar in bars:
            for i,sl in enumerate(k):
                s=bar*BAR+pos[i]-PRE
                sl2=sl[-s:] if s<0 else sl; s=max(s,0); e=min(N,s+len(sl2)); out[s:e]+=sl2[:e-s]
        return out
    KA,KB,KC=kit(3),kit(23),kit(25)
    sosl=ss.butter(4,xo/(SR/2),output='sos'); sosh=ss.butter(4,xo/(SR/2),btype='high',output='sos')
    KB5=[s.copy() for s in KB]; KB5[13]=KA[13]; KB5[21]=KA[21]
    sosb=ss.butter(2,700/(SR/2),btype='high',output='sos')
    for i in (0,4,8,12,16,20,24,28):
        hi=ss.sosfiltfilt(sosb,KB5[i],axis=0); KB5[i]=KB5[i]+(10**(b5_beat/20)-1)*hi
    A=tile(KA,[0,2]); A2=tile(KA,[4,6,8,10]); B1=tile(KB5,[4,6,8,10]); B13=tile(KB,[12,14,16,18]); sosk=ss.butter(2,7000/(SR/2),btype='high',output='sos'); B13=B13+(10**(-4/20)-1)*ss.sosfiltfilt(sosk,B13,axis=0)
    B=B13+tile(KB,[20,22]); C=tile(KC,[24,26])
    if low_mode=='A_all': mid=ss.sosfiltfilt(sosl,A2,axis=0)+ss.sosfiltfilt(sosh,B1,axis=0)
    else:
        KBx=[s.copy() for s in KB5]
        for i in (0,1,2,16,17,18):
            n_=min(len(KA[i]),len(KBx[i])); KBx[i]=ss.sosfiltfilt(sosl,KA[i][:n_],axis=0)+ss.sosfiltfilt(sosh,KBx[i][:n_],axis=0)
        mid=tile(KBx,[4,6,8,10])
    if hf_from_78:
        KD=kit(7); Dt=tile(KD,[4,6,8,10]); sx=ss.butter(4,hf_xo/(SR/2),output='sos'); sxh=ss.butter(4,hf_xo/(SR/2),btype='high',output='sos')
        mid=ss.sosfiltfilt(sx,mid,axis=0)+ss.sosfiltfilt(sxh,Dt,axis=0)
    return A+mid+B+C
if __name__=='__main__':
    orig,_=sf.read('/home/user/work/sa/audio/sabgm_t1.wav'); d4,_=sf.read('/home/user/work/sa/out/v/drums4.wav')
    print('drums4',d4.shape,'orig',orig.shape)
    for lm in ('A_all','first3'):
        for hf in (True,False):
            raw=drums_from(orig,low_mode=lm,hf_from_78=hf); L=min(len(raw),len(d4)); row=[]
            for b0,b1 in ((1,4),(5,8),(9,12),(13,20),(21,28)):
                a=(b0-1)*BAR; e=min(b1*BAR,L); row.append('%d-%d: %.1f dB'%(b0,b1,10*np.log10(((raw[a:e]-d4[a:e])**2).mean()/((d4[a:e])**2).mean()+1e-12)))
            print('low_mode',lm,'hf_from_78',hf,'| recipe minus drums4, relative:',' | '.join(row))
