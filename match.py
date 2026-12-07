"""Подбор вакансий под владельца. Анкета — ориентир: главный критерий — должность,
остальное даёт небольшие плюсы/минусы и пометки ⚠️; «❌ не подходит» — только явное ограничение по гражданству.

- Анкета владельца (должности, DP-сертификат, суда, зарплата, гражданство, визы…) хранится
  ЗАШИФРОВАННОЙ в profile.enc: репозиторий открытый, а ключ — из секрета TELEGRAM_TOKEN.
- requirements(): условия из полного текста вакансии (гражданство, визы, уровень DP, опыт, возраст).
- red_flags(): признаки мошенничества (деньги за трудоустройство, gmail у «крупной компании»…).
- market(): медианы зарплат по должностям из статистики (features.stats) — для «выше/ниже рынка».
- evaluate(): оценка «подходит мне» 0–100 и причины (✅ ⚠️ ❌ 🚩 👀).
"""

import base64
import hashlib
import json
import os
import re
import statistics
from datetime import date, datetime, timedelta
from pathlib import Path

import features

PROFILE_FILE = Path("profile.enc")

# Пока анкета не заполнена — то, на что бот был настроен изначально
DEFAULT_PROFILE = {
    "ranks": ["Chief Officer", "2nd Officer", "JDPO", "DP Trainee", "DPO"],
    "dp_cert": "",          # "", induction, simulator, limited, unlimited
    "like": ["PSV / OSV", "AHTS", "MPSV / DSV / Subsea", "SOV / CSOV / ветер"],
    "avoid": [],
    "min_salary": 0,        # $ в месяц
    "citizenship": "",      # страна, например «Georgia»
    "docs": [],             # UK, EU, Schengen, US
    "years": 0,             # опыт в должности, лет
    "age": 0,
    "watch": [],            # компании, за которыми следить
    "avoid_words": [],      # регионы/компании, которые не нравятся
    "filled": False,
}

RANK_OPTIONS = ["Chief Officer", "2nd Officer", "3rd Officer", "SDPO", "DPO", "JDPO", "DP Trainee", "AB"]
DP_LEVELS = ["", "induction", "simulator", "limited", "unlimited"]
DP_NAMES = {"": "нет", "induction": "DP Induction", "simulator": "DP Simulator", "limited": "DP Limited",
            "unlimited": "DP Unlimited"}
VESSEL_GROUPS = {
    "PSV / OSV": ["psv", "osv", "supply"],
    "AHTS": ["ahts", "aht", "anchor handl"],
    "MPSV / DSV / Subsea": ["mpsv", "dsv", "subsea", "diving", "rov", "survey", "cable", "pipe lay", "pipelay"],
    "SOV / CSOV / ветер": ["sov", "csov", "w2w", "walk to work", "wind", "ctv"],
    "Jack-up / Rig": ["jack-up", "jack up", "rig", "drill", "fpso", "platform"],
    "Буксиры": ["tug"],
    "Земснаряды": ["dredg"],
    "Танкеры": ["tanker", "vlcc", "aframax", "suezmax", "chemical", "crude", "product"],
    "Газовозы": ["lpg", "lng", "gas carrier"],
    "Балкеры": ["bulk"],
    "Контейнеровозы": ["container"],
    "Генгруз / MPP": ["general cargo", "mpp", "multi-purpose", "multipurpose", "coaster"],
    "Ro-Ro / PCTC": ["ro-ro", "roro", "pctc", "car carrier"],
    "Круиз / пассажирские": ["cruise", "passenger", "ferry", "yacht"],
}
OFFSHORE_GROUPS = {"PSV / OSV", "AHTS", "MPSV / DSV / Subsea", "SOV / CSOV / ветер", "Jack-up / Rig"}


# ---------- Анкета (зашифрована) ----------
def _fernet():
    from cryptography.fernet import Fernet
    secret = os.environ.get("TELEGRAM_TOKEN", "")
    key = base64.urlsafe_b64encode(hashlib.sha256(("oceanjob-profile:" + secret).encode()).digest())
    return Fernet(key)


# «Почтовый ящик с замком»: бот публикует открытый ключ (profile_pubkey.txt). Анкету можно зашифровать
# этим ключом где угодно и положить в репозиторий как profile_import.json — открыть её может только бот.
PUBKEY_FILE = Path("profile_pubkey.txt")
IMPORT_FILE = Path("profile_import.json")


def _x25519():
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    seed = hashlib.sha256(("oceanjob-x25519:" + os.environ.get("TELEGRAM_TOKEN", "")).encode()).digest()
    return X25519PrivateKey.from_private_bytes(seed)


def public_key():
    from cryptography.hazmat.primitives import serialization
    raw = _x25519().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode()


def seal(data, pub_b64):
    """Шифрует данные открытым ключом бота (используется вне бота)."""
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    eph = X25519PrivateKey.generate()
    epk = eph.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    shared = eph.exchange(X25519PublicKey.from_public_bytes(base64.b64decode(pub_b64)))
    key = base64.urlsafe_b64encode(hashlib.sha256(shared + epk).digest())
    return {"epk": base64.b64encode(epk).decode(), "data": Fernet(key).encrypt(data.encode()).decode()}


def unseal(box):
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
    epk = base64.b64decode(box["epk"])
    shared = _x25519().exchange(X25519PublicKey.from_public_bytes(epk))
    key = base64.urlsafe_b64encode(hashlib.sha256(shared + epk).digest())
    return Fernet(key).decrypt(box["data"].encode()).decode()


def load_profile():
    p = dict(DEFAULT_PROFILE)
    if PROFILE_FILE.exists():
        try:
            p.update(json.loads(_fernet().decrypt(PROFILE_FILE.read_bytes())))
        except Exception as e:
            print(f"Анкета не прочиталась (сменился токен?): {e}")
    return p


def save_profile(p):
    PROFILE_FILE.write_bytes(_fernet().encrypt(json.dumps(p, ensure_ascii=False).encode()))


def clean_profile(raw):
    """Приводит анкету из формы к нужному виду (на случай мусора во входных данных)."""
    p = dict(DEFAULT_PROFILE)
    lst = lambda v, n=30: [str(x).strip()[:60] for x in (v or [])[:n] if str(x).strip()]
    p["ranks"] = [r for r in lst(raw.get("ranks")) if r in RANK_OPTIONS] or DEFAULT_PROFILE["ranks"]
    p["dp_cert"] = raw.get("dp_cert") if raw.get("dp_cert") in DP_LEVELS else ""
    p["like"] = [v for v in lst(raw.get("like")) if v in VESSEL_GROUPS]
    p["avoid"] = [v for v in lst(raw.get("avoid")) if v in VESSEL_GROUPS and v not in p["like"]]
    for k in ("min_salary", "years", "age"):
        try:
            p[k] = max(0, int(float(str(raw.get(k) or 0).replace(" ", ""))))
        except ValueError:
            p[k] = 0
    p["citizenship"] = str(raw.get("citizenship") or "").strip()[:40]
    p["docs"] = [d for d in lst(raw.get("docs")) if d in ("UK", "EU", "Schengen", "US")]
    p["watch"] = [w.lower() for w in lst(raw.get("watch"))]
    p["avoid_words"] = [w.lower() for w in lst(raw.get("avoid_words"))]
    p["filled"] = True
    return p


TEMPLATE = """/profile
1. Должности: Chief Officer, 2nd Officer, JDPO
2. DP-сертификат: Induction
3. Суда хочу: PSV, AHTS, DSV
4. Суда НЕ хочу: Танкеры
5. Мин. зарплата $/мес: 7000
6. Гражданство: Georgia
7. Документы: UK, Schengen
8. Опыт в должности, лет: 2
9. Возраст: 35
10. Следить за компаниями: Bourbon, Tidewater
11. Не нравится: Nigeria"""

RANK_WORDS = [("Chief Officer", ["chief", "c/o", "старпом", "старш", "1st"]), ("2nd Officer", ["2nd", "second", "2/o", "втор"]),
              ("3rd Officer", ["3rd", "third", "3/o", "трет"]), ("SDPO", ["sdpo", "senior dp"]), ("JDPO", ["jdpo", "junior"]),
              ("DP Trainee", ["trainee", "стаж"]), ("DPO", ["dpo"]), ("AB", ["ab", "матрос", "able"])]
VESSEL_WORDS = {g: [w for w in ws] + [x.strip().lower() for x in g.split("/")] for g, ws in VESSEL_GROUPS.items()}
VESSEL_WORDS["Круиз / пассажирские"] += ["круиз", "пассаж"]
VESSEL_WORDS["Танкеры"] += ["танкер"]
VESSEL_WORDS["Газовозы"] += ["газовоз"]
VESSEL_WORDS["Балкеры"] += ["балкер"]
VESSEL_WORDS["Контейнеровозы"] += ["контейнер"]
VESSEL_WORDS["Генгруз / MPP"] += ["генгруз", "сухогруз"]
VESSEL_WORDS["Буксиры"] += ["буксир"]
VESSEL_WORDS["Земснаряды"] += ["земснаряд", "dredger"]
VESSEL_WORDS["SOV / CSOV / ветер"] += ["ветер", "ветр", "wind"]


def parse_template(text):
    """Разбирает заполненный шаблон анкеты (строки «N. вопрос: ответ») в словарь для clean_profile()."""
    raw = {}
    for line in text.splitlines():
        m = re.match(r"\s*(\d{1,2})\s*[.)]\s*([^:]*):?\s*(.*)$", line)
        if not m:
            continue
        n, val = int(m.group(1)), m.group(3).strip()
        low = " " + val.lower() + " "
        if val in ("", "-", "—", "нет") and n not in (2,):
            continue
        items = [x.strip() for x in re.split(r"[,;/]| и ", val) if x.strip()]
        if n == 1:
            raw["ranks"] = []
            for it in items:
                il = " " + it.lower() + " "
                r = next((name for name, ws in RANK_WORDS if any(re.search(rf"(?<![a-zа-я]){re.escape(w)}", il) for w in ws)), "")
                if r and r not in raw["ranks"]:
                    raw["ranks"].append(r)
        elif n == 2:
            raw["dp_cert"] = next((lvl for lvl in ("unlimited", "limited", "simulator", "induction") if lvl in low), "")
        elif n in (3, 4):
            groups = [g for g, ws in VESSEL_WORDS.items() if any(has_word(" " + it.lower() + " ", ws) for it in items)]
            raw["like" if n == 3 else "avoid"] = groups
        elif n in (5, 8, 9):
            num = re.sub(r"[^\d]", "", val.lower().replace("k", "000"))
            raw[{5: "min_salary", 8: "years", 9: "age"}[n]] = int(num) if num else 0
        elif n == 6:
            raw["citizenship"] = val
        elif n == 7:
            raw["docs"] = [d for d, ws in (("UK", ["uk", "brit", "велико"]), ("EU", ["eu", "ес", "европ"]),
                                           ("Schengen", ["schengen", "шенген"]), ("US", ["us", "c1", "сша", "амер"]))
                           if any(re.search(rf"(?<![a-zа-я]){w}", low) for w in ws)]
        elif n == 10:
            raw["watch"] = items
        elif n == 11:
            raw["avoid_words"] = items
    return raw


def describe(p):
    """Анкета текстом для чата (HTML)."""
    lst = lambda xs: ", ".join(xs) if xs else "—"
    return "\n".join([
        "📝 <b>Анкета</b>" + ("" if p.get("filled") else " (ещё не заполнена — оцениваю по настройкам по умолчанию)"),
        f"🧭 Должности: {lst(p['ranks'])}",
        f"🎓 DP-сертификат: {DP_NAMES.get(p['dp_cert'], '—')}",
        f"👍 Суда: {lst(p['like'])}",
        f"👎 Не хочу: {lst(p['avoid'])}",
        f"💰 Минимум: {'$' + format(p['min_salary'], ',').replace(',', ' ') + '/мес' if p['min_salary'] else '—'}",
        f"🛂 Гражданство: {p['citizenship'] or '—'} · документы: {lst(p['docs'])}",
        f"📆 Опыт в должности: {p['years'] or '—'} · возраст: {p['age'] or '—'}",
        f"👀 Слежу за компаниями: {lst(p['watch'])}",
        f"🚫 Не нравится: {lst(p['avoid_words'])}",
    ])


# ---------- Слова ----------
def has_word(text, words):
    """Есть ли в тексте одно из слов; короткие (≤4 букв) — только целым словом."""
    for w in words:
        if len(w) <= 4 and re.fullmatch(r"[a-z0-9]+", w):
            if re.search(rf"\b{re.escape(w)}\b", text):
                return w
        elif w in text:
            return w
    return ""


def vessel_groups(text):
    t = " " + text.lower() + " "
    return [g for g, ws in VESSEL_GROUPS.items() if has_word(t, ws)]


# ---------- Требования из текста ----------
NATIONS = {   # страна → как её пишут в вакансиях
    "georgia": ["georgia", "georgian", "грузи"], "ukraine": ["ukrain", "украин"], "russia": ["russia", "росси", "рф "],
    "india": ["india"], "philippines": ["filipino", "philippin"], "latvia": ["latvia"], "lithuania": ["lithuania"],
    "estonia": ["estonia"], "poland": ["poland", "polish"], "romania": ["romania"], "bulgaria": ["bulgaria"],
    "croatia": ["croatia"], "turkey": ["turk"], "azerbaijan": ["azerbaijan", "азербайдж"],
    "moldova": ["moldov", "молдав"], "belarus": ["belarus", "белорус"], "kazakhstan": ["kazakh", "казах"],
    "united kingdom": ["british", "uk ", "united kingdom"], "norway": ["norw"], "greece": ["greek", "greece"],
    "indonesia": ["indonesia"], "myanmar": ["myanmar"], "egypt": ["egypt"], "nigeria": ["nigeria"],
}
EU_COUNTRIES = {"latvia", "lithuania", "estonia", "poland", "romania", "bulgaria", "croatia", "greece"}
NATION_RE = re.compile(
    r"(?i:(?:\bonly\b|\bexclusively\b|\bstrictly\b)[^.\n]{0,40}?\b(?:nationals?|citizens?|passport holders?|nationality|crew|candidates)\b)"
    r"|(?i:\b(?:nationals?|citizens?|passport holders?|nationality|residents?)\s+only\b)"
    r"|\b(?i:only)\s+(?:for\s+)?[A-Z][a-z]+(?:\s*/\s*[A-Z][a-z]+)*\s+(?i:nationals?|citizens?|seafarers|crew)\b"
    r"|(?i:только\s+(?:для\s+)?граждан\w*[^.\n]{0,30}|только\s+\w+\s+(?:моряк\w*|граждан\w*|паспорт\w*))")
VISA_RE = {
    "US": re.compile(r"\bc1\s*/\s*d\b|\bus\s+visa|\bamerican\s+visa|\bвиз\w*\s+(?:сша|c1)", re.I),
    "Schengen": re.compile(r"schengen|шенген", re.I),
}
DP_REQ_RE = re.compile(r"(?:dp|dynamic positioning)[\w\s()/-]{0,25}?\b(unlimited|full|limited)\b"
                       r"|\b(unlimited|full|limited)\s+dp\b", re.I)
EXP_RE = re.compile(r"(?:min(?:imum)?\.?\s*)?(\d{1,2})\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp\b|in\s+(?:the\s+)?rank|as\s)"
                    r"|опыт\w*[^.\n]{0,20}?(?:от|не менее|min)\s*(\d{1,2})\s*(?:лет|год)", re.I)
AGE_RE = re.compile(r"(?:age|возраст)\D{0,15}?(?:up to|under|below|max(?:imum)?|not older than|до|не старше)\s*(\d{2})"
                    r"|(?:age|возраст)\s*[:\-–]?\s*\d{2}\s*[-–]\s*(\d{2})", re.I)


def _snip(text, m, pad=30):
    a, b = max(0, m.start() - pad), min(len(text), m.end() + pad)
    return re.sub(r"\s+", " ", text[a:b]).strip(" .,;:-–")


def requirements(text):
    """Условия из полного текста вакансии: [{'kind', 'need', 'text'}]."""
    if not text:
        return []
    out = []
    m = NATION_RE.search(text)
    if m:
        out.append({"kind": "nation", "need": m.group(0)[:80], "text": _snip(text, m)})
    for doc, rx in VISA_RE.items():
        m = rx.search(text)
        if m:
            out.append({"kind": "visa", "need": doc, "text": _snip(text, m)})
    m = DP_REQ_RE.search(text)
    if m:
        lvl = (m.group(1) or m.group(2)).lower()
        out.append({"kind": "dp", "need": "unlimited" if lvl == "full" else lvl, "text": _snip(text, m)})
    m = EXP_RE.search(text)
    if m and 0 < int(m.group(1) or m.group(2)) < 30:
        out.append({"kind": "exp", "need": int(m.group(1) or m.group(2)), "text": _snip(text, m)})
    m = AGE_RE.search(text)
    if m and 30 <= int(m.group(1) or m.group(2)) <= 70:
        out.append({"kind": "age", "need": int(m.group(1) or m.group(2)), "text": _snip(text, m)})
    return out


# ---------- Признаки мошенничества ----------
FEE_RE = re.compile(r"(?:placement|registration|processing|recruitment|service|visa|agency|joining|training)\s+(?:fee|charge)s?"
                    r"|pay(?:ment)?\s+(?:for|of)\s+(?:the\s+)?(?:visa|ticket|registration|placement|processing)"
                    r"|\bdeposit\b|предоплат\w*|\bвзнос\w*"
                    r"|оплат\w*\s+(?:за\s+)?(?:услуг|трудоустройств|оформлени|регистрац)", re.I)
NO_FEE_RE = re.compile(r"no\s+(?:\w+\s+)?(?:fee|charge)|free of charge|without (?:any )?(?:fee|charge)|бесплатн|без оплат"
                       r"|не бер[её]м|никаких (?:оплат|взнос)", re.I)
BIG_NAMES = ["maersk", "bourbon", "tidewater", "shell", "chevron", "exxon", "solstad", "subsea 7", "subsea7", "boskalis",
             "van oord", "jan de nul", "msc ", "cma cgm", "dof ", "siem", "seacor", "harvey gulf", "petrobras", "aramco"]
FREE_MAIL = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "mail.ru", "ukr.net", "yandex.ru", "i.ua",
             "icloud.com", "bk.ru", "inbox.ru", "list.ru", "meta.ua", "yandex.ua", "proton.me", "aol.com"}


def red_flags(text, info=None):
    """Признаки мошенничества: список коротких пояснений."""
    flags = []
    low = (text or "").lower()
    m = FEE_RE.search(low)
    if m and not NO_FEE_RE.search(low):
        flags.append(f"просят деньги: «{_snip(text, m, 15)}»")
    em = re.search(r"[\w.+-]+@([\w-]+\.[\w.-]+)", text or "")
    big = next((b.strip() for b in BIG_NAMES if b in low + " "), "")
    if em and em.group(1).lower().rstrip(".") in FREE_MAIL and big:
        flags.append(f"«{big.title()}», а почта {em.group(1).lower()}")
    return flags


# ---------- Рынок ----------
def market(stats):
    """Медианы зарплат за 2 последние недели: {(должность, оффшор): медиана}, только если вакансий ≥ 3."""
    weeks = sorted(stats.get("weeks", {}))[-2:]
    vals = {}
    for w in weeks:
        for rank, off, usd in stats["weeks"][w].values():
            if rank and usd:
                vals.setdefault((rank, off), []).append(usd)
                vals.setdefault((rank, None), []).append(usd)
    return {k: statistics.median(v) for k, v in vals.items() if len(v) >= 3}


def market_compare(usd, rank, off, mkt):
    """На сколько % зарплата выше/ниже рынка (None — сравнить не с чем)."""
    if not usd:
        return None, None
    r = features.stat_rank(rank)
    med = mkt.get((r, 1 if off else 0)) or mkt.get((r, None))
    if not med:
        return None, None
    return round((usd - med) / med * 100), med


# ---------- Оценка ----------
def _nation_ok(need, p):
    """Подходит ли владелец под «только граждане …»: True / False / None (непонятно)."""
    low = need.lower() + " "
    mine = (p.get("citizenship") or "").lower().strip()
    mine = next((c for c, ws in NATIONS.items() if c == mine or any(w.strip() in mine for w in ws)), mine)
    words = NATIONS.get(mine, [mine] if mine else [])
    if words and any(w.strip() in low for w in words):
        return True
    eu = re.search(r"\beu\b|\beea\b|europe|ес\b", low)
    uk = re.search(r"\buk\b|british|united kingdom", low)
    if eu and ("EU" in p.get("docs", []) or mine in EU_COUNTRIES):
        return True
    if uk and "UK" in p.get("docs", []):
        return True
    if eu or uk:
        return False if (mine or p.get("docs")) else None
    if not mine:
        return None
    # названа другая страна
    if any(any(w.strip() in low for w in ws) for c, ws in NATIONS.items() if c != mine):
        return False
    return None


def evaluate(job, p, mkt, today=None):
    """Оценка «подходит мне» 0–100 и причины. job — вакансия из day.json."""
    info = features.tidy_info(job.get("info") or {})
    text = " ".join([job.get("title", ""), job.get("full", ""), info.get("vessel", ""), job.get("company", "")]).lower()
    reasons, score, blocked = [], 30, False
    good = lambda s: reasons.append("✅ " + s)
    warn = lambda s: reasons.append("⚠️ " + s)
    bad = lambda s: reasons.append("❌ " + s)

    # Должность
    ranks = [r.strip() for r in (info.get("rank") or "").split("/") if r.strip()]
    junior = job.get("junior_dp")
    wanted = [r for r in ranks if any(r.startswith(w) for w in p["ranks"])]
    if wanted:                                  # должность — главный критерий
        score += 30
        good(wanted[0])
    elif ranks:
        score -= 30
        warn(f"должность {ranks[0]} — не из анкеты")
    if junior and p["dp_cert"] in ("", "induction", "simulator") and (
            {"JDPO", "DP Trainee"} & set(p["ranks"])):
        score += 15
        good("берут с начальным DP (JDPO / Trainee / Induction)")
    elif job.get("dp_officer"):
        score += 5
        good("DP-судно — DP sea time")

    # Суда
    groups = vessel_groups(text)
    liked = [g for g in groups if g in p["like"]]
    avoided = [g for g in groups if g in p["avoid"]]
    if liked:
        score += 8
        good(liked[0])
    if avoided and not liked:
        score -= 12
        warn(f"{avoided[0]} — в списке «не хочу»")
    elif not groups and job.get("offshore") and OFFSHORE_GROUPS & set(p["like"]):
        score += 5

    # Зарплата
    usd = features.salary_usd_month(info.get("salary"))
    pct, med = market_compare(usd, ranks[0] if ranks else "", job.get("offshore"), mkt)
    if pct is not None:
        if pct >= 5:
            score += min(12, 4 + pct // 4)
            good(f"зарплата на {pct}% выше рынка")
        elif pct <= -10:
            score -= min(8, -pct // 4)
            warn(f"зарплата на {-pct}% ниже рынка")
    if usd and p["min_salary"] and usd < p["min_salary"]:
        score -= 8
        warn(f"зарплата ниже твоего ориентира (${p['min_salary']:,})".replace(",", " "))
    elif usd and p["min_salary"]:
        score += 5

    # UK Work Permit
    if job.get("uk"):
        if "UK" in p["docs"]:
            score += 6
            good("UK — у тебя есть право работать")
        elif p["filled"]:
            score -= 5
            warn("нужно право работать в UK — проверь условия")

    # Условия из текста
    level = DP_LEVELS.index(p["dp_cert"]) if p["dp_cert"] in DP_LEVELS else 0
    for r in job.get("req") or []:
        if r["kind"] == "nation":
            ok = _nation_ok(r["text"], p)
            if ok is False:
                score -= 45
                blocked = True
                bad(f"гражданство: «{r['text'][:60]}»")
            elif ok is None:
                warn(f"ограничение по гражданству: «{r['text'][:60]}»")
        elif r["kind"] == "visa":
            if r["need"] in p["docs"] or (r["need"] == "Schengen" and "EU" in p["docs"]):
                good(f"нужна виза {r['need']} — у тебя есть")
            elif p["filled"]:
                score -= 10
                warn(f"нужна виза {r['need']}")
            else:
                warn(f"нужна виза {r['need']}")
        elif r["kind"] == "dp":
            need = DP_LEVELS.index(r["need"])
            if p["filled"] and level < need and not junior:
                score -= 10
                warn(f"нужен DP {r['need'].title()}")
        elif r["kind"] == "exp" and p.get("years"):
            if p["years"] < r["need"]:
                score -= 5
                warn(f"просят опыт {r['need']} г.")
        elif r["kind"] == "age" and p.get("age"):
            if p["age"] > r["need"]:
                score -= 10
                warn(f"возраст до {r['need']}")

    # Мошенники и «вечные» вакансии
    for f in job.get("flags") or []:
        score -= 35
        reasons.append("🚩 " + f)
    if job.get("first_seen"):
        days = ((today or date.today()) - date.fromisoformat(job["first_seen"])).days
        if days >= 30:
            score -= 10
            warn(f"висит с {job['first_seen'][8:10]}.{job['first_seen'][5:7]} ({days} дн.) — «вечная» вакансия")

    # Компании
    watch = has_word(" " + text + " ", p["watch"]) if p["watch"] else ""
    if watch:
        score += 15
        reasons.insert(0, f"👀 {watch.title()} — компания из твоего списка")
    avoid = has_word(" " + text + " ", p["avoid_words"]) if p["avoid_words"] else ""
    if avoid:
        score -= 15
        warn(f"«{avoid}» — в списке «не нравится»")

    order = {"👀": 0, "❌": 1, "🚩": 2, "✅": 3, "⚠️": 4}
    reasons.sort(key=lambda s: order.get(s.split(" ")[0], 5))
    return {"score": max(0, min(100, score)), "reasons": reasons, "blocked": blocked,
            "flag": bool(job.get("flags")), "watch": bool(watch)}
