import sys; sys.path.insert(0, ".")
import bot
js = bot.get_ukrcrewing()
print("TOTAL", len(js))
for j in js:
    print(" ", "OFF" if j.get("offshore") else "   ", "AHT" if bot.is_aht(j["title"]) else "", j["title"][:140])
