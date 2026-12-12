import sys, os, re, time
sys.path.insert(0, os.getcwd())
import bot
from bs4 import BeautifulSoup
def show(u, pat, n=25, nav=None):
    try:
        r = bot.http_get(u); s = BeautifulSoup(r.text, "html.parser")
        M = list(dict.fromkeys((a.get_text(" ", strip=True)[:80], a["href"][:100]) for a in s.find_all("a", href=True) if re.search(pat, a["href"])))
        print(f"== {u} {r.status_code} {len(r.text)} n={len(M)}")
        for m in M[:n]: print("    ", m)
        if nav: print("    NAV", sorted(set(a["href"][:90] for a in s.find_all("a", href=True) if re.search(nav, a["href"])))[:100])
    except Exception as e: print("==", u, "ERR", e)
    time.sleep(1.5)
show("https://www.faststream.com/jobs", r"/job/", 30, r"/disciplines/|/jobs/|[?&]")
show("https://www.faststream.com/job/ab-uk-work-permit-863772", r"/job/|/disciplines/", 20)
show("https://www.faststream.com/jobs?keywords=work+permit", r"/job/", 25)
show("https://www.faststream.com/jobs/marine-jobs", r"/job/", 25)
show("https://www.faststream.com/disciplines/marine-jobs", r"/job/", 25)
