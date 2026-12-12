import requests, re, time
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def show(u,pat,n=25,nav=None):
    try:
        r=requests.get(u,headers=H,timeout=30); s=BeautifulSoup(r.text,"html.parser")
        L=[(" ".join(a.get_text(" ").split())[:100],a["href"][:90]) for a in s.find_all("a",href=True) if re.search(pat,a["href"])]
        L=[x for x in dict.fromkeys(L) if x[0]]
        print(f"== {u} {r.status_code} {len(r.text)} n={len(L)}")
        for x in L[:n]: print("    ",x[0],"|",x[1])
        if nav:
            N=sorted(set(a["href"] for a in s.find_all("a",href=True) if re.search(nav,a["href"])))
            print("   NAV:",N[:60])
    except Exception as e: print("==",u,"ERR",str(e)[:100])
    time.sleep(1.5)
show("https://ukrcrewing.com.ua/en/vacancies",r"/vacancy/\d+",25,r"vacanc|fleet|type|rank|vessel")
show("https://crewell.net/ru/vacancies/",r"/vacancies/\d+",10)
show("https://crewell.net/ua/vacancies/?page=2",r"/vacancies/\d+",10)
show("https://www.seajobs.ru/ru/vacancies?rank=4",r"vacanc",15,r"rank=|vessel|type=")
