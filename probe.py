"""Зонд 2: списки вакансий оффшорных компаний (JSON и HTML)."""
import json, re, requests
from playwright.sync_api import sync_playwright
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "application/json, text/html"}

def show(name, url, method="get", **kw):
    print("=" * 20, name, url)
    try:
        r = requests.request(method, url, headers=UA, timeout=30, **kw)
        print("status", r.status_code, r.headers.get("content-type"), len(r.text))
        print(r.text[:1500].replace("\n", " "))
        return r
    except Exception as e:
        print("ERR", e)

show("workable widget", "https://apply.workable.com/api/v1/widget/accounts/dof")
show("workable v3", "https://apply.workable.com/api/v3/accounts/dof/jobs", "post", json={"query": "", "location": [], "department": [], "worktype": [], "remote": []})
r = show("boskalis", "https://careers.boskalis.com/api/vacancy/?sort=created&sortDir=DESC")
show("boskalis p2", "https://careers.boskalis.com/api/vacancy/?sort=created&sortDir=DESC&page=2")
show("allseas", "https://www.allseas.com/en/career/api-data-list")
r = show("subsea7 offshore", "https://careers.subsea7.com/go/All-Offshore-Jobs/9310855/")
if r is not None:
    for m in re.findall(r'href="(/job/[^"]+)"[^>]*>([^<]+)<', r.text)[:40]:
        print("  JOB", m)
r = show("subsea7 search", "https://careers.subsea7.com/search/?q=officer")
if r is not None:
    for m in re.findall(r'href="(/job/[^"]+)"[^>]*>([^<]+)<', r.text)[:40]:
        print("  JOB", m)
r = show("ostensjo", "https://ostensjo.no/vacant-positions/")
if r is not None:
    for m in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>([^<]{4,80})</a>', r.text):
        print("  A", m)
show("ostensjo trainees", "https://ostensjo.no/join-us/trainees/")
r = show("seacor", "https://seacormarine.com/careers/")
if r is not None:
    for m in re.findall(r'href="([^"]+)"', r.text):
        if re.search(r"job|career|apply|recruit|workday|icims|adp|ultipro|paylocity", m, re.I): print("  L", m)
r = show("eidesvik", "https://eidesvik.no/career/")
if r is not None:
    for m in re.findall(r'href="([^"]+)"', r.text):
        if re.search(r"job|career|stilling|apply|reachmee|webcruiter|jobylon|recman", m, re.I): print("  L", m)

with sync_playwright() as p:
    b = p.chromium.launch()
    for url in ["https://www.olympic.no/career-crew/", "https://www.havilashipping.no/career/vacancies"]:
        pg = b.new_page()
        print("=" * 20, "browser", url)
        try:
            pg.goto(url, timeout=40000, wait_until="domcontentloaded"); pg.wait_for_timeout(8000)
            for f in pg.frames:
                if "reachmee" in f.url:
                    print("frame", f.url[:200])
                    for t, h in f.eval_on_selector_all("a", "els => els.map(e => [e.innerText.trim().replace(/\\s+/g,' ').slice(0,90), e.href])")[:60]:
                        if t: print("  F", t, "->", h[:160])
            txt = pg.inner_text("body")
            print("BODY", re.sub(r"\s+", " ", txt)[:2500])
        except Exception as e:
            print("ERR", e)
    b.close()
