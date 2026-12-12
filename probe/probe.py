import sys; sys.path.insert(0, ".")
import re, bot
H = bot.http_get
def get(u):
    try:
        r = H(u, timeout=25); return r.status_code, r.text
    except Exception as e: return "ERR "+str(e)[:80], ""
doms = ["crewell.net","www.marinelike.com","marinepublic.com","jobs.gcaptain.com","www.energyjobsearch.com",
        "www.allmarinejobs.com","seajob.net","www.maritime-zone.com","orca-crew.com","www.oilandgasjobsearch.com",
        "www.jobmarineman.com","crewbase.pro","www.osmthome.com","jobs.osmthome.com","www.rigzone.com","www.marinelink.com",
        "www.seacareer.com","www.martide.com","www.balticcareer.com","www.portalmorski.pl"]
for d in doms:
    b = "https://"+d
    st, t = get(b+"/robots.txt")
    sm = re.findall(r"(?im)^sitemap:\s*(\S+)", t) if st==200 else []
    dis = re.findall(r"(?im)^disallow:\s*(\S+)", t)[:15] if st==200 else []
    print("=="+d, "robots", st, "sitemaps", sm[:6], "disallow", dis, flush=True)
    for p in sm[:3] + [b+"/sitemap.xml"]:
        st2, t2 = get(p)
        locs = re.findall(r"<loc>([^<]+)</loc>", t2)
        print("   SM", p, st2, len(t2), len(locs), [l for l in locs if re.search(r"vacanc|job|career", l, re.I)][:8], flush=True)
    for f in ["/rss","/feed","/rss.xml","/jobs/rss","/vacancies/rss","/feed/jobs","/jobs/feed"]:
        st3, t3 = get(b+f)
        if st3==200 and re.search(r"<rss|<feed|<channel", t3[:2000]):
            print("   FEED", f, len(t3), re.findall(r"<title>([^<]{5,90})", t3)[:6], flush=True)
    st4, t4 = get(b+"/")
    tg = sorted(set(re.findall(r"t\.me/([A-Za-z0-9_+]{4,40})", t4)))
    print("   HOME", st4, len(t4), "tg", tg, "rssLinks", re.findall(r'type="application/(?:rss|atom)\+xml"[^>]*href="([^"]+)"', t4)[:3], flush=True)
