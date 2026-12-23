# compact piano roll from a notes json: one text row per pitch, 16 swung steps per bar; symbols show level
# usage: roll.py <notes.json> <first bar> <last bar> [min level] [min length s] [lowest midi] [highest midi]
import sys, json, numpy as np
J=json.load(open(sys.argv[1])); BAR=J['bar']; b0=int(sys.argv[2]); b1=int(sys.argv[3]); minl=float(sys.argv[4]) if len(sys.argv)>4 else -24; mind=float(sys.argv[5]) if len(sys.argv)>5 else 0.09
lo=int(sys.argv[6]) if len(sys.argv)>6 else 0; hi=int(sys.argv[7]) if len(sys.argv)>7 else 127
SW=[0,0.30,0.50,0.80]; grid=np.array([b+s for b in range(4) for s in SW]+[4.0])
NN=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B']
N=[n for n in J['notes'] if b0<=n['bar']<=b1 and n['lvl']>=minl and n['d']>=mind and lo<=round(n['midi'])<=hi and (n['nh']>=2 or n['d']>=0.2 or n['lvl']>=minl+8)]
rows={}
for n in N:
    m=int(round(n['midi'])); r=rows.setdefault(m,[' ']*(16*(b1-b0+1)))
    st=int(np.argmin(np.abs(grid-(n['beat']-1)))); 
    if st==16: st=0; bar=n['bar']+1
    else: bar=n['bar']
    if bar>b1: continue
    c=(bar-b0)*16+st; L=max(1,int(round(n['d']*44100/(BAR/16))))
    sym='#' if n['lvl']>=-10 else 'O' if n['lvl']>=-16 else 'o' if n['lvl']>=-21 else '.'
    for k in range(L):
        if c+k<len(r): r[c+k]=sym if k==0 else ('-' if r[c+k]==' ' else r[c+k])
print(f"bars {b0}-{b1}  (# loud, O, o, . quiet; - held)   "+''.join(f"|{b:<15d}" for b in range(b0,b1+1)))
for m in sorted(rows,reverse=True): print(f"{NN[m%12]:2s}{m//12-1} "+''.join(('|' if i%16==0 else '')+c for i,c in enumerate(rows[m])))
