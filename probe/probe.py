import requests, re, time
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
names="drillingmarinejobs drilling_marine_jobs DrillingMarineJobs drillingandmarinejobs drilling_and_marine_jobs DrillingAndMarineJobs drillingmarine drilling_marine drillingjobs drilling_jobs DrillingJobs marinedrillingjobs marine_drilling_jobs offshoredrillingjobs offshore_drilling_jobs drilling_marine_job drillingmarinejob dmjobs dm_jobs drillingandmarine drilling_n_marine drillmarinejobs rigjobs rig_jobs oilrigjobs drillingvacancies drilling_vacancies".split()
for n in names:
    try:
        r=requests.get("https://t.me/"+n,headers=H,timeout=20); s=BeautifulSoup(r.text,"html.parser")
        t=s.select_one(".tgme_page_title"); ex=s.select_one(".tgme_page_extra")
        if not t: continue
        print("=====",n,"|"," ".join(t.get_text(" ").split()),"|",ex.get_text(" ",strip=True) if ex else "")
        r2=requests.get("https://t.me/s/"+n,headers=H,timeout=20); s2=BeautifulSoup(r2.text,"html.parser")
        msgs=s2.select(".tgme_widget_message_text"); dates=[x["datetime"][:10] for x in s2.select("time[datetime]")]
        print("   preview msgs",len(msgs),"last dates",dates[-3:])
        for m in msgs[-5:]: print("     ", " ".join(m.get_text(" ").split())[:140])
    except Exception as e: print(n,"ERR",e)
    time.sleep(0.5)
