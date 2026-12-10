import re, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
def txt(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()
t = requests.get("https://gloap.net/en/vacancy/", headers=H, timeout=30).text
for m in re.finditer(r'(?:value|data-id|href)="([^"]*?(?:r_|\b)(\d{2,4})[^"]*)"[^>]*>\s*([^<]{2,40})<', t):
    if re.search(r"dpo|dp |officer|mate|offshore|ahts|psv|supply|anchor", m.group(3), re.I): print("  G", m.group(3).strip(), "|", m.group(1)[:80])
for kw in ["DPO", "Offshore", "AHTS", "Supply"]:
    for m in list(re.finditer(kw, t))[:3]: print("  CTX", kw, re.sub(r"\s+", " ", t[max(0, m.start()-200):m.start()+100]))
r = requests.get("https://layboard.com/vakansii/morskie-specialnosti", headers=H, timeout=30); t = r.text
hs = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S)
for h, s in hs:
    s = txt(s)
    if re.search(r"помощник|офицер|officer|mate|капитан|dpo|оффшор|offshore", s, re.I): print("  LB", s[:120], "|", h[:100])
