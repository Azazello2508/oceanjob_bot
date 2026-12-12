import sys, os, re, time
sys.path.insert(0, os.getcwd())
import bot
from bs4 import BeautifulSoup
for n in ["wilhelmsen-wsm","csm-baltija","seafarerjobs.com","tschudishipmanagement.com","scm-crew.com","spinnaker-global.com","jandenul.com","ipspowerfulpeople.com","balticcareer.eu"]:
    site = bot.SITES[n]; u = site["pages"][0]
    r = bot.http_get(u); s = BeautifulSoup(r.text, "html.parser")
    A = s.find_all("a", href=True)
    M = [(a.get_text(" ", strip=True)[:70], a["href"][:90]) for a in A if re.search(site["pattern"], a["href"])]
    print(f"== {n} {r.status_code} {len(r.text)} anchors={len(A)} match={len(M)} title={s.title.get_text(strip=True)[:60] if s.title else ''}")
    for m in M[:8]: print("    M", m)
    if not M:
        H = sorted(set(a["href"][:90] for a in A))
        print("    HREFS", [h for h in H if not h.startswith("#")][:60])
        print("    TEXT", re.sub(r"\s+"," ",s.get_text(" "))[:400])
    time.sleep(1)
def show(u, pat, n=15):
    try:
        r = bot.http_get(u); s = BeautifulSoup(r.text, "html.parser")
        M = list(dict.fromkeys((a.get_text(" ", strip=True)[:80], a["href"][:100]) for a in s.find_all("a", href=True) if re.search(pat, a["href"])))
        print(f"== {u} {r.status_code} {len(r.text)} n={len(M)}")
        for m in M[:n]: print("    ", m)
    except Exception as e: print("==", u, "ERR", e)
    time.sleep(1)
show("https://findseajobs.com/tags/jdpo/", r"/seajobs/\d+\.html")
show("https://findseajobs.com/tags/dpo/", r"/seajobs/\d+\.html")
show("https://crewbase.pro/", r"job|vacanc")
show("https://crewbase.pro/jobs", r"/jobs?/")
show("https://www.tsmexp.com/vacancies.php", r"vacanc")
show("https://careers.boskalis.com/vacancy/2497/2nd-mate-dpo-6", r"/vacancy/\d+")
show("https://careers.boskalis.com/vacancies", r"/vacancy/\d+")
