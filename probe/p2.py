import re, sys, os
sys.path.insert(0, os.getcwd())
import bot
PAT = re.compile(r'href="([^"]+)"[^>]*>(.*?)</a>', re.S)
for u in ["https://www.jobonship.org/2nd-officer-jobs/", "https://www.jobonship.org/jobs/", "https://seacareer.com/jobs/ryan-ship-management-india"]:
    r = bot.http_get(u, timeout=30); t=r.text; print("\n=====", u, r.status_code, len(t))
    n=0
    for h,a in PAT.findall(t):
        a=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',a)).strip()
        if a and (bot.wanted(a) or re.search(r'officer|dpo', h, re.I)):
            n+=1
            if n<25: print('  ', h[:100], '|', a[:120], '| W' if bot.wanted(a) else '')
    print('  N', n)
    for d in re.findall(r'(?:Posted|posted|Date)[^<]{0,40}', t)[:5]: print('  D', d)
