import requests, re, time
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
KW=re.compile(r"officer|mate\b|dpo|master|deck",re.I)
for u in ["https://apply-now.serco.com/search/?q=officer","https://apply-now.serco.com/search/?q=shipboard",
          "https://apply-now.serco.com/services/rss/job/?locale=en_GB&keywords=shipboard",
          "https://rejobs.org/en/renewable-energy-jobs","https://rejobs.org/en/renewable-energy-jobs?search=master",
          "https://rejobs.org/en/offshore-wind-jobs","https://www.simplyhired.co.uk/search?q=ctv+master",
          "https://rejobs.org/en/renewable-energy-jobs/160038-master-ctv-windcat"]:
    try:
        r=requests.get(u,headers=H,timeout=30); print("=====",u,r.status_code,len(r.text),r.url)
        if "rss" in u:
            for t in re.findall(r"<title>(.*?)</title>",r.text)[:15]: print("   ",t[:100])
            continue
        s=BeautifulSoup(r.text,"html.parser"); n=0
        for a in s.find_all("a",href=True):
            t=" ".join(a.get_text(" ").split())
            if KW.search(t) and n<15: print("   ",t[:90],"|",a["href"][:110]); n+=1
        if n==0: print("  TEXT:"," ".join(s.get_text(" ").split())[:300])
    except Exception as e: print(u,"ERR",e)
    time.sleep(1)
