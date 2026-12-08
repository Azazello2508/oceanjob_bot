"""Зонд 6: прямое чтение вакансий новых компаний."""
import json, re, requests
from bs4 import BeautifulSoup
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "text/html,application/json,application/rss+xml,*/*"}
DECK = re.compile(r"officer|mate\b|master|captain|dpo|\bdp\b|deck|cadet|trainee|navigat|styrmann|kaptein|bosun|able|seaman|crew", re.I)

def html_links(name, url):
    print("=" * 10, name, url)
    try:
        r = requests.get(url, headers=UA, timeout=30)
        print("status", r.status_code, len(r.text), r.headers.get("content-type", "")[:40])
        s = BeautifulSoup(r.text, "html.parser")
        seen = set()
        for a in s.select("a[href]"):
            t = a.get_text(" ", strip=True)[:90]; h = requests.compat.urljoin(url, a["href"])
            if t and DECK.search(t) and h not in seen and len(seen) < 25:
                seen.add(h); print("   ", t, "->", h[:150])
        if not seen:
            print("   text:", re.sub(r"\s+", " ", s.get_text(" "))[:600])
    except Exception as e:
        print("ERR", e)

def workday(name, host, tenant, site):
    url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    print("=" * 10, name, url)
    for q in ("officer", "mate", "deck", "DPO"):
        try:
            r = requests.post(url, headers=dict(UA, **{"Content-Type": "application/json"}), timeout=30,
                              json={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": q})
            d = r.json(); print("  q", q, r.status_code, "total", d.get("total"))
            for x in d.get("jobPostings", [])[:12]:
                print("    ", x.get("title"), "|", x.get("externalPath"), "|", x.get("postedOn"))
        except Exception as e:
            print("ERR", q, e)

def jsonapi(name, url):
    print("=" * 10, name, url)
    try:
        r = requests.get(url, headers=UA, timeout=30); print("status", r.status_code, len(r.text))
        print("  ", r.text[:700].replace("\n", " "))
    except Exception as e:
        print("ERR", e)

html_links("Bourbon", "https://bourbon-career.talent-soft.com/offre-de-emploi/liste-offres.aspx")
html_links("Tidewater", "https://offshoreapply.tdw.com/")
html_links("Tidewater careers", "https://www.tdw.com/careers/offshore-careers/")
html_links("Solstad", "https://www.solstad.com/opportunities/")
html_links("Chouest", "https://www.chouest.com/jobs/index.html")
html_links("Van Oord", "https://careers.vanoord.com/vacancies")
html_links("Van Oord crew", "https://careers.vanoord.com/marine-crew")
html_links("Jan De Nul", "https://jobs.jandenul.com/")
html_links("Esvagt", "https://esvagt.com/career/list-of-jobs/")
html_links("Esvagt trainee", "https://esvagt.com/career/trainee-positions/")
html_links("Eidesvik", "https://eidesvik.no/career/job-vacancies/")
html_links("Mokster", "https://www.mokster.no/career")
html_links("Rem", "https://remoffshore.no/career/")
html_links("North Star", "https://www.north-star.co.uk/careers")
html_links("Bibby", "https://www.bibbymarine.com/marine-careers/")
html_links("Vroon", "https://www.vroon.nl/our-jobs")
html_links("OSM Thome", "https://jobs.osmthome.com/jobs")
html_links("BSM careers at sea", "https://www.bs-shipmanagement.com/careers-at-sea/")
jsonapi("BSM teamtailor rss", "https://bsm.teamtailor.com/jobs.rss")
jsonapi("Windcat recruitee", "https://windcat.recruitee.com/api/offers/")
jsonapi("CMB.tech recruitee", "https://cmbtech.recruitee.com/api/offers/")
jsonapi("V.Group pinpoint", "https://vgroup.pinpointhq.com/postings.json")
workday("Fugro", "fugro.wd3.myworkdayjobs.com", "fugro", "Careers")
workday("DEME", "demegroup.wd3.myworkdayjobs.com", "demegroup", "careers_external")
workday("Wilhelmsen", "wilhelmsen.wd3.myworkdayjobs.com", "wilhelmsen", "Wilhelmsen")
