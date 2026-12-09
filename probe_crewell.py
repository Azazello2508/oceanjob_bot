import os, re, sys
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
import bot
for url in bot.CREWELL_URLS + ["https://crewell.net/en/vacancies/", "https://crewell.net/en/"]:
    try:
        r = bot.http_get(url, timeout=30)
        t = r.text
        print("====", url, r.status_code, r.url, len(t))
        hrefs = re.findall(r'href="([^"]+)"', t)
        vac = [h for h in hrefs if "vacanc" in h]
        print("vacancy-like hrefs:", len(vac), vac[:25])
        print("numeric:", sorted(set(re.findall(r"/vacancies/(\d+)", t)))[-10:])
        print("other id-like:", sorted(set(re.findall(r"/vacanc\w*/[\w-]*?(\d{5,})", t)))[-10:])
        i = t.find("Chief")
        print("snippet:", re.sub(r"\s+", " ", t[max(0, i-1500):i+1500]))
    except Exception as e:
        print("ERR", url, e)
try:
    print("get_crewell ->", len(bot.get_crewell()), bot.get_crewell()[:3])
except Exception as e:
    print("get_crewell ERR", e)
