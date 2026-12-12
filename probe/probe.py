import requests, re, time, json
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def links(u,pat,n=40):
    try:
        r=requests.get(u,headers=H,timeout=30); s=BeautifulSoup(r.text,"html.parser")
        L=[(" ".join(a.get_text(" ").split())[:90],a["href"][:100]) for a in s.find_all("a",href=True) if re.search(pat,a["href"])]
        L=list(dict.fromkeys(L)); print(f"== {u} {r.status_code} {len(r.text)} n={len(L)}")
        for x in L[:n]: print("    ",x[0],"|",x[1])
        if not L: print("   TEXT:"," ".join(s.get_text(" ").split())[:300])
    except Exception as e: print("==",u,"ERR",str(e)[:100])
    time.sleep(1)
for p in (1,2,3): links(f"https://www.careers-page.com/linked4hr-human-resources-consultancies-llc?page={p}",r"/job/\w+",30)
links("https://careers-page.com/star-services-llc-2",r"/job/\w+",30)
try:
    r=requests.get("https://apply.workable.com/api/v1/widget/accounts/royal-ocean-marine",headers=H,timeout=30)
    j=r.json(); print("== royal-ocean-marine", r.status_code, len(j.get("jobs",[])))
    for x in j.get("jobs",[])[:30]: print("    ",x.get("title"),"|",x.get("country"),"|",x.get("published_on"))
except Exception as e: print("royal ERR",e)
links("https://vacancies.james-fisher.com/vacancies/vacancy-search-results.aspx",r"/vacancies/\d+/",60)
links("https://www.kintecglobal.com/jobs/",r"/job/",30)
links("https://www.oosinternational.com/careers/",r"career|job|vacanc",20)
links("https://www.maukerja.my/en/jobsearch/offshore-vessel-jobs",r"/job",20)
