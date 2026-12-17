import re, sys, os
sys.path.insert(0, os.getcwd())
import bot
PAT = re.compile(r'href="([^"]+)"[^>]*>(.*?)</a>', re.S)
for u in open('probe/urls.txt').read().split():
    try:
        r = bot.http_get(u, timeout=30); s, t = r.status_code, r.text
    except Exception as e:
        print("\n=====", u, "ERR", str(e)[:150]); continue
    print("\n=====", u, s, len(t), r.url[:100])
    if 'robots' in u: print('\n'.join(l for l in t.splitlines() if re.match(r'(?i)(user-agent: \*|disallow|allow|sitemap)', l))[:800]); continue
    if s >= 400: print(t[:200]); continue
    if 'json' in u or t.lstrip().startswith(('[','{')):
        print(t[:1500]); continue
    seen=set(); n=w=0
    for h,a in PAT.findall(t):
        a=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',a)).strip()
        if not a or h in seen: continue
        seen.add(h)
        ok = bot.wanted(a)
        if ok or re.search(r'officer|mate|dpo|vacanc|/job', h+a, re.I):
            n+=1; w+=ok
            if n<=35: print('  ', h[:110], '|', a[:110], '| W' if ok else '')
    print('  LINKS', n, 'WANTED', w)
    if n==0: print('  TEXT', re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',re.sub(r'(?s)<(script|style).*?</\1>','',t)))[:800])
