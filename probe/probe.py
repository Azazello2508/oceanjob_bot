import requests, re, time
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
for u,slug in [("https://careers-page.com/linked4hr-human-resources-consultancies-llc","linked4hr-human-resources-consultancies-llc"),("https://careers-page.com/star-services-llc-2","star-services-llc-2"),("https://careers-page.com/wsmjobs","wsmjobs")]:
    r=requests.get(u,headers=H,timeout=30); s=BeautifulSoup(r.text,"html.parser")
    A=[a for a in s.find_all("a",href=True) if f"/{slug}/job/" in a["href"]]
    print("==",u,r.status_code,len(A))
    print("   first anchor:",A[0].decode()[:600] if A else None)
    seen=set()
    for a in A:
        if a["href"] in seen: continue
        seen.add(a["href"])
        p=a
        for _ in range(4):
            if len(p.get_text(" ",strip=True))>15: break
            p=p.parent
        print("    ",a["href"][-10:],"|"," ".join(p.get_text(" ").split())[:150])
    time.sleep(1)
