# Зонд новых источников: открывает страницы на серверах GitHub и печатает, что нашёл.
import re, sys, time, html
import requests
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}
RANK = re.compile(r"chief\s*(?:officer|mate)|\bC/?O\b|2nd\s*(?:officer|mate)|second\s*(?:officer|mate)|\bj?dpo\b|dp\s*(?:trainee|basic|induction)|старпом|старш\w+ помощ|второй помощ|2-?й помощ", re.I)
OFF = re.compile(r"\b(psv|ahts|osv|sov|csov|mpsv|dsv|clv|dp\s*[123]|offshore|оффшор|jack-?up|w2w|ctv|ervv|errv)\b", re.I)

def get(u):
    try:
        r = requests.get(u, headers=UA, timeout=25)
        return r.status_code, r.text, r.url
    except Exception as e:
        return "ERR " + type(e).__name__, "", u

def site(u):
    st, t, final = get(u)
    links = set(re.findall(r'href="([^"#]+)"', t))
    txt = html.unescape(re.sub(r"<[^>]+>", " ", t))
    ranks = RANK.findall(txt); off = OFF.findall(txt)
    print(f"\n### {u}\n  status={st} size={len(t)} final={final} links={len(links)} rank_hits={len(ranks)} offshore_hits={len(off)}")
    if "<item" in t or "<entry" in t:
        items = re.findall(r"<(?:item|entry)\b.*?</(?:item|entry)>", t, re.S)
        print(f"  RSS items={len(items)}")
        for it in items[:40]:
            ti = re.search(r"<title>(.*?)</title>", it, re.S); li = re.search(r"<link[^>]*>(.*?)</link>|<link[^>]*href=\"([^\"]+)", it, re.S)
            d = re.search(r"<(?:pubDate|updated|published)>(.*?)<", it)
            print("    *", html.unescape((ti.group(1) if ti else "")).strip()[:110], "|", (d.group(1) if d else "")[:22], "|", (li.group(1) or li.group(2) if li else "")[:90])
    jobish = [l for l in links if re.search(r"job|vacanc|career|position|stilling|vacature|/\d{3,}", l, re.I)]
    for l in sorted(jobish)[:25]:
        print("   ", l[:150])
    m = re.findall(r'[^.<>\n]{0,60}(?:' + RANK.pattern + r')[^<>\n]{0,80}', txt, re.I)
    for s in m[:8]:
        print("   >", " ".join(s.split())[:160])

def tg(name):
    st, t, final = get(f"https://t.me/s/{name}")
    posts = re.findall(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', t, re.S)
    dates = re.findall(r'datetime="([^"]+)"', t)
    title = re.search(r'<meta property="og:title" content="([^"]*)"', t)
    subs = re.search(r'<span class="counter_value">([^<]+)</span>\s*<span class="counter_type">subscribers', t)
    texts = [html.unescape(re.sub(r"<[^>]+>", " ", p)) for p in posts]
    rk = sum(1 for x in texts if RANK.search(x)); of = sum(1 for x in texts if OFF.search(x))
    both = sum(1 for x in texts if RANK.search(x) and OFF.search(x))
    print(f"TG {name:28} st={st} title={title.group(1)[:40] if title else '-'!r} subs={subs.group(1) if subs else '-'} posts={len(posts)} "
          f"last={dates[-1][:10] if dates else '-'} first={dates[0][:10] if dates else '-'} rank={rk} offshore={of} both={both}")
    for x in texts:
        if RANK.search(x) and OFF.search(x):
            print("      >", " ".join(x.split())[:170]); break

mode = sys.argv[1]
for line in open(sys.argv[2], encoding="utf-8"):
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    (tg if mode == "tg" else site)(line)
    time.sleep(1.5)
