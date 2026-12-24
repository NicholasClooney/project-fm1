import json, numpy as np, soundfile as sf, scipy.signal as ss
from pathlib import Path
SR=44100; BAR=107980; BEAT=BAR/4; NB=29; N=NB*BAR
S=Path(__file__).resolve().parents[2]/'scratch'   # the experiment's scratch folder: orig/, m91w/ and venv/ are links, see README.md
(S/'m911').mkdir(exist_ok=True)
NAMES=["C","C#","D","Eb","E","F","F#","G","Ab","A","Bb","B"]
def nn(m): return f"{NAMES[int(round(m))%12]}{int(round(m))//12-1}"
def hz(m): return 440.0*2**((m-69)/12)
def f2m(f): return 69+12*np.log2(f/440.0)
def pos(bar,beat): return int(round((bar-1)*BAR+(beat-1)*BEAT))
def load(p):
    x,sr=sf.read(str(p))
    if x.ndim==1: x=np.column_stack([x,x])
    if sr==22050: x=ss.resample(x,2*len(x),axis=0)
    x=np.vstack([x,np.zeros((max(0,N+SR-len(x)),2))])[:N+SR]
    return x
def orig(): return load(S/'orig/sabgm_t0.wav')
V2=S/'m91w/scratch/work/out/t0'; V3=S/'m91w/scratch/v3/out'
def v2(k=''): return load(V2/f't0_v2{"_"+k if k else ""}.wav')
def v3(k='full_mix'): return load(V3/f't0_v3_{k}.wav')
def het(x,f,bw=12.0):
    """complex envelope of mono x around f Hz, low-pass bw Hz"""
    t=np.arange(len(x))/SR; z=x*np.exp(-2j*np.pi*f*t)
    sos=ss.butter(4,bw,fs=SR,output='sos'); return 2*ss.sosfiltfilt(sos,z)
def db(a): return 20*np.log10(np.abs(a)+1e-9)
