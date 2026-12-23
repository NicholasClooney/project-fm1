# Per-step, per-band loudness trim of the sampled drum layer under the tonal sections (bars 9-20),
# taken as the median over the bars that repeat the same pattern, so it cannot chase single notes.
import sys, json, copy, numpy as np, soundfile as sf, librosa, scipy.ndimage as ndi
sys.path.insert(0,'/home/user/sa/scripts'); import sl
from sl import SR,BAR,NB
mid,drums_in,fitj,drums_out=sys.argv[1:5]
notes=sl.read_notes(mid); J=json.load(open(fitj)); P=copy.deepcopy(sl.DEF); P.update(J['P'])
o,_=sf.read('/home/user/sa/audio/sabgm_t1.wav'); o=o.mean(1); N=NB*BAR+SR
d,_=sf.read(drums_in); D=np.zeros((N,2)); D[:min(N,len(d))]=d[:N]
st=sl.mix_notes(notes,P,J['gains'],N=N); ton=(st[0]+st[1]+st[2]+st[3]+sl.reverb(st[1]*0.12+st[2]*0.12+st[3]*0.10)).mean(1)
n=2048; hop=256
S=lambda x: librosa.stft(x,n_fft=n,hop_length=hop,center=True)
So=np.abs(S(o))**2; St=np.abs(S(ton[:len(o)]))**2; Dm=D.mean(1)[:len(o)]; Sd=np.abs(S(Dm))**2
f=librosa.fft_frequencies(sr=SR,n_fft=n); edges=[0,90,180,350,700,1400,2800,4000,5600,8000,22051]
G=np.ones_like(Sd)
groups=[[9,11],[10,12],[13,15,17,19],[14,16,18,20]]
rep=[]
for grp in groups:
    for stp in range(16):
        for bi,(lo,hi) in enumerate(zip(edges[:-1],edges[1:])):
            k=(f>=lo)&(f<hi); r=[]
            for b in grp:
                a=int(round(((b-1)*BAR+stp*BAR/16)/hop)); e=int(round(((b-1)*BAR+(stp+1)*BAR/16)/hop))
                po,pt,pd=So[k,a:e].sum(),St[k,a:e].sum(),Sd[k,a:e].sum()
                # only trust the trim where the drum layer is the main thing in this band and step
                if pd>2*pt and pd>0: r.append(10*np.log10(max(po-pt,0.1*po)/pd))
            g=float(np.clip(np.median(r),-8,6)) if len(r)>=max(2,len(grp)-1) else 0.0
            for b in grp:
                a=int(round(((b-1)*BAR+stp*BAR/16)/hop)); e=int(round(((b-1)*BAR+(stp+1)*BAR/16)/hop)); G[np.ix_(k,range(a,e))]=10**(g/20)
            rep.append(g)
G=ndi.uniform_filter1d(G,5,axis=1)
rep=np.array(rep).reshape(len(groups),16,len(edges)-1)
for gi,grp in enumerate(groups): print('bars',grp,'mean trim dB per band',np.round(rep[gi].mean(0),1))
out=np.stack([librosa.istft(S(D[:len(o),c])*G,hop_length=hop,n_fft=n,length=len(o)) for c in (0,1)],1)
sf.write(drums_out,out,SR,subtype='PCM_16')
