import os, sys, re, json, time, importlib.util
sys.path.insert(0, os.getcwd())
import bot, discover
from bs4 import BeautifulSoup
from datetime import datetime, timezone, timedelta
spec = importlib.util.spec_from_file_location("bot_old", "probe/bot_old.py"); old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
week = datetime.now(timezone.utc) - timedelta(days=7)
TURK = re.compile(r"turk|türk|istanbul|tuzla|izmir|mersin|samsun|black sea|karadeniz|sakarya|tpao|zabit|kaptan|gemi|denizci", re.I)

def posts(name, pages=3):
    url, out = f"https://t.me/s/{name}", []
    for _ in range(pages):
        r = bot.http_get(url, timeout=30)
        if r.status_code != 200: break
        pg = BeautifulSoup(r.text, "html.parser"); ms = pg.select("div.tgme_widget_message[data-post]")
        if not ms: break
        for m in ms:
            b, t = m.select_one("div.tgme_widget_message_text"), m.select_one("time[datetime]")
            if b and t: out.append((datetime.fromisoformat(t["datetime"]), b.get_text("\n", strip=True), m["data-post"], str(b)))
        url = f"https://t.me/s/{name}?before={min(bot.num(m['data-post']) for m in ms)}"
    return out

print("=== 1. Турецкие каналы")
for n in ["denizcilim", "elektroteknikofficer", "viramaritime", "BeykozDenizcilerDernegi"]:
    ps = posts(n, 4); wk = [p for p in ps if p[0] >= week]; j = [p for p in wk if bot.wanted(p[1])]
    print(f"{n}: за неделю {len(wk)}, подходят {len(j)} (было {sum(old.wanted(p[1]) for p in wk)}), офф {sum(bot.is_offshore(p[1]) for p in j)}")
    for p in j[:25]: print("   ✔", p[0].strftime("%d.%m"), p[1][:150].replace("\n", " | "))
    for p in [p for p in wk if p not in j][:12]: print("   ✘", p[1][:110].replace("\n", " | "))
print("=== 3. Сайты")
for u in ["https://orfadder.org/job-category/birinci-zabit/", "https://orfadder.org/is-ara/", "https://dynpostraining.com/job-openings/",
          "https://dynpostraining.com/?feed=job_feed", "https://maritimejobfinder.com/tr/jobs/dp-operator", "https://maritimejobfinder.com/jobs?type=offshore"]:
    try: r = bot.http_get(u, timeout=30)
    except Exception as e: print(u, "ERR", e); continue
    pg = BeautifulSoup(r.text, "html.parser")
    links = [(a.get_text(" ", strip=True), a.get("href")) for a in pg.select("a[href]")]
    rank = [l for l in links if l[0] and (bot.wanted(l[0]) or re.search(r"zabit|kaptan|dpo|offshore|psv|ahts", l[0], re.I))]
    print(f"{u}: {r.status_code} {len(r.text)}Б ссылок {len(links)}")
    for l in rank[:12]: print("   ", l[0][:110], "->", (l[1] or "")[:90])
    for it in re.findall(r"<item>.*?<title>(.*?)</title>.*?<pubDate>(.*?)</pubDate>", r.text, re.S)[:10]: print("   rss", it)
print("=== 4. Все подключённые каналы: что даёт новое распознавание (турецкие должности)")
gain, tr_total = [], 0
for n in bot.CHANNELS:
    try: ps = posts(n, 2)
    except Exception: continue
    for p in ps:
        if p[0] < week: continue
        if TURK.search(p[1]): tr_total += 1
        if bot.wanted(p[1]) and not old.wanted(p[1]): gain.append((n, p[1][:150].replace("\n", " | ")))
        if old.wanted(p[1]) and not bot.wanted(p[1]): print("ПОТЕРЯН", n, p[1][:100])
print("постов про Турцию/Чёрное море за неделю в подключённых каналах:", tr_total)
print("новых подходящих:", len(gain))
for g in gain[:40]: print("  +", g)
