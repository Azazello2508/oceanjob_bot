"""Временный зонд: открывает страницы-кандидаты и печатает ссылки, похожие на вакансии."""
import re, requests
from bs4 import BeautifulSoup
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
URLS = """
https://atlasnextwave.com/jobs/job-category/offshore-marine/
https://atlasnextwave.com/jobs/job-category/offshore-marine/page/2/
https://www.vroon.com/careers/vacancies/
https://www.vroon.com/vacancies/
https://careers.vroon.com/
https://www.islandoffshore.com/career
https://www.islandoffshore.com/careers
https://havila.no/en/career
https://www.havilashipping.no/career
https://www.spinnaker-global.com/jobs
https://www.spinnakerglobal.com/jobs/
https://www.airswift.com/jobs?search=marine
https://www.airswift.com/jobs?search=dpo
https://www.halcyonrecruitment.co.uk/jobs/
https://www.halcyonoffshore.com/jobs/
""".split()
for u in URLS:
    try:
        r = requests.get(u, headers=H, timeout=30)
        soup = BeautifulSoup(r.text, "html.parser")
        t = soup.title.get_text(strip=True)[:60] if soup.title else ""
        links = [(a["href"], a.get_text(" ", strip=True)[:70]) for a in soup.find_all("a", href=True)
                 if re.search(r"job|vacan|career|position|stilling|opening", a["href"], re.I)]
        print(f"\n### {u} -> {r.status_code} {r.url} len={len(r.text)} title={t!r} links={len(links)}")
        seen = set()
        for h, x in links:
            if h in seen: continue
            seen.add(h); print("   ", h[:120], "|", x)
            if len(seen) >= 30: break
    except Exception as e:
        print(f"\n### {u} -> ERROR {e}")
