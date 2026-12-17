import sys, os, re
sys.path.insert(0, os.getcwd())
import bot
for u in ["https://www.deckilo.com/en/offer/ac8bef90-549c-466e-a84a-5350d7861149",
          "https://www.deckilo.com/en/offer/d41d1344-8f34-4c87-a543-c82219396e2d",
          "https://www.deckilo.com/en/offer/69239715-4ea6-4b1b-bfab-f1c61dcf1061",
          "https://www.crewval.com/job-board/ab-deckhand-uk-work-permit-f0ccaf",
          "https://www.crewval.com/job-board/chief-mate-1d51de"]:
    t = bot.http_get(u, timeout=30).text
    print("\n==", u)
    for k in re.findall(r'.{0,80}(?:datePosted|validThrough|[Pp]osted|ago\b|Published|published|createdAt|publishedAt).{0,120}', t)[:8]: print("   ", k)
    print("  TEXT:", bot.page_text(t)[:700] if hasattr(bot, "page_text") else "")
