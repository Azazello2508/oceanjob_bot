import requests, re
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
URLS=["https://www.briggsmarine.com/careers/vacancies/","https://careers.briggsmarine.com/","https://careers.briggsmarine.com/jobs",
"https://www.northlinkferries.co.uk/support/job-opportunities/vessel","https://manning.cosulich.com/all-rank-jobs",
"https://www.calmac.co.uk/careers","https://careers.calmac.co.uk/vacancies","https://oceaninfinity.com/careers/",
"https://www.careerbeacon.com/en/search?keywords=officer+dpo","https://www.karrierestart.no/ledig-stilling?q=styrmann"]
KW=re.compile(r"officer|mate|dpo|master|styrmann|deck",re.I)
for u in URLS:
    try:
        r=requests.get(u,headers=H,timeout=30)
        s=BeautifulSoup(r.text,"html.parser")
        print("=====",u,r.status_code,len(r.text),r.url)
        n=0
        for a in s.find_all("a",href=True):
            t=" ".join(a.get_text(" ").split())
            if KW.search(t) and n<25:
                print("  ",t[:90],"|",a["href"][:120]); n+=1
        if n==0: print("  TEXT:", " ".join(s.get_text(" ").split())[:400])
    except Exception as e: print("=====",u,"ERR",e)
