import re, sys, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
URLS = sys.argv[1:]
W = re.compile(r"chief (officer|mate)|2nd (officer|mate)|second (officer|mate)|3rd officer|third officer|dpo|dp trainee|junior officer|deck officer|offshore|psv|ahts|sov", re.I)
for u in URLS:
    print("=" * 80); print("URL", u)
    try:
        r = requests.get(u, headers=H, timeout=30)
    except Exception as e:
        print("ERR", e); continue
    t = r.text
    print("STATUS", r.status_code, "LEN", len(t), "CT", r.headers.get("content-type"))
    tl = re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I)
    print("TITLE", tl.group(1).strip()[:120] if tl else None)
    links = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S | re.I)
    n = 0
    for h, txt in links:
        s = re.sub(r"<[^>]+>", " ", txt); s = re.sub(r"\s+", " ", s).strip()
        if W.search(s) or W.search(h):
            print("  L", s[:100], "|", h[:150]); n += 1
            if n > 40: break
    items = re.findall(r"<item>.*?<title>(.*?)</title>.*?<link>(.*?)</link>", t, re.S)
    for a, b in items[:30]: print("  RSS", a.strip()[:100], "|", b.strip()[:120])
    if not n and not items: print("  SNIP", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:600])
