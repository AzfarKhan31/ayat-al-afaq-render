#!/usr/bin/env python3
"""Detect re-recited words inside pauses of an aligned surah (reciter stops, then repeats).
For each intra-ayah pause >=1.4 s, every candidate  [forward first-pass words ws[i+1..m]] + [step-back words ws[j..i]]
(and the empty/silence candidate) is scored by CTC loss on the pause audio; the best one wins.
Writes {rc.OUTL}/sNNN_rep.json {ayah:[[pos,start_abs,end_abs],...]} and sNNN_rep_log.json.
Usage: QRECITER=x aln/bin/python repdetect.py N"""
import sys,json,os,torch,torchaudio; sys.path.insert(0,'/home/user/workspace/qgen')
from align2 import _emit, model, norm, transcribe
from fetch import surah
import rc
n=int(sys.argv[1]); s=f'{n:03d}'
proc,_=model(); vocab=proc.tokenizer.get_vocab(); blank=proc.tokenizer.pad_token_id; sep=vocab['|']
A=json.load(open(f'{rc.OUTL}/s{s}_align.json')); V=surah(n)['verses']; AU=f'{rc.AU}/{s}.mp3'
def toks(words):
    t=[]; sp=[]
    for i,w in enumerate(words):
        nn=norm(w,vocab) or 'ا'
        if i: t.append(sep)
        a=len(t); t+=[vocab[c] for c in nn]; sp.append((a,len(t)))
    return t,sp
def loss(em,t):
    T=em.shape[0]
    if not t: return float(-em[:,blank].sum())
    if len(t)+sum(1 for a,b in zip(t,t[1:]) if a==b)>T: return 1e9
    v=float(torch.nn.functional.ctc_loss(em[:,None,:],torch.tensor([t]),torch.tensor([T]),torch.tensor([len(t)]),blank=blank,reduction='sum',zero_infinity=False))
    return v if v==v and v<1e8 else 1e9
SH,NS=(int(sys.argv[2]),int(sys.argv[3])) if len(sys.argv)>3 else (0,1)
out={}; log=[]
for k in sorted([k for k in A if k.isdigit()],key=int):
    if int(k)%NS!=SH: continue
    tt=A[k]['t'][A[k].get('pre',0):]; ws=[w['text_uthmani'] for w in V[int(k)-1]['words'] if w['char_type_name']=='word']
    for i in range(len(tt)-1):
        g0,g1=tt[i][1]+0.03,tt[i+1][0]-0.03
        if g1-g0<1.4: continue
        em,fps=_emit(AU,g0,g1)
        cands=[((),loss(em,[]))]
        for m in range(i,min(len(ws)-1,i+14)+1):
            for j in range(max(0,i-12),i+2):
                seq=tuple(range(i+1,m+1))+(tuple(range(j,i+1)) if j<=i else ())
                if seq: cands.append((seq,loss(em,toks([ws[q] for q in seq])[0])))
        cands.sort(key=lambda x:x[1]); (seq,L),(seq2,L2)=cands[0],cands[1]
        Le=[c[1] for c in cands if c[0]==()][0]
        if not seq: log.append((k,i+1,round(g1-g0,2),'silence','',round(L,1),round(L2,1))); continue
        t,sp=toks([ws[q] for q in seq])
        ali,_=torchaudio.functional.forced_align(em[None],torch.tensor([t],dtype=torch.int32),blank=blank)
        ali=ali[0].tolist(); ti=-1; prev=blank; fo=[[] for _ in t]
        for f,a in enumerate(ali):
            if a==blank: prev=blank; continue
            if a!=prev: ti+=1
            fo[ti].append(f); prev=a
        times=[]
        for a,b in sp:
            fr=[f for q in range(a,b) for f in fo[q]]; times.append((g0+fr[0]/fps,g0+(fr[-1]+1)/fps))
        conf=(Le-L)/max(1,len(t))      # loss gain per token vs silence
        lab=' '.join(str(q+1) for q in seq)
        rec=(k,i+1,round(g1-g0,2),'repeat' if conf>1.0 else 'WEAK',lab,round(L,1),round(Le,1),round(conf,2))
        log.append(rec)
        if conf>1.0:
            for q,(a_,b_) in zip(seq,times): out.setdefault(k,[]).append([q+1,round(a_,3),round(b_,3)])
json.dump(out,open(f'{rc.OUTL}/s{s}_rep.json','w')); json.dump(log,open(f'{rc.OUTL}/s{s}_rep_log.json','w'),ensure_ascii=False)
from collections import Counter
print('RESULT',n,Counter(x[3] for x in log))
