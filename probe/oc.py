import sys, os; sys.path.insert(0, os.getcwd())
import bot
js = bot.get_site("oceancrew.org")
print("TOTAL", len(js))
for j in js:
    if "/drilling/" in j["url"]: print("DRILL", bot.job_region(j), j["url"][-60:], "|", j["title"][:100])
