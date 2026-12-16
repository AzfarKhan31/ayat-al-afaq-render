import json,glob,sys
sn=int(sys.argv[1]); c={'_v':3}
for f in sorted(glob.glob('parts/**/part*.json',recursive=True)): c.update(json.load(open(f)))
n=json.load(open(f'/home/user/workspace/qgen/cache/s{sn:03d}.json'))['verses']
miss=[k for k in range(1,len(n)+1) if str(k) not in c]; assert not miss, miss
c['_done']=True; json.dump(c,open(f's{sn:03d}_align.json','w'))
print('low',[(k,round(v['score'],2)) for k,v in c.items() if isinstance(v,dict) and v['score']<0.7])
