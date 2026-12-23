# render t0 with the current notes and settings, score it, optionally write files.  usage: t0try.py [out prefix] [json of setting overrides]
import sys, json, numpy as np, soundfile as sf
sys.path.insert(0,'/home/user/sa/scripts'); import t0lib as T, t0notes
P=json.load(open('/home/user/sa/out/t0/P.json')) if __import__('os').path.exists('/home/user/sa/out/t0/P.json') else {}
if len(sys.argv)>2: P.update(json.loads(sys.argv[2]))
P.setdefault('lead_h',{'default':[-11,0,-23,-27,-25,-24],str(T.m('G5')):[-13,0,-18,-31,-25,-37],str(T.m('F5')):[-7,0,-26,-27,-24,-24],str(T.m('E5')):[-11,0,-23,-27,-25,-24],str(T.m('D5')):[-1,0,-23,-19,-20,-20]})
notes=t0notes.all_notes(); stems=T.render(notes,P); mix,rv=T.mixdown(stems,P)
SECS={'5-8':(5,8),'9-12':(9,12),'5-12':(5,12),'13-20':(13,20),'21-28':(21,28),'all':(1,29)}
sc=T.score(mix,SECS); print(' | '.join(f"{k}: {v:.1f}%" for k,v in sc.items()))
if len(sys.argv)>1 and sys.argv[1]!='-':
    pre=sys.argv[1]; sf.write(pre+'.wav',mix,T.SR,subtype='PCM_16'); sf.write(pre+'_reverb.wav',rv,T.SR,subtype='PCM_16'); sf.write(pre+'_drums.wav',T.DR[:T.N],T.SR,subtype='PCM_16')
    for k,s in stems.items(): sf.write(pre+f'_{k}.wav',s[:T.N],T.SR,subtype='PCM_16')
    json.dump(P,open(pre+'_P.json','w'))
