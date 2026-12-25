# Whole-track synthesized drum layer: the v3.5 recipe applied to the synthesized bars, then the same per-step, per-band
# trims that v3.5 applied under the pitched parts in bars 9-20 (read off v3.5's own drum file against the untrimmed recipe).
import sys; sys.path.insert(0,'/home/user/work/scripts')
import numpy as np, soundfile as sf, pickle, librosa, scipy.ndimage as ndi
from asm_full import drums_from, BAR, NB, N, SR
orig,_=sf.read('/home/user/work/sa/audio/sabgm_t1.wav'); d4,_=sf.read('/home/user/work/sa/out/v/drums4.wav'); L=len(orig)
raw_o=drums_from(orig)[:L]
n=2048; hop=256
S=lambda x: librosa.stft(x,n_fft=n,hop_length=hop,center=True)
f=librosa.fft_frequencies(sr=SR,n_fft=n); edges=[0,90,180,350,700,1400,2800,4000,5600,8000,22051]
Sr=np.abs(S(raw_o.mean(1)))**2; S4=np.abs(S(d4.mean(1)))**2; G=np.ones_like(Sr); tab=np.zeros((12,16,len(edges)-1))
for b in range(9,21):
    for stp in range(16):
        a=int(round(((b-1)*BAR+stp*BAR/16)/hop)); e=int(round(((b-1)*BAR+(stp+1)*BAR/16)/hop))
        for bi,(lo,hi) in enumerate(zip(edges[:-1],edges[1:])):
            k=(f>=lo)&(f<hi); pr=Sr[k,a:e].sum(); p4=S4[k,a:e].sum(); g=float(np.clip(10*np.log10((p4+1e-12)/(pr+1e-12)),-10,8)) if pr>1e-9 else 0.0
            tab[b-9,stp,bi]=g; G[np.ix_(k,range(a,e))]=10**(g/20)
G=ndi.uniform_filter1d(G,5,axis=1)
ap=lambda D: np.stack([librosa.istft(S(D[:,c])*G,hop_length=hop,n_fft=n,length=L) for c in (0,1)],1)
chk=ap(raw_o); a=8*BAR; e=20*BAR
print('trim table check: trimmed recipe minus v3.5 drum file, bars 9-20: %.1f dB relative (untrimmed: %.1f)'%(10*np.log10(((chk[a:e]-d4[a:e])**2).mean()/(d4[a:e]**2).mean()),10*np.log10(((raw_o[a:e]-d4[a:e])**2).mean()/(d4[a:e]**2).mean())))
print('mean trim per band dB, bars 9-12:',np.round(tab[:4].mean((0,1)),1),'bars 13-20:',np.round(tab[4:].mean((0,1)),1))
# the stand-in source: synthesized bars only
src=np.zeros((L+SR,2))
A=pickle.load(open('/home/user/work/d/A_stereo.pkl','rb'))['Y']; Bs,_=sf.read('/home/user/work/d/B_syn_st.wav'); Ds,_=sf.read('/home/user/work/d/D_syn_st.wav')
src[:4*BAR+2000]+=A[:4*BAR+2000]; 
for X in (Bs,Ds): src[:len(X)]+=X[:len(src)]
raw_s=drums_from(src)[:L]; out=ap(raw_s)
pk=np.abs(out).max(); print('peak',round(float(pk),3))
sf.write('/home/user/work/sa/out/v/drums_syn_full.wav',out,SR,subtype='PCM_16'); sf.write('/home/user/work/d/drums_syn_full.wav',out,SR,subtype='FLOAT')
np.save('/home/user/work/d/trim_table_bars9-20.npy',tab)
from dlib import BANDS, band_db, bp
import synth
print('bands',[f'{lo}-{hi}' for lo,hi in BANDS])
for b0,b1 in ((1,4),(5,8),(9,12),(13,20),(21,28)):
    k=np.zeros(L); k[(b0-1)*BAR:b1*BAR]=1
    print(' bars %d-%d synth layer minus v3.5 slice layer, dB:'%(b0,b1),np.round(band_db(out.mean(1),k)-band_db(d4.mean(1),k),1),'| mel distance %.2f dB'%synth.distance(d4.mean(1)[(b0-1)*BAR:b1*BAR],out.mean(1)[(b0-1)*BAR:b1*BAR]))
