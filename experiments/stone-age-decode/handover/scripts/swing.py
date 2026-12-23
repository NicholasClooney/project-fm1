import numpy as np, soundfile as sf, scipy.signal as ss
y, sr = sf.read('/home/user/sa/audio/sabgm_t1.wav'); m=y.mean(1)
# broadband envelope derivative
env = np.abs(ss.hilbert(m)); 
b,a = ss.butter(2, 200/(sr/2)); env = ss.filtfilt(b,a,env)
d = np.diff(np.log(env+1e-4)); 
# for each 8th-note cell in first 9.6s find the onset times (max derivative) within windows
res=[]
for k in range(0, 222):
    t8 = k*0.3
    for name,(lo,hi) in {'on':(-0.03,0.04),'off':(0.12,0.22)}.items():
        a0=int((t8+lo)*sr); b0=int((t8+hi)*sr)
        if a0<0: a0=0
        if b0>=len(d): continue
        i = a0+np.argmax(d[a0:b0]); 
        if d[i]>0.004: res.append((name, k, i/sr - t8, d[i]))
on=[r[2] for r in res if r[0]=='on']; off=[r[2] for r in res if r[0]=='off']
print('on  median %.4f  iqr %.4f %.4f n=%d'%(np.median(on), *np.percentile(on,[25,75]), len(on)))
print('off median %.4f  iqr %.4f %.4f n=%d'%(np.median(off), *np.percentile(off,[25,75]), len(off)))
h,e=np.histogram(off, bins=np.arange(0.12,0.221,0.005)); print(list(zip(np.round(e[:-1],3),h)))
h,e=np.histogram(on, bins=np.arange(-0.03,0.041,0.005)); print(list(zip(np.round(e[:-1],3),h)))
