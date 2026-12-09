import re, html, requests
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
for u in ["https://jobatsea.online/rss/all/","https://crewplanet.eu/v2/en/vacancies/feed/rss"]:
    t=requests.get(u,headers=UA,timeout=30).text
    items=re.findall(r"<item\b.*?</item>",t,re.S)
    print("\n###",u,len(items))
    print(items[0][:1500])
    E=re.compile(r"no (?:previous |prior )?offshore experience|cross[- ]?over|trainee|dp induction|dp basic|jdpo|junior|entry[- ]level|cadet|sponsored",re.I)
    for it in items:
        d=re.search(r"<description>(.*?)</description>",it,re.S); ti=re.search(r"<title>(.*?)</title>",it,re.S)
        dd=html.unescape(re.sub(r"<[^>]+>"," ",html.unescape(d.group(1) if d else "")))
        m=E.findall(dd)
        if m: print(" *",ti.group(1)[:90],"| desc",len(dd),"|",sorted(set(x.lower() for x in m)))
