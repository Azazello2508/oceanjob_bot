import re, sys
sys.path.insert(0, ".")
import bot
from bs4 import BeautifulSoup
URLS = [
 "https://vroon.nl/vacancies",
 "https://www.oeg.group/company/job-vacancies",
 "https://globalmarine.co.uk/vacancies/",
 "https://ukrcrewing.com.ua/en/agency/alpha_crew",
 "https://ukrcrewing.com.ua/en/agency/ray_marine",
 "https://ukrcrewing.com.ua/en/agency/osm",
 "https://www.milaha.com/en/careers/sea-going-careers",
 "https://www.deme-group.com/jobs",
 "https://careers.boskalis.com/vacancies",
 "https://www.bs-shipmanagement.com/careers-at-sea/",
 "https://esvagt.easycruit.com/",
 "https://jobs.smartrecruiters.com/rawabiholding",
 "https://www.oilgasrecruitment.ro/",
 "https://www.careers-page.com/linked4hr-human-resources-consultancies-llc",
]
for u in URLS:
    try:
        r = bot.http_get(u, timeout=30)
        html = r.text
        soup = BeautifulSoup(html, "html.parser")
        print("\n=====", u, r.status_code, len(html), "final:", r.url)
        seen = set()
        for a in soup.find_all("a", href=True):
            t = a.get_text(" ", strip=True)[:120]
            h = a["href"]
            if (h, t) in seen or not t: continue
            seen.add((h, t))
            if bot.wanted(t + " " + h.replace("-", " ")) or re.search(r"(?i)officer|mate|master|dpo|vacanc|job", t + h):
                print("  ", "W" if bot.wanted(t + " " + h.replace("-", " ")) else "-", t, "|", h[:140])
    except Exception as e:
        print("\n=====", u, "ERR", e)
