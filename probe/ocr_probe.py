import os, sys, time
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
sys.path.insert(0, os.getcwd())
import bot, ocr
ocr.OCR_BUDGET = 400
print("tesseract:", ocr.available())
tot = img = 0
t0 = time.time()
for c in bot.CHANNELS:
    try:
        jobs = bot.get_channel(c)
    except Exception as e:
        print(c, "ошибка", e); continue
    o = [j for j in jobs if bot.OCR_MARK in j["title"]]
    tot += len(jobs); img += len(o)
    for j in o[:3]:
        print(f"--- {c} {j['url']}\n{j['title'][:400]}\n")
print("каналов", len(bot.CHANNELS), "вакансий", tot, "из них с картинок", img, "картинок распознано", ocr._used, "секунд", int(time.time() - t0))
