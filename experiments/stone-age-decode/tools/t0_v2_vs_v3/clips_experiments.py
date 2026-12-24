# two swap experiments for the ear, bars 13-20 only (not versions): v3's parts over v2's drum layer, and v2's parts over v3's drum layer
import sys, subprocess; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
sys.path.insert(0,str(S/'m91w/tools')); import t0_v3 as T, t0_v3_notes as N3
OUT=Path.home()/'Desktop/stone-age-listen/t0-v2-vs-v3'; TMP=S/str(S/'m911')+'/tmp'; TMP.mkdir(exist_ok=True)
P=T.load_settings(); O,ref=T.load_original(str(S/'orig/sabgm_t0.wav')); st3=T.render(N3.all_notes(),P,ref); d3=T.drum_layer(O,P); d2=v2('drums')
def mix(drums,parts):
    m=drums.copy(); send=np.zeros((N+SR,2))
    for st,sd in parts: m+=st; send+=st*sd
    m+=T.reverb(send,rt=1.3,lp=8000,pre=0.018); return np.clip(m[:N],-1,1)
def write(name,x):
    k=int(0.008*SR); r=np.linspace(0,1,k)[:,None]; x=x.copy(); x[:k]*=r; x[-k:]*=r[::-1]
    w=TMP/(name+'.wav'); sf.write(w,x,SR,subtype='PCM_16'); subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(w),'-c:a','aac','-b:a','192k',str(OUT/(name+'.m4a'))],check=True); w.unlink()
a,b=12*BAR,20*BAR+int(0.3*SR)
write('experiment_bars13-20_v3_parts_over_v2_drum_layer',mix(d2,[(st3['mallet'],0.4),(st3['pluck'],0.4)])[a:b])
write('experiment_bars13-20_v2_parts_over_v3_drum_layer',mix(d3,[(st3['deep'],0.0),(v2('mallet'),0.0),(v2('bell'),0.1)])[a:b])
write('experiment_bars13-20_v2_plus_v3_plucked_string',mix(d2,[(v2('mallet'),0.0),(v2('bell'),0.1),(st3['pluck'],0.4)])[a:b])
print(sorted(p.name for p in OUT.iterdir() if p.name.startswith('exp')))
