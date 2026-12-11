import requests, re
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def soup(u):
    r=requests.get(u,headers=H,timeout=30); print("=====",u,r.status_code,len(r.text)); return BeautifulSoup(r.text,"html.parser")
# 1) category links
for u,pat in [("https://maritime-union.com/jobs",r"^/jobs/[\w-]+$|maritime-union\.com/jobs/[\w-]+$"),
              ("https://www.seacareer.com/offshore-jobs/",r"seacareer\.com/[\w-]+-jobs/?$|^/[\w-]+-jobs/?$"),
              ("https://gloap.net/en/vacancy/",r"/vacancy/f/"),
              ("https://oceancrew.org/vacancies/offshore",r"/vacancies/offshore/[\w-]+/?$"),
              ("https://www.martide.com/en/jobs/offshore-vessels",r"/jobs/offshore-vessels/[\w-]+$|/jobs/[\w-]+/[\w-]+$")]:
    try:
        s=soup(u); seen=set()
        for a in s.find_all("a",href=True):
            if re.search(pat,a["href"]) and a["href"] not in seen:
                seen.add(a["href"]); print("  ",a["href"][:100],"|"," ".join(a.get_text(" ").split())[:50])
    except Exception as e: print("ERR",e)
# 2) candidate pages: count job links
for u,pat in [("https://www.martide.com/en/jobs/offshore-vessels/chief-officer",r"/en/job/"),
              ("https://www.martide.com/en/jobs/offshore-vessels/second-officer",r"/en/job/"),
              ("https://maritime-union.com/jobs/survey",r"/job/\d+"),("https://maritime-union.com/jobs/dsv",r"/job/\d+"),
              ("https://maritime-union.com/jobs/osv",r"/job/\d+"),("https://maritime-union.com/jobs/csv",r"/job/\d+"),
              ("https://maritime-union.com/jobs/sov",r"/job/\d+"),("https://maritime-union.com/jobs/jack-up",r"/job/\d+"),
              ("https://maritime-union.com/jobs/aht",r"/job/\d+")]:
    try:
        s=soup(u); n=0
        for a in s.find_all("a",href=True):
            if re.search(pat,a["href"]) and n<12:
                print("  ",a["href"][:90],"|"," ".join(a.get_text(" ").split())[:90]); n+=1
    except Exception as e: print("ERR",e)
