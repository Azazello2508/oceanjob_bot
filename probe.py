"""Зонд 3: поля JSON и чтение без браузера."""
import json, re, requests
from bs4 import BeautifulSoup
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
def get(url, **kw):
    print("=" * 20, url)
    r = requests.get(url, headers=UA, timeout=30, **kw); print("status", r.status_code, len(r.text)); return r

r = get("https://careers.boskalis.com/api/vacancy/?sort=created&sortDir=DESC")
d = r.json(); v = d["vacancies"]; print("keys top", list(d)[:20], "n", len(v)); print("vac keys", list(v[0]))
print(json.dumps({k: v[0][k] for k in v[0] if k not in ("description",)}, ensure_ascii=False)[:2500])
for x in v:
    t = x["title"]
    if re.search(r"officer|mate|master|dpo|deck|captain|stuurman|kapitein|navigat", t, re.I):
        print("  BOS", t, "|", x.get("url") or x.get("slug"), "|", x.get("city"), x.get("country"))

r = requests.post("https://apply.workable.com/api/v3/accounts/dof/jobs", headers=UA, timeout=30,
                  json={"query": "", "location": [], "department": [], "worktype": [], "remote": []})
d = r.json(); print("WORKABLE keys", list(d), "n", len(d["results"]), "total", d.get("total"))
print(json.dumps(d["results"][0], ensure_ascii=False)[:800])
tok, n = d.get("nextPage"), len(d["results"])
for x in d["results"]: print("  DOF", x["title"], "|", x["shortcode"], "|", x.get("department"), x["published"][:10])
while tok and n < 200:
    d = requests.post("https://apply.workable.com/api/v3/accounts/dof/jobs", headers=UA, timeout=30,
                      json={"query": "", "location": [], "department": [], "worktype": [], "remote": [], "token": tok}).json()
    n += len(d["results"]); tok = d.get("nextPage")
    for x in d["results"]: print("  DOF", x["title"], "|", x["shortcode"], "|", x.get("department"), x["published"][:10])
print("DOF total read", n)

r = get("https://www.allseas.com/en/career/api-data-list")
d = r.json(); v = d["vacancyList"]["vacancy"]; print("n", len(v)); print(json.dumps(v[0], ensure_ascii=False))
for x in v:
    if re.search(r"officer|mate|master|dpo|deck|captain|navigat|bosun", x["title"], re.I): print("  ALL", x)
r = get("https://www.allseas.com/en/careers")
print([h for h in re.findall(r'href="([^"]+)"', r.text) if "vacanc" in h or "job" in h][:15])

for u in ["https://careers.subsea7.com/go/All-Offshore-Jobs/9310855/", "https://careers.subsea7.com/go/All-Offshore-Jobs/9310855/25/"]:
    r = get(u)
    jobs = sorted(set((h, re.sub(r"\s+", " ", t).strip()) for h, t in re.findall(r'href="(/job/[^"]+)"[^>]*>([^<]+)<', r.text)))
    print("jobs", len(jobs)); [print("  S7", t, "|", h) for h, t in jobs[:40]]
    print("total?", re.findall(r"Results\s*<b>[^<]*</b>[^<]*<b>[^<]*</b>[^<]*<b>([^<]*)</b>", r.text)[:2], re.findall(r'paginationLabel[^>]*>([^<]+)', r.text)[:2])

r = get("https://web103.reachmee.com/ext/I005/1007/main?site=7&validator=a63f5a4b750fe5a3f5c29be35ceb0fe0&lang=UK")
s = BeautifulSoup(r.text, "html.parser")
for a in s.select("a"):
    t = a.get_text(" ", strip=True)
    if t and "job?" in (a.get("href") or ""): print("  HAV", t, "|", a["href"][:200])
r = get("https://www.olympic.no/career-crew/")
s = BeautifulSoup(r.text, "html.parser")
for a in s.select("a[href*=rmjob]")[:40]:
    print("  OLY", repr(a.get_text(" ", strip=True)[:100]), "|", a["href"], "| parent:", a.parent.get_text(" ", strip=True)[:120])
print("olympic text sample:", re.sub(r"\s+", " ", s.get_text(" "))[:1200])
print("olympic reachmee:", re.findall(r"reachmee[^\"' ]+", r.text)[:5])
