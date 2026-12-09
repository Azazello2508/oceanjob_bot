import os, re, sys, json, html
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
import bot
from bs4 import BeautifulSoup
j = bot.get_crewell()
print("get_crewell ->", len(j)); [print("  ", x) for x in j]
def anchors(url, rx, n=25):
    r = bot.http_get(url); print("##", url, r.status_code, len(r.text))
    for a in BeautifulSoup(r.text, "html.parser").find_all("a", href=True):
        if re.search(rx, a["href"]):
            print("   ", repr(a["href"]), "|", repr(a.get_text(" ", strip=True)[:120])); n -= 1
            if n <= 0: break
    return r.text
anchors("https://www.martide.com/en/jobs/chief-officer", r"/en/jobs/[\w-]+-\d+")
print("wanted martide:", bot.wanted("inter gulf marine offshore vessel chief officer 608586"))
t = anchors("https://scm-crew.com/", r"vacanc", 40)
anchors("https://www.seafarerjobs.com/hot-jobs", r"/hot-jobs/\d+")
t = anchors("https://www.tschudishipmanagement.com/vacancies-at-sea", r".", 60)
i = t.find("acanc"); print(re.sub(r"\s+", " ", BeautifulSoup(t, "html.parser").get_text(" "))[:2500])
anchors("https://jobs.jandenul.com/jobs?f%5B0%5D=engineering_or_technical_expertises%3ANautical", r"^/jobs/[a-z]", 20)
r = bot.http_get("https://jobs.jandenul.com/jobs?page=1")
print("jdn filters:", sorted(set(re.findall(r'f%5B0%5D=([^"&]+)', r.text)))[:60])
