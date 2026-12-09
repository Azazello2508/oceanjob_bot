import os, re
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
import bot
from bs4 import BeautifulSoup
for k in ("martide.com", "scm-crew.com"):
    j = bot.get_site(k); print(k, "->", len(j)); [print("  ", x["id"], "|", x["title"], "|", x["url"]) for x in j[:15]]
print("crewell ->", len(bot.get_crewell()))
r = bot.http_get("https://www.seafarerjobs.com/hot-jobs")
for a in BeautifulSoup(r.text, "html.parser").find_all("a", href=re.compile(r"/hot-jobs/\d+"))[:6]:
    p = a
    for lvl in range(1, 6):
        p = p.parent
        txt = p.get_text(" | ", strip=True)
        print(lvl, p.name, p.get("class"), repr(txt[:300]))
    print("-----")
