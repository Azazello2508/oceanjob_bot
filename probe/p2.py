import sys, os
sys.path.insert(0, os.getcwd())
import bot
js = bot.get_site("crewing.rynda.io")
print("== RYNDA", len(js), "mine", sum(1 for j in js if bot.my_rank(j)))
for j in js[:70]: print("  ", j["id"], j["title"][:90], "| mine" if bot.my_rank(j) else "")
