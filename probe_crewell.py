import os
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
import bot
for k in ("seafarerjobs.com", "martide.com", "scm-crew.com"):
    j = bot.get_site(k); print(k, "->", len(j)); [print("  ", x["id"], "|", x["title"]) for x in j[:8]]
