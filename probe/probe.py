import sys; sys.path.insert(0, ".")
import bot
for n in bot.SITEMAPS:
    j = bot.get_sitemap(n); print("==", n, len(j), flush=True)
    for x in j: print("   ", x["title"], "|", x["url"])
