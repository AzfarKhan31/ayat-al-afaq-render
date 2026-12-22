#!/usr/bin/env python3
"""Second, independent check of repdetect results: keep a repeat only if greedy ASR of the pause agrees with the chosen words (sim>=0.6).
Rewrites sNNN_rep.json with confirmed entries only; writes sNNN_rep_confirm.json log."""
import sys,json,re,difflib; sys.path.insert(0,'/home/user/workspace/qgen')
from align2 import transcribe
from fetch import surah
import rc
n=int(sys.argv[1]); s=f'{n:03d}'
def pl(t): return re.sub('[اويىءئؤ]','',re.sub('[^\u0621-\u064A]','',re.sub('[\u064B-\u065F\u0670\u06D6-\u06ED]','',t).replace('ٱ','ا').replace('أ','ا').replace('إ','ا').replace('آ','ا').replace('ة','ه')))
L=json.load(open(f'{rc.OUTL}/s{s}_rep_log.json')); A=json.load(open(f'{rc.OUTL}/s{s}_align.json')); V=surah(n)['verses']
R=json.load(open(f'{rc.OUTL}/s{s}_rep.json')) if L else {}
keep={}; clog=[]
for x in L:
    if x[3]!='repeat': continue
    k,i=x[0],x[1]; ws=[w['text_uthmani'] for w in V[int(k)-1]['words'] if w['char_type_name']=='word']; tt=A[k]['t'][A[k].get('pre',0):]
    g0,g1=tt[i-1][1]+0.03,tt[i][0]-0.03
    seq=[int(q) for q in x[4].split()]
    asr=pl(transcribe(f'{rc.AU}/{s}.mp3',g0,g1-g0)); exp=pl(''.join(ws[q-1] for q in seq))
    r=difflib.SequenceMatcher(None,asr,exp).ratio(); ok=r>=0.6
    clog.append((k,i,x[4],round(r,2),ok))
    if ok:
        ent=[e for e in R.get(k,[]) if g0-0.01<=e[1]<=g1+0.01]
        keep.setdefault(k,[]).extend(ent)
json.dump(keep,open(f'{rc.OUTL}/s{s}_rep.json','w')); json.dump(clog,open(f'{rc.OUTL}/s{s}_rep_confirm.json','w'))
print('RESULT',n,'confirmed',sum(c[4] for c in clog),'of',len(clog))
