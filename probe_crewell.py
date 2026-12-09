import os, re, sys, json, html
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
import bot
t = bot.http_get("https://crewell.net/en/").text
for m in re.finditer(r'data-vacancies="([^"]+)"', t):
    d = json.loads(html.unescape(m.group(1)))
    print("KEYS", {k: len(v) for k, v in d.items()})
    for k, v in d.items():
        for x in v:
            print(k, json.dumps(x, ensure_ascii=False))
print("==== status of all SITES pages")
for k, s in bot.SITES.items():
    for p in s["pages"][:2]:
        try:
            r = bot.http_get(p)
            print(r.status_code, k, p, len(r.text))
        except Exception as e:
            print("ERR", k, p, e)
print(bot.http_get("https://ukrcrewing.com.ua/en").status_code, "ukrcrewing")
print(bot.http_get("https://crewell.net/en/companies/").status_code, "crewell companies (справочник)")
