import sys, os, re, time
sys.path.insert(0, os.getcwd())
import bot
from bs4 import BeautifulSoup
r = bot.http_get("https://careers-page.com/wsmjobs?page=1"); s = BeautifulSoup(r.text, "html.parser")
a = [x for x in s.find_all("a", href=True) if "/wsmjobs/job/" in x["href"]]
for x in a[:2]:
    p = x
    for i in range(4):
        p = p.parent
        print(f"--- parent{i} <{p.name} class={p.get('class')}> text={p.get_text(' | ', strip=True)[:200]}")
print("ANCHOR HTML:", str(a[0])[:600])
print("ANCHOR2 HTML:", str(a[1])[:600])
for u in ["https://pal-applicant.tschudishipmanagement.com/", "https://findseajobs.com/tags/"]:
    r = bot.http_get(u); s = BeautifulSoup(r.text, "html.parser")
    print("==", u, r.status_code, len(r.text), s.title.get_text(strip=True)[:80] if s.title else "")
    print("   ", sorted(set(x["href"] for x in s.find_all("a", href=True)))[:150])
