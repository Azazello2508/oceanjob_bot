import requests
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
r=requests.get("https://careers.briggsmarine.com/vacancies",headers=H,timeout=30)
s=BeautifulSoup(r.text,"html.parser")
n=0
for a in s.find_all("a",href=True):
    if "/job/" in a["href"] and n<2:
        print(a.decode()[:1500]); print("PARENT:", a.parent.name, a.parent.get("class")); n+=1
print("PAGINATION:", [x["href"] for x in s.find_all("a",href=True) if "page" in x["href"].lower()][:10])
import re; print("TOTAL:", re.findall(r"\d+\s+(?:vacancies|jobs|results)", r.text, re.I)[:5])
