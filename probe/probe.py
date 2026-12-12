import sys, os, re, time
sys.path.insert(0, os.getcwd())
import bot
from bs4 import BeautifulSoup
for n in ["wilhelmsen-wsm", "csm-baltija", "findseajobs.com"]:
    jobs = bot.get_site(n)
    print(f"SRC {n} jobs={len(jobs)}")
    for j in jobs[:25]: print("    ", j["title"][:100])
try:
    bot.SITES["x"] = {"pages": ["https://findajob.dwp.gov.uk/search?q=sdpo"], "pattern": r"/details/(\d+)", "base": ""}
    bot.get_site("x"); print("findajob: no error?!")
except Exception as e: print("findajob raises:", e)
def show(u, pat, n=15, nav=None):
    try:
        r = bot.http_get(u); s = BeautifulSoup(r.text, "html.parser")
        M = list(dict.fromkeys((a.get_text(" ", strip=True)[:90], a["href"][:110]) for a in s.find_all("a", href=True) if re.search(pat, a["href"])))
        print(f"== {u} {r.status_code} {len(r.text)} n={len(M)} | {s.title.get_text(strip=True)[:50] if s.title else ''}")
        for m in M[:n]: print("    ", m)
        if nav: print("    NAV", sorted(set(a["href"][:90] for a in s.find_all("a", href=True) if re.search(nav, a["href"])))[:80])
    except Exception as e: print("==", u, "ERR", e)
    time.sleep(1.5)
show("https://www.marinepublic.com/jobs/Offshore", r"/jobs/", 25, r"/jobs/[A-Z]")
show("https://findseajobs.com/vessels/96/", r"/seajobs/\d+\.html", 10)
show("https://findseajobs.com/seajobs/", r"/vessels/\d+|/tags/", 0, r"/vessels/\d+|/tags/\w+")
