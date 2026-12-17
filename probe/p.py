import re, sys
sys.path.insert(0, ".")
import bot
from bs4 import BeautifulSoup
def show(u, f):
    try:
        r = bot.http_get(u, timeout=30); print("\n=====", u, r.status_code, len(r.text)); f(r.text)
    except Exception as e: print("\n=====", u, "ERR", e)
def bsm(h):
    s = BeautifulSoup(h, "html.parser")
    for a in s.find_all("a", href=re.compile("jobsdetail")):
        p = a
        for _ in range(6):
            p = p.parent
            if len(p.get_text(" ", strip=True)) > 60: break
        print("  CARD:", p.get_text(" | ", strip=True)[:300])
    print("  total links", len(s.find_all("a", href=re.compile("jobsdetail"))))
def txt(h):
    s = BeautifulSoup(h, "html.parser")
    t = s.get_text(" ", strip=True)
    i = t.find("Vessel")
    print(t[max(0,i-600):i+1200])
def gm(h):
    s = BeautifulSoup(h, "html.parser")
    for a in s.find_all("a", href=True):
        t=a.get_text(" ",strip=True)
        if re.search(r"(?i)officer|mate|master|vacanc", t+a["href"]): print("  ", t[:100], "|", a["href"][:150])
def ukr(h):
    s = BeautifulSoup(h, "html.parser")
    for sel in s.find_all("select"):
        opts=[o.get_text(strip=True)+"="+str(o.get("value")) for o in sel.find_all("option")]
        print("  SELECT", sel.get("name"), [o for o in opts if re.search(r"(?i)off|ahts|psv|supply|tug|dp", o)][:30])
    for a in s.find_all("a", href=re.compile(r"/en/vacancy/\d+"))[:15]:
        p=a.find_parent("tr") or a.parent
        print("  ROW:", p.get_text(" | ", strip=True)[:200])
show("https://www.bs-shipmanagement.com/careers-at-sea/", bsm)
show("https://careers.globalmarine.group/vacancies/vacancy-search-results.aspx", gm)
show("https://ukrcrewing.com.ua/en/vacancy/374032", txt)
show("https://ukrcrewing.com.ua/en/vacancy", ukr)
show("https://ukrcrewing.com.ua/en/agency/alpha_crew", ukr)
