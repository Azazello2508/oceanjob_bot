import sys;sys.path.insert(0,".")
import bot
from datetime import datetime,timedelta,timezone
from bs4 import BeautifulSoup
wk=datetime.now(timezone.utc)-timedelta(days=7)
for n in ["armatorcrewing","iqrew_management","osg_sm","ultramarinvacancies","asapcrewing"]:
    p=BeautifulSoup(bot.http_get(f"https://t.me/s/{n}",timeout=25).text,"html.parser")
    print("==",n)
    for m in p.select("div.tgme_widget_message[data-post]"):
        b=m.select_one("div.tgme_widget_message_text");t=m.select_one("time[datetime]")
        if b and t and datetime.fromisoformat(t["datetime"])>=wk:
            x=b.get_text(" ",strip=True)
            if bot.wanted(x): print(" ",t["datetime"][:10],x[:130])
