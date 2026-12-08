"""Отклики, напоминания и проверка компаний.

- Отклики: кнопка «✅ Откликнулся» под 🔔-оповещением или ✅ в приложении (ссылка t.me/бот?start=ap_…).
  Хранятся зашифрованными в applications.enc (репозиторий открытый). Через 6 и 14 дней без ответа
  бот напоминает в чате и даёт готовое повторное письмо.
- Проверка компании: /check имя_или_почта, кнопка «🔍» под оповещением или в приложении (start=ck_…).
- Раз в месяц (1-го числа) — напоминание проверить программы для новичков (trainee / cadet).

Вызывается из commands.py (каждые 4 минуты внутри вахты).
"""

import hashlib
import html
import json
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlencode

import bot
import match

APPS_FILE = Path("applications.enc")
REMIND_DAYS = (6, 14)

# Оффшорные компании, у которых бывают программы для новичков / набор на DP-позиции.
# Только страницы, которые проверены зондом (открываются); бот вакансии с них не читает — это напоминание.
CAREER_PAGES = [   # проверены зондом 08.12.2026 (Bourbon и Tidewater — страницы вакансий не открылись, 404)
    ("DOF — вакансии и Graduate", "https://www.dof.com/vacancies"),
    ("Subsea7 — Graduate / начальные позиции", "https://careers.subsea7.com/go/Graduate-Jobs/9311155/"),
    ("Subsea7 — все оффшорные вакансии", "https://careers.subsea7.com/go/All-Offshore-Jobs/9310855/"),
    ("Østensjø — Trainees", "https://ostensjo.no/join-us/trainees/"),
    ("Østensjø — открытая анкета (оффшор)", "https://ostensjo.no/join-us/job-application/"),
    ("Boskalis — Traineeships", "https://careers.boskalis.com/traineeships"),
    ("Olympic — вакансии экипажа", "https://www.olympic.no/career-crew/"),
    ("Havila Shipping — вакансии", "https://www.havilashipping.no/career/vacancies"),
    ("Eidesvik — вакансии", "https://eidesvik.no/career/"),
    ("Allseas — вакансии", "https://www.allseas.com/en/careers"),
    ("SEACOR Marine — вакансии", "https://seacormarine.com/careers/"),
]


def key(url):
    return hashlib.sha1(url.encode()).hexdigest()[:10]


# ---------- Отклики ----------
def load_apps():
    if not APPS_FILE.exists():
        return {}
    try:
        return json.loads(match._fernet().decrypt(APPS_FILE.read_bytes()))
    except Exception as e:
        print(f"Отклики не прочитались: {e}")
        return {}


def save_apps(apps):
    APPS_FILE.write_bytes(match._fernet().encrypt(json.dumps(apps, ensure_ascii=False).encode()))


def find_job(k):
    """Вакансия из сегодняшнего списка по короткому ключу ссылки."""
    try:
        day = bot.load_day()
    except Exception:
        return None
    return next((j for j in day.get("jobs", []) if key(j["url"]) == k), None)


def job_record(j):
    import features
    i = features.tidy_info(j.get("info") or {})
    return {"url": j["url"], "rank": bot.apply_rank(i), "vessel": bot.apply_vessel(i),
            "company": (j.get("company") or i.get("company") or j.get("source", "").replace("Telegram: ", ""))[:40],
            "email": i.get("email", ""), "date": datetime.now(bot.LOCAL_TZ).strftime("%Y-%m-%d"),
            "status": "sent", "reminded": 0}


def add_application(k):
    apps = load_apps()
    if k in apps:
        return f"Уже записано: {html.escape(apps[k]['rank'])} — {html.escape(apps[k]['company'])}."
    j = find_job(k)
    if not j:
        return "Не нашёл эту вакансию в сегодняшнем списке — отметь её ✅ в приложении ещё раз после обновления."
    apps[k] = job_record(j)
    save_apps(apps)
    a = apps[k]
    return (f"✅ Записал отклик: <b>{html.escape(a['rank'])}</b>" + (f" · {html.escape(a['vessel'])}" if a["vessel"] else "")
            + f" · {html.escape(a['company'])}\nЕсли ответа не будет — напомню через {REMIND_DAYS[0]} дней "
            "и дам готовое повторное письмо. Все отклики: /applied")


def followup_link(a):
    if not a.get("email"):
        return ""
    d = a["date"][8:10] + "." + a["date"][5:7]
    body = (f"Good day,\n\nOn {d} I applied for the {a['rank']} position" + (f" on {a['vessel']}" if a["vessel"] else "")
            + ". I would like to confirm that I am still very interested and available.\n\n"
            "Please let me know if you need any additional documents.\n\nBest regards,")
    return bot.MAIL_PAGE + "?" + urlencode({"to": a["email"], "su": f"Follow-up: application for {a['rank']}",
                                            "body": body})


def status_buttons(k, a):
    row = []
    fu = followup_link(a)
    if fu:
        row.append({"text": "📧 Повторное письмо", "url": fu})
    return {"inline_keyboard": ([row] if row else []) + [[
        {"text": "💬 Ответили", "callback_data": f"st:{k}:r"},
        {"text": "❌ Отказ", "callback_data": f"st:{k}:n"},
        {"text": "🗑 Убрать", "callback_data": f"st:{k}:x"}]]}


def set_status(k, st):
    apps = load_apps()
    if k not in apps:
        return "Этого отклика уже нет в списке."
    a = apps[k]
    if st == "x":
        del apps[k]
        msg = f"🗑 Убрал отклик: {html.escape(a['rank'])} — {html.escape(a['company'])}"
    else:
        a["status"] = {"r": "reply", "n": "reject"}.get(st, "sent")
        msg = ("💬 Отлично! Отметил: ответили" if st == "r" else "❌ Отметил отказ — больше не напоминаю") + \
              f" ({html.escape(a['rank'])}, {html.escape(a['company'])})"
    save_apps(apps)
    return msg


def applied_list():
    apps = load_apps()
    if not apps:
        return ("📋 Откликов пока нет.\nОтметить: кнопка «✅ Откликнулся» под оповещением 🔔 или ✅ на карточке в приложении.")
    today = datetime.now(bot.LOCAL_TZ).date()
    mark = {"sent": "⏳", "reply": "💬", "reject": "❌"}
    rows = []
    for a in sorted(apps.values(), key=lambda a: a["date"], reverse=True)[:30]:
        days = (today - date.fromisoformat(a["date"])).days
        rows.append(f"{mark.get(a['status'], '⏳')} {a['date'][8:10]}.{a['date'][5:7]} · <b>{html.escape(a['rank'])}</b>"
                    + (f" · {html.escape(a['vessel'])}" if a["vessel"] else "") + f" · {html.escape(a['company'])}"
                    + (f" — {days} дн. без ответа" if a["status"] == "sent" and days >= REMIND_DAYS[0] else ""))
    n = {s: sum(a["status"] == s for a in apps.values()) for s in mark}
    return (f"📋 <b>Отклики</b>: {len(apps)} · ждём {n['sent']} · ответили {n['reply']} · отказ {n['reject']}\n"
            + "\n".join(rows))


def reminders():
    """Отклики без ответа 6 и 14 дней — напоминание с повторным письмом. Возвращает [(текст, кнопки)]."""
    apps = load_apps()
    today = datetime.now(bot.LOCAL_TZ).date()
    out = []
    for k, a in apps.items():
        days = (today - date.fromisoformat(a["date"])).days
        if a["status"] != "sent" or a["reminded"] >= len(REMIND_DAYS) or days < REMIND_DAYS[a["reminded"]]:
            continue
        if a.get("last_rem") and (today - date.fromisoformat(a["last_rem"])).days < REMIND_DAYS[1] - REMIND_DAYS[0]:
            continue                              # между напоминаниями — не меньше 8 дней
        a["reminded"] += 1
        a["last_rem"] = today.isoformat()
        text = (f"⏰ <b>{days} дней без ответа</b>\n{html.escape(a['rank'])}" + (f" · {html.escape(a['vessel'])}" if a["vessel"] else "")
                + f" · {html.escape(a['company'])}\n"
                + ("Напомни о себе — повторное письмо уже готово 👇" if a.get("email") else
                   "Почты в вакансии не было — напиши туда же, где откликался.")
                + f"\n<a href=\"{html.escape(a['url'])}\">Вакансия</a>")
        out.append((text, status_buttons(k, a)))
    if out:
        save_apps(apps)
    return out


# ---------- Проверка компании ----------
def _crewings():
    try:
        return json.loads(Path("crewings.json").read_text()).get("companies", {})
    except Exception:
        return {}


def _notes():
    try:
        return json.loads(match.NOTES_FILE.read_text())
    except Exception:
        return {}


def company_report(query="", job=None):
    """Что известно о компании: справочник крюингов, почта/сайт, подозрительное, брала ли новичков."""
    query = (query or "").strip()
    text = ""
    if job:
        text = job.get("full") or job.get("title") or ""
        info = job.get("info") or {}
        query = info.get("email") or job.get("company") or match.company_key(job, text) or query
    q = query.lower().strip()
    if len(q) < 3:
        return "Напишите название компании или почту: <code>/check Alpha Crew</code> или <code>/check hr@alphacrew.com</code>"
    domain = q.split("@")[-1] if "@" in q else ""
    crew = _crewings()
    hits = []
    for k, c in crew.items():
        names = [c.get("name", "").lower(), c.get("website", "").lower()] + [e.lower() for e in c.get("emails", [])]
        if any(q == n or (len(q) >= 4 and q in n) or (domain and n.endswith("@" + domain)) for n in names if n):
            hits.append(c)
    notes = _notes()
    note_keys = [k for k in notes if k == q or (len(q) >= 4 and (q in k or k in q)) or (domain and k == domain)]
    title = (hits[0].get("name") if hits and hits[0].get("name") else query)
    lines = [f"🔍 <b>Проверка: {html.escape(title[:50])}</b>"]
    warn = 0
    if hits:
        first = min(c.get("first", "9") for c in hits)
        total = sum(c.get("total", 0) for c in hits)
        off = sum(c.get("off", 0) for c in hits)
        lines.append(f"📇 В справочнике крюингов: да — вакансии с {first[8:10]}.{first[5:7]}, всего {total}"
                     + (f" (оффшор {off})" if off else ""))
        sites = sorted({c.get("website") for c in hits if c.get("website")})
        if sites:
            lines.append("🌐 Сайт: " + ", ".join(html.escape(s) for s in sites[:2]))
    else:
        lines.append("📇 В справочнике крюингов: не встречалась (новая или редкая компания)")
        warn += 1
    emails = sorted({e for c in hits for e in c.get("emails", [])} | ({q} if "@" in q else set()))
    for e in emails[:3]:
        d = e.split("@")[-1]
        if d in match.FREE_MAIL:
            big = any(b in (title + " " + text).lower() for b in match.BIG_NAMES)
            lines.append(f"📧 {html.escape(e)} — бесплатная почта" + (" ⚠️ у крупной компании так не бывает" if big else ""))
            warn += 2 if big else 0
        else:
            ok = _site_ok(d)
            lines.append(f"📧 {html.escape(e)} — почта на домене компании" + (" ✅ сайт открывается" if ok else
                                                                            " ⚠️ сайт домена не открылся" if ok is False else ""))
            warn += 1 if ok is False else 0
    flags, n, entry = {}, 0, 0
    for k in note_keys:
        n += notes[k]["n"]
        entry += notes[k].get("entry", 0)
        for f, c in notes[k].get("flags", {}).items():
            flags[f] = flags.get(f, 0) + c
    if job and job.get("flags"):
        for f in job["flags"]:
            flags[f] = flags.get(f, 0) + 1
    if flags:
        lines.append("🚩 Подозрительное в вакансиях: " + ", ".join(f"{html.escape(f)} ({c})" for f, c in flags.items()))
        warn += 3
    elif n or hits:
        lines.append("🚩 Подозрительного в вакансиях не замечено")
    if entry or q in match.entry_companies():
        lines.append("🚪 Брала новичков в оффшор: да")
    p = match.load_profile()
    if any(w in q or w in title.lower() for w in p.get("watch", [])):
        lines.append("👀 В твоём списке «следить»")
    lines.append("")
    lines.append("Итог: " + ("✅ выглядит нормально" if warn == 0 else "🟡 мало данных — проверь сайт и отзывы" if warn < 3
                             else "⚠️ будь осторожен: не плати за трудоустройство и не отправляй паспорт до контракта"))
    return "\n".join(lines)


def _site_ok(domain):
    try:
        r = bot.http_get(f"https://{domain}", timeout=10)
        return r.status_code < 500
    except Exception:
        return False


def report_for_key(k):
    j = find_job(k)
    if not j:
        return "Не нашёл эту вакансию в сегодняшнем списке. Проверить компанию по имени: <code>/check имя</code>"
    return company_report(job=j)


# ---------- Программы для новичков ----------
def trainee_text():
    p = match.load_profile()
    cos = sorted(match.entry_companies().items(), key=lambda x: -x[1].get("n", 0))[:10]
    lines = ["🎓 <b>Программы для новичков в оффшоре</b>",
             "Наборы trainee / cadet / JDPO часто открываются заранее и закрываются быстро — "
             "раз в месяц стоит проверить сайты и отправить заявку напрямую."]
    if cos:
        lines += ["", "🚪 <b>Брали без оффшорного опыта</b> (бот видел сам):"]
        lines += [f"• {html.escape(k)} — {v.get('n', 1)} ваканс., последняя {v.get('last', '')[8:10]}.{v.get('last', '')[5:7]}"
                  for k, v in cos]
    if p.get("watch"):
        lines += ["", "👀 <b>Твой список</b>: " + ", ".join(html.escape(w.title()) for w in p["watch"])]
    if CAREER_PAGES:
        lines += ["", "🌐 <b>Страницы вакансий оффшорных компаний</b>:"]
        lines += [f"• <a href=\"{html.escape(u)}\">{html.escape(n)}</a>" for n, u in CAREER_PAGES]
    lines += ["", "Совет: в письме пиши, что готов начать с JDPO / DP Trainee и закрыть DP-стаж. Прогресс по стажу: /dp"]
    return "\n".join(lines)


# ---------- Что сейчас открыто на сайтах оффшорных компаний ----------
def companies_text():
    """Список текущих вакансий с сайтов компаний (bot.get_companies), JDPO / DP — сверху."""
    jobs = bot.get_companies()
    if not jobs:
        return "🏢 На сайтах оффшорных компаний сейчас нет вакансий по твоим должностям."
    jd = lambda j: bool(bot.is_junior_dp(j["title"]) or re.search(r"dpo|cadet|trainee", j["title"], re.I))
    jobs.sort(key=lambda j: (not jd(j), j["company"]))
    lines = [f"🏢 <b>Сейчас открыто на сайтах оффшорных компаний</b> — {len(jobs)}"]
    for j in jobs:
        title = j["title"].rsplit(" — ", 1)[0]
        lines.append(f"{'🎯' if jd(j) else '•'} <a href=\"{html.escape(j['url'])}\">{html.escape(title[:70])}</a> — {html.escape(j['company'])}")
    lines.append("\n<i>DOF, Olympic, Havila, Allseas, Subsea7, Boskalis. Новые вакансии с этих сайтов бот присылает сам; "
                 "список целиком — /companies</i>")
    return "\n".join(lines)


# ---------- Ежедневные дела (из commands.py) ----------
def daily(state):
    """Раз в день после 10:00: напоминания об откликах; 1-го числа — программы для новичков."""
    now = datetime.now(bot.LOCAL_TZ)
    today = now.strftime("%Y-%m-%d")
    if now.hour < 10 or state.get("daily") == today:
        return
    state["daily"] = today
    for text, markup in reminders():
        try:
            bot.send(text, html_mode=True, markup=markup, loud=True)
        except Exception as e:
            print(f"Напоминание об отклике не ушло: {e}")
    if now.day == 1 and state.get("trainee") != now.strftime("%Y-%m"):
        state["trainee"] = now.strftime("%Y-%m")
        try:
            bot.send(trainee_text(), html_mode=True)
        except Exception as e:
            print(f"Напоминание о программах не ушло: {e}")
