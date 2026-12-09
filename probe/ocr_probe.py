import os, sys, time, re
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
sys.path.insert(0, os.getcwd())
import bot, ocr
ocr.OCR_BUDGET = 400
for c in bot.CHANNELS[:40]:
    try:
        bot.get_channel(c)
    except Exception as e:
        pass
n = 0
for k, (d, t) in ocr._load().items():
    w = bot.wanted(t)
    if n < 45:
        print(f"=== {k} wanted={w} len={len(t)}\n{t[:300]}\n")
    n += 1
print("всего", n, "подходящих", sum(bot.wanted(t) for _, t in ocr._load().values()))
# Bing RSS
from urllib.parse import quote
for q in ["JDPO vacancy", "\"DP trainee\" vacancy", "junior DPO job offshore", "2nd officer DPO vacancy", "chief officer offshore vacancy"]:
    for extra in ["", '&filters=ex1%3a"ez1"']:
        u = f"https://www.bing.com/search?format=rss&q={quote(q)}{extra}"
        try:
            r = bot.http_get(u, timeout=30)
            items = re.findall(r"<item>.*?<title>(.*?)</title>.*?<link>(.*?)</link>", r.text, re.S)
            print("BING", q, extra[:10], r.status_code, len(r.text), len(items))
            for t, l in items[:6]:
                print("   ", t[:90], l[:110])
        except Exception as e:
            print("BING", q, "ошибка", e)
for u in ["https://html.duckduckgo.com/html/?q=JDPO+vacancy&df=d", "https://www.google.com/search?q=JDPO+vacancy&tbs=qdr:d"]:
    try:
        r = bot.http_get(u, timeout=30); print("OTHER", u[:40], r.status_code, len(r.text), r.text.count("result__a"))
    except Exception as e:
        print("OTHER", u, e)
