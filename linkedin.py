"""Опрос LinkedIn отдельной задачей (.github/workflows/linkedin.yml), раз в час на новом сервере.

LinkedIn быстро начинает отвечать «слишком часто» (429) серверу, который спрашивает его часами, —
а вахта (check.yml) живёт на одном сервере ~5,5 часа. Поэтому LinkedIn спрашивает эта короткая задача:
все запросы из bot.LINKEDIN_QUERIES с паузами, результат — в linkedin_cache.json (пишет сама, руками не править).
bot.py берёт вакансии LinkedIn из этого файла (get_linkedin).
"""

import json
from datetime import datetime, timedelta, timezone

import bot

KEEP_DAYS = 7


def main():
    try:
        cache = json.loads(bot.LINKEDIN_CACHE.read_text())
    except Exception:
        cache = {"ok": "2000-01-01T00:00:00+00:00", "jobs": [], "cards": []}
    bot.LINKEDIN_DEEP_PER_RUN = 8
    # LinkedIn обычно отвечает на первые несколько запросов, а дальше — «слишком часто».
    # Поэтому каждый запуск начинаем с другого места списка: за несколько часов ответ получат все.
    q = list(bot.LINKEDIN_QUERIES)
    start = cache.get("start", 0) % len(q)
    jobs, answered, total = bot.fetch_linkedin(q[start:] + q[:start])
    cache["start"] = start + max(answered, 3)
    now = datetime.now(timezone.utc)
    cut = (now - timedelta(days=KEEP_DAYS)).isoformat()
    print(f"LinkedIn ответил на {answered} из {total} запросов, подходящих вакансий: {len(jobs)}")
    if answered:
        cache["ok"] = now.isoformat()
    old = {j["id"]: j for j in cache.get("jobs", []) if j.get("found_at", "") >= cut}
    for j in jobs:
        j["found_at"] = old.get(j["id"], {}).get("found_at", now.isoformat())
        old[j["id"]] = j
    cache["jobs"] = sorted(old.values(), key=lambda j: j["found_at"], reverse=True)[:300]
    cards = {c["id"]: c for c in cache.get("cards", [])}
    cards.update({c["id"]: c for c in bot.LINKEDIN_CARDS})
    cache["cards"] = list(cards.values())[-300:]
    cache["last"] = {"time": now.isoformat(), "answered": answered, "total": total}
    bot.LINKEDIN_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
