import sys; sys.path.insert(0, ".")
import re, bot
def get(u):
    try:
        r = bot.http_get(u, timeout=25); return r.status_code, r.text
    except Exception as e: return "ERR "+str(e)[:80], ""
st, t = get("https://crewell.net/robots.txt"); print("==crewell robots\n", t[:1500], flush=True)
st, t = get("https://t.me/s/seavacancies"); posts = re.findall(r'tgme_widget_message_text[^>]*>(.*?)</div>', t, re.S)
print("==seavacancies", st, len(posts), re.findall(r'datetime="([^"]+)"', t)[-3:], flush=True)
for p in posts[-12:]: print("   ", re.sub(r"<[^>]+>", " ", p)[:200].replace("\n"," "))
def sm(u, n=15):
    st, t = get(u)
    items = re.findall(r"<url>(.*?)</url>", t, re.S)
    print("==SM", u, st, len(t), len(items), flush=True)
    rows = []
    for it in items:
        loc = re.search(r"<loc>([^<]+)", it); lm = re.search(r"<lastmod>([^<]+)", it)
        rows.append(((lm.group(1) if lm else ""), loc.group(1) if loc else ""))
    rows.sort(reverse=True)
    for r in rows[:n]: print("   ", r)
    return rows
rows = sm("https://jobs.osmthome.com/sitemap.xml", 25)
print("   osm wanted:", [r for r in rows if bot.wanted(r[1].rsplit('/',1)[-1].replace('-',' '))][:30])
st, t = get("https://jobs.osmthome.com/jobs/763/2nd-or-3rd-officer"); print("==osm job page", st, len(t), re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",t))[:300], flush=True)
for i in range(4): sm(f"https://crewbase.pro/sitemap-jobs-{i}.xml", 8)
st, t = get("https://crewbase.pro/sitemap-jobs-0.xml")
st, t = get("https://www.rigzone.com/GoogleSSLSiteMapIndex.asp"); print("==rigzone idx", re.findall(r"<loc>([^<]+)", t))
sm("https://www.rigzone.com/GoogleSSLSiteMapForJobPostings.asp", 15)
sm("https://energyjobsearch.com/jobs-sitemaps/0.xml", 10)
for u in ["https://energyjobsearch.com/jobs?q=chief+officer", "https://energyjobsearch.com/jobs?q=dpo"]:
    st, t = get(u); print("==", u, st, len(t), re.findall(r'href="(/job[^"]+)"', t)[:15], flush=True)
