"""Зонд: открывает страницы вакансий настоящим браузером и печатает, что видно."""
import re
from playwright.sync_api import sync_playwright

URLS = [
    "https://www.tdw.com/careers/", "https://www.solstad.com/career/", "https://www.dof.com/career",
    "https://www.bourbonoffshore.com/en/careers", "https://careers.subsea7.com/", "https://www.esvagt.com/careers",
    "https://www.olympic.no/career", "https://www.ostensjo.no/career", "https://boskalis.com/careers",
    "https://allseas.com/careers/", "https://www.bibbymarine.com/careers", "https://seacormarine.com/careers/",
    "https://www.harveygulf.com/careers", "https://www.hornbeckoffshore.com/careers/", "https://www.topazenergy.com/careers",
    "https://www.deepocean.com/careers", "https://www.siemoffshore.com/career", "https://eidesvik.no/career",
    "https://www.maersksupplyservice.com/careers/", "https://www.eddawind.com/career", "https://www.atlasprofessionals.com/en/vacancies",
    "https://www.nesfircroft.com/jobs/", "https://www.havilashipping.no/career/vacancies", "https://www.reach-subsea.no/career",
]
WORD = re.compile(r"officer|dpo|\bdp\b|deck|mate|master|navigat|trainee|cadet|vacanc|position|job|career|styrmann|kaptein", re.I)

with sync_playwright() as p:
    b = p.chromium.launch()
    for url in URLS:
        pg = b.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36")
        api = []
        pg.on("response", lambda r: api.append(r.url) if ("json" in (r.headers.get("content-type") or "")) else None)
        print("=" * 30, url)
        try:
            r = pg.goto(url, timeout=40000, wait_until="domcontentloaded")
            pg.wait_for_timeout(7000)
            print("status", r.status if r else None, "| final", pg.url, "| title", pg.title()[:80])
            links = pg.eval_on_selector_all("a", "els => els.map(e => [e.innerText.trim().replace(/\\s+/g,' ').slice(0,90), e.href])")
            print("links:", len(links))
            seen = set()
            for t, h in links:
                if (WORD.search(t) or WORD.search(h)) and h not in seen:
                    seen.add(h)
                    print("  ", t[:80], "->", h[:150])
                if len(seen) > 40:
                    break
            frames = [f.url for f in pg.frames if f.url and f.url != pg.url and not f.url.startswith("about")]
            if frames:
                print("iframes:", frames[:6])
            print("json:", [u[:160] for u in api if not re.search(r"google|analytics|cookie|consent|hotjar|facebook", u)][:10])
        except Exception as e:
            print("ERR", str(e)[:200])
        pg.close()
    b.close()
