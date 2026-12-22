"""Independent check of a FINISHED video: speech recognition of its own audio, for every ayah, inside that ayah's on-screen window.
videocheck.py ASSET SHARD NSHARDS  (v.wav, proj/timeline.json, cache in place)  -> vc<SHARD>.json
cov = share of the ayah's letters heard in order; head/tail = similarity of the first/last seconds to the ayah's first/last words."""
import sys,json,re,difflib,subprocess; sys.path.insert(0,'.')
from align2 import transcribe
from fetch import surah
a=sys.argv[1]; n=int(a[-3:]); sh,ns=int(sys.argv[2]),int(sys.argv[3])
T=json.load(open('proj/timeline.json')); V=surah(n)['verses']; at={int(k):v for k,v in T['ayah_t'].items()}
pl=lambda t: re.sub('[اويىءئؤ]','',re.sub('[^\u0621-\u064A]','',re.sub('[\u064B-\u065F\u0670\u06D6-\u06ED]','',t).replace('ٱ','ا').replace('ة','ه')))
R=lambda x,y: difflib.SequenceMatcher(None,x,y,autojunk=False).ratio()
out={}
if sh==0:   # opening: isti'adha and Bismillah as heard
    b=at[1]; o=min(v for v in at.values()); out['open']=[round(o,2),round(b,2),transcribe('v.wav',o,max(2,b-o)) if b-o>1 else '']
ks=sorted(k for k in at if k>0)
assert ks==list(range(1,len(V)+1)), 'ayah list mismatch'
for k in ks[sh::ns]:
    s=at[k]; e=at.get(k+1,T['credits_t']); ws=pl(''.join(w['text_uthmani'] for w in V[k-1]['words'] if w['char_type_name']=='word'))
    H=''; c=s
    while c<e-.5: d=min(14,e-c); H+=pl(transcribe('v.wav',c,d)); c+=d
    cov=sum(m.size for m in difflib.SequenceMatcher(None,ws,H,autojunk=False).get_matching_blocks())/max(1,len(ws))
    if e-s>14:
        h=pl(transcribe('v.wav',s,14)); t=pl(transcribe('v.wav',e-12,12)); hd=R(h,ws[:int(len(h)*1.02)]); tl=R(t,ws[-max(1,len(t)):])
    else: hd=tl=R(H,ws)
    out[k]=[round(cov,2),round(hd,2),round(tl,2),round(s,1),round(e-s,1)]
json.dump(out,open(f'vc{sh}.json','w'),ensure_ascii=False)
