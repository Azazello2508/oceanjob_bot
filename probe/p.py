import sys, os
sys.path.insert(0, os.getcwd())
import bot
js = bot.get_site("deckilo.com")
print("== deckilo", len(js), "mine", sum(1 for j in js if bot.my_rank(j)))
for j in js: print("  ", j["title"][:100], "|", j["company"], "| mine" if bot.my_rank(j) else "")
