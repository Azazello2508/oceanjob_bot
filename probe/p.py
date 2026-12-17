import sys, os
sys.path.insert(0, os.getcwd())
import bot
for n in ("deckilo.com", "crewval.com", "ojcrew.com"):
    js = bot.get_site(n)
    print("\n==", n, len(js))
    for j in js: print("  ", j["title"][:110], "|", j["url"][-60:], "| mine" if bot.my_rank(j) else "")
