import bot, json
qs = bot.WEB_QUERIES[:6]
key = __import__("os").environ.get("TAVILY_API_KEY", "")
print("key set:", bool(key))
since = "x"
for q in qs:
    r = bot.SESSION.post("https://api.tavily.com/search", timeout=40, headers={"Authorization": f"Bearer {key}"},
        json={"query": q, "search_depth": "basic", "max_results": 20, "start_date": (bot.datetime.now(bot.timezone.utc)-bot.timedelta(days=2)).strftime("%Y-%m-%d"),
              "include_published_date": True, "exclude_domains": bot.web_hosts_skip()})
    print("==", q, r.status_code)
    if r.status_code >= 400: print(r.text[:300]); continue
    for x in r.json().get("results", []):
        ok = bot.web_take(x.get("title",""), x.get("content","") or "", x.get("url",""))
        print("  ", "OK " if ok else "-- ", (x.get("published_date") or "")[:10], x.get("title","")[:90], "|", x.get("url","")[:100])
