# listening files for t0 v2 vs v3: bars 13-20 (full and mallet alone) and one clip per wrong mallet note (original, v2, v3)
import sys, subprocess; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
from lib import *
OUT=Path.home()/'Desktop/stone-age-listen/t0-v2-vs-v3'; OUT.mkdir(parents=True,exist_ok=True); TMP=S/str(S/'m911')+'/tmp'; TMP.mkdir(exist_ok=True)
o=orig(); m2=v2(); m3=v3(); s2=v2('mallet')+v2('bell'); s3=v3('mallet')
def fade(x,ms=8):
    x=x.copy(); k=int(ms/1000*SR); r=np.linspace(0,1,k)[:,None]; x[:k]*=r; x[-k:]*=r[::-1]; return x
def write(name,x):
    w=TMP/(name+'.wav'); sf.write(w,np.clip(x,-1,1),SR,subtype='PCM_16')
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(w),'-c:a','aac','-b:a','192k',str(OUT/(name+'.m4a'))],check=True); w.unlink()
a,b=12*BAR,20*BAR+int(0.3*SR)
write('bars13-20_1_original',fade(o[a:b])); write('bars13-20_2_v2',fade(m2[a:b])); write('bars13-20_3_v3',fade(m3[a:b]))
bp=ss.sosfiltfilt(ss.butter(6,[430,1150],'bp',fs=SR,output='sos'),o[a:b],axis=0)
write('bars13-20_mallet_1_original_430-1150Hz_only',fade(bp)); write('bars13-20_mallet_2_v2_alone',fade(s2[a:b])); write('bars13-20_mallet_3_v3_alone',fade(s3[a:b]))
gap=np.zeros((int(0.35*SR),2))
CL=[('01_bar13_beat4_F5_slides_up_from_E5',13,4.0),('02_bar14_beat1_C5_v2_adds_B4',14,1.0),('03_bar15_beat3_F5_v2_adds_E5',15,3.0),('04_bar15_beat3.5_D5_v2_plays_Csharp5',15,3.5),
    ('05_bar16_beat1_C5_slides_up_from_A4',16,1.0),('06_bar17_beat4_F5_v2_adds_Fsharp5',17,4.0),('07_bar18_beat1_E5_struck_on_D5_slides_up',18,1.0),
    ('08_bar19_beat3.5_D5_v2_adds_Csharp5',19,3.5),('09_bar20_beat1_C5_slides_up_from_A4-Bb4',20,1.0)]
for name,bar,beat in CL:
    s=pos(bar,beat); c0=s-int(0.45*SR); c1=s+int(0.95*SR)
    write('note_'+name,np.vstack([fade(o[c0:c1]),gap,fade(m2[c0:c1]),gap,fade(m3[c0:c1])]))
    c0=s-int(0.05*SR); c1=s+int(0.60*SR)
    write('note_'+name+'_mallet_band_only',np.vstack([fade(ss.sosfiltfilt(ss.butter(6,[430,1150],'bp',fs=SR,output='sos'),o[c0-SR:c1+SR],axis=0)[SR:-SR]),gap,fade(s2[c0:c1]),gap,fade(s3[c0:c1])]))
print(sorted(p.name for p in OUT.iterdir()))
