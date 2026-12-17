import re, sys, os, time
sys.path.insert(0, os.getcwd())
import bot
t = bot.http_get("https://jobs.tospeople.com/en", timeout=30).text
i = t.find('/en/job-posting/'); a = t.rfind('<a', 0, i); j = t.find('</a>', i)
print("CARD", re.sub(r'class="[^"]*"', '', t[a:j+4])[:2500])
PAT = re.compile(r'href="(/en/job-posting/(\d+)/[^"]+)"', re.S)
ids = {}
for p in range(1, 48):
    tt = bot.http_get(f"https://jobs.tospeople.com/en?page={p}", timeout=30).text
    for h, n in PAT.findall(tt): ids[int(n)] = h
for n in sorted(ids, reverse=True)[120:]:
    tt = bot.http_get("https://jobs.tospeople.com" + ids[n], timeout=30).text
    txt = re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',tt))
    if re.search(r'bra[sz]il', txt, re.I) and re.search(r'heavy|hlv', txt, re.I): print("FOUND", n, ids[n])
    if re.search(r'3rd officer dpo|3/o dpo|third officer dpo', txt, re.I): print("3ODPO", n, ids[n])
    time.sleep(0.2)
print("DONE")
