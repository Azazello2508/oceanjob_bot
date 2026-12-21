import sys,re,json,collections,time;sys.path.insert(0,".")
import bot,discover,tguser
from bs4 import BeautifulSoup
d=json.load(open("discover.json"))
known={c.lower() for c in bot.CHANNELS}|{c.lower() for c in tguser.USER_CHANNELS}|set(d["checked"])|set(d["notchan"])
known|={k.lower() for k in (d["removed"] if isinstance(d["removed"],list) else d["removed"])}
known|={k.lower() for k in json.dumps(d.get("user_chans","")).split('"') if k}
BAD=re.compile(r"bot$|admin|manager|hr|recruit|_ua$|^[a-z]+_[a-z]+$",re.I)
cnt=collections.Counter(); where=collections.defaultdict(set); fwd=collections.Counter()
for ch in bot.CHANNELS:
    url=f"https://t.me/s/{ch}"
    for _ in range(3):
        try: t=bot.http_get(url,timeout=25).text
        except Exception as e: break
        p=BeautifulSoup(t,"html.parser"); msgs=p.select("div.tgme_widget_message[data-post]")
        if not msgs: break
        for m in msgs:
            box=m.select_one("div.tgme_widget_message_text")
            s=(box.get_text(" ") if box else "")+" "+" ".join(a.get("href","") for a in (box.select("a[href]") if box else []))
            for n in set(re.findall(r"(?:@|t\.me/)([A-Za-z]\w{4,31})",s)):
                n=n.lower()
                if n in known or n==ch.lower() or n in ("joinchat","share","iv","s"): continue
                cnt[n]+=1; where[n].add(ch)
            f=m.select_one("a.tgme_widget_message_forwarded_from_name[href]")
            mm=re.search(r"t\.me/([A-Za-z]\w{3,31})",f["href"]) if f else None
            if mm and mm.group(1).lower() not in known: fwd[mm.group(1).lower()]+=1
        url=f"https://t.me/s/{ch}?before={min(bot.num(m['data-post']) for m in msgs)}"
print("channels scanned",len(bot.CHANNELS))
print("FWD",fwd.most_common(30))
extra="seafarers_employment_news worldwidecrewing1 global_crew_service maritimevacansiess seaworkfree tankerjobatsea xaricde_gemi_is_elani the_first_nautical denizciturkiye fly_job_vacancies_gcc seavest starpomovich sea_service_agent prusmarine drydockcrew salvage_and_wreck seaformat".split()
cands=[n for n,_ in fwd.most_common(30)]+extra+[n for n,c in cnt.most_common(400) if len(where[n])>=2 or c>=3]
seen=set(); res=[]
for n in cands:
    if n in seen or n in known: continue
    seen.add(n)
    if len(seen)>90: break
    try: r=discover.check(bot,n)
    except Exception as e: r=str(e)[:40]
    print("CHK",n,cnt[n],len(where[n]),fwd[n],r,flush=True)
    if isinstance(r,dict): res.append((r["jobs"],n,r))
    time.sleep(0.5)
print("TOP"); [print(x) for x in sorted(res,reverse=True)[:30]]
