import json, sys
sys.path.insert(0, ".")
import tguser, discover
st = tguser._load(tguser.SESSION_FILE) or {}
safe = {k: v for k, v in st.items() if k not in ("s",)}
print("KEYS", list(st.keys()))
for k in ("joined", "dead", "requested", "join_day", "join_last", "flood_until", "join_extra"):
    print(k, json.dumps(safe.get(k), ensure_ascii=False))
print("join_log", json.dumps(safe.get("join_log"), ensure_ascii=False, indent=1))
s = json.load(open("discover.json"))
print("QUEUE", discover.queue(s))
print("can_join", tguser.can_join(0), tguser._join_blocked(st, __import__('datetime').datetime.now(__import__('datetime').timezone.utc), 0))
