# mallet voice: partials, attack, decay, pulse and vibrato of single notes in the original, against v2's and v3's part alone
import sys, json; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
o=orig().mean(1); ref=20*np.log10(np.sqrt((o[:N]**2).mean()))
X={'orig':o,'v2':(v2('mallet')+v2('bell')).mean(1),'v3':v3('mallet').mean(1)}
NOTES=[(13,1.0,84,2.0),(17,1.0,84,2.0),(14,1.0,72,2.0),(19,1.0,72,2.0),(13,3.0,82,0.5),(17,3.0,82,0.5),(15,1.0,76,2.0),(15,3.0,77,0.5),(19,3.5,74,0.5),(17,4.0,77,0.5),(13,3.5,79,0.5),(19,4.0,77,0.5)]
RAT=[2,3,4,5,6,7,8,10]
def env(x,s,f,bw,pre=0.1,dur=1.4):
    a=s-int((pre+0.3)*SR); b=s+int((dur+0.3)*SR); seg=x[max(a,0):b]; seg=np.r_[np.zeros(max(0,-a)),seg]; z=het(seg,f,bw); k=int(0.3*SR); return z[k:-k], (np.arange(len(z)-2*k)/SR-pre)
out=[]
for bar,beat,m,ln in NOTES:
    s=pos(bar,beat); f0=None; print(f'\n=== bar {bar} beat {beat} {nn(m)} ({s/SR:.2f} s), free for {ln} beats')
    for name,x in X.items():
        z,t=env(x,s,hz(m)*2**(4/1200),40); e=db(z)-ref; ipk=np.argmax(e[(t>-0.03)&(t<0.12)])+np.searchsorted(t,-0.03); pk=e[ipk]
        # attack: time from 10% to 90% of peak amplitude
        amp=np.abs(z); a10=np.where(amp[:ipk]<0.1*amp[ipk])[0]; a90=np.where(amp[:ipk+1]>=0.9*amp[ipk])[0]; att=(t[a90[0]]-t[a10[-1]])*1000 if len(a10) and len(a90) else np.nan
        # exact frequency 60-300 ms after the peak, and its wobble (vibrato)
        w=(t>t[ipk]+0.05)&(t<t[ipk]+min(0.5,ln*BEAT/SR-0.08)); ph=np.unwrap(np.angle(z[w])); sl=np.polyfit(t[w],ph,1); fq=hz(m)*2**(4/1200)+sl[0]/(2*np.pi)
        inst=np.gradient(ph,t[w])/(2*np.pi); k=int(0.02*SR); inst=np.convolve(inst-sl[0]/(2*np.pi),np.ones(k)/k,'same')[k:-k]; vib=1200*np.log2((fq+np.std(inst))/fq) if len(inst)>10 else np.nan
        # decay and pulse from a narrower envelope over the free length
        z2,t2=env(x,s,fq,12); e2=db(z2)-ref; L=ln*BEAT/SR; w2=(t2>t[ipk]+0.03)&(t2<L-0.03); p=np.polyfit(t2[w2],e2[w2],1); res=e2[w2]-np.polyval(p,t2[w2])
        rate=depth=np.nan
        if L>0.8:
            r=res-res.mean(); n=1<<17; sp=np.abs(np.fft.rfft(r*np.hanning(len(r)),n)); fr=np.fft.rfftfreq(n,1/SR); sel=(fr>1.5)&(fr<16); rate=fr[sel][np.argmax(sp[sel])]; depth=np.percentile(res,97)-np.percentile(res,3)
        # partials: peak in the first 100 ms and level 250-350 ms, re the fundamental's peak
        parts=[]
        for r_ in RAT:
            if r_*fq>10500: continue
            zp,tp=env(x,s,r_*fq,25); ep=db(zp)-ref; a=ep[(tp>0)&(tp<0.1)].max(); b=ep[(tp>0.25)&(tp<0.35)].mean()
            sd=s-(bar-1)*BAR+((bar-1)%4)*BAR; zd,td=env(o,sd,r_*fq,25); d=(db(zd)-ref)[(td>0)&(td<0.1)].max()
            parts.append((r_,round(a-pk,1),round(b-pk,1),round(d-pk,1)))
        print(f' {name:5s} f0 {fq:7.1f} Hz ({1200*np.log2(fq/hz(m)):+4.0f} c)  peak {pk:5.1f} dB  attack {att:4.0f} ms  fade {-p[0]:5.1f} dB/s  pulse {rate:4.1f} Hz depth {depth:4.1f} dB  pitch wobble {vib:3.0f} c rms')
        print('       partials x(strike,300ms'+(',drum bar' if name=='orig' else '')+'): '+' '.join(f'{r_}:{a:.0f},{b:.0f}'+(f',{d:.0f}' if name=='orig' else '') for r_,a,b,d in parts))
        out.append(dict(bar=bar,beat=beat,note=nn(m),src=name,f0=round(fq,1),cents=round(1200*np.log2(fq/hz(m)),1),peak=round(pk,1),attack_ms=round(float(att),1),fade=round(-p[0],1),pulse_hz=round(float(rate),2),pulse_db=round(float(depth),1),parts=parts))
json.dump(out,open(str(S/'m911')+'/voice.json','w'),indent=1)
