import sys,re,json;sys.path.insert(0,".")
import bot,discover
from bs4 import BeautifulSoup
for u in ["https://tosea.me/","https://tosea.me/sitemap.xml"]:
    r=bot.http_get(u,timeout=25); t=r.text; print("==",u,r.status_code,len(t))
    locs=re.findall(r"<loc>([^<]*)",t); print(len(locs),locs[:30])
    p=BeautifulSoup(t,"html.parser"); L=[(a.get_text(" ",strip=True)[:90],a["href"]) for a in p.select("a[href]")]
    print(L[:60])
r=bot.http_get("https://t.me/s/VshipsOffshoreOpenings",timeout=25)
p=BeautifulSoup(r.text,"html.parser")
for m in p.select("div.tgme_widget_message[data-post]")[-12:]:
    b=m.select_one("div.tgme_widget_message_text"); t=m.select_one("time[datetime]")
    print(t["datetime"] if t else "", (b.get_text(" ",strip=True)[:160] if b else ""))
