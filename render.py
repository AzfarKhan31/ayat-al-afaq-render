#!/usr/bin/env python3
# Fast renderer: capture only changed frames of the overlay, composite on a seamless bg loop, segment at juz starts.
import json, math, os, subprocess, sys, argparse, shutil
ap=argparse.ArgumentParser()
ap.add_argument('proj'); ap.add_argument('--loop',required=True); ap.add_argument('--loopdur',type=float,required=True)
ap.add_argument('--out',required=True); ap.add_argument('--seglen',type=float,default=120); ap.add_argument('--crf',default='22')
ap.add_argument('--keep',action='store_true'); ap.add_argument('--shard',type=int,default=-1); ap.add_argument('--nshards',type=int,default=1); ap.add_argument('--concat-only',action='store_true'); ap.add_argument('--preset',default='superfast')
a=ap.parse_args()
FPS=30; P=os.path.abspath(a.proj); HERE=os.path.dirname(os.path.abspath(__file__))
TL=json.load(open(P+'/timeline.json')); TOTAL=TL['total']; N=int(math.ceil(TOTAL*FPS))
work=a.out+'.work'; os.makedirs(work,exist_ok=True)
ivf=work+'/iv.json'
subprocess.run(['node',HERE+'/render.js',P+'/index.html','intervals',ivf],check=True)
IV=sorted(json.load(open(ivf)))
# need[k]: frame k differs from k-1
need=[False]*N; need[0]=True
for s,e in IV:
    a0=max(1,int(math.floor(s*FPS))); a1=min(N-1,int(math.ceil(e*FPS))+1)
    for k in range(a0,a1+1):
        if k<N and s<=k/FPS and e>(k-1)/FPS: need[k]=True
# segment boundaries
bd={0,N}
for j in TL['juz_starts']: bd.add(min(N,max(0,int(round(j['t']*FPS)))))
# never let one encode cross the background loop's restart (stream_loop restarts are very slow and break timestamps)
m_=1
while m_*a.loopdur*FPS < N: bd.add(int(math.ceil(m_*a.loopdur*FPS))); m_+=1
segs=[]; b=sorted(bd)
for i in range(len(b)-1):
    k0,k1=b[i],b[i+1]
    if k1<=k0: continue
    n=max(1,int(round((k1-k0)/(a.seglen*FPS))))
    for m in range(n): segs.append([k0+(k1-k0)*m//n, k0+(k1-k0)*(m+1)//n])
juzat={int(round(j['t']*FPS)):j['juz'] for j in TL['juz_starts']}
print('frames',N,'captures',sum(need),'segments',len(segs),flush=True)
meta=[]; cur=TL.get('juz0')
for si,(k0,k1) in enumerate(segs):
    if k0 in juzat: cur=juzat[k0]
    seg=f'{work}/seg{si:03d}.mp4'
    meta.append(dict(file=os.path.basename(seg),k0=k0,k1=k1,juz=cur))
    if os.path.exists(seg+'.ok'): continue
    if a.shard>=0 and si%a.nshards!=a.shard: continue
    if a.concat_only: raise SystemExit(f'missing segment {si}')
    fd=f'{work}/f{si:03d}'; shutil.rmtree(fd,ignore_errors=True); os.makedirs(fd)
    caps=[k for k in range(k0,k1) if need[k] or k==k0]
    with open(fd+'/times.txt','w') as f:
        for k in caps: f.write(f'k{k:07d} {k/FPS:.5f}\n')
    import time; T0=time.time()
    for _try in range(4):
        r_=subprocess.run(['node',HERE+'/render.js',P+'/index.html','shots',fd,fd+'/times.txt'])
        if r_.returncode==0 and all(os.path.exists(f'{fd}/k{k:07d}.png') for k in caps): break
        print('capture retry',si,_try,flush=True); time.sleep(20)
    else: raise SystemExit(f'capture failed seg {si}')
    T1=time.time()
    with open(fd+'/list.txt','w') as f:
        for i,k in enumerate(caps):
            nx=caps[i+1] if i+1<len(caps) else k1
            f.write(f"file 'k{k:07d}.png'\nduration {(nx-k)/FPS:.5f}\n")
        f.write(f"file 'k{caps[-1]:07d}.png'\n")
    off=(k0/FPS)%a.loopdur
    subprocess.run(['ffmpeg','-v','error','-y','-ss',f'{off:.3f}','-i',a.loop,
        '-f','concat','-safe','0','-i',fd+'/list.txt',
        '-filter_complex','[1:v]fps=30,format=rgba[o];[0:v]fps=30,tpad=stop_mode=clone:stop=30[b];[b][o]overlay=0:0:format=auto,format=yuv420p[v]',
        '-map','[v]','-frames:v',str(k1-k0),'-c:v','libx264','-crf',a.crf,'-preset',a.preset,'-g','60','-r','30',seg],check=True)
    open(seg+'.ok','w').close(); shutil.rmtree(fd)
    print('seg',si,k0,k1,len(caps),'cap',round(T1-T0),'enc',round(time.time()-T1),flush=True)
json.dump(dict(segs=meta,total=TOTAL,lead=TL['lead'],N=N),open(work+'/segs.json','w'),indent=1)
if a.shard>=0: print('shard done',a.shard,flush=True); sys.exit(0)
# full audio track aligned to timeline
aud=work+'/audio.m4a'
subprocess.run(['ffmpeg','-v','error','-y','-i',P+'/assets/recitation.mp3','-vn','-af',f"adelay={int(TL['lead']*1000)}:all=1,apad",
    '-t',f'{N/FPS:.3f}','-c:a','aac','-b:a','256k',aud],check=True)
with open(work+'/cat.txt','w') as f:
    for m in meta: f.write(f"file '{m['file']}'\n")
import time, re as _re
pr=subprocess.Popen(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',work+'/cat.txt','-i',aud,'-map','0:v','-map','1:a','-c','copy',a.out])
names=[m['file'] for m in meta]
while pr.poll() is None:
    time.sleep(0.5)
    try:
        op=[os.readlink(f'/proc/{pr.pid}/fd/{x}') for x in os.listdir(f'/proc/{pr.pid}/fd')]
    except Exception: continue
    cur_=[names.index(os.path.basename(o)) for o in op if os.path.basename(o) in names]
    if cur_:
        for nm in names[:min(cur_)]:
            fp=f'{work}/{nm}'
            if os.path.exists(fp): os.remove(fp)
assert pr.returncode==0, 'concat failed'
shutil.copy(work+'/segs.json',a.out+'.segs.json')
if not a.keep: shutil.rmtree(work)
print('done',a.out)
