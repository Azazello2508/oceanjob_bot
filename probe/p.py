import re, sys, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
W = re.compile(r"chief (officer|mate)|2nd (officer|mate)|second (officer|mate)|\bc/o\b|\b2/o\b|dpo|offshore|psv|ahts|старш\w* помічник|старпом|другий помічник|второй помощник|офшор|оффшор", re.I)
def txt(s): return re.sub(r"\s+", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", s, flags=re.S)).strip()
for u in sys.argv[1:]:
    print("=" * 70); print("URL", u)
    try: r = requests.get(u, headers=H, timeout=30)
    except Exception as e: print("ERR", e); continue
    t = r.text; print("STATUS", r.status_code, "LEN", len(t), "FINAL", r.url)
    n = 0; seen = set()
    for h, s in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S | re.I):
        s = txt(s)
        if W.search(s) and h not in seen:
            seen.add(h); print("  L", s[:130], "|", h[:120]); n += 1
            if n > 30: break
    if not n: print("  SNIP", txt(t)[:400])
