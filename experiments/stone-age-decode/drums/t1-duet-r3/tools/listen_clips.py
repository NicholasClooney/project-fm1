# M100: listening clips, original and v3.5 + Duet r3 drums, per section. Output holds game audio: scratch only.
import sys, subprocess, numpy as np, soundfile as sf
SR=44100; BAR=105808; orig_p,mix_p,out=sys.argv[1:4]
orig=sf.read(orig_p)[0]; mix=sf.read(mix_p)[0]; L=min(len(orig),len(mix))
g=np.sqrt((orig[:L]**2).mean()/(mix[:L]**2).mean()); g=min(g,0.99/np.abs(mix).max()); print('gain on ours %.3f dB'%(20*np.log10(g)))
fade=lambda s,k=600: s*np.minimum(1,np.minimum(np.arange(len(s))/k,(len(s)-1-np.arange(len(s)))/k))[:,None]
for a,b in ((1,4),(5,12),(13,20),(21,28)):
    s=max(0,(a-1)*BAR-300); e=min(L,b*BAR+int(0.2*SR))
    for name,x in (('original',orig),('v3.5_duet_drums_r3',mix*g)):
        w=f'{out}/tmp.wav'; sf.write(w,np.clip(fade(x[s:e].copy()),-1,1),SR,subtype='PCM_16')
        p=f'{out}/t1_bars_{a:02d}-{b:02d}_{name}.m4a'; subprocess.run(['ffmpeg','-y','-loglevel','error','-i',w,'-c:a','aac','-b:a','256k',p],check=True); print(p)
