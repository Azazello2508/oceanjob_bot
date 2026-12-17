import re, sys, os, time
sys.path.insert(0, os.getcwd())
import bot
PAT = re.compile(r'href="(/en/job-posting/(\d+)/[^"]+)"', re.S)
ids = {}
for p in range(1, 48):
    t = bot.http_get(f"https://jobs.tospeople.com/en?page={p}", timeout=30).text
    for h, n in PAT.findall(t): ids[int(n)] = h
    time.sleep(0.3)
print("IDS", len(ids))
for n in sorted(ids, reverse=True)[:120]:
    u = "https://jobs.tospeople.com" + ids[n]
    t = bot.http_get(u, timeout=30).text
    txt = bot.page_text(t) or re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t))
    dates = re.findall(r'"(?:datePosted|createdAt|created_at|publishedAt|published_at)\\?"\s*:\s*\\?"([^"\\]+)', t)[:2]
    hit = re.search(r'brazil|heavy.?lift|3rd officer|third officer|3/o', txt, re.I)
    print(n, dates, ids[n][:80], "| HIT" if hit else "")
    if hit and re.search(r'brazil', txt, re.I) and re.search(r'heavy', txt, re.I):
        print("   >>>", txt[:1500])
    time.sleep(0.3)
