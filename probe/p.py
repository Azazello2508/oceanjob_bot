import re, sys, os
sys.path.insert(0, os.getcwd())
import bot
def get(u):
    try:
        r = bot.http_get(u, timeout=30)
        return r.status_code, r.text
    except Exception as e:
        return 'ERR', str(e)[:200]
URLS = sys.argv[1:] if len(sys.argv) > 1 else []
PAT = re.compile(r'href="([^"]+)"[^>]*>(.*?)</a>', re.S)
for u in open('probe/urls.txt').read().split():
    s, t = get(u)
    print('\n=====', u, s, len(t))
    if s != 200: print(t[:300]); continue
    if u.endswith('.xml') or 'robots' in u:
        print(t[:2500]); continue
    seen=set(); n=0
    for h, a in PAT.findall(t):
        a = re.sub(r'<[^>]+>|\s+', ' ', a).strip()
        if not a or h in seen: continue
        seen.add(h)
        if bot.wanted(a) or re.search(r'offer|job|vacanc|officer|mate|dpo', h+a, re.I):
            print(' ', h[:120], '|', a[:100], '| W' if bot.wanted(a) else ''); n+=1
            if n>60: break
    if n==0: print(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t))[:1500])
for ch in ['aiverniq_marinejobs','thegalleyboss','jobpelautgls','vesselwork1']:
    s,t = get(f'https://t.me/s/{ch}')
    posts = re.findall(r'tgme_widget_message_text[^>]*>(.*?)</div>', t, re.S)
    w=[re.sub(r'<[^>]+>',' ',p)[:90] for p in posts if bot.wanted(re.sub(r'<[^>]+>',' ',p))]
    dates = re.findall(r'datetime="([^"]+)"', t)
    print('\n== TG', ch, s, len(posts), 'wanted', len(w), dates[:1], dates[-1:])
    for x in w: print('  ', re.sub(r'\s+',' ',x))
