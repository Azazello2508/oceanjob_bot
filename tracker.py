"""Отклики, напоминания и проверка компаний.

- Отклики: кнопка «✅ Откликнулся» под 🔔-оповещением или ✅ в приложении (ссылка t.me/бот?start=ap_…).
  Хранятся зашифрованными в applications.enc (репозиторий открытый). Через 6 и 14 дней без ответа
  бот напоминает в чате и даёт готовое повторное письмо.
- Проверка компании: /check имя_или_почта, кнопка «🔍» под оповещением или в приложении (start=ck_…).
- Раз в месяц (1-го числа) — напоминание проверить программы для новичков (trainee / cadet).
- По средам — «📮 Открытые заявки»: 5 компаний для письма без вакансии (/open).
- /interview [компания] — вопросы к собеседованию на JDPO и сведения о компании.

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


# ---------- Открытые заявки: компании, которым стоит написать без вакансии ----------
OPEN_PER_WEEK = 5
OPEN_REPEAT_DAYS = 70      # одну компанию предлагать не чаще раза в 10 недель


def _domain(c, k):
    return (c.get("website") or (k.split("@")[-1] if "@" in k else k)).lower().removeprefix("www.")


def open_candidates(state, n=OPEN_PER_WEEK, today=None):
    """Компании из справочника, которые чаще всех ищут оффшорных офицеров / брали новичков / искали JDPO."""
    import features
    today = today or date.today()
    crew, notes, entry = _crewings(), _notes(), match.entry_companies()
    jd = {}
    for week in features.load_stats().get("jdpo", {}).values():
        for x in week.values():
            co = (x.get("co") or "").lower()
            if co:
                jd[co] = jd.get(co, 0) + 1
    sent = state.get("open_sent", {})
    applied = {(a.get("email") or "").split("@")[-1].lower() for a in load_apps().values()} - {""}
    applied |= {(a.get("company") or "").lower() for a in load_apps().values()} - {""}
    rows = []
    for k, c in crew.items():
        emails = [e for e in c.get("emails", []) if e.split("@")[-1].lower() not in match.FREE_MAIL]
        if not emails:
            continue
        dom, name = _domain(c, k), (c.get("name") or "").strip()
        keys = {dom, name.lower(), k.lower()} - {""}
        note = next((notes[x] for x in keys if x in notes), {})
        if note.get("flags"):
            continue        # были подозрительные вакансии
        if keys & applied or any(x in sent and (today - date.fromisoformat(sent[x])).days < OPEN_REPEAT_DAYS
                                 for x in keys):
            continue
        ent = any(x in entry for x in keys) or note.get("entry", 0) > 0
        jdpo = sum(v for co, v in jd.items() if co in keys or (len(co) >= 4 and name and co in name.lower()))
        off = c.get("off", 0)
        if off < 3 and not ent and not jdpo:
            continue
        score = min(off, 300) + 150 * bool(ent) + 100 * min(jdpo, 3) + (20 if c.get("offshore_hint") else 0)
        rows.append((score, dom, name or dom, emails[0], off, ent, jdpo, c.get("website", "")))
    rows.sort(key=lambda r: -r[0])
    return rows[:n]


def open_rank():
    p = match.load_profile()
    f = p.get("focus") or ""
    return "Junior DPO / DP Trainee" if f in ("JDPO", "DP Trainee", "") else f


def open_text(state, today=None):
    """Сообщение «📮 Открытые заявки» и пометка, что эти компании уже предлагались."""
    today = today or date.today()
    rows = open_candidates(state, today=today)
    if not rows:
        return "📮 Новых компаний для открытой заявки пока нет — справочник ещё пополняется."
    rank = open_rank()
    lines = ["📮 <b>Открытые заявки на неделю</b>",
             "Компании, которые чаще всего ищут оффшорных офицеров. Вакансии сейчас может не быть — "
             "письмо «возьмите меня, когда будет место» часто срабатывает, особенно на JDPO / DP Trainee.", ""]
    for i, (_, dom, name, email, off, ent, jdpo, site) in enumerate(rows, 1):
        why = [f"оффшорных вакансий: {off}"] if off else []
        if ent:
            why.append("🚪 брали без оффшорного опыта")
        if jdpo:
            why.append(f"🎯 искали JDPO ({jdpo})")
        url = bot.MAIL_PAGE + "?" + urlencode({"to": email, "r": rank, "co": name[:40], "k": "o"})
        lines.append(f"{i}. <b>{html.escape(name[:45])}</b> — " + ", ".join(why))
        lines.append(f"   📧 <a href=\"{html.escape(url)}\">Письмо на {html.escape(email)}</a>"
                     + (f" · 🌐 {html.escape(site)}" if site else ""))
        state.setdefault("open_sent", {})[dom] = today.isoformat()
    lines += ["", "<i>Резюме приложи в Gmail перед отправкой. Ещё 5 компаний — /open</i>"]
    return "\n".join(lines)


# ---------- Подготовка к собеседованию ----------
INTERVIEW_TECH = [
    ("What is Dynamic Positioning and what are the main parts of a DP system?",
     "Удержание судна на месте/курсе подруливающими. Части: питание (power), движители (thrusters), "
     "управление (DP control: компьютеры, консоль), датчики (гиро, ветер, MRU), позиционные системы (DGPS, HPR, Fanbeam/CyScan, Taut wire)."),
    ("Difference between DP1, DP2 and DP3?",
     "DP1 — без резервирования. DP2 — один отказ активного элемента не приводит к потере позиции. "
     "DP3 — плюс отказ от пожара/затопления в одном отсеке (разделённые отсеки)."),
    ("What is a Worst Case Failure (WCF / WCFDI)?",
     "Самый тяжёлый единичный отказ, после которого должна остаться способность держать позицию. "
     "Определяется в FMEA; от него зависят лимиты по погоде."),
    ("What is FMEA and what is it used for?",
     "Анализ отказов DP-системы: что будет при отказе каждого элемента. По нему — проверки, ASOG/CAMO, лимиты."),
    ("What is ASOG (or WSOG) / CAMO / TAM?",
     "ASOG — заранее оговорённые пределы для работы и что делать при выходе за них (зелёный / синий / жёлтый / красный). "
     "CAMO — критическая конфигурация (всё резервировано), TAM — допустимый режим с меньшим резервом."),
    ("Explain the alert levels: green, blue/advisory, yellow, red.",
     "Зелёный — норма. Синий — внимание, оценить. Жёлтый — прекратить работу, готовиться отойти. Красный — аварийно отойти/остановить."),
    ("Which position reference systems do you know? Pros and cons?",
     "DGPS (простая, но тени/помехи от платформы), HPR/HiPAP (акустика, шум воды), Fanbeam/CyScan/RadaScan "
     "(лазер/радар, нужны отражатели), Taut wire (глубина, течение). Нужны минимум 2–3 независимые."),
    ("What checks do you do before entering the 500 m zone?",
     "DP-чеклист (field arrival), тест движителей и ручного управления, проверка ПРС, связь с платформой, "
     "погода и прогноз, режим CAMO, разрешение на вход, план отхода (escape route)."),
    ("What would you do on a drive-off / drift-off?",
     "Распознать (позиция уходит), сразу ручной режим/joystick, остановить работу, уйти от установки, "
     "оповестить капитана и установку (red alert), записать в журнал."),
    ("What is the DP capability plot?",
     "Диаграмма: при каком ветре/течении с каких направлений судно удержит позицию — в норме и после WCF."),
    ("How does the DP system calculate position when references are lost?",
     "Модель судна (Kalman filter) — «dead reckoning» по модели; ограниченное время, точность падает."),
    ("What is your role as Junior DPO on watch?",
     "Вести журнал и чеклисты, следить за ПРС, погодой и тревогами, вести связь, сразу докладывать SDPO; "
     "вахта у пульта — под контролем DPO."),
]
INTERVIEW_GENERAL = [
    ("Tell us about yourself and your sea experience.",
     "2 минуты: суда, тоннаж, должности, сколько контрактов; почему оффшор — по делу, без лишнего."),
    ("Why do you want to move to offshore / DP?",
     "Интерес к DP, точная работа рядом с установками, рост; готов начать с JDPO и закрыть стаж."),
    ("Where is your DP certificate / sea time status?",
     "Честно: этап NI-схемы, сколько дней набрано (смотри /dp), что осталось."),
    ("Any accidents, incidents or near misses you dealt with?",
     "Короткий пример: ситуация → что сделал → чем закончилось (без выдумок)."),
    ("When are you available, and what salary do you expect?",
     "Дата готовности; зарплата — «по ставке компании для JDPO», если не знаешь рынок (рынок — в /stats)."),
]
INTERVIEW_ASK = [
    "What vessel and DP class? What work does she do (supply, subsea, walk-to-work)?",
    "Will the company sign my DP sea time in the logbook and support the DP Advanced / simulator course?",
    "Rotation (e.g. 4/4, 5/5) and who pays travel?",
    "Is this a permanent position or a single contract?",
    "How many DPOs on board and is there a training plan for Junior DPOs?",
]


def interview_text(query):
    query = (query or "").strip()
    lines = ["🎤 <b>Подготовка к собеседованию" + (f": {html.escape(query[:40])}" if query else "") + "</b>",
             "Отвечать по-английски, коротко. Подсказки — по-русски.", "", "<b>Технические (DP)</b>"]
    for q, a in INTERVIEW_TECH:
        lines.append(f"• <b>{html.escape(q)}</b>\n  <i>{html.escape(a)}</i>")
    lines += ["", "<b>Общие</b>"]
    for q, a in INTERVIEW_GENERAL:
        lines.append(f"• <b>{html.escape(q)}</b>\n  <i>{html.escape(a)}</i>")
    lines += ["", "<b>Что спросить у них</b>"] + [f"• {html.escape(q)}" for q in INTERVIEW_ASK]
    parts = ["\n".join(lines)]
    if len(query) >= 3:
        co = [company_report(query)]
        try:
            day = json.loads(Path("day.json").read_text())
            q = query.lower()
            jobs = [j for j in day.get("jobs", []) if q in (j.get("company", "") + " " + j.get("title", "")).lower()]
        except Exception:
            jobs = []
        if jobs:
            co += ["", "<b>Их вакансии сегодня</b>"] + [
                f"• <a href=\"{html.escape(j['url'])}\">{html.escape(j['title'][:70])}</a>" for j in jobs[:8]]
        co += ["", "Перед звонком открой их сайт: флот (какие суда, DP-класс), где работают, новости за месяц."]
        parts.append("\n".join(co))
    else:
        parts.append("Чтобы добавить сведения о компании: <code>/interview DOF</code>")
    return parts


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
    week = f"{now.isocalendar()[0]}-{now.isocalendar()[1]}"
    if now.weekday() == 2 and state.get("open_week") != week:     # среда — открытые заявки
        state["open_week"] = week
        try:
            bot.send(open_text(state, now.date()), html_mode=True)
        except Exception as e:
            print(f"Открытые заявки не ушли: {e}")
    if now.day == 1 and state.get("trainee") != now.strftime("%Y-%m"):
        state["trainee"] = now.strftime("%Y-%m")
        try:
            bot.send(trainee_text(), html_mode=True)
        except Exception as e:
            print(f"Напоминание о программах не ушло: {e}")
