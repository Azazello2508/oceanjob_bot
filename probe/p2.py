import re, requests
H = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}
def txt(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()
t = requests.get("https://gloap.net/en/vacancy/f/r_472,487,515/", headers=H, timeout=30).text
for h, s in re.findall(r'<a[^>]+href="(/en/vacancy/item/\d+/)"[^>]*>(.*?)</a>', t, re.S): print("  V", txt(s)[:200], h)
print("LEN", len(t), "items", len(re.findall(r"/en/vacancy/item/\d+", t)))
i = t.find("Nothing"); print("SNIP", txt(t[t.find("<main") if "<main" in t else 0:])[:600])
