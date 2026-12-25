# M100: is there a trace of the original recording in a Duet listening file, beyond what my rebuild explains?
# usage: python -I trace_check.py <duet decoded wav> <my wav through the same mp3 step, decoded> <my wav> <original wav>
# Per bar: take my rebuild out of the Duet file (least squares), take it out of the original too, and correlate what is left.
# The same figure for my own mp3 round trip is the baseline. A planted original at level x shows as corr well above baseline.
import sys, numpy as np, soundfile as sf, scipy.signal as ss
SR=44100; BAR=105808
duet,self_,mine,orig=[sf.read(p)[0] for p in sys.argv[1:5]]
L=min(map(len,(duet,self_,mine,orig))); duet,self_,mine,orig=[x[:L] for x in (duet,self_,mine,orig)]
sos=ss.butter(6,4000,'lp',fs=SR,output='sos'); lp=lambda x: ss.sosfiltfilt(sos,x,axis=0)
db=lambda x:10*np.log10(np.mean(x**2)+1e-20)
def perp(x,m): return x-m*float((x*m).sum()/((m*m).sum()+1e-20))
def cc(x,y): return float((x*y).sum()/np.sqrt((x*x).sum()*(y*y).sum()+1e-20))
print('below 4 kHz, whole file: duet minus my wav (best gain): %.1f dB below the signal; my own mp3 round trip: %.1f dB below'%(
    db(lp(duet))-db(perp(lp(duet),lp(mine))), db(lp(self_))-db(perp(lp(self_),lp(mine)))))
rows=[]
for b in range(L//BAR):
    s=slice(b*BAR,(b+1)*BAR); m=mine[s]; o=perp(orig[s],m); e=perp(duet[s],m); e0=perp(self_[s],m)
    # level of the original that would explain the leftover, in dB relative to the original itself
    x=float((e*o).sum()/((o*o).sum()+1e-20)); x0=float((e0*o).sum()/((o*o).sum()+1e-20))
    rows.append((b+1,cc(e,o),cc(e0,o),x,x0))
print('bar: corr(duet leftover, original leftover) | same for my own mp3 | implied share of the original, duet | own')
for r in rows: print('%2d: %+.4f | %+.4f | %+.5f | %+.5f'%r)
a=np.array(rows); print('max |corr| duet %.4f, own %.4f; max |share| duet %.5f (%.1f dB), own %.5f (%.1f dB)'%(
    abs(a[:,1]).max(),abs(a[:,2]).max(),abs(a[:,3]).max(),20*np.log10(abs(a[:,3]).max()+1e-12),abs(a[:,4]).max(),20*np.log10(abs(a[:,4]).max()+1e-12)))
