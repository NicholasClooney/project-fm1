import sys, json, copy, numpy as np, soundfile as sf
sys.path.insert(0,'/home/user/sa/scripts'); import sl
from sl import SR,BAR,NB
mid,drums_path,fitj,out=sys.argv[1:5]; extra=json.loads(sys.argv[5]) if len(sys.argv)>5 else {}
notes=sl.read_notes(mid); J=json.load(open(fitj)); P=copy.deepcopy(sl.DEF); P.update(J['P']); P.update(extra.get('P',{}))
gains=J['gains'] if len(J['gains'])==len(notes) else None
drums,_=sf.read(drums_path); N=NB*BAR+SR
D=np.zeros((N,2)); D[:min(N,len(drums))]=drums[:N]
st=sl.mix_notes(notes,P,gains,N=N)
if extra.get('bass_wav'):
    bw,_=sf.read(extra['bass_wav']); st[0]=np.zeros((N,2)); st[0][:min(N,len(bw))]=bw[:N]
sd=extra.get('sends',[0.12,0.12,0.10]); send=st[1]*sd[0]+st[2]*sd[1]+st[3]*sd[2]+st[8]*0.08
stems={'drums':D,'bass':st[0],'melody1':st[1],'melody2':st[2],'strings':st[3],'keys':st[8],'reverb':sl.reverb(send,rt=extra.get('rt',1.3),lp=extra.get('lp',5000))}
mix=sum(stems.values())[:NB*BAR+int(0.6*SR)]; fl=int(0.5*SR); mix[-fl:]*=np.linspace(1,0,fl)[:,None]
pk=np.abs(mix).max(); print('peak',round(float(pk),3))
if pk>0.999:
    th_=0.85; a=np.abs(mix); m=a>th_; mix[m]=np.sign(mix[m])*(th_+(0.999-th_)*np.tanh((a[m]-th_)/(0.999-th_)))
sf.write(out,mix,SR,subtype='PCM_16')
if extra.get('stems'):
    for k,v in stems.items(): sf.write(out.replace('.wav',f'_{k}.wav'),v[:NB*BAR],SR,subtype='PCM_16')
