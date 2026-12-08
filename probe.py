"""Зонд 4: Olympic (ReachMee), ссылки Allseas, страницы Boskalis."""
import json, re, requests
from bs4 import BeautifulSoup
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
r = requests.get("https://www.olympic.no/career-crew/", headers=UA, timeout=30)
print("OLY hosts", sorted(set(re.findall(r"https?://[\w.]*reachmee\.com/ext/[^\"' ]+", r.text)))[:8])
for site, val in set(re.findall(r"I018/1563/\w+\?site=(\d+)&(?:amp;)?lang=UK&(?:amp;)?validator=(\w+)", r.text)):
    for host in ["web103", "web102", "web104", "site106", "web100"]:
        u = f"https://{host}.reachmee.com/ext/I018/1563/main?site={site}&validator={val}&lang=UK"
        try:
            x = requests.get(u, headers=UA, timeout=20)
        except Exception as e:
            print("ERR", u, e); continue
        jobs = [(a.get_text(" ", strip=True), a["href"]) for a in BeautifulSoup(x.text, "html.parser").select("a[href*='job_id']")]
        print("OLY", u, x.status_code, len(jobs)); [print("   ", t, "|", h[:180]) for t, h in jobs[:30]]
        if jobs: break
r = requests.get("https://www.allseas.com/en/careers", headers=UA, timeout=30)
print("ALLSEAS js/templates:", sorted(set(re.findall(r"[\"'](/en/career[^\"' ]*)", r.text)))[:20])
print("ALLSEAS vacancy words:", sorted(set(re.findall(r"vacanc[\w/{}.-]*", r.text)))[:30])
for u in ["https://www.allseas.com/en/career/vacancy/1009", "https://www.allseas.com/en/careers/vacancy/1009",
          "https://www.allseas.com/en/career/1009", "https://www.allseas.com/en/careers/1009", "https://www.allseas.com/en/vacancy/1009"]:
    try:
        x = requests.get(u, headers=UA, timeout=20); t = BeautifulSoup(x.text, "html.parser").title
        print("ALLSEAS try", u, x.status_code, t.get_text()[:80] if t else "")
    except Exception as e:
        print("ERR", u, e)
d = requests.get("https://careers.boskalis.com/api/vacancy/?sort=created&sortDir=DESC", headers=UA, timeout=30).json()
print("BOS meta", json.dumps(d["meta"])[:600])
for q in ["&page%5Bnumber%5D=2", "&offset=9", "&limit=200", "&per_page=200", "&pageSize=200", "&size=200"]:
    x = requests.get("https://careers.boskalis.com/api/vacancy/?sort=created&sortDir=DESC" + q, headers=UA, timeout=30)
    try:
        v = x.json()["vacancies"]; print("BOS", q, len(v), v[0]["title"])
    except Exception:
        print("BOS", q, x.status_code)
print("BOS url fields", {k: d["vacancies"][0].get(k) for k in ("url", "slug", "attributes", "links") if k in d["vacancies"][0]})
x = requests.get("https://careers.boskalis.com/vacancies/" + d["vacancies"][0]["slug"], headers=UA, timeout=30)
print("BOS page", x.status_code, (BeautifulSoup(x.text, "html.parser").title or "").get_text()[:90] if x.ok else "")
x = requests.get("https://careers.boskalis.com/vacancy/" + d["vacancies"][0]["slug"], headers=UA, timeout=30)
print("BOS page2", x.status_code)
