import re, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
def txt(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()
allj = {}
for p in range(1, 20):
    u = f"https://careers-page.com/wsmjobs?page={p}"
    r = requests.get(u, headers=H, timeout=30)
    js = re.findall(r'<a[^>]+href="(/wsmjobs/job/[^"]+)"[^>]*>(.*?)</a>', r.text, re.S)
    new = {h: txt(s) for h, s in js if txt(s) and txt(s) != "Apply"}
    fresh = [h for h in new if h not in allj]
    print("page", p, r.status_code, len(new), "new", len(fresh))
    if not fresh: break
    allj.update(new)
print("TOTAL", len(allj))
for h, s in allj.items():
    if re.search(r"officer|c/o|2/o|mate|dpo|offshore|psv|ahts|dp\b", s, re.I) and not re.search(r"engineer|eto", s, re.I): print("  ", s, h)
