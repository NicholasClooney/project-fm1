import sys, numpy as np, soundfile as sf, scipy.signal as ss
y,sr=sf.read('/home/user/sa/audio/sabgm_t1.wav'); BAR=105808
def analyze(ch,bar,t0,t1,f0,nh=8,bwfrac=0.25,verbose=True):
    x={'m':y.mean(1),'l':y[:,0],'r':y[:,1],'s':(y[:,0]-y[:,1])/2}[ch]
    a=(bar-1)*BAR+int((t0-0.15)*sr); b=(bar-1)*BAR+int((t1+0.25)*sr); seg=x[a:b]; t=np.arange(len(seg))/sr
    # refine f0 on sustain
    mid=seg[int(0.15*sr)+int((t1-t0)*0.3*sr):int(0.15*sr)+int((t1-t0)*0.9*sr)]
    S=np.abs(np.fft.rfft(mid*np.hanning(len(mid)),1<<18)); f=np.fft.rfftfreq(1<<18,1/sr); k=(f>f0*0.97)&(f<f0*1.03); f0=f[k][np.argmax(S[k])]
    envs=[]; inst=None
    for h in range(1,nh+1):
        z=seg*np.exp(-2j*np.pi*h*f0*t); sos=ss.butter(3,min(f0*bwfrac,60)/(sr/2),output='sos'); zz=ss.sosfiltfilt(sos,z)
        envs.append(np.abs(zz)*2)
        if h==1: ph=np.unwrap(np.angle(zz)); inst=f0+np.gradient(ph)*sr/(2*np.pi)
    envs=np.array(envs); st=441
    E=envs[:,::st]; F=inst[::st]; tt=t[::st]-0.15
    i0=np.searchsorted(tt,0.0); i1=np.searchsorted(tt,t1-t0)
    sus=E[:,i0+int((i1-i0)*0.3):i0+int((i1-i0)*0.9)].mean(1)
    if verbose:
        print(f"f0={f0:.2f}Hz  sustain harmonic levels dB rel h1: "+" ".join(f"{20*np.log10(v/sus[0]+1e-9):.0f}" for v in sus)+f"  (h1 abs {20*np.log10(sus[0]):.1f} dB)")
        e1=E[0]; pk=e1[i0:i1].max()
        print("  h1 env (dB rel peak, 10ms steps from -50ms): "+" ".join(f"{20*np.log10(v/pk+1e-4):.0f}" for v in e1[i0-5:i0+25]))
        print("  h1 env at release (from note end -50ms): "+" ".join(f"{20*np.log10(v/pk+1e-4):.0f}" for v in e1[i1-5:i1+25]))
        fs=F[i0+8:i1-3]; c=1200*np.log2(np.maximum(fs,1)/f0)
        print("  f0 cents (10ms steps, first 60): "+" ".join(f"{v:.0f}" for v in 1200*np.log2(np.maximum(F[i0-3:i0+57],1)/f0)))
        if len(c)>40:
            c2=c-np.mean(c); sp=np.abs(np.fft.rfft(c2*np.hanning(len(c2)),2048)); fr=np.fft.rfftfreq(2048,0.01); k=(fr>2)&(fr<15)
            print(f"  vibrato: rate {fr[k][np.argmax(sp[k])]:.1f} Hz, depth ±{np.percentile(np.abs(c2),90):.0f} cents; ", end='')
            am=20*np.log10(e1[i0+8:i1-3]/pk); am-=am.mean(); sp=np.abs(np.fft.rfft(am*np.hanning(len(am)),2048))
            print(f"tremolo rate {fr[k][np.argmax(sp[k])]:.1f} Hz, depth ±{np.percentile(np.abs(am),90):.1f} dB")
    return f0,sus,E,F,tt
if __name__=='__main__':
    T=[('ocarina B5 bar9',('m',9,0.0,0.19,987.8)),('ocarina D5 held bar9-10',('m',9,1.8,3.3,587.3)),('ocarina A5 bar9',('m',9,0.6,0.79,880)),
       ('panflute A5 bar13',('m',13,0.25,2.3,880)),('panflute D5 bar16',('m',16,0.05,2.3,587.3)),('panflute C#6 bar14',('m',14,2.12,2.39,1108.7)),
       ('bass E2 bar5',('m',5,0.0,0.45,82.4)),('bass E2 bar7',('m',7,0.0,0.45,82.4)),('bass D2 bar5',('m',5,0.45,0.6,73.4)),
       ('strings G2 bar6',('m',6,0.9,1.5,98.0)),('strings G2 bar6 late',('m',6,1.8,2.39,98.0)),('drone D3 bar13 (side)',('s',13,0.3,2.3,146.8)),('pad A3 bar13 (side)',('s',13,0.3,2.3,220.0))]
    for nm,args in T:
        print('==',nm); analyze(*args, nh=8)
