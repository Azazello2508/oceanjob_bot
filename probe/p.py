import re, sys, os, time
sys.path.insert(0, os.getcwd())
import bot
PAT = re.compile(r'href="(/en/job-posting/(\d+)/[^"]+)"[^>]*>(.*?)</a>', re.S)
def links(u):
    t = bot.http_get(u, timeout=30).text
    out=[]
    for h,n,a in PAT.findall(t):
        a=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',a)).strip(); out.append((n,h,a))
    return out
for q in ["3rd officer", "heavy lift", "brazil", "DPO"]:
    u = "https://jobs.tospeople.com/en?query=" + q.replace(" ", "+")
    L = links(u); print("\nQ", q, len(L))
    for n,h,a in L: print("  ", n, a[:150])
allj = {}
for p in range(1, 48):
    for n,h,a in links(f"https://jobs.tospeople.com/en?page={p}"): allj[n]=(h,a,p)
    time.sleep(0.5)
print("\nTOTAL", len(allj))
for n,(h,a,p) in sorted(allj.items(), key=lambda x:-int(x[0])):
    if re.search(r'3rd|third|heavy|brazil|dpo|officer|mate|stuurman|ab\b|able', a, re.I):
        print("  ", p, n, h, "|", a[:170], "| W" if bot.wanted(a) else "")
