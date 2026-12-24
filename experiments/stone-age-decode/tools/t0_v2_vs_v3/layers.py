import sys, json; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
sys.path.insert(0,str(S/'m91w/tools')); import t0_v3 as T, t0_v3_notes as N3
O=orig(); o=O.mean(1); ref=20*np.log10(np.sqrt((o[:N]**2).mean()))
d2=v2('drums'); P=T.load_settings(); d3=T.drum_layer(O,P)[:N+SR]; st3=T.render(N3.all_notes(),P,10**(ref/20)); 
def rms(x): return 10*np.log10((x**2).mean()+1e-12)
print('v2 drum layer per bar: residual against original bar (b-1)%4+1 (dB re that bar; very negative = the same samples), and against the original bar itself')
for b in range(1,30):
    a=d2[(b-1)*BAR:b*BAR]; src=(b-1)%4; s=O[src*BAR:(src+1)*BAR]; same=O[(b-1)*BAR:b*BAR]
    print(f'  bar {b:2d}: vs bar {src+1}: {rms(a-s)-rms(s):6.1f} dB   vs original bar {b}: {rms(a-same)-rms(same):6.1f} dB   level {rms(a)-rms(same):+5.1f} dB')
# deep drum band: original vs v3 (layer + synth) envelope per 16th, bars 1-4 (drum only): mean abs difference
def bandenv(x,lo,hi):
    y=ss.sosfiltfilt(ss.butter(4,[lo,hi],'bp',fs=SR,output='sos'),x); n=int(BEAT/4); return np.array([10*np.log10((y[i*n:(i+1)*n]**2).mean()+1e-12) for i in range(4*16)])
v3low=(d3+st3['deep'])[:N+SR].mean(1)
for lo,hi in ((36,84),(84,165)):
    a=bandenv(o[:4*BAR+SR],lo,hi); b=bandenv(v3low[:4*BAR+SR],lo,hi); print(f'deep drum, bars 1-4, {lo}-{hi} Hz: mean |level difference| per 16th {np.abs(a-b).mean():.1f} dB, worst {np.abs(a-b).max():.1f} dB (v2: 0, it is the original)')
# loudness per section
m2=v2()[:N]; m3=v3()[:N]
for nm,(a,b) in {'1-4':(1,4),'5-12':(5,12),'13-20':(13,20),'21-24':(21,24),'25-28':(25,28)}.items():
    sl=slice((a-1)*BAR,b*BAR); print(f'bars {nm}: loudness re original  v2 {rms(m2[sl])-rms(O[sl]):+.1f} dB  v3 {rms(m3[sl])-rms(O[sl]):+.1f} dB')
# bars 25-26 mallet notes of v3: level in the original at that pitch against the same position four bars earlier (bars 21-22, no mallet)
hop=int(0.005*SR)
print('bars 25-26, v3 mallet notes: original level at the pitch (dB re track RMS), same position in bars 21-22, v3 part alone')
s3=st3['mallet'].mean(1)
for n in N3.mallet_notes():
    if n['bar']<25: continue
    m=n['midi']; s=pos(n['bar'],n['beat']); L=int(min(n['len'],1.0)*BEAT)
    f=lambda x,s: (db(het(x[s-SR//2:s+L+SR//2],hz(m)*2**(2/1200),9))[SR//2:-SR//2]-ref).max()
    print(f"  bar {n['bar']} beat {n['beat']:.2f} {nn(m):4s} original {f(o,s):6.1f}  four bars earlier {f(o,s-4*BAR):6.1f}  v3 {f(s3,s):6.1f}")
n2=json.load(open(S/'m91w/scratch/work/out/t0/notes_C.json')); print('v2 notes in bars 25-28:',len(n2),'loudest:',sorted([(x['lvl'],x['bar'],round(x['beat'],2),nn(x['midi'])) for x in n2],reverse=True)[:12])
