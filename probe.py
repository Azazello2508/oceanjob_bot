"""Временный зонд: новые источники через настоящий get_site() бота."""
import os
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
import bot
for name in ["atlasnextwave.com", "spinnaker-global.com"]:
    try:
        jobs = bot.get_site(name)
        print(f"### {name}: найдено {len(jobs)}")
        for j in jobs:
            print("   ", j["id"], "|", j["title"][:100], "| UK:", bot.uk_permit(j["title"])[:40])
    except Exception as e:
        print(f"### {name}: ОШИБКА {e}")
