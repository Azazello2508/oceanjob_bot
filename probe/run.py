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

print("=== 1. Турецкие каналы-кандидаты")
cands = ["DARGEBDenizcilik", "denizcilim", "elektroteknikofficer", "yatkariyer", "denizcilikilanlari", "gemiadamiilanlari",
         "denizcilik_is_ilanlari", "gemiadamlari", "turkishseafarers", "denizkariyer", "viramaritime", "gemipersoneli",
         "denizcilikgazetesi", "denizhaber", "turkcrew", "offshoreturkey", "gemiadamiisilanlari", "denizciler", "denizcilikhaber"]
seen, more = set(), {}
for n in cands:
    try:
        ps = posts(n, 3)
    except Exception as e:
        print(n, "ERR", e); continue
    if not ps: print(n, "— нет веб-страницы/пусто"); continue
    wk = [p for p in ps if p[0] >= week]
    j = [p for p in wk if bot.wanted(p[1])]
    print(f"{n}: постов {len(ps)} (с {min(p[0] for p in ps):%d.%m}), за неделю {len(wk)}, подходят {len(j)}, офф {sum(bot.is_offshore(p[1]) for p in j)}")
    for p in j[:6]: print("   ✔", p[0].strftime("%d.%m"), p[1][:160].replace("\n", " | "))
    for p in wk[:3]:
        if p not in j: print("   ✘", p[1][:120].replace("\n", " | "))
    for p in ps:
        for m in re.findall(r"(?:t\.me/|(?<![\w.])@)([A-Za-z][\w]{4,31})", p[3] + p[1]):
            if m.lower() not in {c.lower() for c in cands}: more[m] = more.get(m, 0) + 1
print("упоминания:", sorted(more.items(), key=lambda x: -x[1])[:40])
print("=== 2. второй круг")
for n, k in sorted(more.items(), key=lambda x: -x[1])[:25]:
    try:
        ps = posts(n, 2)
    except Exception as e:
        print(n, "ERR", e); continue
    if not ps: print(n, "—"); continue
    wk = [p for p in ps if p[0] >= week]; j = [p for p in wk if bot.wanted(p[1])]
    tr = sum(bool(TURK.search(p[1])) for p in wk)
    print(f"{n} (×{k}): за неделю {len(wk)}, подходят {len(j)}, турецких {tr}")
    for p in j[:3]: print("   ✔", p[1][:140].replace("\n", " | "))

print("=== 3. Сайты")
sites = ["https://maritimejobfinder.com/tr/jobs", "https://maritimejobfinder.com/jobs", "https://maritimejobfinder.com/tr/jobs/chief-officer",
         "https://viramaritime.com/is-ilanlari/ikinci-kaptan", "https://viramaritime.com/is-ilanlari/ucuncu-kaptan",
         "https://viramaritime.com/is-ilanlari/vardiya-zabiti", "https://viramaritime.com/jobs", "https://app.viramaritime.com/jobs",
         "https://altintasdenizcilik.com/is-ilanlari/", "https://www.adadenizcilik.com/is-ilanlari", "https://www.gemipersoneli.com/ilanlar.asp",
         "https://orfadder.org/is-ara/", "https://isinolsun.com/is-ilanlari/denizcilik-gemi", "https://www.kariyer.net/is-ilanlari/denizcilik",
         "https://www.secretcv.com/is-ilanlari/?k=gemi_adam%C4%B1", "https://denizlink.com/", "https://www.haberdenizde.com/denizde-kariyer/",
         "https://oceancrew.org/vacancies/offshore/full-crew"]
for u in sites:
    try:
        r = bot.http_get(u, timeout=30)
    except Exception as e:
        print(u, "ERR", e); continue
    pg = BeautifulSoup(r.text, "html.parser")
    links = [(a.get_text(" ", strip=True), a.get("href")) for a in pg.select("a[href]")]
    good = [l for l in links if l[0] and bot.wanted(l[0])]
    rank = [l for l in links if re.search(r"zabit|kaptan|officer|mate|dpo|gemici", l[0] or "", re.I)]
    print(f"{u}: {r.status_code} {len(r.text)}Б, ссылок {len(links)}, подходят {len(good)}, со словами должностей {len(rank)}")
    for l in (good or rank)[:8]: print("   ", l[0][:100], "->", (l[1] or "")[:90])
    try:
        rb = bot.http_get(re.match(r"https://[^/]+", u).group() + "/robots.txt", timeout=15)
        dis = [x for x in rb.text.splitlines() if x.lower().startswith("disallow")][:6] if rb.status_code == 200 else rb.status_code
        print("    robots:", dis)
    except Exception: pass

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
