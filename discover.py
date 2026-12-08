"""Поиск новых Telegram-каналов с вакансиями.

Бот читает посты своих каналов (bot.ALL_POSTS) и замечает, на какие ещё каналы в них ссылаются
(@имя или t.me/имя). Раз в «полную» проверку открывает до 3 таких каналов, считает в них вакансии
за неделю (сколько JDPO/DP, сколько оффшор) и, если канал полезный, один раз предлагает его в чате:
/addchannel имя — подключить, /skipchannel имя — больше не предлагать.

Файлы (пишет сам бот, руками не править):
  discover.json        — сколько раз каналы упоминались, что уже проверено/предложено/отклонено
  channels_extra.json  — каналы, подключённые командой /addchannel (bot.py добавляет их к CHANNELS)
"""

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE_FILE = Path("discover.json")
EXTRA_FILE = Path("channels_extra.json")
MENTION_RE = re.compile(r"(?:t(?:elegram)?\.me/(?:s/)?|(?<![\w.@])@)([A-Za-z][A-Za-z0-9_]{3,31})\b")
NAME_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{3,31}")
SKIP_WORDS = ("joinchat", "share", "addstickers", "proxy", "iv", "contact")
CHECKS_PER_RUN = 3
MIN_MENTIONS = 2       # канал должен упоминаться хотя бы в 2 постах
MIN_JOBS = 4           # и иметь хотя бы 4 вакансии за неделю
RECHECK_DAYS = 7


def clean_name(text):
    """«@Name», «t.me/Name», «https://t.me/s/Name» → «Name» (или "")."""
    t = (text or "").strip().split()[0] if (text or "").strip() else ""
    t = re.sub(r"^(?:https?://)?(?:t(?:elegram)?\.me/)(?:s/)?", "", t).lstrip("@").strip("/")
    return t if NAME_RE.fullmatch(t) else ""


def load_state():
    try:
        s = json.loads(STATE_FILE.read_text())
    except Exception:
        s = {}
    for k in ("mentions", "upto", "checked", "suggested", "skip"):
        s.setdefault(k, {})
    return s


def save_state(s):
    STATE_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=1))


def extra_channels():
    try:
        return [c for c in json.loads(EXTRA_FILE.read_text()) if NAME_RE.fullmatch(c)]
    except Exception:
        return []


def add_channel(name):
    extra = extra_channels()
    if name.lower() not in {c.lower() for c in extra}:
        extra.append(name)
        EXTRA_FILE.write_text(json.dumps(extra, indent=1))
    s = load_state()
    s["suggested"].pop(name.lower(), None)
    s["skip"].pop(name.lower(), None)
    save_state(s)


def skip_channel(name):
    s = load_state()
    s["skip"][name.lower()] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    s["suggested"].pop(name.lower(), None)
    save_state(s)


def scan(s, all_posts, known, today):
    """Считает упоминания других каналов в новых постах (каждый пост — один раз)."""
    for chan, posts in all_posts.items():
        upto = s["upto"].get(chan.lower(), 0)
        for n, text in posts:
            if n <= upto:
                continue
            names = {m.lower(): m for m in MENTION_RE.findall(text)}
            for low, orig in names.items():
                if (low in known or low == chan.lower() or low.endswith("bot") or low in SKIP_WORDS
                        or low in s["skip"]):
                    continue
                rec = s["mentions"].setdefault(low, {"name": orig, "n": 0, "last": today})
                rec["n"] += 1
                rec["last"] = today
        if posts:
            s["upto"][chan.lower()] = max(upto, max(n for n, _ in posts))
    old = (datetime.fromisoformat(today) - timedelta(days=60)).strftime("%Y-%m-%d")
    s["mentions"] = {k: v for k, v in s["mentions"].items() if v["last"] >= old}


def check(bot, name):
    """Открывает t.me/s/имя и считает вакансии за последние 7 дней. None — если это не публичный канал."""
    from bs4 import BeautifulSoup
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    url, posts, opened = f"https://t.me/s/{name}", [], False
    for _ in range(3):
        page = BeautifulSoup(bot.http_get(url, timeout=30).text, "html.parser")
        msgs = page.select("div.tgme_widget_message[data-post]")
        if not msgs:
            break
        opened = True
        oldest = None
        for m in msgs:
            box, t = m.select_one("div.tgme_widget_message_text"), m.select_one("time[datetime]")
            when = datetime.fromisoformat(t["datetime"]) if t else None
            if when:
                oldest = min(oldest or when, when)
            if box and when and when >= week_ago:
                posts.append(box.get_text("\n", strip=True))
        if oldest is None or oldest < week_ago:
            break
        url = f"https://t.me/s/{name}?before={min(bot.num(m['data-post']) for m in msgs)}"
    if not opened:
        return None
    jobs = [t for t in posts if bot.wanted(t)]
    return {"jobs": len(jobs), "jdpo": sum(bool(bot.is_junior_dp(t) or bot.is_dp_officer(t)) for t in jobs),
            "off": sum(bool(bot.is_offshore(t)) for t in jobs), "posts": len(posts)}


def run(bot, day):
    """Вызывает bot.py при полной проверке: считает упоминания, проверяет кандидатов, предлагает лучший канал."""
    s = load_state()
    today = datetime.now(bot.LOCAL_TZ).strftime("%Y-%m-%d")
    known = {c.lower() for c in bot.CHANNELS}
    scan(s, bot.ALL_POSTS, known, today)
    recheck = (datetime.now(bot.LOCAL_TZ) - timedelta(days=RECHECK_DAYS)).strftime("%Y-%m-%d")
    cands = sorted([(v["n"], k) for k, v in s["mentions"].items()
                    if v["n"] >= MIN_MENTIONS and k not in known and k not in s["suggested"] and k not in s["skip"]
                    and s["checked"].get(k, {}).get("date", "") < recheck], reverse=True)[:CHECKS_PER_RUN]
    best = None
    for _, low in cands:
        name = s["mentions"][low]["name"]
        try:
            res = check(bot, name)
        except Exception as e:
            print(f"Новый канал @{name}: не открылся ({e})")
            res = None
        s["checked"][low] = dict(res or {}, date=today)
        print(f"Новый канал @{name}: {res}")
        if res and res["jobs"] >= MIN_JOBS and (best is None or
                                                 (res["jdpo"], res["off"], res["jobs"]) > (best[1]["jdpo"], best[1]["off"], best[1]["jobs"])):
            best = (name, res)
    if best:
        name, r = best
        text = (f"🔎 <b>Нашёл новый канал</b> @{name}\n"
                f"За неделю: {r['jobs']} вакансий по твоим должностям (JDPO / DP — {r['jdpo']}, оффшор — {r['off']}).\n"
                f"На него ссылались в других каналах {s['mentions'][name.lower()]['n']} раз.\n\n"
                f"Подключить: /addchannel {name}\nНе надо: /skipchannel {name}")
        try:
            mid = bot.send(text, html_mode=True)
            day.setdefault("alert_ids", []).append(mid)
            s["suggested"][name.lower()] = today
        except Exception as e:
            print(f"Не отправил предложение канала: {e}")
    save_state(s)
