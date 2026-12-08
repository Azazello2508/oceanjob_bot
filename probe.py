import os, json, time
os.environ.setdefault("TELEGRAM_TOKEN","x"); os.environ.setdefault("TELEGRAM_CHAT_ID","0")
import bot, sitefinder
from datetime import date
crew=json.load(open("crewings.json"))
c=sitefinder.candidates(bot,crew,sitefinder.load(),date.today())
print("candidates",len(c))
for _,d,name in c[:30]:
    t=time.time()
    try:
        page,jobs=sitefinder.explore(bot,d)
        print(f"{d:30} {time.time()-t:4.0f}s page={page} n={len(jobs)}")
        for u,ti in jobs[:4]: print("     ",ti[:70],"|",u[:90])
    except Exception as e:
        print(f"{d:30} {time.time()-t:4.0f}s ERR {str(e)[:80]}")
