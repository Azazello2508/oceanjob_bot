import re, sys, time, requests, datetime as dt
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
known = set(open("probe/known.txt").read().split())
SRC = ["https://ariacrew.com/eng/blog/career-at-sea/telegram-kanaly-s-vakansiyami-dlya-moryakov-offshore-merchant-tanker-i-yacht-jobs-1154",
       "https://jobmarineman.com/marine-log/telegram-channels-for-seafarers-seafarer-job-vacancies-on-telegram",
       "https://telegramadsarchive.com/channels/shipjobsindia", "https://telegramadsarchive.com/channels/balticcareer",
       "https://t.me/s/MCHUpdate", "https://ariacrew.com/ru/promo/telegram"]
BAD = {"s", "share", "joinchat", "addstickers", "proxy", "iv", "c", "contact"}
cands = {}
for u in SRC:
    try: t = requests.get(u, headers=H, timeout=30).text
    except Exception as e: print("ERR", u, e); continue
    names = set(n.lower() for n in re.findall(r"(?:t\.me/|telegram\.me/)(?:s/)?([A-Za-z][\w]{3,31})", t)) | \
            set(n.lower() for n in re.findall(r"(?<![\w.])@([A-Za-z][\w]{4,31})", t))
    names -= BAD
    print("SRC", u[:90], len(t), "names", len(names))
    for n in names: cands.setdefault(n, set()).add(u[:40])
new = [n for n in cands if n not in known]
print("candidates", len(cands), "new", len(new))
W = re.compile(r"chief (officer|mate)|ch\.? ?off|c/o\b|2nd (officer|mate)|second (officer|mate)|2/o\b|\bdpo\b|sdpo|jdpo|dp ?trainee|старп|помощник|offshore|ahts|\bpsv\b|\bsov\b|\bcsov\b", re.I)
OFF = re.compile(r"offshore|ahts|\baht\b|\bpsv\b|\bsov\b|\bcsov\b|\bdp\s?[12]|\bdpo\b|jack.?up|mpsv|errv|dsv|оффшор", re.I)
JD = re.compile(r"jdpo|junior dpo|dp ?trainee|trainee dpo|3/o ?dpo|3rd officer ?/ ?dpo", re.I)
week = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)
for n in sorted(new):
    try: r = requests.get(f"https://t.me/s/{n}", headers=H, timeout=20)
    except Exception as e: print("CH", n, "ERR"); continue
    t = r.text
    if "tgme_widget_message_text" not in t: print("CH", n, "no-web"); time.sleep(0.5); continue
    posts = re.findall(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>.*?<time[^>]+datetime="([^"]+)"', t, re.S)
    recent = [(re.sub(r"<[^>]+>", " ", p), d) for p, d in posts if dt.datetime.fromisoformat(d) >= week]
    m = [p for p, d in recent if W.search(p)]
    title = re.search(r'<meta property="og:title" content="([^"]*)"', t)
    print("CH", n, "| posts", len(posts), "week", len(recent), "match", len(m), "off", sum(1 for p in m if OFF.search(p)),
          "jd", sum(1 for p in m if JD.search(p)), "|", title.group(1)[:50] if title else "")
    time.sleep(0.7)
