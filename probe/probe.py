import sys, os, re, time, collections
sys.path.insert(0, os.getcwd())
import bot
from bs4 import BeautifulSoup
from datetime import datetime, timezone, timedelta
def show(u, pat, n=12, nav=None):
    try:
        r = bot.http_get(u); s = BeautifulSoup(re.sub(r"</?template[^>]*>", "", r.text), "html.parser")
        M = list(dict.fromkeys((a.get_text(" ", strip=True)[:90], a["href"][:110]) for a in s.find_all("a", href=True) if re.search(pat, a["href"])))
        print(f"== {u} {r.status_code} {len(r.text)} n={len(M)}")
        for m in M[:n]: print("    ", m)
        if nav: print("    NAV", sorted(set(a["href"][:90] for a in s.find_all("a", href=True) if re.search(nav, a["href"])))[:80])
    except Exception as e: print("==", u, "ERR", e)
    time.sleep(1.5)
show("https://careers-page.com/wsmjobs?page=1", r"/wsmjobs/job/\w+", 6)
show("https://www.careers-page.com/linked4hr-human-resources-consultancies-llc", r"/job/\w+", 20)
show("https://jobmarineman.com/vacancies/f-offshore-5", r"jobmarineman|^/", 40, r"vacanc")
show("https://shiplo.in/careers/chief-officer/", r".", 40)
# --- глубокий сбор упоминаний каналов
known = set(open("probe/known.txt").read().split())
cnt = collections.Counter(); where = collections.defaultdict(set)
SKIP = {"joinchat","share","proxy","addstickers","iv","s","c","socks","contact","addlist","boost"}
for c in bot.CHANNELS:
    url = f"https://t.me/s/{c}"
    for _ in range(3):
        try: r = bot.http_get(url, timeout=30)
        except Exception: break
        s = BeautifulSoup(r.text, "html.parser")
        msgs = s.select("div.tgme_widget_message[data-post]")
        if not msgs: break
        for m in msgs:
            for a in m.find_all("a", href=True):
                mm = re.search(r"t\.me/([A-Za-z]\w{3,31})(?:/|$|\?)", a["href"])
                if mm and mm.group(1).lower() not in SKIP: cnt[mm.group(1).lower()] += 1; where[mm.group(1).lower()].add(c)
            b = m.select_one("div.tgme_widget_message_text")
            if b:
                for mm in re.findall(r"@([A-Za-z]\w{3,31})", b.get_text(" ")):
                    cnt[mm.lower()] += 1; where[mm.lower()].add(c)
        url = f"https://t.me/s/{c}?before={min(bot.num(m['data-post']) for m in msgs)}"
        time.sleep(0.6)
cand = [(k, n) for k, n in cnt.most_common() if k not in known and not k.endswith("bot") and k != "".join(k)[:0]]
print("CANDIDATES", len(cand))
now = datetime.now(timezone.utc)
for k, n in cand[:70]:
    try:
        r = bot.http_get(f"https://t.me/s/{k}", timeout=30); s = BeautifulSoup(r.text, "html.parser")
        msgs = s.select("div.tgme_widget_message[data-post]")
        title = (s.find("meta", property="og:title") or {}).get("content", "")[:45]
        wk = good = off = 0
        for m in msgs:
            t = m.select_one("time[datetime]"); b = m.select_one("div.tgme_widget_message_text")
            if t and now - datetime.fromisoformat(t["datetime"]) <= timedelta(days=7):
                wk += 1
                if b and bot.wanted(b.get_text(" ")):
                    good += 1; off += bool(bot.is_offshore(b.get_text(" ")))
        print(f"C {k:28} men={n:3} from={len(where[k]):2} posts={len(msgs):2} week={wk:2} wanted={good:2} off={off:2} | {title}")
    except Exception as e: print("C", k, "ERR", str(e)[:50])
    time.sleep(0.8)
