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
CHECKS_PER_RUN = 8
MIN_SCORE = 2          # упоминание в посте = 1, пересылка из канала = 2, адрес из справочника крюингов = 1
MIN_JOBS = 4           # предложить: хотя бы 4 вакансии за неделю
AUTO_JOBS = 10         # подключить самому: 10+ вакансий за неделю и 2+ JDPO/DP или 5+ оффшор
SUGGEST_PER_RUN = 2
RECHECK_DAYS = 14
# Поиск Telegram со второго аккаунта владельца (tguser.search): по одному запросу за полную проверку,
# не больше SEARCH_PER_DAY в день — чтобы Telegram не счёл аккаунт ботом
SEARCH_QUERIES = ["crewing", "offshore vacancies", "DPO vacancy", "seaman jobs", "крюинг", "вакансии моряков",
                  "offshore jobs", "seafarer jobs", "chief officer vacancy", "морские вакансии", "crew vacancies",
                  "работа в море", "dp officer", "maritime jobs", "вакансии оффшор", "marine vacancy",
                  "крюинговая компания", "vessel jobs", "seaman vacancy", "вакансии для моряков",
                  "AHTS vacancy", "anchor handling jobs",
                  "PSV vacancy", "DSV crew", "SOV jobs",
                  # 12.12.2026 (вечер, просьба владельца «ищи где только возможно»): должности, non-DP, регионы,
                  # оффшорные компании и крюинги — идут первыми, т.к. индекс поиска сейчас здесь
                  "UK work permit seaman", "AB UK work permit", "UK visa sponsorship seafarer", "second officer vacancy", "third officer offshore", "2nd officer jobs", "junior DPO", "DP trainee",
                  "старпом вакансии", "второй помощник", "третий помощник", "вакансии AHTS", "вакансии PSV",
                  "буксир вакансии", "оффшор работа", "вакансії моряків", "крюінг", "offshore crewing",
                  "supply vessel jobs", "crew boat jobs", "CTV jobs", "offshore wind crew", "North Sea jobs",
                  "Middle East offshore jobs", "Gulf offshore vacancy", "West Africa offshore jobs",
                  "Nigeria offshore jobs", "Guyana offshore jobs", "Brazil offshore jobs", "Mexico offshore jobs",
                  "Select Offshore", "OSM Thome", "TOS offshore", "Anglo-Eastern offshore", "Bourbon offshore",
                  "Tidewater", "Zamil offshore", "Halul offshore", "crewing Odessa", "crewing Batumi",
                  "crewing Mumbai", "crewing Manila", "crewing Riga", "crewing Klaipeda", "crewing Split",
                  # 12.12.2026: владелец нашёл «Drilling & Marine Jobs» сам — таких запросов не было
                  "drilling marine jobs", "drilling jobs", "marine jobs", "rig jobs", "oil gas offshore jobs",
                  "jack-up jobs", "FPSO jobs",
                  "ERRV jobs", "drillship jobs", "seismic vessel jobs", "flotel jobs", "survey vessel crew",
                  # 12.12.2026: non-DP суда — вход в оффшор без DP (просьба владельца)
                  "non DP vessel", "non DP AHTS", "tug supply vacancy", "offshore tug jobs"]
SEARCH_PER_DAY = 12
DEAD_DAYS = 30         # канал без подходящих вакансий столько дней — в /channels «молчащие»
AUTO_OFF_DAYS = 14     # столько дней читаю канал и ни одной подходящей вакансии — отключаю сам
AUTO_OFF_PER_DAY = 3   # не больше стольких за день (защита от ошибки: вдруг сломался разбор постов)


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
    for k in ("mentions", "upto", "checked", "suggested", "skip", "yield", "removed", "notchan"):
        s.setdefault(k, {})
    return s


def save_state(s):
    STATE_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=1))


def extra_channels():
    try:
        return [c for c in json.loads(EXTRA_FILE.read_text()) if NAME_RE.fullmatch(c)]
    except Exception:
        return []


def user_channels():
    """Найденные группы/каналы без веб-страницы — читаются под аккаунтом владельца (tguser)."""
    s = load_state()
    return [c for c in s.get("user_chans", []) if NAME_RE.fullmatch(c) and c.lower() not in s["removed"]]


def _strong(r):
    return r["jobs"] >= AUTO_JOBS and (r["jdpo"] >= 2 or r["off"] >= 5)


def _add_user(s, name):
    uc = s.setdefault("user_chans", [])
    if name.lower() not in {c.lower() for c in uc}:
        uc.append(name)


def add_channel(name, state=None):
    """state — состояние run(), которое сохранится потом (иначе run затрёт запись)."""
    s = state if state is not None else load_state()
    if s.get("checked", {}).get(name.lower(), {}).get("via") == "user":   # нет веб-страницы — читать под аккаунтом
        _add_user(s, name)
        for k in ("suggested", "skip", "removed"):
            s.setdefault(k, {}).pop(name.lower(), None)
        if state is None:
            save_state(s)
        return
    else:
        extra = extra_channels()
        if name.lower() not in {c.lower() for c in extra}:
            extra.append(name)
            EXTRA_FILE.write_text(json.dumps(extra, indent=1))
    s = load_state()
    s["suggested"].pop(name.lower(), None)
    s["skip"].pop(name.lower(), None)
    s["removed"].pop(name.lower(), None)
    save_state(s)


def removed_channels():
    """Каналы, убранные командой /removechannel (bot.py их не читает)."""
    return set(load_state()["removed"])


def remove_channel(name):
    s = load_state()
    s["removed"][name.lower()] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    save_state(s)
    extra = [c for c in extra_channels() if c.lower() != name.lower()]
    EXTRA_FILE.write_text(json.dumps(extra, indent=1))


def skip_channel(name):
    s = load_state()
    s["skip"][name.lower()] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    s["suggested"].pop(name.lower(), None)
    save_state(s)


def _bump(s, name, weight, today, how):
    low = name.lower()
    rec = s["mentions"].setdefault(low, {"name": name, "n": 0, "last": today})
    rec["n"] += weight
    rec["last"] = today
    rec.setdefault("how", [])
    if how not in rec["how"]:
        rec["how"].append(how)


def scan(s, all_posts, known, today, forwards=None, wanted=None):
    """Новые посты (каждый — один раз): упоминания и пересылки других каналов, и сколько подходящих
    вакансий принёс каждый наш канал (s["yield"]: канал → {дата: число})."""
    forwards = forwards or {}
    for k in ("mentions", "upto", "skip", "yield", "notchan"):
        s.setdefault(k, {})
    skip = lambda low, chan: (low in known or low == chan.lower() or low.endswith("bot") or low in SKIP_WORDS
                              or low in s["skip"] or low in s["notchan"])
    for chan, posts in all_posts.items():
        upto = s["upto"].get(chan.lower(), 0)
        fresh = [(n, text) for n, text in posts if n > upto]
        for n, text in fresh:
            for low, orig in {m.lower(): m for m in MENTION_RE.findall(text)}.items():
                if not skip(low, chan):
                    _bump(s, orig, 1, today, "упоминание")
        for n, src in forwards.get(chan, []):
            if n > upto and not skip(src.lower(), chan):
                _bump(s, src, 2, today, "пересылка")
        if wanted and fresh:
            y = s["yield"].setdefault(chan.lower(), {})
            y[today] = y.get(today, 0) + sum(1 for _, t in fresh if wanted(t))
        if posts:
            s["upto"][chan.lower()] = max(upto, max(n for n, _ in posts))
            s.setdefault("since", {}).setdefault(chan.lower(), min(s["yield"].get(chan.lower()) or [today]))  # читаю с …
    old = (datetime.fromisoformat(today) - timedelta(days=60)).strftime("%Y-%m-%d")
    s["mentions"] = {k: v for k, v in s["mentions"].items() if v["last"] >= old}
    cut = (datetime.fromisoformat(today) - timedelta(days=45)).strftime("%Y-%m-%d")
    for chan, y in s["yield"].items():
        s["yield"][chan] = {d: n for d, n in y.items() if d >= cut}


def from_directory(s, known, today):
    """Telegram-адреса из справочника крюингов (crewings.json) — тоже кандидаты (раз в день)."""
    if s.get("dir_day") == today:
        return
    s["dir_day"] = today
    try:
        comps = json.loads(Path("crewings.json").read_text()).get("companies", {})
    except Exception:
        return
    for c in comps.values():
        for t in c.get("telegram", []):
            name = clean_name(t)
            low = name.lower()
            if (name and low not in known and not low.endswith("bot") and low not in s["skip"]
                    and low not in s["notchan"] and "справочник" not in s["mentions"].get(low, {}).get("how", [])):
                _bump(s, name, 1, today, "справочник")


def check(bot, name):
    """Открывает t.me/s/имя и считает вакансии за последние 7 дней. None — если это не публичный канал."""
    from bs4 import BeautifulSoup
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    url, posts, opened = f"https://t.me/s/{name}", [], False
    for _ in range(3):
        r = bot.http_get(url, timeout=30)
        if r.status_code != 200:
            raise RuntimeError(f"код {r.status_code}")   # не путать сбой с «это не канал»
        page = BeautifulSoup(r.text, "html.parser")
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
    return _count(bot, posts)


def _count(bot, posts):
    jobs = [t for t in posts if bot.wanted(t)]
    return {"jobs": len(jobs), "jdpo": sum(bool(bot.is_junior_dp(t) or bot.is_dp_officer(t)) for t in jobs),
            "off": sum(bool(bot.is_offshore(t)) for t in jobs), "posts": len(posts)}


def check_user(bot, name):
    """То же, что check(), но под аккаунтом владельца (группы и каналы без веб-страницы), без вступления."""
    import tguser
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    res = _count(bot, [t for _, t, _, _ in tguser.messages(name, week_ago, limit=200, join_first=False)])
    return dict(res, via="user")


def tg_search(s, known, today):
    """Один запрос в поиск Telegram (по кругу), найденные группы/каналы — кандидаты (вес 2)."""
    try:
        import tguser
        if not tguser.available():
            return
    except Exception:
        return
    cnt = s.setdefault("search_cnt", {})
    if cnt.get(today, 0) >= SEARCH_PER_DAY:
        return
    i = s.get("search_i", 0) % len(SEARCH_QUERIES)
    q = SEARCH_QUERIES[i]
    s["search_i"] = i + 1
    s["search_cnt"] = {today: cnt.get(today, 0) + 1}
    try:
        found = tguser.search(q)
    except Exception as e:
        print(f"Поиск Telegram «{q}»: {e}")
        return
    print(f"Поиск Telegram «{q}»: {[f[0] for f in found]}")
    for name, kind, members in found:
        low = name.lower()
        if low in known or low.endswith("bot") or low in s["skip"] or low in s["notchan"]:
            continue
        if "поиск Telegram" not in s["mentions"].get(low, {}).get("how", []):
            _bump(s, name, 2, today, "поиск Telegram")


def run(bot, day):
    """Вызывает bot.py при полной проверке: собирает кандидатов, проверяет до 8, сильные каналы подключает сам,
    средние (до 2 за раз) предлагает."""
    s = load_state()
    today = datetime.now(bot.LOCAL_TZ).strftime("%Y-%m-%d")
    known = {c.lower() for c in bot.CHANNELS} | set(s["removed"]) | {c.lower() for c in user_channels()}
    try:
        import tguser
        known |= {c.lower() for c in tguser.USER_CHANNELS}
        by_user = tguser.available()
    except Exception:
        by_user = False
    scan(s, bot.ALL_POSTS, known, today, getattr(bot, "FORWARDS", {}), bot.wanted)
    from_directory(s, known, today)
    tg_search(s, known, today)
    auto_off(bot, s, day, today)
    # сильные группы без веб-страницы, подключённые до 09.12.2026 13:40 (их запись затиралась) — восстановить
    for low, r in s["checked"].items():
        if r.get("via") == "user" and _strong(r) and low not in known and low not in s["skip"]:
            _add_user(s, s["mentions"].get(low, {}).get("name", low))
    recheck = (datetime.now(bot.LOCAL_TZ) - timedelta(days=RECHECK_DAYS)).strftime("%Y-%m-%d")
    cands = sorted([(v["n"], k) for k, v in s["mentions"].items()
                    if v["n"] >= MIN_SCORE and k not in known and k not in s["suggested"] and k not in s["skip"]
                    and k not in s["notchan"] and s["checked"].get(k, {}).get("date", "") < recheck],
                   reverse=True)[:CHECKS_PER_RUN]
    good = []
    for _, low in cands:
        name = s["mentions"][low]["name"]
        try:
            res = check(bot, name)
            if res is None and by_user:           # нет веб-страницы (группа) — смотрим под аккаунтом владельца
                res = check_user(bot, name)
        except Exception as e:
            print(f"Новый канал @{name}: не открылся ({e})")
            continue                              # сеть — попробуем в другой раз
        print(f"Новый канал @{name}: {res}")
        if res is None:                           # личный аккаунт или закрытая группа — больше не проверяем
            s["notchan"][low] = today
            continue
        s["checked"][low] = dict(res, date=today)
        if res["jobs"] >= MIN_JOBS:
            good.append((name, res))
    good.sort(key=lambda x: (x[1]["jdpo"], x[1]["off"], x[1]["jobs"]), reverse=True)
    suggested = 0
    for name, r in good:
        strong = _strong(r)
        how = ", ".join(s["mentions"][name.lower()].get("how", [])) or "упоминание"
        if r.get("via") == "user":
            how += " (без веб-страницы — читаю со второго аккаунта)"
        stat = (f"За неделю: {r['jobs']} вакансий по твоим должностям (JDPO / DP — {r['jdpo']}, оффшор — {r['off']}).\n"
                f"Где нашёл: {how}.")
        if strong:
            add_channel(name, s)
            text = f"✅ <b>Подключил новый канал</b> @{name}\n{stat}\n\nНе нужен: /removechannel {name}"
        elif suggested < SUGGEST_PER_RUN:
            text = f"🔎 <b>Нашёл новый канал</b> @{name}\n{stat}\n\nПодключить: /addchannel {name}\nНе надо: /skipchannel {name}"
        else:
            continue                              # остальных предложу в следующие проверки
        try:
            mid = bot.send(text, html_mode=True)
            day.setdefault("alert_ids", []).append(mid)
            if not strong:
                s["suggested"][name.lower()] = today
                suggested += 1
        except Exception as e:
            print(f"Не отправил сообщение о канале: {e}")
    save_state(s)


def silent(s, today, days=AUTO_OFF_DAYS):
    """Каналы, которые читаются не меньше days дней и не дали ни одной подходящей вакансии."""
    cut = (datetime.fromisoformat(today) - timedelta(days=days)).strftime("%Y-%m-%d")
    out = []
    for low, since in s.get("since", {}).items():
        if since > cut or low in s["removed"]:
            continue
        if not any(n for d, n in s["yield"].get(low, {}).items() if d >= cut):
            out.append(low)
    return out


def auto_off(bot, s, day, today):
    """Отключает каналы, молчащие AUTO_OFF_DAYS дней (раз в день, до AUTO_OFF_PER_DAY), и сообщает об этом.
    Только те, что сегодня прочитались (значит, разбор работает, а вакансий там просто нет)."""
    if s.get("off_day") == today:
        return
    read_today = {c.lower(): c for c in bot.ALL_POSTS}
    if not read_today:
        return
    s["off_day"] = today
    names = {c.lower(): c for c in list(bot.CHANNELS) + user_channels()}
    try:
        import tguser
        names.update({c.lower(): c for c in tguser.USER_CHANNELS})
    except Exception:
        pass
    gone = [names.get(low, read_today[low]) for low in silent(s, today) if low in read_today and low in names]
    gone = gone[:AUTO_OFF_PER_DAY]
    if not gone:
        return
    for name in gone:
        s["removed"][name.lower()] = today
    extra = [c for c in extra_channels() if c.lower() not in {g.lower() for g in gone}]
    EXTRA_FILE.write_text(json.dumps(extra, indent=1))
    text = (f"💤 <b>Отключил молчащие каналы</b>: " + ", ".join("@" + g for g in gone)
            + f"\nЧитал их {AUTO_OFF_DAYS} дней — ни одной вакансии по твоим должностям."
            + "\n\nВернуть: " + ", ".join(f"/addchannel {g}" for g in gone))
    try:
        mid = bot.send(text, html_mode=True)
        day.setdefault("alert_ids", []).append(mid)
    except Exception as e:
        print(f"Не отправил сообщение об отключённых каналах: {e}")


def channel_report(channels):
    """Для /channels: сколько вакансий за 30 дней дал каждый наш канал; молчащие — предложить убрать."""
    s = load_state()
    today = datetime.now(timezone.utc).date()
    cut = (today - timedelta(days=DEAD_DAYS)).isoformat()
    rows, dead = [], []
    for c in channels:
        y = s["yield"].get(c.lower(), {})
        n = sum(v for d, v in y.items() if d >= cut)
        tracked = min(y) if y else ""
        rows.append((n, c))
        if y and n == 0 and tracked <= cut:
            dead.append(c)
    rows.sort(reverse=True)
    return rows, dead
