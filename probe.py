"""Временный зонд: открывает страницы-кандидаты и печатает ссылки, похожие на вакансии."""
import re, requests
from bs4 import BeautifulSoup
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
URLS = """
https://www.islandoffshore.com/jobs-available
https://www.havilashipping.no/career/vacancies
https://spinnaker-global.com/jobseekers/search/
https://spinnaker-global.com/jobseekers/search/?keywords=chief+officer
https://www.airswift.com/jobs?search=chief+officer
https://www.airswift.com/jobs?search=deck+officer
https://www.airswift.com/jobs?search=mate
https://atlasnextwave.com/jobs/job-category/offshore-marine/page/3/
""".split()
for u in URLS:
    try:
        r = requests.get(u, headers=H, timeout=30)
        soup = BeautifulSoup(r.text, "html.parser")
        t = soup.title.get_text(strip=True)[:60] if soup.title else ""
        links = [(a["href"], a.get_text(" ", strip=True)[:70]) for a in soup.find_all("a", href=True)
                 if not a["href"].startswith("#")]
        print(f"\n### {u} -> {r.status_code} {r.url} len={len(r.text)} title={t!r} links={len(links)}")
        seen = set()
        for h, x in links:
            if h in seen: continue
            seen.add(h); print("   ", h[:120], "|", x)
            if len(seen) >= 70: break
    except Exception as e:
        print(f"\n### {u} -> ERROR {e}")
