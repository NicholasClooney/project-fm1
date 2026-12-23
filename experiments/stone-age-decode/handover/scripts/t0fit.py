# score-driven tuning: try values for one setting at a time, keep what raises the tone score of the chosen section, repeat.
# usage: t0fit.py <section name e.g. 5-12> <json list of [setting, [values...]]> [rounds]
import sys, json, numpy as np
sys.path.insert(0,'/home/user/sa/scripts'); import t0lib as T, t0notes, os
sec=sys.argv[1]; grid=json.loads(sys.argv[2]); rounds=int(sys.argv[3]) if len(sys.argv)>3 else 2
SECS={'5-8':(5,8),'9-12':(9,12),'5-12':(5,12),'13-20':(13,20),'21-28':(21,28),'13-16':(13,16),'21-24':(21,24),'all':(1,29)}
pp='/home/user/sa/out/t0/P.json'; P=json.load(open(pp)) if os.path.exists(pp) else {}
P.setdefault('lead_h',{'default':[-11,0,-23,-27,-25,-24],str(T.m('G5')):[-13,0,-18,-31,-25,-37],str(T.m('F5')):[-7,0,-26,-27,-24,-24],str(T.m('E5')):[-11,0,-23,-27,-25,-24],str(T.m('D5')):[-1,0,-23,-19,-20,-20]})
notes=t0notes.all_notes()
def val(P): 
    mix,_=T.mixdown(T.render(notes,P),P); return T.score(mix,{sec:SECS[sec]})[sec]
def setp(P,key,v):
    Q=json.loads(json.dumps(P))
    if ':' in key:      # e.g. lead_h:79:2 = third number of the table for pitch 79; mal_partials:3:1 = level of the 4th partial
        a,b,c=key.split(':'); (Q[a][b] if isinstance(Q[a],dict) else Q[a][int(b)])[int(c)]=v
    else: Q[key]=v
    return Q
def getp(P,key):
    if ':' in key: a,b,c=key.split(':'); return (P[a][b] if isinstance(P[a],dict) else P[a][int(b)])[int(c)]
    return P.get(key)
best=val(P); print('start %.2f%%'%best)
for r in range(rounds):
    for key,vals in grid:
        cur=getp(P,key); res=[(val(setp(P,key,v)),v) for v in vals if v!=cur]; top=max(res)
        if top[0]>best+0.02: best=top[0]; P=setp(P,key,top[1]); print(f"  {key}: {cur} -> {top[1]}  score {best:.2f}%",flush=True)
json.dump(P,open(pp,'w')); print('end %.2f%%'%best)
