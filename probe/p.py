import re, sys, os
sys.path.insert(0, os.getcwd())
import bot
def get(u):
    r = bot.http_get(u, timeout=30); return r.status_code, r.text
s,t = get('https://www.deckilo.com/en/jobs/second-officer-jdpo')
i = t.find('data-testid="offer-card"'); j = t.find('</a>', i)
seg = re.sub(r'srcSet="[^"]*"|class="[^"]*"', '', t[i:j+4]); print('CARD', s, seg[:4000])
print('NCARDS', t.count('data-testid="offer-card"'))
s,t = get('https://ukrcrewing.com.ua/en/vacancy'); print('UKRLIST', s, len(t))
hs = re.findall(r'href="([^"]*/vacancy/(\d+))"[^>]*>(.*?)</a>', t, re.S)
seen=set()
for h,n,a in hs:
    a=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',a)).strip()
    if n in seen or not a: continue
    seen.add(n); print('  ', n, '|', a[:100], '| W' if bot.wanted(a) else '')
print(sorted(set(re.findall(r'href="([^"]*vacancy\?[^"]+)"', t)))[:40])
