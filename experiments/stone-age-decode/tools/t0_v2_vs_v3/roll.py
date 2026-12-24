# text piano roll: narrow-band level per semitone per 32nd, original bars; blank where not >=8 dB over the drum-only bar
import sys; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
src=sys.argv[1] if len(sys.argv)>1 else 'orig'
x={'orig':orig,'v2':v2,'v3':v3}[src]().mean(1); o=orig().mean(1)
ref=20*np.log10(np.sqrt((o[:N]**2).mean())); hop=int(0.005*SR); lo,hi=int(sys.argv[3]) if len(sys.argv)>3 else 68,int(sys.argv[4]) if len(sys.argv)>4 else 90
E={m:db(het(x,hz(m)*2**(4/1200),bw=9))[::hop]-ref for m in range(lo,hi)}
bars=[int(b) for b in sys.argv[2].split(',')] if len(sys.argv)>2 else range(13,21)
for bar in bars:
    print(f'=== {src} bar {bar}   (level dB below track RMS, per 32nd; . = under 8 dB above drum-only bar {(bar-1)%4+1})')
    print('      '+''.join(f'{1+k/8:<6.2f}' if k%2==0 else '' for k in range(32)))
    for m in range(hi-1,lo-1,-1):
        row=''
        for k in range(32):
            a=int((pos(bar,1+k/8))/hop); b=int((pos(bar,1+(k+1)/8))/hop); a0=int(pos((bar-1)%4+1,1+k/8)/hop); b0=int(pos((bar-1)%4+1,1+(k+1)/8)/hop)
            v=E[m][a:b].max(); d=E[m][a0:b0].max()
            row+=(f'{int(round(-v)):2d} ' if v<0 else f'+{int(round(v)):1d} ') if (v-d>=8 and v>-30) else ' . '
        print(f'{nn(m):4s}  {row}')
