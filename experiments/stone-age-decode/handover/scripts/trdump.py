import sys, numpy as np, pickle
R=pickle.load(open(sys.argv[1],'rb')); b0=int(sys.argv[2]); b1=int(sys.argv[3]); fmin=float(sys.argv[4]); fmax=float(sys.argv[5]); amin=float(sys.argv[6]) if len(sys.argv)>6 else -60
BAR=423232/4/44100; sw=0.18
names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
def pos(t):
    b=int(t//BAR); r=t-b*BAR; e=int(r//0.3); x=r-e*0.3
    s=e*2+(x/sw if x<sw else 1+(x-sw)/(0.3-sw))
    return b+1, s
def nn(f):
    m=69+12*np.log2(f/440); r=int(round(m)); return f"{names[r%12]}{r//12-1}{(m-r)*100:+.0f}"
for b in range(b0,b1+1):
    L=[]
    for tr in R:
        bb,s=pos(tr['t0']+0.05)  # compensate window pre-ring
        if bb==b and fmin<=tr['f']<=fmax and tr['a']>=amin:
            L.append((tr['f'],s,tr))
    print(f"--- bar {b}")
    for f,s,tr in sorted(L,key=lambda x:(-x[0])):
        dur=(tr['t1']-tr['t0']-0.09)/0.15
        print(f"  {nn(f):8s} {f:7.1f}Hz st {s:5.2f} len {dur:5.1f} amp {tr['a']:5.1f} pan {tr['pan']:+.2f} fstd {tr['fstd']:4.0f}")
