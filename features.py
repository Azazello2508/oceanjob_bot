"""Настройки владельца (фильтры) и недельная статистика зарплат.

settings.json — настройки. Их меняют командами в чате бота (/exclude, /salary, /joining…),
см. commands.py. stats.json — зарплаты по неделям (пишет сам бот, руками не править).
"""

import json
import re
import statistics
from datetime import date, datetime, timedelta
from pathlib import Path

SETTINGS_FILE = Path("settings.json")
STATS_FILE = Path("stats.json")

DEFAULT_SETTINGS = {
    "exclude": [],          # слова-исключения: вакансия с таким словом не показывается
    "min_salary": 0,        # минимальная зарплата, $ в месяц (0 — фильтр выключен)
    "joining_days": 0,      # посадка не позже чем через N дней (0 — фильтр выключен)
    "weekly_stats": True,   # присылать статистику зарплат по понедельникам
}


def load_settings():
    s = dict(DEFAULT_SETTINGS)
    try:
        s.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass
    return s


def save_settings(s):
    SETTINGS_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------- Зарплата ----------
EUR_USD = 1.08     # примерный курс, для фильтра и статистики точность не важна
GBP_USD = 1.27
DAILY_RE = re.compile(r"/\s*d(?:ay)?\b|per\s*day|a\s*day|daily|day\s*rate|в\s*день|/\s*сут|/\s*день|p/?d\b", re.I)
NUM_RE = re.compile(r"(\d[\d\s,.]*\d|\d)\s*(k\b)?")


def _number(raw, k=False):
    """'9 000' / '9,000' / '9.000' / '9.5' + k → 9000.0"""
    raw = re.sub(r"\s+", "", raw)
    if re.fullmatch(r"\d{1,3}([,.]\d{3})+", raw):          # разделители тысяч
        raw = re.sub(r"[,.]", "", raw)
    else:
        raw = raw.replace(",", ".")
        if raw.count(".") > 1:
            raw = raw.replace(".", "")
    try:
        v = float(raw)
    except ValueError:
        return None
    return v * 1000 if k and v < 100 else v


def salary_usd_month(text):
    """Зарплата в $ в месяц из строки вида «$9000», «8500-9500 USD», «€350/day», «9k».
    Берём верхнюю границу диапазона. None — если разобрать не удалось (рубли, «по договорённости»…)."""
    if not text:
        return None
    low = text.lower()
    if re.search(r"руб|₽|rub|грн|uah|inr|₹", low):
        return None
    nums = [n for n in (_number(m.group(1), bool(m.group(2))) for m in NUM_RE.finditer(low)) if n]
    nums = [n for n in nums if n >= 50]          # «28/28», «4 months» и т.п. сюда не попадут, но и не нужны
    if not nums:
        return None
    v = max(nums[:2])
    daily = bool(DAILY_RE.search(low)) or 50 <= v < 1000    # 350–900 без «в месяц» — это дневная ставка
    if daily:
        v *= 30
    if "€" in low or "eur" in low:
        v *= EUR_USD
    elif "£" in low or "gbp" in low:
        v *= GBP_USD
    if not 1500 <= v <= 60000:                   # явно не месячная зарплата моряка — не доверяем
        return None
    return round(v)


# ---------- Дата посадки ----------
MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9,
          "oct": 10, "nov": 11, "dec": 12,
          "янв": 1, "фев": 2, "мар": 3, "апр": 4, "мая": 5, "май": 5, "июн": 6, "июл": 7, "авг": 8,
          "сен": 9, "окт": 10, "ноя": 11, "дек": 12}
ASAP_RE = re.compile(r"asap|a\.s\.a\.p|immediate|urgent|\bnow\b|срочн|немедленн|сейчас", re.I)


def joining_date(text, today=None):
    """Дата посадки из строки «ASAP», «15.12», «15/12/2026», «mid January», «конец января».
    None — если дату понять нельзя."""
    if not text:
        return None
    today = today or date.today()
    low = text.lower()
    if ASAP_RE.search(low):
        return today
    m = re.search(r"\b(\d{1,2})[./-](\d{1,2})(?:[./-](\d{2,4}))?\b", low)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if mo > 12 and d <= 12:                  # «12/15» — американский порядок
            d, mo = mo, d
        year = (int(y) + 2000 if len(y) == 2 else int(y)) if y else today.year
        try:
            when = date(year, mo, d)
            if not y and when < today - timedelta(days=60):
                when = when.replace(year=year + 1)  # «10.01» в декабре — это январь следующего года
            return when
        except ValueError:
            pass                                 # «15-20 декабря» — не дата, ищем месяц словом
    for word, mo in MONTHS.items():
        if re.search(rf"(?<![a-zа-я]){word}", low):
            day = 1
            if re.search(r"mid|middle|середи", low):
                day = 15
            elif re.search(r"end|late|конец|конце|кон\.", low):
                day = 25
            dm = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\b", low)
            if dm and 1 <= int(dm.group(1)) <= 31:
                day = int(dm.group(1))
            year = today.year
            try:
                when = date(year, mo, day)
            except ValueError:
                when = date(year, mo, 1)
            if when < today - timedelta(days=60):
                when = when.replace(year=year + 1)
            return when
    return None


# ---------- Чистка полей карточки ----------
CONTRACT_RE = re.compile(r"\d|month|week|мес|нед|permanent|rotation|ротац", re.I)


def tidy_info(info, today=None):
    """Оставляет в карточке только осмысленные поля: зарплата — если в ней есть сумма,
    посадка — если в ней есть дата или «срочно», контракт — если есть срок. Иначе поле не показываем
    (раньше туда попадали обрывки вроде «opportunities!» или «s – 870 USD»)."""
    out = dict(info or {})
    sal = re.sub(r"@\w+\s*\d*", "", out.get("salary", "")).strip()   # «@crewjoinbot 3976» — номер поста, не зарплата
    if sal:
        m = re.search(r"[$€£]|\d", sal)
        sal = sal[m.start():] if m else ""          # «s – 870 USD per day» → «870 USD per day»
        if not (re.search(r"\d{3}|\dk\b", sal, re.I) and (salary_usd_month(sal) or re.search(r"руб|₽|rub", sal, re.I))):
            sal = ""
    out["salary"] = sal
    jn = re.sub(r"\s*\([^)]*\)?$", "", out.get("joining", "")).strip(" ·,;")   # хвост «(20-12-2…» не нужен
    if jn and not joining_date(jn, today or date.today()):
        jn = ""
    out["joining"] = jn
    if out.get("contract") and not CONTRACT_RE.search(out["contract"]):
        out["contract"] = ""
    return {k: v for k, v in out.items() if v}


# ---------- Фильтр ----------
def hidden_reason(job, settings, today=None):
    """Почему вакансия скрыта настройками ('' — показываем). Вакансии, где зарплата или дата
    не указаны, НЕ скрываются: лучше показать лишнее, чем пропустить нужное."""
    info = job.get("info") or {}
    text = " ".join([job.get("title", ""), job.get("url", ""), job.get("company", ""),
                     info.get("vessel", ""), info.get("company", ""), info.get("rank", "")]).lower()
    for w in settings.get("exclude") or []:
        if w and w.lower() in text:
            return "exclude"
    if settings.get("min_salary"):
        usd = salary_usd_month(info.get("salary"))
        if usd is not None and usd < settings["min_salary"]:
            return "salary"
    if settings.get("joining_days"):
        today = today or date.today()
        when = joining_date(info.get("joining"), today)
        if when and when > today + timedelta(days=settings["joining_days"]):
            return "joining"
    return ""


def describe(settings):
    """Текст «текущие настройки» для чата (HTML)."""
    ex = settings.get("exclude") or []
    lines = ["⚙️ <b>Настройки</b>",
             "🚫 Слова-исключения: " + (", ".join(f"<code>{w}</code>" for w in ex) if ex else "нет"),
             "💰 Мин. зарплата: " + (f"${settings['min_salary']:,}/мес".replace(",", " ")
                                     if settings.get("min_salary") else "не задана"),
             "📅 Посадка: " + (f"не позже чем через {settings['joining_days']} дн."
                              if settings.get("joining_days") else "любая"),
             "📊 Статистика по понедельникам: " + ("вкл" if settings.get("weekly_stats", True) else "выкл"),
             "",
             "Вакансии без зарплаты или без даты посадки фильтры не скрывают."]
    return "\n".join(lines)


# ---------- Статистика зарплат ----------
STAT_RANKS = ["Chief Officer", "2nd Officer", "3rd Officer", "SDPO", "DPO", "JDPO", "DP Trainee", "AB"]


def stat_rank(rank):
    for r in STAT_RANKS:
        if (rank or "").startswith(r):
            return r
    return ""


def load_stats():
    try:
        return json.loads(STATS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"weeks": {}, "last_sent": ""}


def save_stats(stats):
    STATS_FILE.write_text(json.dumps(stats, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def week_of(dt):
    return dt.strftime("%G-%V")


def collect(stats, jobs, now):
    """Запоминает вакансии дня в статистике недели: ссылка → должность, оффшор ли, зарплата."""
    week = stats["weeks"].setdefault(week_of(now), {})
    for j in jobs:
        info = j.get("info") or {}
        ranks = [r.strip() for r in (info.get("rank") or "").split("/") if r.strip()]
        rank = stat_rank(ranks[0]) if len(ranks) == 1 else ""   # пост на несколько должностей — чья зарплата, непонятно
        week[j["url"]] = [rank, 1 if j.get("offshore") else 0, salary_usd_month(info.get("salary")) if rank else None]
        if j.get("junior_dp"):                    # рынок JDPO / DP Trainee — отдельно, подробнее
            from match import entry_signal
            jd = stats.setdefault("jdpo", {}).setdefault(week_of(now), {})
            jd[j["url"]] = {"co": (j.get("company") or info.get("company") or "")[:40],
                            "usd": salary_usd_month(info.get("salary")), "v": (info.get("vessel") or "").split(",")[0][:30],
                            "off": 1 if j.get("offshore") else 0, "req": sorted({r["kind"] for r in j.get("req") or []}),
                            "entry": 1 if entry_signal(j.get("full") or j.get("title") or "") else 0}
    for w in sorted(stats["weeks"])[:-9]:          # храним последние 9 недель
        del stats["weeks"][w]
    for w in sorted(stats.get("jdpo", {}))[:-9]:
        del stats["jdpo"][w]


def _fmt(v):
    return f"${v:,.0f}".replace(",", " ")


def summary(stats, week):
    """Статистика недели в виде данных: {'start', 'end', 'total', 'with_salary', 'groups': [...]}."""
    data = stats["weeks"].get(week, {})
    if not data:
        return None
    y, w = week.split("-")
    start = date.fromisocalendar(int(y), int(w), 1)
    prev = stats["weeks"].get(week_of(datetime.combine(start - timedelta(days=7), datetime.min.time())), {})
    groups = []
    for off, title in ((1, "🛢 Оффшор"), (0, "🚢 Торговый флот")):
        rows = []
        for rank in STAT_RANKS:
            vals = [v[2] for v in data.values() if v[0] == rank and v[1] == off and v[2]]
            if not vals:
                continue
            med = statistics.median(vals)
            pv = [v[2] for v in prev.values() if v[0] == rank and v[1] == off and v[2]]
            change = None
            if len(pv) >= 3 and len(vals) >= 3:
                change = round((med - statistics.median(pv)) / statistics.median(pv) * 100)
            rows.append({"rank": rank, "median": round(med), "min": min(vals), "max": max(vals),
                         "n": len(vals), "change": change})
        if rows:
            groups.append({"title": title, "rows": rows})
    return {"start": start.isoformat(), "end": (start + timedelta(days=6)).isoformat(), "total": len(data),
            "prev_total": len(prev), "with_salary": sum(1 for v in data.values() if v[2]), "groups": groups}


def report(stats, week):
    """Текст статистики за неделю (HTML)."""
    s = summary(stats, week)
    if not s:
        return ""
    start, end = date.fromisoformat(s["start"]), date.fromisoformat(s["end"])
    lines = [f"📊 <b>Зарплаты за неделю {start:%d.%m}–{end:%d.%m}</b>",
             f"Вакансий: <b>{s['total']}</b>" + (f" (неделей раньше {s['prev_total']})" if s["prev_total"] else "")
             + f", с указанной зарплатой: {s['with_salary']}", ""]
    for g in s["groups"]:
        lines.append(f"<b>{g['title']}</b>")
        for r in g["rows"]:
            line = f"• {r['rank']}: медиана <b>{_fmt(r['median'])}</b>/мес"
            if r["n"] > 1:
                line += f" ({_fmt(r['min'])}–{_fmt(r['max'])})"
            line += f", {r['n']} шт."
            if r["change"] and abs(r["change"]) >= 1:
                line += f" {'↑' if r['change'] > 0 else '↓'}{abs(r['change'])}%"
            lines.append(line)
        lines.append("")
    lines.append("<i>Зарплата — верхняя граница, дневные ставки ×30, € и £ пересчитаны в $ примерно.</i>")
    jd = jdpo_report(stats, week)
    if jd:
        lines += ["", jd]
    return "\n".join(lines)


REQ_NAMES = {"nation": "гражданство", "visa": "визы", "dp": "уровень DP", "exp": "опыт в должности", "age": "возраст"}


def jdpo_report(stats, week):
    """Рынок JDPO / DP Trainee за неделю: сколько, кто нанимал, зарплаты, что просят."""
    data = list(stats.get("jdpo", {}).get(week, {}).values())
    if not data:
        return "🎓 <b>JDPO / DP Trainee</b>: на этой неделе вакансий не было."
    y, w = week.split("-")
    prev_start = date.fromisocalendar(int(y), int(w), 1) - timedelta(days=7)
    prev = len(stats.get("jdpo", {}).get(prev_start.strftime("%G-%V"), {}))
    cos = {}
    for d in data:
        if d["co"]:
            cos[d["co"]] = cos.get(d["co"], 0) + 1
    pay = sorted(d["usd"] for d in data if d["usd"])
    reqs = {}
    for d in data:
        for r in d["req"]:
            reqs[r] = reqs.get(r, 0) + 1
    vs = {}
    for d in data:
        if d["v"]:
            vs[d["v"]] = vs.get(d["v"], 0) + 1
    lines = [f"🎓 <b>Рынок JDPO / DP Trainee</b>: {len(data)} ваканс." + (f" (неделей раньше {prev})" if prev else "")
             + f", оффшор {sum(d['off'] for d in data)}"]
    if cos:
        lines.append("Нанимали: " + ", ".join(f"{c} ({n})" if n > 1 else c
                                               for c, n in sorted(cos.items(), key=lambda x: -x[1])[:8]))
    if vs:
        lines.append("Суда: " + ", ".join(f"{v} {n}" for v, n in sorted(vs.items(), key=lambda x: -x[1])[:5]))
    if pay:
        lines.append(f"Зарплата: медиана <b>{_fmt(statistics.median(pay))}</b>" + (f" ({_fmt(pay[0])}–{_fmt(pay[-1])})" if len(pay) > 1 else "")
                     + f", указана в {len(pay)} из {len(data)}")
    if reqs:
        lines.append("Чаще всего просят: " + ", ".join(f"{REQ_NAMES.get(r, r)} ({n})" for r, n in sorted(reqs.items(), key=lambda x: -x[1])))
    n_entry = sum(d["entry"] for d in data)
    if n_entry:
        lines.append(f"🚪 Без оффшорного опыта: {n_entry}")
    return "\n".join(lines)
