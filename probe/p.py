import sys, os
sys.path.insert(0, os.getcwd())
import bot
js = bot.get_site("jobs.tospeople.com")
print("== TOS", len(js))
for j in js: print("  ", j["id"], j["title"][:90], "| mine" if bot.my_rank(j) else "")
