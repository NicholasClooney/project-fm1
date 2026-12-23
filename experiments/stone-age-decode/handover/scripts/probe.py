import sys, numpy as np, soundfile as sf
o,sr=sf.read(sys.argv[1]); r,_=sf.read(sys.argv[2]); om=o.mean(1); rm=r.mean(1)
BAR=423232/4/44100
P=[('lowdrum 95',1,1.10,1.34,85,112),('lowdrum s0',1,0.02,0.2,85,112),('glide ring',1,0.66,0.76,180,215),('loconga',1,0.2,0.42,200,275),('hiconga',1,0.9,1.02,280,400),('hat s2',1,0.30,0.37,3000,10000),('hat s6',1,0.90,0.97,5000,10000),('slap s9',1,1.38,1.48,500,1100),('timb s14',1,2.1,2.2,260,320),('mute s15',1,2.28,2.36,700,950),
   ('bass E2 h2',5,0.2,0.45,155,172),('bass E2 h3',5,0.2,0.45,236,256),('bass E2 f',5,0.2,0.45,76,88),('str G3',6,1.0,1.3,190,202),('str G4',6,1.0,1.3,384,400),('str B4',6,1.0,1.3,480,500),('str G4 late',6,1.9,2.3,384,400),
   ('mel B5',9,0.03,0.18,970,1005),('mel D5',9,1.9,2.3,575,600),('c4 perc',21,0.95,1.12,255,269),('c4 perc 455',21,0.95,1.12,445,465),('thump',21,0.0,0.15,50,70),
   ('lead A5',13,0.8,1.6,865,895),('lead A5 h3',13,0.8,1.6,2600,2680),('pad D3',13,0.8,1.6,143,151),('pad A3',13,0.8,1.6,215,225),('pad A4',13,0.8,1.6,432,448),('pad B3',14,0.8,1.6,242,252),('lead D6',14,1.25,1.45,1160,1190),('lead D5',16,0.3,1.2,578,596)]
def lev(x,b,t0,t1,lo,hi):
    s=x[int(((b-1)*BAR+t0)*sr):int(((b-1)*BAR+t1)*sr)]; n=len(s); S=np.abs(np.fft.rfft(s*np.hanning(n)))/n*4; f=np.fft.rfftfreq(n,1/sr); k=(f>=lo)&(f<=hi)
    return 20*np.log10(np.sqrt((S[k]**2).sum())+1e-9)
anchor=None; rows=[]
for name,b,t0,t1,lo,hi in P:
    a=lev(om,b,t0,t1,lo,hi); c=lev(rm,b,t0,t1,lo,hi); rows.append((name,a,c))
off=float(sys.argv[3]) if len(sys.argv)>3 else rows[0][2]-rows[0][1]
print(f"(render offset removed: {off:+.1f} dB)  name: orig dB / render-orig diff")
print("  ".join(f"{n}: {a:.0f}/{c-a-off:+.0f}" for n,a,c in rows))
