#!/usr/bin/env python3
"""Final pass on repeated phrases, run after repdetect/repconfirm.
A. every uncertain pause is re-tested WITH its neighbouring words in the window (a repeat can start inside the previous word's aligned span).
B. every ayah: what is heard (speech recognition) is compared with what the highlight follows (first pass + repeats); any surplus or
   shortfall of 5+ letters triggers a context test of all its pauses, best correction applied, then it is scanned again.
Rewrites sNNN_align.json / sNNN_rep.json, writes sNNN_repfix.json {fixed:[...], residual:[...]}.  Usage: repfix.py N"""
import sys,json,re,difflib,torch; sys.path.insert(0,'/home/user/workspace/qgen')
from align2 import _emit, model, norm, transcribe, align_groups
from fetch import surah
import rc
n=int(sys.argv[1]); s=f'{n:03d}'; O=rc.OUTL; AU=f'{rc.AU}/{s}.mp3'
proc,_=model(); vocab=proc.tokenizer.get_vocab(); blank=proc.tokenizer.pad_token_id; sep=vocab['|']
A=json.load(open(f'{O}/s{s}_align.json')); V=surah(n)['verses']
L=json.load(open(f'{O}/s{s}_rep_log.json')); C=json.load(open(f'{O}/s{s}_rep_confirm.json')); R=json.load(open(f'{O}/s{s}_rep.json'))
pl=lambda t: re.sub('[اويىءئؤ]','',re.sub('[^\u0621-\u064A]','',re.sub('[\u064B-\u065F\u0670\u06D6-\u06ED]','',t).replace('ٱ','ا').replace('ة','ه')))
W=lambda k:[w['text_uthmani'] for w in V[int(k)-1]['words'] if w['char_type_name']=='word']
def toks(ws):
    t=[]
    for i,w in enumerate(ws):
        if i: t.append(sep)
        t+=[vocab[c] for c in (norm(w,vocab) or 'ا')]
    return t
def loss(em,t):
    T=em.shape[0]
    if len(t)+sum(a==b for a,b in zip(t,t[1:]))>T: return 1e9
    v=float(torch.nn.functional.ctc_loss(em[:,None,:],torch.tensor([t]),torch.tensor([T]),torch.tensor([len(t)]),blank=blank,reduction='sum'))
    return v if v==v else 1e9
def tt_(k): p=A[k].get('pre',0); return p,A[k]['t'][p:]
def inpause(k,i):
    _,tt=tt_(k); return [e for e in R.get(k,[]) if tt[i][1]-0.05<=e[1]<=tt[i+1][0]+0.05]
fixed=[]
def test(k,i,apply=True):
    p,tt=tt_(k); ws=W(k); N=len(ws)
    busy=lambda q: q<0 or q+1>=N or tt[q+1][0]-tt[q][1]>=0.7 or bool(inpause(k,q))
    a=i if busy(i-1) else i-1; b=i+1 if busy(i+1) else i+2; b=min(b,N-1)
    g0=max(tt[a][0]-0.1,(tt[a-1][1] if a else 0)); g1=tt[b][1]+0.1
    em,_f=_emit(AU,g0,g1); pre=list(range(a,i+1)); post=list(range(i+1,b+1)); cur=[e[0]-1 for e in inpause(k,i)]; c=[]
    for m in range(i,min(N-1,i+12)+1):
        for j in range(max(0,i-12),i+2):
            x=list(range(i+1,m+1))+(list(range(j,i+1)) if j<=i else [])
            if x: c.append((loss(em,toks([ws[q] for q in pre+x+post])),x))
    c.append((loss(em,toks([ws[q] for q in pre+post])),[]))
    L0=loss(em,toks([ws[q] for q in pre+cur+post])); L1,x=min(c); gain=L0-L1; per=gain/max(1,abs(len(toks([ws[q] for q in x]))-len(toks([ws[q] for q in cur]))) or 1)
    if x==cur or gain<6 or per<0.8: return False
    (t,sc),=align_groups(AU,g0,g1,[[ws[q] for q in pre+x+post]])
    t=[(float(u),float(v)) for u,v in t]; old=inpause(k,i)
    keep=[e for e in R.get(k,[]) if e not in old]
    for q,z in zip(pre,t[:len(pre)]): A[k]['t'][p+q]=[z[0] if q>a else A[k]['t'][p+q][0],z[1]]
    for q,z in zip(post,t[len(pre)+len(x):]): A[k]['t'][p+q]=[z[0],z[1] if q<b else max(z[1],A[k]['t'][p+q][1])]
    R[k]=sorted(keep+[[q+1,round(z[0],3),round(z[1],3)] for q,z in zip(x,t[len(pre):len(pre)+len(x)])],key=lambda e:e[1])
    fixed.append([k,i+1,[q+1 for q in cur],[q+1 for q in x],round(gain,1),round(per,2),round(sc,2),round(g0,1),round(g1,1),transcribe(AU,g0,g1-g0)]); print('FIX',fixed[-1],flush=True); return True
def scan(k):
    _,tt=tt_(k); ws=W(k); seq=sorted([(t[0],w) for t,w in zip(tt,ws)]+[(e[1],ws[e[0]-1]) for e in R.get(k,[])])
    exp=pl(''.join(norm(w,vocab) for _,w in seq)); s0=max(0,tt[0][0]-0.2); e0=tt[-1][1]+0.4; H=''; c=s0
    while c<e0-.3: d=min(14,e0-c); H+=pl(transcribe(AU,c,d)); c+=d
    bad=[]
    for op,i1,i2,j1,j2 in difflib.SequenceMatcher(None,exp,H,autojunk=False).get_opcodes():
        if op!='equal' and abs((j2-j1)-(i2-i1))>=5: bad.append([op,exp[i1:i2],H[j1:j2]])
    if abs(len(H)-len(exp))>=max(6,0.12*len(exp)) and not bad: bad.append(['len',len(exp),len(H)])
    return bad
import os; KS=os.environ.get("KS","").split()
for k,i1 in sorted({(x[0],x[1]) for x in L if x[3]=='WEAK'}|{(x[0],x[1]) for x in C if not x[4]},key=lambda x:(int(x[0]),x[1])):
    if (not KS or k in KS) and not inpause(k,i1-1): test(k,i1-1)
residual=[]
import os; KS=os.environ.get('KS','').split()
for k in sorted([k for k in A if k.isdigit() and (not KS or k in KS)],key=int):
    try: b=scan(k)
    except Exception as ex: b=[['error',str(ex)[:80]]]
    if not b: continue
    print('SCAN',k,b,flush=True); _,tt=tt_(k)
    for i in range(len(tt)-1):
        _,tt=tt_(k)
        if tt[i+1][0]-tt[i][1]>=0.35: test(k,i)
    b=scan(k)
    if b: residual.append([k,b]); print('RESIDUAL',k,b,flush=True)
A['_repfix']=1
json.dump(A,open(f'{O}/s{s}_align.json','w')); json.dump(R,open(f'{O}/s{s}_rep.json','w'))
json.dump(dict(fixed=fixed,residual=residual),open(f'{O}/s{s}_repfix.json','w'),ensure_ascii=False); print('DONE',n,'fixed',len(fixed),'residual',len(residual))
