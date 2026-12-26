#!/usr/bin/env python3
"""Global repeat search. For every ayah, a Viterbi pass over the whole ayah's recognition scores in which the reciter may, after any word,
go back to an earlier word (or restart the same word) at a fixed penalty. Finds every re-recited phrase, with or without a pause.
Ayat without a step back keep their alignment untouched. Main time = first visit, rep = later visits (gen.py moves the main time
when a repeat crosses a screen). Independent check: what is heard is compared with the final word sequence -> residual list.
Usage: repfix.py N [ayah ...]   (ayat given: print only, nothing saved)"""
import sys,json,re,difflib,torch,numpy as np; sys.path.insert(0,'/home/user/workspace/qgen')
from align2 import model, norm, load
from fetch import surah
import rc
n=int(sys.argv[1]); only=sys.argv[2:]; s=f'{n:03d}'; O=rc.OUTL; AU=f'{rc.AU}/{s}.mp3'; PEN=4.0; BACK=30
proc,mod=model(); vocab=proc.tokenizer.get_vocab(); inv={v:k for k,v in vocab.items()}; blank=proc.tokenizer.pad_token_id; sep=vocab['|']
A=json.load(open(f'{O}/s{s}_align.json')); V=surah(n)['verses']
try: OLD=json.load(open(f'{O}/s{s}_rep.json'))
except FileNotFoundError: OLD={}
pl=lambda t: re.sub('[اويىءئؤ]','',re.sub('[^\u0621-\u064A]','',re.sub('[\u064B-\u065F\u0670\u06D6-\u06ED]','',t).replace('ٱ','ا').replace('ة','ه')))
W=lambda k:[w['text_uthmani'] for w in V[int(k)-1]['words'] if w['char_type_name']=='word']
def emit(a,b):
    wav=load(AU,a,b-a); H=320; C=20*50; X=2*50; F=len(wav)//H; out=[]
    if F<=C+X: rng=[(0,F)]
    else: rng=[(f,min(f+C,F)) for f in range(0,F,C)]
    if len(rng)>1 and rng[-1][1]-rng[-1][0]<100: rng[-2]=(rng[-2][0],F); rng.pop()
    with torch.inference_mode():
        for f0,f1 in rng:
            c0=max(0,f0-X); c1=min(F,f1+X); seg=wav[c0*H:min(len(wav),c1*H+80)]
            l=torch.log_softmax(mod(proc(seg.numpy(),sampling_rate=16000,return_tensors='pt').input_values).logits[0],-1)
            l=l[f0-c0:f0-c0+(f1-f0)]; out.append(l)
    return torch.cat(out).numpy()
def vit(em,ws,pen):
    toks=[];sp=[]
    for w in ws:
        st=len(toks); toks+=[vocab[c] for c in (norm(w,vocab) or 'ا')]; sp.append((st,len(toks))); toks.append(sep)
    S=len(toks); N=2*S+1; lab=np.full(N,blank); lab[1::2]=toks; T=em.shape[0]; nW=len(ws); NI=-1e9
    first=np.array([2*a+1 for a,b in sp]); ex=np.array([[2*b-1,2*b,2*b+1,2*b+2] for a,b in sp])   # last letter, blank, separator, blank
    skip=np.zeros(N,bool); skip[3::2]=lab[3::2]!=lab[1:-2:2]
    J=np.arange(nW)[:,None]; Mi=np.arange(nW)[None,:]; ok=(Mi>=J)&(Mi-J<=BACK)
    v=np.full(N,NI); v[0]=em[0,blank]; v[1]=em[0,lab[1]]; bp=np.zeros((T,N),np.int32); idx=np.arange(N)
    same=lab[first][:,None]==lab[ex[:,0]][None,:]
    for t in range(1,T):
        c1=np.concatenate(([NI],v[:-1])); c2=np.where(skip,np.concatenate(([NI,NI],v[:-2])),NI)
        b=v.copy(); p=idx.copy(); m=c1>b; b[m]=c1[m]; p[m]=idx[m]-1; m=c2>b; b[m]=c2[m]; p[m]=idx[m]-2
        if pen is not None:
            E=v[ex]; E1=E[:,1:]; q1=E1.argmax(1); e1=E1.max(1); e0=E[:,0]
            M=np.where(same,e1[None,:],np.maximum(e1,e0)[None,:]); M=np.where(ok,M,NI); mm=M.argmax(1); mv=M[np.arange(nW),mm]-pen
            for j in np.nonzero(mv>b[first])[0]:
                w=mm[j]; src=ex[w,1+q1[w]] if (same[j,w] or e1[w]>=e0[w]) else ex[w,0]; b[first[j]]=mv[j]; p[first[j]]=src
        v=b+em[t,lab]; bp[t]=p
    ends=ex[-1]; e=ends[v[ends].argmax()]; sc=float(v[e]); path=[e]
    for t in range(T-1,0,-1): e=bp[t,e]; path.append(e)
    path=path[::-1]; wo={}
    for i,(a,b) in enumerate(sp):
        for q in range(a,b): wo[2*q+1]=i
    vis=[]; pq=None
    for t,q in enumerate(path):
        if q in wo:
            i=wo[q]
            new=not vis or vis[-1][0]!=i or (q==2*sp[i][0]+1 and pq!=q and pq not in(q-1,))   # word restart
            if new: vis.append([i,t,t+1])
            vis[-1][2]=t+1
        pq=q
    return sc,vis
def heard(em):
    o=[];p=None
    for i in em.argmax(1).tolist():
        if i!=p and i!=blank: o.append(inv[i])
        p=i
    return ''.join(o).replace('|',' ')
keys=sorted([k for k in A if k.isdigit()],key=int); R={}; fixed=[]; residual=[]
for x,k in enumerate(keys):
    if only and k not in only: 
        if k in OLD: R[k]=OLD[k]
        continue
    p=A[k].get('pre',0); tt=A[k]['t'][p:]; ws=W(k); a=max(0,tt[0][0]-(0.3 if not p else 0.05))
    if x: a=max(a,A[keys[x-1]]['t'][-1][1]) if A[keys[x-1]]['t'][-1][1]<tt[0][0] else a
    b=A[keys[x+1]]['t'][0][0]-0.02 if x+1<len(keys) else tt[-1][1]+1.5
    b=max(b,tt[-1][1]+0.02)
    try:
        em=emit(a,b); s1,vis=vit(em,ws,PEN); rep=[]
        if any(q[0]!=i for i,q in enumerate(vis)):
            s0,_=vit(em,ws,None); jumps=[(vis[i-1][0]+1,vis[i][0]+1) for i in range(1,len(vis)) if vis[i][0]<=vis[i-1][0]]
            extra=len(vis)-len(ws); L=sum(len(norm(ws[q[0]],vocab)) for q in vis)-sum(len(norm(w,vocab)) for w in ws); per=(s1-s0+PEN*len(jumps))/max(1,L)
            f=lambda z: round(a+z/50,3)
            seen={}
            for i,t0,t1 in vis: seen.setdefault(i,[]).append([f(t0),f(t1)])
            assert len(seen)==len(ws)
            old=[e[0] for e in OLD.get(k,[])]
            for i in range(len(ws)): A[k]['t'][p+i]=seen[i][0]
            rep=sorted([[i+1,*z] for i in seen for z in seen[i][1:]],key=lambda e:e[1]); R[k]=rep
            same=sorted(e[0] for e in rep)==sorted(old)
            fixed.append([k,('WEAK ' if per<3 else '')+('same' if same else 'NEW' if not old else 'CHANGED'),jumps,[e[0] for e in rep],old,round(s1-s0,1),round(per,2),[rep[0][1],rep[-1][2]]]); print('REP',*fixed[-1],flush=True)
        elif OLD.get(k): fixed.append([k,'DROPPED',[],[],[e[0] for e in OLD[k]],0,0,[]]); print('REP',*fixed[-1],flush=True)
        exp=pl(''.join(norm(ws[q[0]],vocab) for q in vis)); h=heard(em); H=pl(h); bad=[]
        for op,i1,i2,j1,j2 in difflib.SequenceMatcher(None,exp,H,autojunk=False).get_opcodes():
            if op!='equal' and abs((j2-j1)-(i2-i1))>=4: bad.append([op,exp[i1:i2],H[j1:j2]])
        if bad: residual.append([k,round(a,1),round(b,1),bad,h]); print('RESIDUAL',*residual[-1],flush=True)
        # words still stretched over 5 s are listed too: a long madd is normal, a hidden restart is not
        for i,(u,z) in enumerate(A[k]['t'][p:]):
            if z-u>6: print('LONG',k,i+1,ws[i],round(u,1),round(z,1),flush=True)
    except Exception as ex_:
        residual.append([k,'error',repr(ex_)[:200]]); print('RESIDUAL',*residual[-1],flush=True)
if not only:
    A['_repfix']=2
    json.dump(A,open(f'{O}/s{s}_align.json','w')); json.dump(R,open(f'{O}/s{s}_rep.json','w'))
    json.dump(dict(fixed=fixed,residual=residual),open(f'{O}/s{s}_repfix.json','w'),ensure_ascii=False)
print('DONE',n,'repeats',len(fixed),'residual',len(residual))
