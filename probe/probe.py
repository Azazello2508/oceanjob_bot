import requests, re
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
def get(u):
    r=requests.get(u,headers=H,timeout=30); print("=====",u,r.status_code,len(r.text)); return BeautifulSoup(r.text,"html.parser")
s=get("https://careers.briggsmarine.com/vacancies")
for a in s.find_all("a",href=True):
    if "/job/" in a["href"] or "page" in a["href"]: print("  ",a["href"][:80],"|"," ".join(a.get_text(" ").split())[:100])
s=get("https://careers.briggsmarine.com/job/964397")
print(" ".join(s.get_text(" ").split())[:1500])
s=get("https://manning.cosulich.com/all-rank-jobs")
for a in s.find_all("a",href=True):
    t=" ".join(a.get_text(" ").split())
    if re.search(r"officer|mate|dpo|master",t,re.I): print("  ",t[:60],"|",a["href"][:120])
s=get("https://www.northlinkferries.co.uk/support/job-opportunities/vessel/")
txt=" ".join(s.get_text(" ").split()); i=txt.find("Vessel Based Jobs"); print(txt[i:i+1500])
for a in s.find_all("a",href=True):
    if re.search(r"job|vacanc|apply|career",a["href"],re.I): print("  ",a["href"][:120])
