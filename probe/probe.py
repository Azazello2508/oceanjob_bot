import sys, os, re, time, json, traceback
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.getcwd())
import bot
from bs4 import BeautifulSoup
LOG = []
orig = bot.http_get
def rec(url, **kw):
    try:
        r = orig(url, **kw); LOG.append((url, r.status_code, len(r.text))); return r
    except Exception as e:
        LOG.append((url, "ERR " + str(e)[:60], 0)); raise
bot.http_get = rec
def run(label, fn):
    LOG.clear(); t = time.time()
    try:
        jobs = fn(); err = ""
    except Exception as e:
        jobs = []; err = str(e)[:100]
    pages = " ".join(f"{s}/{n//1000}k" for u, s, n in LOG[:12])
    mine = sum(1 for j in jobs if bot.wanted(j.get("title", "")))
    print(f"SRC {label:28} jobs={len(jobs):3} {('ERR '+err) if err else ''} pages=[{pages}] {time.time()-t:.0f}s")
    for j in jobs[:3]: print("      ", j.get("title","")[:90])
run("crewell", bot.get_crewell)
run("ukrcrewing", bot.get_ukrcrewing)
run("companies", bot.get_companies)
for n in bot.SITES:
    run(n, lambda n=n: bot.get_site(n)); time.sleep(1)
now = datetime.now(timezone.utc)
print("CHANNELS", len(bot.CHANNELS))
for c in bot.CHANNELS:
    try:
        r = orig(f"https://t.me/s/{c}", timeout=30)
        s = BeautifulSoup(r.text, "html.parser")
        msgs = s.select("div.tgme_widget_message[data-post]")
        times = [datetime.fromisoformat(t["datetime"]) for t in s.select("time[datetime]")]
        last = max(times).strftime("%m-%d") if times else "-"
        wk = good = 0
        for m in msgs:
            t = m.select_one("time[datetime]"); b = m.select_one("div.tgme_widget_message_text")
            if not t: continue
            if now - datetime.fromisoformat(t["datetime"]) <= timedelta(days=7):
                wk += 1
                if b and bot.wanted(b.get_text(" ")): good += 1
        print(f"CH {c:28} {r.status_code} posts={len(msgs):2} last={last} week={wk:2} wanted={good:2}")
    except Exception as e:
        print(f"CH {c:28} ERR {str(e)[:60]}")
    time.sleep(1)
