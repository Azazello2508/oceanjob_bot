import requests, re
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
slugs="seismic seismic-vessel cable-layer cable cable-ship pipelay pipe-layer multicat tug tugs crew-boat crew-transfer ctv fpso drillship drilling-rig jack-up-rig jackup liftboat wind wind-farm offshore-wind sov-vessel service-operation-vessel walk-to-work construction-vessel csv-vessel heavy-lift crane-vessel mpsv rov rov-vessel errv standby-vessel research-vessel survey-vessel hydrographic dp2 dp sdpo-jobs junior-dpo jdpo dp-trainee supply-vessel psv-vessel oil-gas barge deck-officers well-intervention accommodation flotel shuttle-tanker dredger dredging".split()
for sl in slugs:
    u="https://maritime-union.com/jobs/"+sl
    try:
        r=requests.get(u,headers=H,timeout=30)
        if r.status_code!=200: print(sl,r.status_code); continue
        s=BeautifulSoup(r.text,"html.parser")
        t=[" ".join(a.get_text(" ").split())[:70] for a in s.find_all("a",href=True) if re.search(r"/job/\d+",a["href"])]
        print("=====",sl,len(t)); [print("   ",x) for x in t[:8]]
    except Exception as e: print(sl,"ERR",e)
