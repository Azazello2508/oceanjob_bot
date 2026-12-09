import re, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
def get(u):
    try:
        r = requests.get(u, headers=H, timeout=30); return r.status_code, r.text
    except Exception as e: return 0, str(e)
def txt(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()
for u in ["https://crew.sea-man.org/", "https://crew.sea-man.org/vac/", "https://crew.sea-man.org/vacancies/",
          "https://crew.sea-man.org/?s=offshore", "https://crew.sea-man.org/feed/", "https://crew.sea-man.org/vac/feed/"]:
    c, t = get(u); print("=" * 60, "\nURL", u, c, len(t))
    vs = re.findall(r'<a[^>]+href="(https://crew\.sea-man\.org/vac/\d+/?)"[^>]*>(.*?)</a>', t, re.S)
    seen = set()
    for h, s in vs:
        if h in seen: continue
        seen.add(h); print("  V", txt(s)[:160], "|", h)
    print("  vac links:", len(seen))
    for a, b in re.findall(r"<item>.*?<title>(.*?)</title>.*?<link>(.*?)</link>", t, re.S)[:20]: print("  RSS", a[:100], b)
    if not seen: print("  SNIP", txt(t)[:300])
c, t = get("https://crew.sea-man.org/vac/1370/"); print("=" * 60, "\nVAC page", c, len(t)); print(txt(t)[:1500])
for u in ["https://www.marinetechnologynews.com/jobs", "https://www.marinetechnologynews.com/jobs/job/third-officer--trainee-436013"]:
    c, t = get(u); print("=" * 60, "\nURL", u, c, len(t))
    for h, s in re.findall(r'<a[^>]+href="(/jobs/job/[^"]+)"[^>]*>(.*?)</a>', t, re.S)[:60]: print("  J", txt(s)[:100], "|", h)
    if "job/" in u: print(txt(t)[:1500])
c, t = get("https://www.careers-page.com/linked4hr-human-resources-consultancies-llc")
print("=" * 60, "\nLINKED4HR", c)
for h, s in re.findall(r'<a[^>]+href="(/linked4hr[^"]+/job/[^"]+)"[^>]*>(.*?)</a>', t, re.S): print("  J", txt(s)[:100], "|", h)
for u in ["https://jobs.gcaptain.com/", "https://gcaptain.com/jobs/"]:
    c, t = get(u); print("=" * 60, "\nURL", u, c, len(t), txt(t)[:300])
