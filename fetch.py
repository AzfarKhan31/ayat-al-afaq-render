import json, os, sys, urllib.request, time
UA={"User-Agent":"Mozilla/5.0"}
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60))
        except Exception as e: time.sleep(2)
    raise
def surah(n):
    p=f"/home/user/workspace/qgen/cache/s{n:03d}.json"
    if os.path.exists(p): return json.load(open(p))
    verses=[]; page=1
    while True:
        d=get(f"https://api.quran.com/api/v4/verses/by_chapter/{n}?words=true&word_fields=text_qpc_hafs,text_uthmani&word_translation_language=en&translations=20&fields=text_qpc_hafs,text_uthmani&per_page=50&page={page}")
        verses+=d['verses']
        if not d['pagination'].get('next_page'): break
        page+=1
    ch=get(f"https://api.quran.com/api/v4/chapters/{n}?language=en")['chapter']
    out={"chapter":ch,"verses":verses}
    json.dump(out,open(p,'w'),ensure_ascii=False); return out
if __name__=="__main__":
    for a in sys.argv[1:]: s=surah(int(a)); print(a, s['chapter']['name_simple'], len(s['verses']))
