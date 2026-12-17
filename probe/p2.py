import re, sys, os
sys.path.insert(0, os.getcwd())
import bot
t = bot.http_get("https://crewing.rynda.io/en/jobs/second-officer", timeout=30)
print("STATUS", t.status_code, len(t.text)); t=t.text
i = t.find('/en/jobs/second-officer-'); a = t.rfind('<a', 0, i); j = t.find('</a>', i)
print("CARD", re.sub(r'class="[^"]*"|style="[^"]*"', '', t[a:j+4])[:3000])
for r in ["third-officer","dpo-dynamic-positioning-operator","officer-of-the-watch-oow","chief-officer","deck-cadet"]:
    tt = bot.http_get(f"https://crewing.rynda.io/en/jobs/{r}", timeout=30)
    ids = set(re.findall(r'href="/en/jobs/[a-z0-9-]+-(\d+)"', tt.text))
    print(r, tt.status_code, len(ids))
