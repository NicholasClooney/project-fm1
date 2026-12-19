"""Cleaner copies of the first hit in sabgm_t1: aligned, averaged, compared with the t0 hit."""
import json
from .common import *
from .xcorr import ncc
from .resample_match import band


def main():
    sr_,tpl=wavfile.read(os.path.join(OUT,"first_hit","hit1_click_above300_avg_of_replays_extracted.wav"))
    tpl=(tpl.astype(float)/32768).mean(1)[int(0.012*SR):int(0.075*SR)]
    x=load("sabgm_t1.wav"); m=x.mean(1); hp=band(m,300,None)
    c=ncc(hp,tpl)
    A=int(0.012*SR); W=int(0.13*SR)
    cands=[2.096,11.695,16.494,50.087,54.883,59.682,64.480]
    idx=[]
    for t in cands:
        s=int(t*SR); j=s-30+int(np.argmax(c[s-30:s+31])); idx.append(j)
    cp=np.stack([x[j-A:j-A+W] for j in idx])         # (n, W, 2)
    mid=cp.mean(2)
    print("t1 copy times",[round(j/SR,3) for j in idx],"ncc",[round(float(c[j]),2) for j in idx])
    print("pairwise ncc full band:\n",np.round(np.corrcoef(mid),2))
    t0=load("sabgm_t0.wav",0.2); t0m=t0.mean(1)[:W]
    print("ncc of each t1 copy with t0 raw first hit (full band):",[round(float(np.corrcoef(mid[i],t0m)[0,1]),2) for i in range(len(idx))])
    avg=cp.mean(0); med=np.median(cp,0)
    out=os.path.join(OUT,"first_hit")
    save(os.path.join(out,"t1_hit_avg_of_replays_extracted.wav"),avg)
    save(os.path.join(out,"t1_hit_first_copy_extracted.wav"),cp[3])
    print("t1 avg L/R rms",avg[:,0].std(),avg[:,1].std(),"t0 L/R",t0[:W,0].std(),t0[:W,1].std())
    # spectrum peaks of the t1 avg low part


if __name__ == "__main__":
    main()
