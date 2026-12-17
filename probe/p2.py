import re, sys, os
sys.path.insert(0, os.getcwd())
import bot
t = bot.http_get("https://crewing.rynda.io/en/jobs", timeout=30).text
print("RYNDA catalog:", sorted(set(h for h in re.findall(r'href="(/en/jobs/[a-z0-9-]+)"', t) if not re.search(r'\d{3,}$', h)))[:120])
t = bot.http_get("https://seadonna.com/category/offshore-jobs-4?designation_id=3", timeout=30).text
print("SEADONNA hrefs:", sorted(set(re.findall(r'href="(https?://seadonna\.com/[^"]+)"', t)))[:60])
i = t.find('Second Officer'); print(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' | ',t[i:i+6000]))[:2000])
for u in ["http://ryan-shipmanagement.com/vacancies/", "https://careerfit.ai/jobs", "https://t.me/s/crewconnecthub"]:
    r = bot.http_get(u, timeout=30); print("\n=====", u, r.status_code, len(r.text), r.url)
    seen=set()
    for h,a in re.findall(r'href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S):
        a=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',a)).strip()
        if a and h not in seen and (bot.wanted(a) or re.search(r'vacanc|job|officer', h+a, re.I)):
            seen.add(h); print('  ', h[:100], '|', a[:100], '| W' if bot.wanted(a) else '')
    if 't.me' in u:
        ps=[re.sub(r'<[^>]+>',' ',p) for p in re.findall(r'tgme_widget_message_text[^>]*>(.*?)</div>', r.text, re.S)]
        print(' posts', len(ps), 'wanted', sum(bool(bot.wanted(p)) for p in ps), re.findall(r'datetime="([^"]+)"', r.text)[:1])
        for p in ps:
            if bot.wanted(p): print('   -', re.sub(r'\s+',' ',p)[:120])
