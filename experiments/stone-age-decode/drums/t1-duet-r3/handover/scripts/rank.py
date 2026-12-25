# where does the synthesized layer differ most from the original? per step, in the drum-only bars (1-4, 21-28)
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, soundfile as sf, json, librosa, collections
from dlib import *
x=load(); m=x.mean(1); n=len(m)
s0,_=sf.read(sys.argv[1] if len(sys.argv)>1 else '/home/user/work/d/measured_bars_r2.wav'); s=np.zeros(n); s[:min(n,len(s0))]=s0[:n].mean(1)
notes=json.load(open('/home/user/work/out/t1_drum_notes_r3.json'))
def lm(y):
    S=np.abs(librosa.stft(y,n_fft=1024,hop_length=128))**2; M=librosa.filters.mel(sr=SR,n_fft=1024,n_mels=64,fmin=40,fmax=11000)@S; return 10*np.log10(M+1e-9)
Lo=lm(m); Ls=lm(s); ref=Lo.max(); fl=ref-55; Lo=np.maximum(Lo,fl); Ls=np.maximum(Ls,fl)
fc=librosa.mel_frequencies(n_mels=64,fmin=40,fmax=11000); reg=[('low<220',fc<220),('220-900',(fc>=220)&(fc<900)),('900-3600',(fc>=900)&(fc<3600)),('>3600',fc>=3600)]
rows=[]; by=collections.defaultdict(list)
for b in [1,2,3,4]+list(range(21,29)):
    for st in range(16):
        a=int(pos(b,st))//128; e=int(pos(b,st+1) if st<15 else pos(b+1,0))//128
        if e>Lo.shape[1]: continue
        d=np.abs(Lo[:,a:e]-Ls[:,a:e]); sg=(Ls[:,a:e]-Lo[:,a:e])
        # also split the step into attack (first 25 ms) and tail
        k=min(9,e-a); rows.append((d.mean(),b,st,[d[r].mean() for _,r in reg],[sg[r].mean() for _,r in reg],d[:,:k].mean(),d[:,k:].mean()))
        v=sorted(set(h['voice'] if not (h['voice'][0] in 'BCD' and h['voice'][1:].isdigit()) else 'new' for h in notes['hits'] if h['bar']==b and h['step']==st)); by[(b,st)]=v
rows.sort(reverse=True)
print('mean distance all steps %.2f dB; attack (first 25 ms) %.2f; rest %.2f'%(np.mean([r[0] for r in rows]),np.mean([r[5] for r in rows]),np.mean([r[6] for r in rows])))
print('by region:',{nm:round(float(np.mean([r[3][i] for r in rows])),2) for i,(nm,_) in enumerate(reg)},'signed (synth minus original):',{nm:round(float(np.mean([r[4][i] for r in rows])),2) for i,(nm,_) in enumerate(reg)})
for sec,bs in (('bars 1-4',(1,2,3,4)),('bars 21-28',tuple(range(21,29)))): print(sec,'%.2f'%np.mean([r[0] for r in rows if r[1] in bs]))
print('worst 22 steps: dist | bar step | per region | signed per region | attack / rest | sounds on that step')
for r in rows[:22]: print(' %.2f | b%d s%d | %s | %s | %.1f / %.1f | %s'%(r[0],r[1],r[2],np.round(r[3],1),np.round(r[4],1),r[5],r[6],','.join(by[(r[1],r[2])])))
# per sound: mean distance of the steps it plays on
ag=collections.defaultdict(list)
for r in rows:
    for v in by[(r[1],r[2])]: ag[v].append(r[0])
print('mean step distance by sound:',{k:(round(float(np.mean(v)),2),len(v)) for k,v in sorted(ag.items(),key=lambda z:-np.mean(z[1]))})
st_=collections.defaultdict(list)
for r in rows: st_[(('A' if r[1]<5 else 'B'),r[1]%2,r[2])].append(r[0])
print('by pattern/odd-even bar/step (mean):'); 
for pat in 'AB':
    for odd in (1,0): print(' ',pat,'odd' if odd else 'even',' '.join('%4.1f'%np.mean(st_[(pat,odd,s_)]) for s_ in range(16)))
