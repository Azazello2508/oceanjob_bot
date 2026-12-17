import os, sys, re
sys.path.insert(0, os.getcwd())
import bot
from bs4 import BeautifulSoup
from datetime import datetime, timezone, timedelta
week = datetime.now(timezone.utc) - timedelta(days=7)
def posts(name, pages=3):
    url, out = f"https://t.me/s/{name}", []
    for _ in range(pages):
        try: r = bot.http_get(url, timeout=20)
        except Exception: break
        if r.status_code != 200: break
        ms = BeautifulSoup(r.text, "html.parser").select("div.tgme_widget_message[data-post]")
        if not ms: break
        for m in ms:
            b, t = m.select_one("div.tgme_widget_message_text"), m.select_one("time[datetime]")
            if b and t: out.append((datetime.fromisoformat(t["datetime"]), b.get_text("\n", strip=True), str(b)))
        url = f"https://t.me/s/{name}?before={min(bot.num(m['data-post']) for m in ms)}"
    return out
def show(n, ps):
    wk = [p for p in ps if p[0] >= week]
    tr = [p for p in wk if bot.wanted(p[1]) and bot.is_turkish({"title": p[1], "source": "Telegram: @" + n, "offshore": bot.is_offshore(p[1]) or bot.is_non_dp(p[1])}) and (bot.is_offshore(p[1]) or bot.is_non_dp(p[1]))]
    print(f"{n}: неделя {len(wk)}, подходят {sum(bot.wanted(p[1]) for p in wk)}, турецкий оффшор {len(tr)}")
    for p in tr[:8]: print("   🇹🇷", p[0].strftime("%d.%m"), p[1][:170].replace("\n", " | "))
    return wk
print("=== кандидаты")
cands = ["marinemanturkiye", "marineman_turkiye", "turkiyeoffshore", "offshoreturkiye", "turkeyoffshore", "offshore_turkey", "denizciler_is", "gemiadamiis",
         "denizcilikis", "romorkor", "turkishoffshore", "karadenizoffshore", "tugjobs", "offshorejobsturkey", "denizlink", "gemiadamiilan", "gemiadamlariisbulma",
         "denizciilanlari", "gemiilanlari", "denizcilikilan", "vira_maritime", "viramaritimetr", "gemipersoneliilan", "kaptanlar", "zabitler", "denizci_ilan",
         "seafarersturkey", "turkcrewing", "crewingturkey", "istanbulcrewing", "tuzlacrewing", "denizcilikkariyer", "dpoturkey", "sakaryagas"]
ment = {}
for n in cands:
    ps = posts(n, 2)
    if not ps: continue
    show(n, ps)
    for p in ps:
        for m in re.findall(r"(?:t\.me/|(?<![\w.])@)([A-Za-z][\w]{4,31})", p[2]): ment[m] = ment.get(m, 0) + 1
print("упоминания:", sorted(ment.items(), key=lambda x: -x[1])[:30])
print("=== подключённые каналы: турецкий оффшор за неделю")
tot = 0
for n in bot.CHANNELS:
    ps = posts(n, 2)
    wk = [p for p in ps if p[0] >= week]
    tr = [p for p in wk if bot.wanted(p[1]) and (bot.is_offshore(p[1]) or bot.is_non_dp(p[1])) and bot.is_turkish({"title": p[1], "source": "Telegram: @" + n, "offshore": True})]
    tot += len(tr)
    for p in tr[:5]: print("  ", n, p[0].strftime("%d.%m"), p[1][:170].replace("\n", " | "))
print("итого турецкий оффшор:", tot)
