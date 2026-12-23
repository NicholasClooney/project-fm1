# t0's notes, written from measurements (leadscan.py and friends). bar and beat are 1-based; len is in beats; lvl is dB re the track's RMS (level of the note's strongest overtone)
from t0lib import m
def lead_notes():
    out=[]
    def ph(bar,seq,first_fall=None):
        prev=None
        for i,(b0,b1,name,lvl) in enumerate(seq):
            n=dict(part='lead',bar=bar,beat=b0,len=b1-b0,midi=m(name),lvl=lvl)
            if prev is not None: n['from']=prev
            elif first_fall: n['fall']=first_fall
            out.append(n); prev=m(name)
    for a in (5,9):
        ph(a,[(1.04,3.19,'G5',0.0),(3.19,4.14,'F5',1.2),(4.14,5.10,'E5',1.3)],first_fall=0.07)
        ph(a+1,[(1.11,5.05,'F5',-0.4)])
        ph(a+2,[(1.13,3.19,'F5',2.0),(3.19,4.10,'E5',1.2),(4.10,5.10,'D5',-4.5)])
        ph(a+3,[(1.13,5.05,'E5',-0.3)] if a==5 else [(1.07,3.10,'E5',0.0)])
    return out
import json, os
def fitted(name):
    p=f'/home/user/sa/out/t0/notes_{name}.json'; return json.load(open(p)) if os.path.exists(p) else []
def all_notes(): return lead_notes()+fitted('B')+fitted('C')
