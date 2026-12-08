"""Зонд 5: каталоги Telegram-каналов и системы вакансий оффшорных компаний."""
import re, requests
from playwright.sync_api import sync_playwright
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
ATS = re.compile(r"workable|reachmee|teamtailor|smartrecruiters|greenhouse|lever\.co|recruitee|personio|jobylon|webcruiter|"
                 r"successfactors|jobs2web|myworkdayjobs|workday|icims|taleo|bamboohr|jobvite|breezy|hrmos|recman|"
                 r"varbi|jobbnorge|easycruit|emply|hr-manager|talentlink|oracle|adp|ultipro|paylocity|paycom|zoho|"
                 r"jobteaser|pinpoint|ashby|homerun|join\.com|softgarden|rexx|umantis|dvinci|onlyfy|crewnet|crewing|seagull|"
                 r"martide|crewlinker|seajob", re.I)
CATALOGS = [
    "https://tgstat.com/search?q=offshore%20jobs", "https://tgstat.ru/search?q=%D0%B2%D0%B0%D0%BA%D0%B0%D0%BD%D1%81%D0%B8%D0%B8%20%D0%BC%D0%BE%D1%80%D1%8F%D0%BA%D0%BE%D0%B2",
    "https://tgstat.com/channels/search?q=offshore", "https://telemetr.io/en/channels?search=offshore%20vacancies",
    "https://telemetr.io/en/channels?search=seaman%20jobs", "https://tlgrm.eu/channels?q=offshore",
    "https://telegramchannels.me/search?q=offshore%20jobs", "https://www.tgfinder.com/search?q=offshore%20jobs",
    "https://combot.org/telegram/top/channels?q=seafarer",
]
COMPANIES = {
    "Bourbon": "https://www.bourbonoffshore.com/en", "Tidewater": "https://www.tdw.com", "Solstad": "https://www.solstad.com",
    "Siem": "https://www.siem.com", "Edison Chouest": "https://www.chouest.com", "Harvey Gulf": "https://www.harveygulf.com",
    "Hornbeck": "https://www.hornbeckoffshore.com", "GMS": "https://www.gmsuae.com", "Zamil Offshore": "https://www.zamiloffshore.com",
    "Halul Offshore": "https://www.halul.com", "Topaz": "https://www.topazenergy.com", "P&O Maritime Logistics": "https://www.pomaritime.com",
    "BSM": "https://www.bs-shipmanagement.com", "Fugro": "https://www.fugro.com/careers", "Van Oord": "https://www.vanoord.com/en/careers/",
    "Jan De Nul": "https://www.jandenul.com/careers", "DEME": "https://www.deme-group.com/careers", "Seaway7": "https://www.seaway7.com",
    "MMA Offshore": "https://www.mmaoffshore.com", "Vroon": "https://www.vroon.nl", "Eidesvik": "https://eidesvik.no/career/",
    "Simon Mokster": "https://www.mokster.no", "Rem Offshore": "https://www.remoffshore.no", "Atlantic Offshore": "https://www.aoff.no",
    "North Star": "https://www.northstarshipping.co.uk", "Esvagt": "https://www.esvagt.com", "Windcat": "https://www.windcatworkboats.com",
    "Bibby Marine": "https://www.bibbymarine.com", "Seacor": "https://seacormarine.com/careers/", "Island Offshore": "https://www.islandoffshore.com",
    "Rederiet Stenersen": "https://www.stenersen.com", "OSM Thome": "https://www.osmthome.com/careers", "V.Group": "https://www.vgrouplimited.com/careers",
    "Anglo-Eastern": "https://www.angloeasterngroup.com/careers", "Wilhelmsen": "https://www.wilhelmsen.com/careers/", "Synergy": "https://www.synergyship.com/careers",
}

with sync_playwright() as p:
    b = p.chromium.launch()
    for url in CATALOGS:
        pg = b.new_page(user_agent=UA)
        print("=" * 10, "CAT", url)
        try:
            r = pg.goto(url, timeout=30000, wait_until="domcontentloaded"); pg.wait_for_timeout(5000)
            print("status", r.status if r else None, "|", pg.title()[:60])
            html = pg.content()
            names = sorted(set(re.findall(r"(?:t\.me/|/channel/@|/@|tgstat\.\w+/channel/@?|telemetr\.io/\w+/channels/\d+-)([A-Za-z][\w]{4,31})", html)))
            print("names", len(names), names[:60])
        except Exception as e:
            print("ERR", str(e)[:150])
        pg.close()
    for name, url in COMPANIES.items():
        pg = b.new_page(user_agent=UA)
        hits = set()
        pg.on("request", lambda r: hits.add(r.url.split("?")[0][:120]) if ATS.search(r.url) else None)
        print("=" * 10, "CO", name, url)
        try:
            r = pg.goto(url, timeout=30000, wait_until="domcontentloaded"); pg.wait_for_timeout(3000)
            links = pg.eval_on_selector_all("a", "els => els.map(e => [e.innerText.trim().replace(/\\s+/g,' ').slice(0,50), e.href])")
            car = [h for t, h in links if re.search(r"career|job|vacanc|recruit|work with|join", t + " " + h, re.I)][:6]
            print("status", r.status if r else None, "| career links:", car)
            for h in car[:2]:
                try:
                    pg.goto(h, timeout=30000, wait_until="domcontentloaded"); pg.wait_for_timeout(4000)
                    for t, hh in pg.eval_on_selector_all("a", "els => els.map(e => [e.innerText.trim().slice(0,50), e.href])"):
                        if ATS.search(hh): hits.add(hh[:140])
                    for f in pg.frames:
                        if ATS.search(f.url): hits.add("frame " + f.url[:140])
                except Exception as e:
                    print("  sub ERR", str(e)[:100])
            print("ATS:", sorted(hits)[:10])
        except Exception as e:
            print("ERR", str(e)[:150])
        pg.close()
    b.close()
