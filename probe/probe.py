import requests, re, time
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def show(u,pat,n=20,nav=None):
    try:
        r=requests.get(u,headers=H,timeout=30); s=BeautifulSoup(r.text,"html.parser")
        L=[(" ".join(a.get_text(" ").split())[:100],a["href"][:110]) for a in s.find_all("a",href=True) if re.search(pat,a["href"])]
        L=list(dict.fromkeys(L))
        cf="CF" if "Just a moment" in r.text[:4000] else ""
        print(f"== {u} {r.status_code} {len(r.text)} {cf} n={len(L)}")
        for x in L[:n]: print("    ",x[0],"|",x[1])
        if nav:
            N=sorted(set(a["href"] for a in s.find_all("a",href=True) if re.search(nav,a["href"])))
            print("   NAV:",N[:80])
    except Exception as e: print("==",u,"ERR",str(e)[:100])
    time.sleep(2)
show("https://www.martide.com/en/jobs/offshore-vessels",r"/en/jobs/[\w-]+-\d+/?$",20,r"/en/jobs/offshore-vessels/")
show("https://www.martide.com/en/jobs/offshore-vessels/junior-officer",r"/en/jobs/[\w-]+-\d+/?$",20)
show("https://www.martide.com/en/jobs/offshore-vessels/chief-officer",r"/en/jobs/[\w-]+-\d+/?$",20)
show("https://www.martide.com/en/jobs/offshore-vessels/second-officer",r"/en/jobs/[\w-]+-\d+/?$",20)
show("https://www.martide.com/en/jobs/junior-officer",r"/en/jobs/[\w-]+-\d+/?$",20)
show("https://builtin.com/jobs?search=DPO",r"/job/",15)
show("https://builtin.com/jobs?search=chief+officer+vessel",r"/job/",15)
show("https://maritime-union.com/jobs/deck-officers",r"/job/\d+",20)
