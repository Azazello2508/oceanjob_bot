import re, sys, os
sys.path.insert(0, os.getcwd())
import bot
def get(u):
    r = bot.http_get(u, timeout=30); return r.status_code, r.text
s,t = get('https://www.deckilo.com/en/jobs')
print('JOBS', s, len(t))
for h in sorted(set(re.findall(r'href="(/en/jobs/[^"#?]+)"', t))): print('  ', h)
s,t = get('https://www.deckilo.com/en/jobs/second-officer-dpo')
print('2ODPO', s, len(t))
i = t.find('/en/offer/'); print(t[i-1500:i+2500])
s,t = get('https://www.deckilo.com/sitemaps/offers-0.xml'); print('SM0', s, len(t)); print(t[:1200])
for u in ['https://www.crewval.com/job-board/category/Marine%20Deck','https://www.crewval.com/job-board/category/Deck','https://www.crewval.com/job-board/category/Marine%20Operations','https://www.crewval.com/offshore-wind-jobs','https://www.crewval.com/job-board?page=2']:
    s,t = get(u); hs = re.findall(r'href="(/job-board/[a-z0-9-]+-[0-9a-f]{6})"[^>]*>(.*?)</a>', t, re.S)
    print('\nCV', u, s, len(t), len(hs))
    for h,a in hs: a=re.sub(r'<[^>]+>',' ',a); a=re.sub(r'\s+',' ',a).strip(); print('  ', h, '|', a[:90], '| W' if bot.wanted(a+' '+h.replace('-',' ')) else '')
s,t = get('https://www.crewval.com/job-board/2nd-officer-2o-bulkcarrier-worldwide-cc1575'); print('CVJOB', s); print(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t))[:2000])
s,t = get('https://ukrcrewing.com.ua/sitemap-vacancy.xml'); print('UKR', s, len(t)); print(t[:1500])
