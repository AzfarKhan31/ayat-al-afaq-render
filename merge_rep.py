import json,glob,sys
s=f'{int(sys.argv[1]):03d}'
for kind,new in (('rep',dict),('rep_log',list),('rep_confirm',list)):
    c=new(); fs=sorted(glob.glob(f'reps/**/s{s}_{kind}.json',recursive=True)); assert len(fs)==8,(kind,len(fs))
    for f in fs:
        d=json.load(open(f)); c.update(d) if new is dict else c.extend(d)
    json.dump(c,open(f's{s}_{kind}.json','w'),ensure_ascii=False)
    print(kind,len(c))
