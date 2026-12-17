import re, sys, os
sys.path.insert(0, os.getcwd())
import bot
PAT = re.compile(r'href="([^"]+)"[^>]*>(.*?)</a>', re.S)
for u in ["https://jobs.tospeople.com/robots.txt", "https://jobs.tospeople.com/sitemap.xml", "https://jobs.tospeople.com/",
          "https://jobs.tospeople.com/?page=2", "https://tospeople.com/"]:
    try:
        r = bot.http_get(u, timeout=30); s, t = r.status_code, r.text
    except Exception as e:
        print("==", u, "ERR", e); continue
    print("\n=====", u, s, len(t), r.url)
    if 'robots' in u or u.endswith('.xml'): print(t[:2000]); continue
    seen=set()
    for h,a in PAT.findall(t):
        a=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',a)).strip()
        if h in seen: continue
        seen.add(h); print('  ', h[:130], '|', a[:120], '| W' if bot.wanted(a) else '')
    print('TEXT:', re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',re.sub(r'(?s)<(script|style).*?</\1>','',t)))[:2500])
    for k in re.findall(r'(?:api|ajax|json|vacanc|jobs?)[\w/.\-?=&]{0,80}', t)[:30]: print('  REF', k)
