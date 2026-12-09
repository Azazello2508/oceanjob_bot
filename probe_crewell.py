import os, re, sys, json, html
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
import bot
from bs4 import BeautifulSoup
t = bot.http_get("https://crewell.net/en/").text
for m in re.finditer(r'data-vacancies="([^"]+)"', t):
    d = json.loads(html.unescape(m.group(1)))
    print("KEYS", {k: len(v) for k, v in d.items()})
    for k, v in d.items():
        for x in v:
            print(k, json.dumps(x, ensure_ascii=False))
EMPTY = ["martide.com", "crewlinker.com", "seafarerjobs.com", "rigzone.com", "findajob.dwp.gov.uk", "osmthome.com",
         "tschudishipmanagement.com", "cmb.tech", "seaemploy.com", "scm-crew.com", "jandenul.com", "worldwide-rs.com",
         "marine-zone.com", "huntukvisasponsors.com", "northstarshipping.co.uk", "deltamarinecrewing.nl", "spinnaker-global.com"]
print("==== пустые сайты подробно")
for k in EMPTY:
    s = bot.SITES[k]
    for p in s["pages"][:3]:
        try:
            r = bot.http_get(p)
            hrefs = [a["href"] for a in BeautifulSoup(r.text, "html.parser").find_all("a", href=True)]
            hit = [h for h in hrefs if re.search(s["pattern"], h)]
            print(f"## {k} {r.status_code} {r.url} len={len(r.text)} links={len(hrefs)} pattern_hits={len(hit)}")
            print("   hits:", hit[:5])
            print("   job-like:", [h for h in hrefs if re.search(r"job|vacanc|career|posting", h, re.I)][:15])
            if not hrefs or len(r.text) < 3000:
                print("   body:", re.sub(r"\s+", " ", r.text[:400]))
        except Exception as e:
            print("ERR", k, p, e)
    try:
        jobs = bot.get_site(k)
        print(f"   get_site -> {len(jobs)}", [j["title"][:60] for j in jobs[:5]])
    except Exception as e:
        print("   get_site ERR", e)
print("==== status of other SITES pages")
for k, s in bot.SITES.items():
    if k in EMPTY: continue
    for p in s["pages"][:1]:
        try:
            r = bot.http_get(p); print(r.status_code, k, len(r.text))
        except Exception as e:
            print("ERR", k, e)
print(bot.http_get("https://ukrcrewing.com.ua/en").status_code, "ukrcrewing")
print(bot.http_get("https://crewell.net/en/companies/").status_code, "crewell companies")
# run 4
