import sys, numpy as np, librosa, soundfile as sf
w=sys.argv[1]; lo=int(sys.argv[2]); hi=int(sys.argv[3]); base=int(sys.argv[4])
y,sr=sf.read(w); y=y.mean(1) if y.ndim>1 else y
GM={35:'Kick2',36:'Kick1',37:'SideStick',38:'Snare1',39:'Clap',40:'Snare2',41:'LoFloorTom',42:'ClHat',43:'HiFloorTom',44:'PedHat',45:'LoTom',46:'OpHat',47:'LoMidTom',48:'HiMidTom',50:'HiTom',54:'Tamb',56:'Cowbell',58:'Vibraslap',60:'HiBongo',61:'LoBongo',62:'MuteHiConga',63:'OpHiConga',64:'LoConga',65:'HiTimbale',66:'LoTimbale',67:'HiAgogo',68:'LoAgogo',69:'Cabasa',70:'Maracas',73:'ShGuiro',75:'Claves',76:'HiWoodBlk',77:'LoWoodBlk',78:'MuCuica',79:'OpCuica',80:'MuTri',81:'OpTri',82:'Shaker',83:'JingleBell',84:'BellTree',85:'Castanets',86:'MuSurdo',87:'OpSurdo'}
for n in range(lo,hi+1):
    t=0.5+(n-base)*0.5; a=int(t*sr); x=y[a:a+int(0.45*sr)]
    if len(x)<1000: break
    pre=y[max(0,a-2048):a]
    S=np.abs(np.fft.rfft(x[:8192]*np.hanning(8192))); f=np.fft.rfftfreq(8192,1/sr)
    pk=[i for i in range(2,len(S)-2) if S[i]>S[i-1] and S[i]>=S[i+1] and S[i]>0.15*S.max()]
    pk=sorted(pk,key=lambda i:-S[i])[:5]
    env=np.abs(x); e=np.array([env[i:i+441].max() for i in range(0,len(env)-441,441)])
    pkv=e.max(); d=np.where(e<pkv*0.1)[0]; d=d[d>np.argmax(e)]
    dec=(d[0]*10 if len(d) else 450)
    cen=(f*S**2).sum()/(S**2).sum()
    print(f"{n} {GM.get(n,''):12s} peak={pkv:.2f} dec10%={dec}ms cent={cen:.0f} peaks="+" ".join(f"{f[i]:.0f}" for i in sorted(pk)))
