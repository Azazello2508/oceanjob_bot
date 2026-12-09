import re, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
def txt(s): return re.sub(r"\s+", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", s, flags=re.S)).strip()
for u in ["https://www.imarest.org/jobs.html", "https://www.imarest.org/marine-jobs.html", "https://www.imarest.org/marine-jobs.html?categories=chief-officer",
          "https://www.imarest.org/jobs.html?format=feed&type=rss", "https://www.imarest.org/marine-jobs.html?format=feed&type=rss"]:
    r = requests.get(u, headers=H, timeout=30); t = r.text
    print("=" * 60, "\nURL", u, r.status_code, len(t), r.headers.get("content-type"))
    seen = set()
    for h in re.findall(r'href="([^"]*/job/[^"]+)"', t):
        if h not in seen: seen.add(h); print("  J", h)
    for a, b in re.findall(r"<item>.*?<title>(.*?)</title>.*?<link>(.*?)</link>", t, re.S)[:30]: print("  RSS", a.strip()[:100], b.strip())
    i = t.find("/job/"); print("  CTX", txt(t[max(0, i-1500):i+3000])[:1500])
for u in ["https://www.imarest.org/job/chief-officer.html", "https://www.imarest.org/job/second-officer.html"]:
    r = requests.get(u, headers=H, timeout=30); t = txt(r.text)
    i = t.find("Chief Officer" if "chief" in u else "Second Officer")
    print("=" * 60, "\nJOB", u, r.status_code); print(t[:3000])
