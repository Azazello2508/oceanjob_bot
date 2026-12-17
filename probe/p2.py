import re, sys, os
sys.path.insert(0, os.getcwd())
import bot
js = bot.get_site("crewing.rynda.io"); print("RYNDA", len(js), [j["title"] for j in js[:3]], [j["title"] for j in js if "Ext" in j["url"] or j["id"].endswith(("53183",))][:2])
PAT = re.compile(r'href="([^"]+)"[^>]*>(.*?)</a>', re.S)
for u in ["https://jobs.workable.com/robots.txt", "https://jobs.workable.com/search?query=dpo", "https://jobs.workable.com/search?query=second+officer",
          "https://jobs.workable.com/api/v1/jobs?query=dpo", "https://www.jobonship.org/robots.txt", "https://www.jobonship.org/"]:
    try: r = bot.http_get(u, timeout=30)
    except Exception as e: print("\n=====", u, "ERR", e); continue
    t=r.text; print("\n=====", u, r.status_code, len(t))
    if 'robots' in u: print('\n'.join(l for l in t.splitlines() if re.match(r'(?i)(user-agent|disallow|allow|sitemap)', l))[:600]); continue
    if t.lstrip().startswith('{'): print(t[:2500]); continue
    n=0
    for h,a in PAT.findall(t):
        a=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',a)).strip()
        if a and (bot.wanted(a) or re.search(r'officer|dpo|/view/|/jobs/', h, re.I)):
            n+=1
            if n<30: print('  ', h[:100], '|', a[:110], '| W' if bot.wanted(a) else '')
    print('  N', n)
    if n==0: print(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',re.sub(r'(?s)<(script|style).*?</\1>','',t)))[:600])
