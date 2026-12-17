import os, sys, re, time
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "probe"))
import requests
from bs4 import BeautifulSoup
import bot, bot_old
import tguser
chans = list(dict.fromkeys(bot.CHANNELS))
newly, rank_fix, total = [], [], 0
for name in chans:
    url = f"https://t.me/s/{name}"
    for _ in range(4):
        try:
            h = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"}).text
        except Exception as e:
            print("ERR", name, e); break
        msgs = BeautifulSoup(h, "html.parser").select("div.tgme_widget_message[data-post]")
        if not msgs: break
        for m in msgs:
            box = m.select_one("div.tgme_widget_message_text")
            if not box: continue
            t = box.get_text("\n", strip=True); total += 1
            o, n = bot_old.wanted(t), bot.wanted(t)
            if n and not o:
                newly.append((m["data-post"], t))
            elif n and o:
                ro, rn = bot_old.summarize(t).get("rank", ""), bot.summarize(t).get("rank", "")
                if ro != rn: rank_fix.append((m["data-post"], ro, rn, t[:120]))
            elif o and not n:
                print("LOST!!", m["data-post"], t[:200].replace("\n"," | "))
        nums = [int(x["data-post"].split("/")[-1]) for x in msgs]
        url = f"https://t.me/s/{name}?before={min(nums)}"
        time.sleep(0.5)
print("TOTAL posts", total, "channels", len(chans))
print("NEWLY ACCEPTED", len(newly))
for p, t in newly:
    al = [nm for rx, nm in bot.RANK_ALIASES if rx.search(t)]
    hits = [rx.search(t).group(0) for rx, nm in bot.RANK_ALIASES if rx.search(t)]
    print("=== NEW", p, al, hits, "rank:", bot.summarize(t).get("rank"))
    print("   ", t[:400].replace("\n", " | "))
print("RANK CHANGED", len(rank_fix))
for r in rank_fix[:150]:
    print("RK", r[0], repr(r[1]), "->", repr(r[2]), "|", r[3].replace("\n", " | "))
# rerun 1797514365
