import sys, numpy as np
N=np.load(sys.argv[1]); b0=int(sys.argv[2]); b1=int(sys.argv[3]); minp=int(sys.argv[4]) if len(sys.argv)>4 else 0
BAR=423232/4/44100; sw=0.18
names=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
def q(t):
    b=int(t//BAR); r=t-b*BAR; e=int(r//0.3); x=r-e*0.3
    # candidates: e*2 at 0, e*2+1 at sw, next at 0.3
    c=[(abs(x-0),0),(abs(x-sw),1),(abs(x-0.3),2)]; d,s=min(c)
    st=b*16+e*2+s
    return st
ev={}
for s,e,p,a in N:
    if p<minp: continue
    qs=q(s); qe=max(q(e),qs+1); b=qs//16+1
    if b0<=b<=b1: ev.setdefault(b,[]).append((qs%16,int(p),qe-qs,a))
for b in range(b0,b1+1):
    L=sorted(ev.get(b,[]))
    print(f"bar {b}: "+"  ".join(f"{s:x}:{names[p%12]}{p//12-1}x{l}({a:.1f})" for s,p,l,a in L))
