"""Зонд LinkedIn: сколько вакансий дают разные запросы и страницы."""
import re, time
from bs4 import BeautifulSoup
import bot

QUERIES = bot.LINKEDIN_QUERIES
_unused = ['"DP Trainee"', '"Trainee DPO"', '"DP Operator"', 'DPO vessel', '"Junior Officer" offshore',
    '"Deck Officer" offshore', '"2nd Officer" DPO', '"Chief Officer" DPO', '"Officer of the Watch" offshore', 'PSV officer',
    'AHTS officer', 'CSOV officer', '"DP Officer"', '"Junior DP"', '"Third Officer" offshore', '"Deck Cadet" offshore']
seen_all = set()
for q in QUERIES:
    for start in (0,):
        time.sleep(12)
        r = bot.http_get(bot.LINKEDIN_URL, timeout=30, params={"keywords": q, "location": "Worldwide", "geoId": "92000000",
                                                              "f_TPR": "r604800", "sortBy": "DD", "start": start})
        cards = []
        for card in BeautifulSoup(r.text, "html.parser").find_all("li"):
            a = card.find("a", href=re.compile(r"/jobs/view/"))
            m = re.search(r"/jobs/view/(?:[^/?]*-)?(\d+)", a["href"]) if a else None
            if not m:
                continue
            t = card.find("h3"); c = card.find("h4")
            title = t.get_text(" ", strip=True) if t else ""
            comp = c.get_text(" ", strip=True) if c else ""
            cards.append((m.group(1), title, comp))
        new = [c for c in cards if c[0] not in seen_all]
        seen_all.update(c[0] for c in cards)
        good = [c for c in new if bot.wanted(c[1]) and not bot.LINKEDIN_SKIP_RE.search((c[1] + " " + c[2]).lower())]
        print(f"{q!r} start={start}: status {r.status_code}, карточек {len(cards)}, новых {len(new)}, подходят по названию {len(good)}")
        for c in good[:6]:
            print("    ", c[1][:70], "|", c[2][:30], "| offshore" if bot.is_offshore(c[1] + " " + c[2]) else "")
        if len(cards) < 10:
            break
print("Всего уникальных карточек:", len(seen_all))
