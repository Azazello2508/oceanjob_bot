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
import features

STATE_FILE = Path("commands.json")
MENU_VERSION = 1
MENU = [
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
/settings — текущие настройки
/exclude <i>слово</i> — скрывать вакансии с этим словом (можно несколько через запятую: <code>/exclude cruise, yacht, tanker</code>)
/include <i>слово</i> — убрать слово из исключений (<code>/include all</code> — убрать все)
/salary <i>сумма</i> — показывать вакансии с зарплатой от этой суммы, $ в месяц (<code>/salary 9000</code>; <code>/salary 0</code> — выключить)
/joining <i>дни</i> — только посадка в ближайшие N дней (<code>/joining 30</code>; <code>/joining 0</code> — выключить)
/stats — статистика зарплат за текущую неделю (<code>/stats off</code> / <code>/stats on</code> — присылать ли по понедельникам)
/refresh — обновить список сейчас
/crewings — прислать справочник крюингов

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
    if cmd in ("/start", "/help"):
        return HELP, False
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


def main():
    state = load_state()
    if state.get("menu") != MENU_VERSION:        # меню команд (кнопка «/» в Telegram)
        r = bot.tg("setMyCommands", tries=2,
                   data={"commands": json.dumps([{"command": c, "description": d} for c, d in MENU])})
        if r.ok:
            state["menu"] = MENU_VERSION
    r = bot.tg("getUpdates", tries=2, data={"offset": state.get("offset", 0), "timeout": 0,
                                           "allowed_updates": json.dumps(["message"])})
    if not r.ok:
        print(f"Команды: Telegram не отдал сообщения: {r.text[:200]}")
        return
    settings = features.load_settings()
    changed_any = False
    for u in r.json().get("result", []):
        state["offset"] = u["update_id"] + 1
        msg = u.get("message") or {}
        if str(msg.get("chat", {}).get("id")) != str(bot.CHAT_ID):
            continue                              # чужие чаты не слушаем
        text = (msg.get("text") or "").strip()
        if not text.startswith("/"):
            continue
        cmd, _, arg = text.partition(" ")
        cmd = cmd.split("@")[0].lower()
        print(f"Команда: {cmd}")
        try:
            answer, changed = handle(cmd, arg, settings)
        except Exception as e:
            answer, changed = f"Не получилось выполнить команду: {html.escape(str(e))}", False
        if changed:
            changed_any = True
            answer += "\nСписок обновится через несколько минут."
        try:
            bot.send(answer, html_mode=True)
        except Exception as e:
            print(f"Команды: не отправил ответ: {e}")
    if changed_any or settings != features.load_settings():
        features.save_settings(settings)
        if changed_any:
            Path("force.txt").write_text("1")      # перерисовать список с новыми фильтрами
    STATE_FILE.write_text(json.dumps(state))


if __name__ == "__main__":
    main()
