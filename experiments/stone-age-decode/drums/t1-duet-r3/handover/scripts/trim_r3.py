# The bars 9-20 trims for a drum layer, worked out the way the handover's drummask.py does it:
# per step and band, the level the drums should have (original minus the synthesized pitched parts) against the level they have,
# median over the bars that repeat the pattern, only where the drums are the main thing in that band and step.
import sys, json, copy, numpy as np, soundfile as sf, librosa
sys.path.insert(0,'/home/user/work/sa/scripts'); import sl
from sl import SR,BAR,NB
mid,drums_in,fitj,out_npy=sys.argv[1:5]
notes=sl.read_notes(mid); J=json.load(open(fitj)); P=copy.deepcopy(sl.DEF); P.update(J['P'])
o,_=sf.read('/home/user/work/sa/audio/sabgm_t1.wav'); o=o.mean(1); N=NB*BAR+SR
d,_=sf.read(drums_in); D=np.zeros((N,2)); D[:min(N,len(d))]=d[:N]
st=sl.mix_notes(notes,P,J['gains'],N=N); ton=(st[0]+st[1]+st[2]+st[3]+sl.reverb(st[1]*0.12+st[2]*0.12+st[3]*0.10)).mean(1)
n=2048; hop=256; S=lambda x: librosa.stft(x,n_fft=n,hop_length=hop,center=True)
So=np.abs(S(o))**2; St=np.abs(S(ton[:len(o)]))**2; Sd=np.abs(S(D.mean(1)[:len(o)]))**2
f=librosa.fft_frequencies(sr=SR,n_fft=n); edges=[0,90,180,350,700,1400,2800,4000,5600,8000,22051]
tab=np.zeros((12,16,len(edges)-1))
for grp in [[9,11],[10,12],[13,15,17,19],[14,16,18,20]]:
    for stp in range(16):
        for bi,(lo,hi) in enumerate(zip(edges[:-1],edges[1:])):
            k=(f>=lo)&(f<hi); r=[]
            for b in grp:
                a=int(round(((b-1)*BAR+stp*BAR/16)/hop)); e=int(round(((b-1)*BAR+(stp+1)*BAR/16)/hop))
                po,pt,pd=So[k,a:e].sum(),St[k,a:e].sum(),Sd[k,a:e].sum()
                if pd>2*pt and pd>0: r.append(10*np.log10(max(po-pt,0.1*po)/pd))
            g=float(np.clip(np.median(r),-8,6)) if len(r)>=max(2,len(grp)-1) else 0.0
            for b in grp: tab[b-9,stp,bi]=g
np.save(out_npy,tab)
print('mean trim dB per band, bars 9-12:',np.round(tab[:4].mean((0,1)),1),'| bars 13-20:',np.round(tab[4:].mean((0,1)),1),'| largest',round(float(np.abs(tab).max()),1))
