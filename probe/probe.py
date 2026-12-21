import sys,re,json,time,concurrent.futures as cf;sys.path.insert(0,".")
import bot,discover,tguser
d=json.load(open("discover.json"))
known={c.lower() for c in bot.CHANNELS}|{c.lower() for c in tguser.USER_CHANNELS}|set(d["checked"])|set(d["notchan"])
known|={k.lower() for k in d["removed"]}|{k.lower() for k in json.dumps(d.get("user_chans","")).split('"') if k}
c=json.load(open("crewings.json"))["companies"]
tg={}; sites=[]
for k,v in c.items():
    for t in v.get("telegram",[]): tg.setdefault(t.lower().lstrip("@"),v.get("name") or k)
    if (v.get("off",0)>=1 or v.get("offshore_hint")) and v.get("website"): sites.append((v.get("off",0),v["website"],v.get("name") or k))
sites.sort(reverse=True)
def site_tg(s):
    out=set()
    for path in ["","/contacts","/contact","/contact-us"]:
        try:
            r=bot.http_get("https://"+s[1].strip("/")+path,timeout=15)
            if r.status_code!=200: continue
            for n in re.findall(r"(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z]\w{4,31})",r.text): out.add(n.lower())
        except Exception: pass
    return s,out
with cf.ThreadPoolExecutor(12) as ex:
    for s,out in ex.map(site_tg,sites):
        for n in out:
            if n not in ("share","joinchat","iv") : tg.setdefault(n,"site:"+s[1])
cands=[n for n in tg if n not in known]
print("directory+sites handles",len(tg),"new",len(cands))
res=[]
for n in cands:
    try: r=discover.check(bot,n)
    except Exception as e: r="ERR "+str(e)[:30]
    print("CHK",n,tg[n],r,flush=True)
    if isinstance(r,dict): res.append((r["jobs"],r["off"],n,tg[n],r))
    time.sleep(0.4)
print("TOP"); [print(x) for x in sorted(res,reverse=True)[:40]]
