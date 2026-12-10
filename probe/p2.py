import re, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
def txt(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()
for u in ["https://ariacrew.com/eng/vacancies/offshore-jobs", "https://ariacrew.com/eng/vacancies/deck/2nd-officer-dpo"]:
    t = requests.get(u, headers=H, timeout=30).text
    print("=" * 70, "\nURL", u)
    hs = re.findall(r'href="([^"]*-\d{3,5})"', t)
    print("hrefs", len(hs), hs[:15])
    i = t.find("2-o-dpo"); print("CTX", re.sub(r"\s+", " ", t[max(0, i-1500):i+800])[:2300])
    print("data-", re.findall(r'(data-[\w-]+)="', t)[:30])
