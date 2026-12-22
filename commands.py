"""Команды в чате бота. Запускается каждые 4 минуты внутри вахты (check.yml), поэтому
ответ на команду приходит в течение ~4 минут (дольше, если в этот момент идёт проверка вакансий).

Команды принимаются только из чата владельца (TELEGRAM_CHAT_ID).
commands.json — номер последнего прочитанного сообщения (пишет сам бот).
"""

import html
import json
import re
from datetime import datetime
from pathlib import Path

import bot
import discover
import features
import match
import tracker

STATE_FILE = Path("commands.json")
KEEP_CMDS = ("/addchannel", "/removechannel", "/skipchannel")   # ответы, которые держатся в чате весь день
MENU_VERSION = 7
STATE = {}          # состояние commands.json (нужно /open)
# Компании с сайтов (bot.TRACKED_COMPANIES) — как их искать в тексте вакансии; при изменении списка +1 к версии
WATCH_VERSION = 1
WATCH_COMPANIES = ["dof", "olympic", "havila", "allseas", "subsea7", "boskalis", "windcat",
                   "bourbon", "van oord", "jan de nul", "kuok", "posh"]
MENU = [
    ("profile", "Моя анкета — по ней бот оценивает вакансии"),
    ("applied", "Мои отклики и напоминания"),
    ("dp", "DP-стаж: сколько набрано и что дальше"),
    ("check", "Проверить компанию: /check Alpha Crew"),
    ("companies", "Что открыто на сайтах DOF, Olympic, Havila и др."),
    ("trainee", "Программы для новичков в оффшоре"),
    ("open", "5 компаний для письма без вакансии"),
    ("interview", "Подготовка к собеседованию: /interview DOF"),
    ("watch", "Следить за компанией: /watch Bourbon"),
    ("channels", "Новые каналы, которые нашёл бот"),
    ("settings", "Текущие настройки и фильтры"),
    ("exclude", "Скрывать вакансии со словом: /exclude cruise, yacht"),
    ("include", "Убрать слово-исключение: /include cruise"),
    ("salary", "Мин. зарплата $/мес: /salary 9000 (0 — выкл)"),
    ("joining", "Посадка не позже N дней: /joining 30 (0 — выкл)"),
    ("stats", "Статистика зарплат за эту неделю"),
    ("refresh", "Обновить список вакансий сейчас"),
    ("crewings", "Прислать справочник крюингов"),
    ("help", "Что умеет бот"),
]

HELP = """🤖 <b>Команды</b>
/profile — твоя анкета: по ней бот ставит каждой вакансии оценку «подходит мне» 0–100 и присылает лучшие сразу 🔔
/applied — мои отклики (отметить: «✅ Откликнулся» под 🔔 или ✅ в приложении); через 6 и 14 дней без ответа напомню и дам повторное письмо
/dp — DP-стаж по схеме NI: сколько набрано и что дальше (<code>/dp +28</code> — добавить дни, <code>/dp sim</code> — прошёл тренажёр)
/check <i>компания или почта</i> — проверить агентство: давно ли публикует вакансии, почта, сайт, было ли подозрительное
/companies — что сейчас открыто на сайтах DOF, Olympic, Havila, Allseas, Subsea7, Boskalis
/trainee — оффшорные компании, которые берут новичков (приходит и само, 1-го числа)
/open — 5 компаний, которым стоит написать без вакансии, с готовым письмом (приходит и само, по средам)
/interview <i>компания</i> — вопросы к собеседованию по темам, подсказки, ответы по-английски и что известно о компании
/watch <i>компания</i> — сразу сообщать о вакансиях этой компании (<code>/unwatch</code> — перестать)
/channels — каналы: какие приносят вакансии, какие молчат, что бот нашёл сам; <code>/addchannel имя</code> — подключить, <code>/removechannel имя</code> — убрать, <code>/skipchannel имя</code> — не предлагать
/settings — текущие настройки
/exclude <i>слово</i> — скрывать вакансии с этим словом (можно несколько через запятую: <code>/exclude cruise, yacht, tanker</code>)
/include <i>слово</i> — убрать слово из исключений (<code>/include all</code> — убрать все)
/salary <i>сумма</i> — показывать вакансии с зарплатой от этой суммы, $ в месяц (<code>/salary 9000</code>; <code>/salary 0</code> — выключить)
/joining <i>дни</i> — только посадка в ближайшие N дней (<code>/joining 30</code>; <code>/joining 0</code> — выключить)
/stats — статистика зарплат за текущую неделю (<code>/stats off</code> / <code>/stats on</code> — присылать ли по понедельникам)
/refresh — обновить список сейчас
/crewings — прислать справочник крюингов
/tglogin +номер — войти в Telegram, чтобы бот читал группы и закрытые каналы (/tgcode 1 2 3 4 5 — код, /tglogout — выйти)

Ответ приходит в течение нескольких минут. Вакансии без зарплаты или без даты посадки фильтры не скрывают."""


def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:
        return {"offset": 0, "menu": 0}


def parse_number(arg):
    """«9000», «9 000», «9k», «off» → число (off/выкл → 0). None — если не понятно."""
    a = arg.strip().lower().replace(" ", "").replace("$", "")
    if a in ("off", "выкл", "нет", "0", ""):
        return 0 if a else None
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)(k|к)?", a)
    if not m:
        return None
    v = float(m.group(1).replace(",", "."))
    return int(v * 1000 if m.group(2) else v)


def handle(cmd, arg, settings):
    """Выполняет команду. Возвращает (ответ, изменились_ли_настройки)."""
    if cmd == "/start" and arg.strip()[:3] in ("ap_", "ck_"):    # ссылки из приложения: ✅ и 🔍
        a = arg.strip()
        return (tracker.add_application(a[3:]) if a.startswith("ap_") else tracker.report_for_key(a[3:])), False
    if cmd in ("/start", "/help"):
        return HELP, False
    if cmd in ("/tglogin", "/tgcode", "/tglogout"):   # вход в Telegram под аккаунтом владельца (tguser.py)
        import tguser
        if cmd == "/tglogin":
            return tguser.start_login(arg), False
        if cmd == "/tgcode":
            return tguser.finish_login(arg), False
        return tguser.logout(), False
    if cmd == "/applied":
        return tracker.applied_list(), False
    if cmd == "/check":
        return tracker.company_report(arg), False
    if cmd == "/companies":
        return tracker.companies_text(), False
    if cmd == "/trainee":
        return tracker.trainee_text(), False
    if cmd == "/open":
        return tracker.open_text(STATE), False
    if cmd == "/interview" or re.fullmatch(r"/interview_\d+", cmd):     # /interview_3 — тема 3
        return tracker.interview_text(cmd[11:] or arg), False
    if cmd == "/dp":
        p = match.load_profile()
        a = arg.strip().lower()
        sim = p["dp_cert"] in ("simulator", "limited", "unlimited")
        field = "dp_days2" if sim else "dp_days"
        if a in ("sim", "simulator", "тренажер", "тренажёр"):
            if not sim:
                p["dp_cert"] = "simulator"
            msg = "✅ Отметил: тренажёр пройден. Дальше дни идут в шаг 4.\n\n"
        elif re.fullmatch(r"[+-]?\d{1,4}", a):
            n = int(a)
            p[field] = max(0, p[field] + n if a[0] in "+-" else n)
            if not p["dp_cert"]:
                p["dp_cert"] = "induction"
            msg = f"✅ DP-стаж обновлён.\n\n"
        elif a:
            return "Не понял. Примеры: <code>/dp +28</code>, <code>/dp 45</code>, <code>/dp sim</code>", False
        else:
            return match.dp_progress(p), False
        match.save_profile(p)
        return msg + match.dp_progress(p), False
    if cmd in ("/profile", "/anketa", "/анкета"):
        if not arg.strip():
            p = match.load_profile()
            return (match.describe(p) + "\n\n<b>Как заполнить:</b> скопируйте шаблон, впишите свои ответы и отправьте боту "
                    "одним сообщением (лишние пункты можно удалить):\n<pre>" + html.escape(match.TEMPLATE) + "</pre>"
                    "\nИли нажмите кнопку «📝 Анкета» под полем ввода — откроется форма."), False
        raw = match.parse_template(arg)
        if not raw:
            return "Не понял анкету. Пришлите её по шаблону: /profile", False
        old = match.load_profile()
        if old.get("filled"):
            raw = {**{k: v for k, v in old.items()}, **raw}
        p = match.clean_profile(raw)
        match.save_profile(p)
        return "✅ Анкета сохранена (зашифрована).\n\n" + match.describe(p), True
    if cmd in ("/watch", "/unwatch"):
        p = match.load_profile()
        words = [w.strip().lower() for w in re.split(r"[,;\n]", arg) if w.strip()]
        if not words:
            return "👀 Слежу за: " + (", ".join(p["watch"]) or "ни за кем") + "\nДобавить: <code>/watch Bourbon</code>", False
        if cmd == "/watch":
            p["watch"] += [w for w in words if w not in p["watch"]]
        else:
            p["watch"] = [w for w in p["watch"] if w not in words]
        match.save_profile(p)
        return "👀 Слежу за: " + (", ".join(p["watch"]) or "ни за кем"), True
    if cmd == "/removechannel":
        name = discover.clean_name(arg)
        if not name:
            return "Напишите имя канала, например: <code>/removechannel offshore_jobs</code>", False
        discover.remove_channel(name)
        return f"🗑 Канал @{html.escape(name)} больше не читаю. Вернуть: /addchannel {html.escape(name)}", False
    if cmd in ("/addchannel", "/skipchannel"):
        name = discover.clean_name(arg)
        if not name:
            return f"Напишите имя канала, например: <code>{cmd} offshore_jobs</code>", False
        if cmd == "/addchannel":
            discover.add_channel(name)
            return f"✅ Канал @{html.escape(name)} подключён — читаю его со следующей проверки (≈15 минут).", False
        discover.skip_channel(name)
        return f"👌 Канал @{html.escape(name)} больше не предлагаю.", False
    if cmd == "/channels":
        s = discover.load_state()
        extra = discover.extra_channels()
        rows, dead = discover.channel_report(bot.CHANNELS)
        lines = [f"📡 <b>Каналы</b>: читаю {len(bot.CHANNELS)}" + (f", из них подключены тобой или ботом: {len(extra)}" if extra else "")]
        top = [f"@{html.escape(c)} {n}" for n, c in rows if n][:12]
        if top:
            lines.append("🏆 Больше всего вакансий за 30 дней: " + ", ".join(top))
        if dead:
            lines.append("💤 Месяц без подходящих вакансий: " + ", ".join("@" + html.escape(c) for c in dead[:15])
                         + "\nУбрать: <code>/removechannel имя</code>")
        wait = [k for k in s["suggested"] if k not in {c.lower() for c in extra}]
        if wait:
            lines.append("🔎 Ждут твоего ответа: " + ", ".join("@" + html.escape(s["mentions"].get(k, {}).get("name", k)) for k in wait[-10:]))
        cand = sorted(((v["n"], v["name"]) for k, v in s["mentions"].items()
                       if k not in s["suggested"] and k not in s["skip"] and k not in s["notchan"] and k not in s["checked"]),
                      reverse=True)[:6]
        if cand:
            lines.append("⏳ Скоро проверю: " + ", ".join(f"@{html.escape(n)}" for c, n in cand))
        lines.append(f"🙅 Оказались не каналами (личные аккаунты): {len(s['notchan'])}")
        lines.append("\nБот сам ищет каналы: по упоминаниям и пересылкам в постах и по адресам из справочника крюингов. "
                     "Сильные (10+ вакансий в неделю, из них JDPO/DP или оффшор) подключает сам, средние — предлагает.\n"
                     "Подключить любой: <code>/addchannel имя</code> · убрать: <code>/removechannel имя</code>")
        return "\n".join(lines), False
    if cmd == "/settings":
        return features.describe(settings), False
    if cmd == "/exclude":
        words = [w.strip().lower() for w in re.split(r"[,;\n]", arg) if w.strip()]
        if not words:
            return "Напишите слово после команды, например: <code>/exclude cruise</code>", False
        added = [w for w in words if w not in settings["exclude"]]
        settings["exclude"] += added
        return (f"🚫 Теперь скрываю вакансии со словами: {html.escape(', '.join(added))}" if added
                else "Эти слова уже в исключениях."), bool(added)
    if cmd == "/include":
        words = [w.strip().lower() for w in re.split(r"[,;\n]", arg) if w.strip()]
        if words == ["all"] or words == ["все"]:
            settings["exclude"] = []
            return "✅ Все слова-исключения убраны.", True
        gone = [w for w in words if w in settings["exclude"]]
        settings["exclude"] = [w for w in settings["exclude"] if w not in gone]
        if not gone:
            return "Таких слов в исключениях нет. Посмотреть список: /settings", False
        return f"✅ Убрал из исключений: {html.escape(', '.join(gone))}", True
    if cmd == "/salary":
        v = parse_number(arg)
        if v is None:
            return "Напишите сумму в $ в месяц, например: <code>/salary 9000</code> (0 — выключить)", False
        settings["min_salary"] = v
        return (f"💰 Показываю вакансии с зарплатой от ${v:,}/мес (без указанной зарплаты — тоже показываю)."
                .replace(",", " ") if v else "💰 Фильтр по зарплате выключен."), True
    if cmd == "/joining":
        v = parse_number(arg)
        if v is None:
            return "Напишите число дней, например: <code>/joining 30</code> (0 — выключить)", False
        settings["joining_days"] = v
        return (f"📅 Показываю вакансии с посадкой в ближайшие {v} дн. (без даты — тоже показываю)."
                if v else "📅 Фильтр по дате посадки выключен."), True
    if cmd == "/stats":
        a = arg.strip().lower()
        if a in ("off", "on", "выкл", "вкл"):
            settings["weekly_stats"] = a in ("on", "вкл")
            return ("📊 Статистика будет приходить по понедельникам." if settings["weekly_stats"]
                    else "📊 Статистику по понедельникам больше не присылаю."), False
        stats = features.load_stats()
        text = features.report(stats, features.week_of(datetime.now(bot.LOCAL_TZ)))
        return text or "📊 За эту неделю данных пока нет.", False
    if cmd == "/refresh":
        Path("force.txt").write_text("1")
        return "🔄 Обновляю список, это займёт несколько минут.", False
    if cmd == "/crewings":
        Path("send_crewings.txt").write_text("1")
        return "📇 Готовлю справочник крюингов, пришлю в течение нескольких минут.", False
    return "Не знаю такой команды. Список команд: /help", False


def callback(data):
    """Нажатие inline-кнопки: ap:<ключ> — откликнулся, ck:<ключ> — проверить компанию, st:<ключ>:r|n|x — статус."""
    kind, _, rest = data.partition(":")
    if kind == "ap":
        return tracker.add_application(rest)
    if kind == "ck":
        return tracker.report_for_key(rest)
    if kind == "st":
        k, _, st = rest.partition(":")
        return tracker.set_status(k, st)
    return ""


def profile_keyboard():
    """Кнопка «📝 Анкета» под полем ввода: открывает форму, форма возвращает ответы боту (sendData).
    Текущая анкета передаётся в адресе после «#» — эта часть адреса на сервер не уходит."""
    import base64
    p = match.load_profile()
    blob = base64.urlsafe_b64encode(json.dumps(p, ensure_ascii=False).encode()).decode()
    return {"keyboard": [[{"text": "📝 Анкета", "web_app": {"url": bot.APP_URL + "#profile=" + blob}}]],
            "resize_keyboard": True, "one_time_keyboard": True}


def mailbox():
    """Публикует открытый ключ и забирает зашифрованную анкету, если её положили в репозиторий."""
    pub = match.public_key()
    if not match.PUBKEY_FILE.exists() or match.PUBKEY_FILE.read_text().strip() != pub:
        match.PUBKEY_FILE.write_text(pub + "\n")
    if not match.IMPORT_FILE.exists():
        return
    try:
        raw = json.loads(match.unseal(json.loads(match.IMPORT_FILE.read_text())))
        p = match.clean_profile(raw)
        match.save_profile(p)
        Path("force.txt").write_text("1")
        bot.send("✅ Анкета сохранена (зашифрована).\n\n" + match.describe(p)
                 + "\nСписок с оценками «подходит мне» обновится через несколько минут.", html_mode=True)
    except Exception as e:
        print(f"Анкета из репозитория не открылась: {e}")
    match.IMPORT_FILE.unlink()


def main():
    try:
        mailbox()
    except Exception as e:
        print(f"Почтовый ящик анкеты: {e}")
    state = load_state()
    STATE.clear()
    STATE.update(state)
    state = STATE
    if state.get("menu") != MENU_VERSION:        # меню команд (кнопка «/» в Telegram)
        r = bot.tg("setMyCommands", tries=2,
                   data={"commands": json.dumps([{"command": c, "description": d} for c, d in MENU])})
        if r.ok:
            state["menu"] = MENU_VERSION
    if not state.get("username"):                 # имя бота — для ссылок ✅ и 🔍 из приложения
        r = bot.tg("getMe", tries=2)
        if r.ok:
            state["username"] = r.json()["result"].get("username", "")
    if Path("send_companies.txt").exists():      # одноразово: прислать список с сайтов компаний
        Path("send_companies.txt").unlink()
        try:
            bot.send(tracker.companies_text(), html_mode=True)
        except Exception as e:
            print(f"Список сайтов компаний: {e}")
    if state.get("watch_v") != WATCH_VERSION:    # одноразово: компании с сайтов → в список «👀 слежу»
        try:
            p = match.load_profile()
            if p.get("filled"):
                add = [w for w in WATCH_COMPANIES if w not in p["watch"]]
                p["watch"] += add
                match.save_profile(p)
                if add:
                    bot.send("👀 Добавил в список «слежу»: " + ", ".join(add) + "\nВсе: /watch, убрать: /unwatch имя")
                state["watch_v"] = WATCH_VERSION
        except Exception as e:
            print(f"Список компаний: {e}")
    try:
        tracker.daily(state)                    # напоминания об откликах, 1-го числа — программы для новичков
    except Exception as e:
        print(f"Ежедневные напоминания: {e}")
    r = bot.tg("getUpdates", tries=2, data={"offset": state.get("offset", 0), "timeout": 0,
                                           "allowed_updates": json.dumps(["message", "callback_query"])})
    if not r.ok:
        print(f"Команды: Telegram не отдал сообщения: {r.text[:200]}")
        return
    settings = features.load_settings()
    changed_any = False
    for u in r.json().get("result", []):
        state["offset"] = u["update_id"] + 1
        cb = u.get("callback_query")
        if cb:                                    # кнопки под сообщениями: ✅ откликнулся, 🔍 проверить, статус отклика
            if str(((cb.get("message") or {}).get("chat") or {}).get("id")) != str(bot.CHAT_ID):
                continue
            bot.tg("answerCallbackQuery", tries=1, data={"callback_query_id": cb["id"]})
            try:
                answer = callback(cb.get("data") or "")
            except Exception as e:
                answer = f"Не получилось: {html.escape(str(e))}"
            if answer:
                bot.send(answer, html_mode=True)
            continue
        msg = u.get("message") or {}
        if str(msg.get("chat", {}).get("id")) != str(bot.CHAT_ID):
            continue                              # чужие чаты не слушаем
        if msg.get("web_app_data"):               # анкета из формы (кнопка «📝 Анкета»)
            try:
                p = match.clean_profile(json.loads(msg["web_app_data"]["data"]))
                match.save_profile(p)
                answer, changed_any = "✅ Анкета сохранена (зашифрована).\n\n" + match.describe(p), True
            except Exception as e:
                answer = f"Не получилось сохранить анкету: {html.escape(str(e))}"
            bot.send(answer + "\nСписок обновится через несколько минут.", html_mode=True)
            continue
        text = (msg.get("text") or "").strip()
        if not text.startswith("/"):
            continue
        cmd, arg = (re.split(r"\s", text, maxsplit=1) + [""])[:2]
        cmd = cmd.split("@")[0].lower()
        print(f"Команда: {cmd}")
        if cmd == "/tgcode":
            bot.delete(msg["message_id"])          # код входа в чате не оставляем
        try:
            answer, changed = handle(cmd, arg, settings)
        except Exception as e:
            answer, changed = f"Не получилось выполнить команду: {html.escape(str(e))}", False
        if changed:
            changed_any = True
            answer += "\nСписок обновится через несколько минут."
        try:
            if cmd in ("/profile", "/anketa", "/анкета"):   # кнопка формы анкеты под полем ввода
                bot.send(answer, html_mode=True, markup=profile_keyboard())
            else:
                for part in (answer if isinstance(answer, list) else [answer]):
                    mid = bot.send(part, html_mode=True)
                    if cmd in KEEP_CMDS:           # подтверждение про каналы не стирается чисткой до конца дня
                        today = datetime.now(bot.LOCAL_TZ).strftime("%Y-%m-%d")
                        state["keep"] = [k for k in state.get("keep", []) if k[1] == today] + [[mid, today]]
        except Exception as e:
            print(f"Команды: не отправил ответ: {e}")
    if changed_any or settings != features.load_settings():
        features.save_settings(settings)
        if changed_any:
            Path("force.txt").write_text("1")      # перерисовать список с новыми фильтрами
    STATE_FILE.write_text(json.dumps(state))


if __name__ == "__main__":
    main()
