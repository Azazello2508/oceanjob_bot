"""Поиск новых Telegram-каналов с вакансиями.

Бот читает посты своих каналов (bot.ALL_POSTS) и замечает, на какие ещё каналы в них ссылаются
(@имя или t.me/имя). Раз в «полную» проверку открывает до 3 таких каналов, считает в них вакансии
за неделю (сколько JDPO/DP, сколько оффшор) и, если канал полезный, один раз предлагает его в чате:
/addchannel имя — подключить, /skipchannel имя — больше не предлагать.

Файлы (пишет сам бот, руками не править):
  discover.json        — сколько раз каналы упоминались, что уже проверено/предложено/отклонено
  channels_extra.json  — каналы, подключённые командой /addchannel (bot.py добавляет их к CHANNELS)
"""

import html
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE_FILE = Path("discover.json")
EXTRA_FILE = Path("channels_extra.json")
MENTION_RE = re.compile(r"(?:t(?:elegram)?\.me/(?:s/)?|(?<![\w.@])@)([A-Za-z][A-Za-z0-9_]{3,31})\b")
NAME_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{3,31}")
# Ссылка-приглашение в закрытую группу: t.me/+AbCd… или t.me/joinchat/AbCd… (17.12.2026: код из PR #13 потерялся)
INVITE_RE = re.compile(r"t(?:elegram)?\.me/(?:\+|joinchat/)([A-Za-z0-9_-]{10,})")
# Название закрытой группы похоже на вакансии — тогда вступаем и смотрим
INVITE_TITLE_RE = re.compile(r"vacan|job|crew|seam[ae]n|seafar|marin|maritim|offshore|fleet|ship|sea|sailor|deck|"
                             r"dpo|vessel|вакан|работ|моря|морск|флот|крюинг|крюінг|судн|оффшор|офшор|матрос|штурман", re.I)
INVITES_PER_RUN = 1    # смотреть не больше одного приглашения за полную проверку (лимит вступлений — в tguser)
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
                  "UK work permit seaman", "AB UK work permit", "UK visa sponsorship seafarer", "second officer vacancy", "third officer offshore", "2nd officer jobs", "junior DPO", "DP trainee", "trainee DPO", "JDPO vacancy", "3rd officer DPO", "DP sea time vacancy",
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
                  "non DP vessel", "non DP AHTS", "tug supply vacancy", "offshore tug jobs",
                  # 17.12.2026: турецкий оффшор (Sakarya, Чёрное море) и турецкие крюинги — идут следующими (индекс был 85)
                  "römorkör iş ilanı", "offshore Türkiye", "PSV iş ilanı", "sondaj gemisi iş ilanı", "DP operatör iş ilanı",
                  "Karadeniz gaz sahası iş", "Turkey offshore vacancy", "Turkish tug jobs",
                  "gemi adamı iş ilanları", "denizci iş ilanları", "zabit iş ilanı", "gemi personeli ilanları",
                  "denizcilik iş ilanları", "offshore iş ilanları", "açık deniz gemi personeli", "DP operatör",
                  "Turkey offshore jobs", "Turkish crewing", "crewing Istanbul", "Black Sea offshore jobs",
                  "Karadeniz offshore", "uzakyol vardiya zabiti", "ikinci kaptan iş ilanı", "römorkör personel ilanı",
                  "Tuzla gemi adamı", "Türk denizciler iş",
                  # 17.12.2026: Западная Африка и Каспий — только оффшор (владелец: «выдели для них ячейку»)
                  "Angola offshore jobs", "Ghana offshore jobs", "Gulf of Guinea vessel jobs", "Port Harcourt marine jobs",
                  "Lagos offshore vessel crew", "Equatorial Guinea offshore", "Senegal offshore jobs", "Cameroon offshore jobs",
                  "Caspian offshore jobs", "Caspian vessel crew", "Baku offshore vacancy", "Baku crewing",
                  "Aktau offshore jobs", "Kazakhstan offshore vacancy", "Turkmenistan offshore jobs",
                  "Каспий оффшор вакансии", "вакансии Актау моряки", "вакансии Баку моряки", "dənizçi vakansiya",
                  "gəmi vakansiya", "Xəzər dənizçi"]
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
    """Подключить самому: сильный канал, или группа без веб-страницы с 4+ вакансиями за неделю — её читает второй
    аккаунт, который владелец завёл именно чтобы вступать в группы (17.12.2026: «зачем мы его создавали»)."""
    return ((r["jobs"] >= AUTO_JOBS and (r["jdpo"] >= 2 or r["off"] >= 5))
            or (r.get("via") == "user" and (r["jobs"] >= MIN_JOBS or (r["jobs"] >= 3 and (r["jdpo"] >= 1 or r["off"] >= 2)))))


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


def scan_invites(s, all_posts, links, today):
    """Ссылки-приглашения в закрытые группы из текста постов и скрытых ссылок (s["invites"]: код → сколько раз, где)."""
    inv = s.setdefault("invites", {})
    for chan in set(all_posts) | set(links):
        upto = s["upto"].get(chan.lower(), 0)
        found = [(n, h) for n, text in all_posts.get(chan, []) if n > upto for h in INVITE_RE.findall(text)]
        found += [(n, h) for n, url in links.get(chan, []) if n > upto for h in INVITE_RE.findall(url)]
        for n, h in set(found):                   # один пост — одно упоминание приглашения
            rec = inv.setdefault(h, {"n": 0, "ch": [], "last": today})
            rec["n"] += 1
            rec["last"] = today
            if chan.lower() not in rec["ch"]:
                rec["ch"].append(chan.lower())
    old = (datetime.fromisoformat(today) - timedelta(days=60)).strftime("%Y-%m-%d")
    s["invites"] = {h: v for h, v in inv.items() if v["last"] >= old}


def try_invites(bot, s, today, by_user, limit=INVITES_PER_RUN, gap_h=None):
    """Закрытые группы: приглашение, встреченное 2+ раза или в 2+ каналах, смотрим без вступления; название похоже
    на вакансии — вступаем (лимит владельца: 3 в сутки, пауза 2 ч), считаем вакансии за неделю: 4+ — читаем дальше
    и сообщаем, меньше — выходим."""
    if not by_user:
        return 0
    import tguser
    done = s.setdefault("inv_done", {})
    if s.get("inv_fix", 0) < 2:   # 19.12.2026: «посмотреть» (ChatInvitePeek) считалось вступлением — проверить заново
        s["inv_fix"] = 2      # 2 — ещё раз: «уже состою» не записывалось в joined, группа выпадала из чтения
        for h in [h for h, v in done.items() if "вак." in v or "не открылось" in v]:
            del done[h]
    joined = tguser.joined()    # закрытая группа, в которую на самом деле не вступили, — не читаем (иначе ошибка)
    s["user_chans"] = [c for c in s.get("user_chans", []) if not tguser.is_private(c) or c.lower() in joined]
    cands = sorted([(len(v["ch"]), v["n"], h) for h, v in s.get("invites", {}).items()
                    if h not in done and (v["n"] >= 2 or len(v["ch"]) >= 2)], reverse=True)
    joined_n = 0
    for _, _, h in cands:
        if limit <= 0:
            break
        limit -= 1
        try:
            info = tguser.check_invite(h)
        except Exception as e:                    # приглашение просрочено / отозвано
            print(f"Приглашение {h[:6]}…: {e}")
            done[h] = f"{today} не открылось"
            continue
        title = info["title"]
        if not INVITE_TITLE_RE.search(title):
            print(f"Приглашение {h[:6]}… «{title}» — не похоже на вакансии")
            done[h] = f"{today} не про вакансии: {title[:40]}"
            continue
        week_ago = datetime.now(timezone.utc) - timedelta(days=7)
        res = None
        if info["already"] or info.get("peek"):
            name = f"id{info['id']}"
            tguser.remember_invite(name, h, member=info["already"])
            try:      # уже состоим или группу можно посмотреть без вступления — сначала считаем вакансии
                res = _count(bot, [t for _, t, _, _ in tguser.messages(name, week_ago, limit=300, join_first=False)])
            except Exception as e:
                print(f"Закрытая группа «{title}»: не прочиталась ({e})")
                done[h] = f"{today} не прочиталась"
                continue
            if info.get("peek"):
                print(f"Закрытая группа «{title}» (посмотрел без вступления): {res}")
                if res["jobs"] < MIN_JOBS:
                    done[h] = f"{today} {res['jobs']} вак. (не вступал)"
                    continue
        if not info["already"]:
            if not tguser.can_join(gap_h):
                print(f"Приглашение «{title}»: вступлю позже (лимит вступлений)")
                return joined_n                   # не отмечаем — попробуем в следующую проверку
            if joined_n and gap_h is not None:
                _pause()
            name = tguser.join_invite(h, gap_h)
            if name == "?":
                done[h] = f"{today} заявка отправлена"
                joined_n += 1
                continue
            if not name:
                return joined_n
            joined_n += 1
        if res is None:
            try:
                res = _count(bot, [t for _, t, _, _ in tguser.messages(name, week_ago, limit=300, join_first=False)])
            except Exception as e:
                print(f"Закрытая группа «{title}»: не прочиталась ({e})")
                done[h] = f"{today} не прочиталась"
                continue
        print(f"Закрытая группа «{title}» ({name}): {res}")
        done[h] = f"{today} {res['jobs']} вак."
        s.setdefault("titles", {})[name] = title
        if res["jobs"] >= MIN_JOBS:
            _add_user(s, name)
            text = (f"🔐 <b>Вступил в закрытую группу</b> «{title}» (второй аккаунт)\n"
                    f"За неделю: {res['jobs']} вакансий по твоим должностям (JDPO / DP — {res['jdpo']}, оффшор — {res['off']}).\n"
                    f"Нашёл по ссылке-приглашению в постах ({len(s['invites'][h]['ch'])} канал(а)). Не нужна: /removechannel {name}")
            try:
                day = getattr(bot, "_DAY", None)
                mid = bot.send(text, html_mode=True)
                if day is not None:
                    day.setdefault("alert_ids", []).append(mid)
            except Exception as e:
                print(f"Не отправил сообщение о группе: {e}")
        elif not info["already"]:
            tguser.leave(name)                    # мало вакансий — выходим, чтобы не копить лишние группы
    return joined_n

JOIN_NOW_PAUSE = (60, 150)   # «вступи сейчас»: пауза между вступлениями, секунд (вместо 2 часов)


def _pause():
    import random
    import time
    time.sleep(random.randint(*JOIN_NOW_PAUSE))


def queue(s, user_list=None):
    """Очередь второго аккаунта: группы, в которые он ещё не вступил (подключённые и сильные найденные)."""
    import tguser
    done = tguser.joined() | tguser.dead() | set(s.get("removed", {}))
    names = list(user_list if user_list is not None else tguser.USER_CHANNELS + user_channels())
    strong = sorted([(r["jdpo"], r["off"], r["jobs"], low) for low, r in s.get("checked", {}).items()
                     if r.get("via") == "user" and _strong(r) and low not in s.get("skip", {})], reverse=True)
    names += [s["mentions"].get(low, {}).get("name", low) for *_, low in strong]
    out = []
    for n in names:
        if not tguser.is_private(n) and n.lower() not in done and n.lower() not in {o.lower() for o in out}:
            out.append(n)
    return out


def join_now(bot, s, today, day, want=3, user_list=None, extra=0):
    """Владелец 17.12.2026: «прям сейчас вступи в 3 новые группы». Вступает в подходящие группы из очереди (и по
    приглашениям), с паузами 1–2,5 мин вместо 2 ч. Лимит владельца — 3 в сутки — остаётся (неудачные попытки
    сегодня не считаются)."""
    import tguser
    st = tguser._load(tguser.SESSION_FILE) or {}
    utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ok_today = len(st.get("join_log", {}).get(utc, {}).get("ok", []))
    st["join_day"] = {utc: ok_today}
    st["join_extra"] = {utc: extra} if extra else {}
    st.pop("join_last", None)
    tguser._save(tguser.SESSION_FILE, st)
    want = max(0, min(want + extra, tguser.JOIN_PER_DAY + extra - ok_today))
    got, fail = [], []
    names = queue(s, user_list)

    def go(lst):
        for name in lst:
            if len(got) >= want or not tguser.can_join(0):
                break
            if got:
                _pause()
            res = tguser.join(name, gap_h=0)
            if res in ("joined", "requested"):
                _add_user(s, name)
                got.append(name)
            elif res in ("dead", "error"):
                fail.append(f"@{name} — {'группы больше нет' if res == 'dead' else 'ошибка'}")

    go(names)
    if len(got) < want and tguser.can_join(0):      # закрытые группы по приглашениям (4+ вакансий за неделю)
        try:
            if got:
                _pause()
            got += ["+"] * try_invites(bot, s, today, True, limit=6, gap_h=0)
        except Exception as e:
            fail.append(f"приглашения: {e}")
    if len(got) < want and tguser.can_join(0):
        # 19.12.2026: очередь кончилась (во все сильные группы уже вступил) — группы послабее (2+ вакансии за неделю)
        done = tguser.joined() | tguser.dead() | {n.lower() for n in names} | set(s.get("removed", {}))
        weak = [s["mentions"].get(low, {}).get("name", low) for *_, low in sorted(
            [(r["jdpo"], r["off"], r["jobs"], low) for low, r in s.get("checked", {}).items()
             if r.get("via") == "user" and r["jobs"] >= 2 and low not in done and low not in s.get("skip", {})],
            reverse=True)]
        names += weak
        go(weak)
    ok = tguser.join_log().get(utc, {}).get("ok", [])
    lines = []
    for o in ok:
        r = s.get("checked", {}).get(o.lstrip("@").lower())
        lines.append(f"• {html.escape(o)}" + (f" — за неделю {r['jobs']} вак. (оффшор {r['off']}, JDPO {r['jdpo']})" if r else ""))
    text = ("🤝 <b>Второй аккаунт: вступил в группы сегодня</b>\n" + "\n".join(lines) if lines
            else "🤝 <b>Второй аккаунт: сейчас не вступил ни в одну группу</b>")
    if fail:
        text += "\n\nНе вышло: " + html.escape("; ".join(fail))
    left = queue(s, user_list)
    text += f"\n\nВ очереди ещё: {len(left)}" + (f" ({', '.join('@' + n for n in left[:5])})" if left else "")
    print(text)
    try:      # отчёт для проверки без логов вахты (данные бота; без личного — только имена групп и итог)
        st2 = tguser._load(tguser.SESSION_FILE) or {}
        Path("join_report.json").write_text(json.dumps({
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "extra": extra,
            "ok_before": ok_today, "want": want, "candidates": len(names),
            "results": tguser.JOIN_RESULTS[-30:], "flood_until": st2.get("flood_until", ""),
            "join_day": st2.get("join_day", {}), "left": left[:20], "ok_today": ok,
            "requested": st2.get("requested", {})}, ensure_ascii=False, indent=1))
    except Exception as e:
        print(f"Не записал join_report.json: {e}")
    try:
        day.setdefault("alert_ids", []).append(bot.send(text, html_mode=True))
    except Exception as e:
        print(f"Не отправил отчёт о вступлениях: {e}")


def watchdog(bot, s, today, day):
    """Сторож второго аккаунта (17.12.2026): раз в день после 10:00 — если вчера были ошибки вступления или он не
    вступил ни в одну группу, хотя очередь не пуста, пишет владельцу."""
    import tguser
    if s.get("watch_day") == today or datetime.now(bot.LOCAL_TZ).hour < 10:
        return
    s["watch_day"] = today
    y = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
    rec = tguser.join_log().get(y, {"ok": [], "err": []})
    left = queue(s)
    if not rec["err"] and (rec["ok"] or not left):
        return
    text = "⚠️ <b>Второй аккаунт вчера</b>: " + (f"вступил в {len(rec['ok'])}" if rec["ok"] else "не вступил ни в одну группу")
    if rec["err"]:
        text += "\nОшибки:\n" + "\n".join("• " + html.escape(e) for e in rec["err"][:6])
    if left:
        text += f"\nЖдут в очереди: {len(left)} ({', '.join('@' + n for n in left[:5])})"
    try:
        day.setdefault("alert_ids", []).append(bot.send(text, html_mode=True))
    except Exception as e:
        print(f"Не отправил сообщение сторожа: {e}")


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
    links = dict(getattr(bot, "LINKS", {}))
    try:
        import tguser
        for k, v in tguser.LINKS.items():
            links.setdefault(k, []).extend(v)
    except Exception:
        pass
    scan_invites(s, bot.ALL_POSTS, links, today)   # до scan(): он сдвигает «upto»
    scan(s, bot.ALL_POSTS, known, today, getattr(bot, "FORWARDS", {}), bot.wanted)
    from_directory(s, known, today)
    tg_search(s, known, today)
    bot._DAY = day
    if by_user:
        dead = tguser.dead()      # групп больше нет — убираем из очереди, чтобы не тратили попытки
        s["user_chans"] = [c for c in s.get("user_chans", []) if c.lower() not in dead]
    try:
        try_invites(bot, s, today, by_user)
    except Exception as e:
        print(f"Закрытые группы: {e}")
    auto_off(bot, s, day, today)
    # сильные группы без веб-страницы, подключённые до 09.12.2026 13:40 (их запись затиралась) — восстановить
    for low, r in s["checked"].items():
        if r.get("via") == "user" and _strong(r) and low not in known and low not in s["skip"] and low not in s["removed"]:
            _add_user(s, s["mentions"].get(low, {}).get("name", low))
    if by_user:
        try:
            if getattr(bot, "JOIN_NOW", False):
                join_now(bot, s, today, day, extra=getattr(bot, "JOIN_EXTRA", 0))
            watchdog(bot, s, today, day)
        except Exception as e:
            print(f"Второй аккаунт (вступления/сторож): {e}")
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
