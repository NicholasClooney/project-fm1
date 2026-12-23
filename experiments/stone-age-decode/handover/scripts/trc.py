import sys, numpy as np, pickle
R=pickle.load(open(sys.argv[1],'rb')); b0=int(sys.argv[2]); b1=int(sys.argv[3]); fmin=float(sys.argv[4]); fmax=float(sys.argv[5]); amin=float(sys.argv[6]); plo=float(sys.argv[7]); phi=float(sys.argv[8]); minlen=float(sys.argv[9]); maxfstd=float(sys.argv[10]) if len(sys.argv)>10 else 1e9
BAR=423232/4/44100; sw=0.18
names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
def pos(t):
    b=int(t//BAR); r=t-b*BAR; e=int(r//0.3); x=r-e*0.3
    s=e*2+(x/sw if x<sw else 1+(x-sw)/(0.3-sw))
    return b+1, s
def nn(f):
    m=69+12*np.log2(f/440); r=int(round(m)); c=(m-r)*100
    return f"{names[r%12]}{r//12-1}"+("" if abs(c)<12 else f"{c:+.0f}")
for b in range(b0,b1+1):
    L=[]
    for tr in R:
        bb,s=pos(tr['t0']+0.05)
        dur=(tr['t1']-tr['t0']-0.09)/0.15
        if bb==b and fmin<=tr['f']<=fmax and tr['a']>=amin and plo<=tr['pan']<=phi and dur>=minlen and tr['fstd']<=maxfstd:
            L.append((s,tr['f'],dur,tr))
    print(f"bar {b}: "+"  ".join(f"{s:.1f}+{d:.1f}:{nn(f)}({tr['a']:.0f})" for s,f,d,tr in sorted(L,key=lambda x:(round(x[0]),x[1]))))
