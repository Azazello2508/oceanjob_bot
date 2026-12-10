import re, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
def txt(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()
for u in ["https://ariacrew.com/eng/vacancies/offshore-jobs", "https://ariacrew.com/eng/vacancies/deck/2nd-officer-dpo",
          "https://ariacrew.com/eng/vacancies/deck/chief-officer-sdpo", "https://ariacrew.com/eng/vacancies/offshore-jobs?page=2"]:
    r = requests.get(u, headers=H, timeout=30); t = r.text
    print("=" * 70, "\nURL", u, r.status_code, len(t))
    ids = {}
    for h, s in re.findall(r'<a[^>]+href="(https://ariacrew\.com/eng/[\w-]+/[\w-]+-(\d+))"[^>]*>(.*?)</a>', t, re.S) if False else []: pass
    for m in re.finditer(r'<a[^>]+href="(https://ariacrew\.com/eng/[\w-]+/[\w-]+-\d+)"[^>]*>(.*?)</a>', t, re.S):
        h, s = m.group(1), txt(m.group(2))
        ids.setdefault(h, []).append(s[:140])
    for h, ss in list(ids.items())[:45]: print("  ", h.split("/eng/")[1], "|", " || ".join(x for x in ss if x)[:180])
    print("  total", len(ids), "pager", re.findall(r'href="([^"]*page=\d+[^"]*)"', t)[:5])
