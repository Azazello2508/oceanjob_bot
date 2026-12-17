import re, sys
sys.path.insert(0, ".")
import bot
from bs4 import BeautifulSoup
r = bot.http_get("https://ukrcrewing.com.ua/en/vacancy", timeout=30)
s = BeautifulSoup(r.text, "html.parser")
for f in s.find_all("form"):
    print("FORM", f.get("action"), f.get("method"), [i.get("name") for i in f.find_all(["input","select"])][:20])
for a in s.find_all("a", href=re.compile(r"page|v_")):
    print("  PG", a.get_text(strip=True)[:30], a["href"][:150])
for u in ["https://ukrcrewing.com.ua/en/vacancy?v_fleet=2",
          "https://ukrcrewing.com.ua/en/vacancy?v_fleet=2&v_position=2",
          "https://ukrcrewing.com.ua/en/vacancy?v_position=70",
          "https://ukrcrewing.com.ua/en/vacancy?v_position=68",
          "https://ukrcrewing.com.ua/en/vacancy?v_fleet=2&v_position=26"]:
    r = bot.http_get(u, timeout=30); s = BeautifulSoup(r.text, "html.parser")
    rows = [ (a.find_parent("tr") or a.parent).get_text(" | ", strip=True)[:150] for a in s.find_all("a", href=re.compile(r"/en/vacancy/\d+"))]
    print("\n=====", u, r.status_code, len(rows))
    for x in rows[:12]: print("  ", x)
