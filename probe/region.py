import re, sys, json, time, os
sys.path.insert(0, os.getcwd())
from collections import Counter, defaultdict
from bs4 import BeautifulSoup
import bot
from datetime import datetime, timedelta, timezone

WAF = re.compile(r"\b(nigeria\w*|lagos|port\s*harcourt|onne|escravos|angola\w*|luanda|soyo|cabinda|ghana\w*|takoradi|equatorial\s+guinea|malabo|conakry|senegal\w*|dakar|sangomar|mauritania\w*|ivory\s+coast|abidjan|cameroon\w*|douala|gabon\w*|port[\s-]gentil|congo\w*|pointe[\s-]noire|namibia\w*|walvis|west\s+afri\w+|\bwaf\b|gulf\s+of\s+guinea|нигери\w*|ангол\w*|западн\w+\s+африк\w*)", re.I)
CAS = re.compile(r"(caspian|baku|azerbaijan\b|kazakhstan|aktau|atyrau|kashagan|tengiz|turkmen\w*|kuryk|shah\s+deniz|absheron|каспи\w*|баку\b|в\s+азербайджане|актау|атырау|туркмен\w*|bakı|xəzər|dənizçi)", re.I)
mode = sys.argv[1]
since = datetime.now(timezone.utc) - timedelta(days=7)

def chan_posts(name, pages=6):
    url = f"https://t.me/s/{name}"; out = []
    for _ in range(pages):
        try: h = bot.http_get(url, timeout=30).text
        except Exception as e: print("ERR", name, e); break
        s = BeautifulSoup(h, "html.parser"); msgs = s.select("div.tgme_widget_message[data-post]")
        if not msgs: break
        old = False
        for m in msgs:
            t = m.select_one("time[datetime]"); box = m.select_one("div.tgme_widget_message_text")
            if not t or not box: continue
            dt = datetime.fromisoformat(t["datetime"])
            if dt < since: old = True; continue
            links = [a["href"] for a in box.select("a[href]")]
            out.append((m["data-post"], box.get_text("\n", strip=True), links))
        if old: break
        url = f"https://t.me/s/{name}?before={min(bot.num(m['data-post']) for m in msgs)}"
    return out

if mode == "channels":
    names = [c for c in bot.CHANNELS] + sys.argv[2:]
    per = defaultdict(lambda: [0, 0, 0, 0]); cand = Counter(); ex = []
    for n in names:
        for post, text, links in chan_posts(n):
            w = WAF.search(text); c = CAS.search(text)
            if not (w or c): continue
            off = bot.is_offshore(text); ok = bot.wanted(text)
            k = 0 if w else 2
            per[n][k] += 1
            if ok and off: per[n][k + 1] += 1; ex.append((n, "WAF" if w else "CAS", (w or c).group(0), text[:160].replace("\n", " ")))
            for l in links + re.findall(r"(?<![\w.])@(\w{4,32})", text):
                m = re.search(r"t\.me/([A-Za-z]\w{3,31})", l)
                nm = m.group(1) if m else (l if not l.startswith("http") else None)
                if nm: cand[nm.lower()] += 1
    print("per channel [WAF all, WAF off+wanted, CAS all, CAS off+wanted]:")
    for n, v in sorted(per.items(), key=lambda x: -sum(x[1])): print(n, v)
    print("EXAMPLES"); [print(*e) for e in ex[:80]]
    print("CANDIDATES", cand.most_common(60))

if mode == "check":
    for n in sys.argv[2:]:
        ps = chan_posts(n, 4)
        tot = len(ps); w = sum(bot.wanted(t) for _, t, _ in ps); r = sum(bool(WAF.search(t) or CAS.search(t)) for _, t, _ in ps)
        ro = sum(bool((WAF.search(t) or CAS.search(t)) and bot.wanted(t) and bot.is_offshore(t)) for _, t, _ in ps)
        print("CHK", n, "posts7d", tot, "wanted", w, "region", r, "region+off+wanted", ro)
        for _, t, _ in ps:
            if bot.wanted(t): print("   ", t[:140].replace("\n", " "))

if mode == "sites":
    for u in sys.argv[2:]:
        try:
            r = bot.requests.get(u, timeout=30, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/120"})
            print("SITE", u, r.status_code, len(r.text))
            s = BeautifulSoup(r.text, "html.parser")
            for a in s.select("a[href]")[:400]:
                t = a.get_text(" ", strip=True)
                if re.search(r"officer|mate|dpo|captain|master|marine|vessel|offshore|deck|dəniz|kapitan|помощ|штурман|vacanc|vakans|job|career|seafar|crew|kategor|categor", t + a["href"], re.I):
                    print("   ", t[:90], "->", a["href"][:120])
            if "json" in r.headers.get("content-type", ""): print(r.text[:3000])
        except Exception as e: print("SITE", u, "ERR", e)
        time.sleep(2)
