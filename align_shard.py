# Same per-ayah alignment as qgen/align_batch.py (v3), split across machines by ayah.
import json, os, sys
sys.path.insert(0,'/home/user/workspace/qgen')
from fetch import surah as get_surah
from align2 import align_groups
sn,shard,ns=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])
S=get_surah(sn); V=S['verses']
audio=f"/home/user/workspace/nufais/audio/{sn:03d}.mp3"
tim={t['ayah']:(t['start_time']/1000,t['end_time']/1000) for t in json.load(open(f"/home/user/workspace/nufais/timing/{sn:03d}.json"))}
out={}
for n in range(1,len(V)+1):
    if (n-1)%ns!=shard: continue
    ws=[w['text_uthmani'] for w in V[n-1]['words'] if w['char_type_name']=='word']
    s,e=tim[n]
    (tt,sc),=align_groups(audio,max(0,s-0.3),e+0.3,[ws]); tries=1
    if sc<0.75:
        lo=max(0,(tim[n-1][1] if n>1 else 0)-0.8, s-2.0); hi=min(e+2.0, (tim[n+1][0]+0.8) if n<len(V) else e+2.0)
        (t2,s2),=align_groups(audio,lo,hi,[ws]); tries=2
        if s2>sc: tt,sc=t2,s2
    out[str(n)]={'t':tt,'score':sc,'tries':tries}
    print(n,round(sc,3),flush=True)
json.dump(out,open(f'part{shard}.json','w'))
