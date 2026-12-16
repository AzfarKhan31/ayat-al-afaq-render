import os; os.environ.setdefault("HF_HUB_OFFLINE","1"); os.environ.setdefault("TRANSFORMERS_OFFLINE","1")
import json, re, sys, subprocess, numpy as np, torch, torchaudio
from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
M="jonatasgrosman/wav2vec2-large-xlsr-53-arabic"
_m=None
def model():
    global _m
    if _m is None:
        p=Wav2Vec2Processor.from_pretrained(M); m=Wav2Vec2ForCTC.from_pretrained(M).eval(); _m=(p,m)
    return _m
def load(path, ss, dur):
    raw=subprocess.run(["ffmpeg","-v","error","-ss",str(ss),"-t",str(dur),"-i",path,"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout
    return torch.from_numpy(np.frombuffer(raw,dtype=np.float32).copy())
MUQ={'ا':'الف','ل':'لام','م':'ميم','ر':'را','ص':'صاد','ك':'كاف','ه':'ها','ي':'يا','ع':'عين','ط':'طا','س':'سين','ح':'حا','ق':'قاف','ن':'نون'}
MUQW={'الم','المص','الر','المر','كهيعص','طه','طسم','طس','يس','ص','حم','عسق','ق','ن'}
def norm(t,vocab):
    if '\u0653' in t:
        b=re.sub('[^\u0621-\u064A]','',t)
        if b in MUQW: t=''.join(MUQ[c] for c in b)
    t=t.replace('ٱ','ا').replace('\u0670','ا').replace('ـ','')
    t=re.sub('[\u064B-\u065F\u06D6-\u06ED\u0640]','',t)
    return ''.join(c for c in t if c in vocab)
def align_ayah(path, ss, ee, words):
    """words: list of uthmani strings. returns list of (start,end) absolute seconds"""
    proc,mod=model(); vocab=proc.tokenizer.get_vocab(); sr=16000
    wav=load(path, ss, ee-ss)
    with torch.inference_mode():
        ems=[]
        C=20*sr; st=list(range(0,len(wav),C))
        if len(st)>1 and len(wav)-st[-1]<400: st.pop()  # fold a sub-frame tail into the previous chunk
        for i,s in enumerate(st):
            e=st[i+1] if i+1<len(st) else len(wav)
            iv=proc(wav[s:e].numpy(),sampling_rate=sr,return_tensors="pt").input_values
            ems.append(torch.log_softmax(mod(iv).logits[0],-1))
    em=torch.cat(ems); fps=em.shape[0]/(len(wav)/sr)
    sep=vocab['|']; toks=[]; spans=[]
    for i,w in enumerate(words):
        n=norm(w,vocab) or 'ا'
        if i: toks.append(sep)
        st=len(toks); toks+=[vocab[c] for c in n]; spans.append((st,len(toks)))
    blank=proc.tokenizer.pad_token_id
    try:
        ali,_=torchaudio.functional.forced_align(em[None],torch.tensor([toks],dtype=torch.int32),blank=blank)
    except Exception as e:
        # proportional fallback
        L=[max(1,len(norm(w,vocab))) for w in words]; tot=sum(L); t=ss; out=[]
        for l in L: d=(ee-ss)*l/tot; out.append((t,t+d)); t+=d
        return out, False
    ali=ali[0].tolist(); ti=-1; prev=blank; fo=[[] for _ in toks]
    for f,a in enumerate(ali):
        if a==blank: prev=blank; continue
        if a!=prev: ti+=1
        fo[ti].append(f); prev=a
    out=[]
    for a,b in spans:
        fr=[f for j in range(a,b) for f in fo[j]]
        out.append((ss+fr[0]/fps, ss+(fr[-1]+1)/fps))
    return out, True

def transcribe(path, ss, dur):
    import torch
    p,m=model(); x=load(path, ss, dur)
    with torch.no_grad(): l=m(p(x,sampling_rate=16000,return_tensors='pt').input_values).logits
    return p.batch_decode(l.argmax(-1))[0]
def has_basmala(path, ss):
    import re
    t=re.sub('[\u064B-\u065F\u0670]','',transcribe(path, ss, 3.5))
    return ('بسم' in t) or ('سم الل' in t) or ('بسمل' in t)

def _emit(path, ss, ee):
    proc,mod=model(); sr=16000
    wav=load(path, ss, ee-ss)
    with torch.inference_mode():
        ems=[]
        C=20*sr; st=list(range(0,len(wav),C))
        if len(st)>1 and len(wav)-st[-1]<400: st.pop()  # fold a sub-frame tail into the previous chunk
        for i,s in enumerate(st):
            e=st[i+1] if i+1<len(st) else len(wav)
            iv=proc(wav[s:e].numpy(),sampling_rate=sr,return_tensors="pt").input_values
            ems.append(torch.log_softmax(mod(iv).logits[0],-1))
    em=torch.cat(ems); return em, em.shape[0]/(len(wav)/sr)
def _greedy(em, f0, f1, proc):
    ids=em[f0:f1].argmax(-1).tolist(); out=[]; prev=None; blank=proc.tokenizer.pad_token_id
    inv={v:k for k,v in proc.tokenizer.get_vocab().items()}
    for i in ids:
        if i!=prev and i!=blank: out.append(inv[i])
        prev=i
    return ''.join(c for c in out if c not in '|')
def _sim(a,b):
    import difflib
    f=lambda s: re.sub('[اويىءئؤ]','',re.sub('[\u064B-\u065F\u0670\u0640]','',s).replace('أ','ا').replace('إ','ا').replace('آ','ا').replace('ة','ه'))
    return difflib.SequenceMatcher(None,f(a),f(b)).ratio()
def align_groups(path, ss, ee, groups):
    """groups: list of word lists. returns [(times[(st,en)...], score)] per group, absolute seconds"""
    proc,mod=model(); vocab=proc.tokenizer.get_vocab()
    em,fps=_emit(path, ss, ee)
    sep=vocab['|']; toks=[]; spans=[]; gw=[]
    for g in groups:
        gs=[]
        for w in g:
            n=norm(w,vocab) or 'ا'
            if toks: toks.append(sep)
            st=len(toks); toks+=[vocab[c] for c in n]; gs.append((st,len(toks)))
        spans.append(gs)
    blank=proc.tokenizer.pad_token_id
    ali,_=torchaudio.functional.forced_align(em[None],torch.tensor([toks],dtype=torch.int32),blank=blank)
    ali=ali[0].tolist(); ti=-1; prev=blank; fo=[[] for _ in toks]
    for f,a_ in enumerate(ali):
        if a_==blank: prev=blank; continue
        if a_!=prev: ti+=1
        fo[ti].append(f); prev=a_
    res=[]
    for g,gs in zip(groups,spans):
        tt=[]; fr0=None
        for a_,b_ in gs:
            fr=[f for j in range(a_,b_) for f in fo[j]]
            tt.append((ss+fr[0]/fps, ss+(fr[-1]+1)/fps)); fr0=fr0 if fr0 is not None else fr[0]; fr1=fr[-1]+1
        exp=''.join(norm(w,vocab) for w in g)
        res.append((tt,_sim(_greedy(em,fr0,fr1,proc),exp)))
    return res
