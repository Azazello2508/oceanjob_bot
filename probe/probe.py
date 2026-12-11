import requests, re, time
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
for u,pat in [(f"https://www.rigzone.com/oil/jobs/search/?sk={q}",r"/oil/jobs/postings/\d+_") for q in ["ahts","psv","survey+vessel","second+mate","2nd+officer","third+officer"]]+[
   ("https://t.me/s/OffshoreCrewJobs",r"t\.me/OffshoreCrewJobs/\d+"),("https://t.me/s/ALPHACREW",r"t\.me/ALPHACREW/\d+"),("https://t.me/s/Sea_format",r"t\.me/Sea_format/\d+")]:
    try:
        r=requests.get(u,headers=H,timeout=30); s=BeautifulSoup(r.text,"html.parser")
        if "t.me" in u:
            msgs=s.select(".tgme_widget_message_text"); dates=[t["datetime"][:10] for t in s.select("time[datetime]")]
            print("=====",u,r.status_code,len(msgs),"dates",dates[-3:] if dates else None)
            for m in msgs[-6:]: print("   ", " ".join(m.get_text(" ").split())[:110])
        else:
            t=[" ".join(a.get_text(" ").split())[:80] for a in s.find_all("a",href=True) if re.search(pat,a["href"])]
            print("=====",u,r.status_code,len(t)); [print("   ",x) for x in list(dict.fromkeys(t))[:10]]
    except Exception as e: print(u,"ERR",e)
    time.sleep(2)
