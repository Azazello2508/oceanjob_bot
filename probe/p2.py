import re, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
def txt(s): return re.sub(r"\s+", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", s, flags=re.S)).strip()
def g(u):
    r = requests.get(u, headers=H, timeout=30); print("=" * 70, "\nURL", u, r.status_code, len(r.text), r.url); return r.text
t = g("https://careers-page.com/wsmjobs")
for h, s in re.findall(r'<a[^>]+href="(/wsmjobs/job/[^"]+)"[^>]*>(.*?)</a>', t, re.S): print("  J", txt(s)[:100], h)
print(txt(t)[:1500])
t = g("https://careers-page.com/wsmjobs/job/Y66XW8V9"); print(txt(t)[:1500])
t = g("https://careers-page.com/wsmjobs/job/8X958Y5R"); print(txt(t)[:800])
for u in ["https://seamanjobsite.workabroad.ph/", "https://seamanjobsite.workabroad.ph/search.php?q=dpo", "https://seamanjobsite.workabroad.ph/latest-jobs"]:
    t = g(u)
    for h, s in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S):
        s = txt(s)
        if re.search(r"officer|mate|dpo|offshore|psv|ahts", s, re.I): print("  L", s[:100], "|", h[:140])
t = g("https://womenoffshore.org/public-jobs/")
for h, s in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S):
    s = txt(s)
    if re.search(r"officer|mate|dpo|deck|captain|master", s, re.I): print("  L", s[:100], "|", h[:140])
t = g("https://jobmarineman.com/vacancies/f-offshore-5")
for m in re.finditer(r"(Chief Officer|Second Officer|2nd Officer|DPO|Junior)", t):
    print("  CTX", re.sub(r"\s+", " ", t[max(0, m.start()-150):m.start()+200]).replace("\\", "")[:350]); 
    if m.start() > 0 and len(list(re.finditer("x", ""))) > 0: break
print("count CO", t.count("Chief Officer"), "2O", t.count("Second Officer"), "vacancy/", len(set(re.findall(r"/vacancy/(\d+)", t))))
print(sorted(set(re.findall(r"/vacancy/(\d+)", t)))[:40])
