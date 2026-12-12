import requests, re, time, datetime
from bs4 import BeautifulSoup
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"en"}
RANK=re.compile(r"chief\s*(officer|mate)|c/o\b|2nd\s*(officer|mate)|second\s*(officer|mate)|2/o\b|\bdpo\b|jdpo|sdpo|dp\s*trainee|3rd\s*officer|старпом|старш\w+ помощ|2\s*пом|втор\w+ помощ",re.I)
OFF=re.compile(r"offshore|ahts|psv|dsv|osv|mpsv|errv|dp\s?2|dp\s?3|jack.?up|fpso|csov|sov\b|оффшор",re.I)
now=datetime.datetime.now(datetime.timezone.utc)
def chan(c):
    try:
        r=requests.get(f"https://t.me/s/{c}",headers=H,timeout=30); s=BeautifulSoup(r.text,"html.parser")
        title=(s.find("meta",property="og:title") or {}).get("content","")
        posts=s.select(".tgme_widget_message_wrap"); wk=rk=of=0
        for p in posts:
            t=p.find("time"); txt=(p.select_one(".tgme_widget_message_text") or p).get_text(" ")
            if not t: continue
            d=datetime.datetime.fromisoformat(t["datetime"])
            if (now-d).days<=7:
                wk+=1
                if RANK.search(txt): rk+=1; of+= bool(OFF.search(txt))
        print(f"CH {c:28} {r.status_code} posts={len(posts)} week={wk} rank={rk} off={of} | {title[:50]}")
    except Exception as e: print("CH",c,"ERR",str(e)[:80])
    time.sleep(1.5)
for c in ["jobatsealive","ariesnav","rabota_v_more4","offshoreoffer","ukrcrewingsgroup","sealander_crewing","skcrewing1","mariscrew_jobs","denmax_ua","tanker_jobs"]:
    chan(c)
# t.me ссылки в каталоге агентств ukrcrewing.com.ua
for u in ["https://ukrcrewing.com.ua/en/agency","https://ukrcrewing.com.ua/agency/georgian_crewing_service","https://ukrcrewing.com.ua/en/agency/ocean-force"]:
    try:
        r=requests.get(u,headers=H,timeout=30)
        L=sorted(set(re.findall(r"t\.me/([A-Za-z0-9_]{5,})",r.text)))
        A=sorted(set(re.findall(r"/agency/([a-z0-9_-]+)",r.text)))
        print("UK",u,r.status_code,len(r.text),"tme:",L[:40],"agencies:",len(A),A[:15])
    except Exception as e: print("UK",u,"ERR",e)
