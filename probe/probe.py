import sys,re,json;sys.path.insert(0,".")
import bot,discover
for n in ["VshipsOffshoreOpenings","More_Rabota","topcrewchannel","moshenniki_Jobatsea"]:
    try: print("CHK",n,discover.check(bot,n))
    except Exception as e: print("CHK",n,"ERR",e)
for u in ["https://tbc-shipmanagement.com/robots.txt","https://tbc-shipmanagement.com/offshore-fleet/","https://www.clyderecruit.com/robots.txt","https://www.clyderecruit.com/jobs/","https://tosea.me/robots.txt","https://tosea.me/en"]:
    try:
        r=bot.http_get(u,timeout=25); t=r.text
        print("==",u,r.status_code,len(t))
        if "robots" in u: print(t[:500]); continue
        from bs4 import BeautifulSoup
        p=BeautifulSoup(t,"html.parser")
        L=[(a.get_text(" ",strip=True)[:90],a["href"]) for a in p.select("a[href]")]
        good=[x for x in L if bot.wanted(x[0]) or re.search(r"officer|mate|dpo|\bab\b|deck",x[0],re.I)]
        print(len(L),len(good)); [print("  ",x) for x in good[:40]]
        print(re.findall(r"\d{1,2}[./]\d{1,2}[./]20\d\d|\d+ (?:days?|hours?) ago",t)[:15])
    except Exception as e: print("ERR",u,e)
