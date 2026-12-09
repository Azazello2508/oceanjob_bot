"""Сайты агентств из справочника крюингов: бот сам находит у них страницу вакансий и читает её.

- Кандидаты — все компании справочника с сайтом (~1000): сначала оффшорные агентства (offshore_co), потом остальные.
  Вакансии оффшорных агентств сразу идут в блок «🛢 Оффшор».
- За полную проверку (раз в ~40 минут) бот открывает главные страницы 6 кандидатов, ищет ссылку
  «vacancies / careers / jobs / вакансии» и смотрит, есть ли там ссылки с нужными должностями.
  Нашёл — запоминает страницу (sites_auto.json) и коротко сообщает в чат. Нет — повторит через 30 дней.
- Источник «Сайты агентств» (get_agencies) читает найденные страницы по кругу, до 15 за проверку.
  Вакансии, которые висели на странице в момент находки, не присылаются (только новые после неё).
- Страница, которая 5 раз подряд не открылась или 30 дней не давала подходящих ссылок, отключается.
"""

import hashlib
import html
import json
import re
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

STATE_FILE = Path("sites_auto.json")
EXPLORE_PER_RUN = 6    # ~1000 сайтов в справочнике → весь проходится примерно за 5 дней
READ_PER_RUN = 15
RETRY_DAYS = 30
MAX_FAILS = 5
VAC_RE = re.compile(r"vacanc|vacature|career|jobs?\b|job-?openings?|positions|opportunit|recruit|seafarers?|"
                    r"join[- ]?(?:us|our)|crew|вакан|работа|ваканс", re.I)
VAC_PATH_RE = re.compile(r"vacanc|career|jobs?|position|opening|вакан|vakans", re.I)
SKIP_HREF_RE = re.compile(r"\.(?:pdf|jpe?g|png|docx?|zip)$|mailto:|tel:|javascript:|facebook|linkedin|twitter|"
                          r"instagram|youtube|t\.me|wa\.me|login|register|apply-form|privacy|cookie", re.I)


def load():
    try:
        s = json.loads(STATE_FILE.read_text())
    except Exception:
        s = {}
    for k in ("sites", "tried", "pos"):
        s.setdefault(k, {} if k != "pos" else 0)
    return s


def save(s):
    STATE_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=0, sort_keys=True))


def norm_domain(d):
    d = (d or "").lower().strip()
    d = re.sub(r"^https?://", "", d).split("/")[0]
    return d.removeprefix("www.")


# Не сайты агентств: мессенджеры, соцсети, площадки, которые бот уже читает отдельно
NOT_AGENCY = {"viber.com", "t.me", "telegram.me", "whatsapp.com", "facebook.com", "linkedin.com", "google.com",
              "instagram.com", "crewell.net", "ukrcrewing.com.ua", "gmail.com", "wixsite.com", "blogspot.com"}


def known_domains(bot):
    """Домены, которые бот уже читает (SITES, сайты компаний) — их не искать."""
    out = set(NOT_AGENCY)
    for cfg in bot.SITES.values():
        for u in cfg.get("pages", []) + [cfg.get("base", "")]:
            d = norm_domain(u)
            if d:
                out.add(d)
                out.add(".".join(d.split(".")[-2:]))
    return out


def offshore_co(c):
    """Оффшорное агентство: в справочнике есть пометка или заметная доля оффшорных вакансий."""
    off, total = c.get("off", 0), c.get("total", 0)
    return bool(c.get("offshore_hint") or off >= 5 or (off and off >= 0.3 * max(total, 1)))


def _offshore_domains():
    try:
        crew = json.loads(Path("crewings.json").read_text()).get("companies", {})
    except Exception:
        return set()
    return {norm_domain(c.get("website")) for c in crew.values() if c.get("website") and offshore_co(c)}


def candidates(bot, crew, s, today):
    known = known_domains(bot)
    rows = []
    for k, c in crew.get("companies", {}).items():
        d = norm_domain(c.get("website"))
        if not d or "." not in d or d in s["sites"] or ".".join(d.split(".")[-2:]) in known:
            continue
        tried = s["tried"].get(d)
        if tried and (today - date.fromisoformat(tried)).days < RETRY_DAYS:
            continue
        # весь справочник, но сначала оффшорные агентства (по числу оффшорных вакансий), потом остальные
        rows.append(((offshore_co(c), c.get("off", 0), c.get("total", 0)), d, c.get("name") or d))
    rows.sort(key=lambda r: r[0], reverse=True)
    return rows


def job_links(bot, page_html, page_url):
    """Ссылки на вакансии с нужными должностями (по тексту ссылки) на этой странице."""
    soup = BeautifulSoup(page_html, "html.parser")
    host = norm_domain(page_url)
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if SKIP_HREF_RE.search(href):
            continue
        url = urljoin(page_url, href).split("#")[0]
        if not url.startswith("http") or url in seen or url.rstrip("/") == page_url.rstrip("/"):
            continue
        dom = norm_domain(url)
        if dom != host and not dom.endswith("." + ".".join(host.split(".")[-2:])):
            continue        # ссылки на чужие сайты не берём
        title = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        if not (6 <= len(title) <= 160) or not bot.wanted(title):
            continue
        seen.add(url)
        out.append((url, title))
    return out


def vacancy_pages(bot, home_html, home_url):
    """Ссылки с главной, похожие на раздел вакансий (сначала самые похожие)."""
    soup = BeautifulSoup(home_html, "html.parser")
    host = norm_domain(home_url)
    found = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if SKIP_HREF_RE.search(href):
            continue
        url = urljoin(home_url, href).split("#")[0]
        if not url.startswith("http") or norm_domain(url).split(".")[-2:] != host.split(".")[-2:]:
            continue
        text = a.get_text(" ", strip=True)
        score = 2 * bool(VAC_PATH_RE.search(urlparse(url).path)) + bool(VAC_RE.search(text))
        if score and url not in [u for _, u in found]:
            found.append((score, url))
    found.sort(key=lambda x: -x[0])
    return [u for _, u in found[:4]]


def explore(bot, domain):
    """Ищет на сайте страницу со ссылками на нужные вакансии. → (url, [(url, title)]) или (None, [])."""
    home = f"https://{domain}/"
    r = bot.http_get(home, timeout=15)
    if r.status_code >= 400:
        raise RuntimeError(f"код {r.status_code}")
    home = r.url or home
    jobs = job_links(bot, r.text, home)
    if len(jobs) >= 2:
        return home, jobs
    best = (None, [])
    for url in vacancy_pages(bot, r.text, home):
        try:
            rr = bot.http_get(url, timeout=15)
        except Exception:
            continue
        if rr.status_code >= 400:
            continue
        jobs = job_links(bot, rr.text, rr.url or url)
        if len(jobs) > len(best[1]):
            best = (rr.url or url, jobs)
    return best


def job_id(url):
    return "ag-" + hashlib.sha1(url.encode()).hexdigest()[:12]


def run(bot, crew, day, today=None):
    """Полная проверка: открыть несколько новых сайтов агентств и найти у них страницы вакансий."""
    today = today or date.today()
    s = load()
    found = []
    for _, d, name in candidates(bot, crew, s, today)[:EXPLORE_PER_RUN]:
        s["tried"][d] = today.isoformat()
        try:
            page, jobs = explore(bot, d)
        except Exception as e:
            print(f"Сайты агентств: {d} — {e}")
            continue
        if page and jobs:
            s["sites"][d] = {"page": page, "name": name[:50], "added": today.isoformat(), "fails": 0,
                             "last_hit": today.isoformat(), "base": [job_id(u) for u, _ in jobs]}
            found.append((name, page, jobs))
            print(f"Сайты агентств: {d} → {page} ({len(jobs)} подходящих)")
        else:
            print(f"Сайты агентств: {d} — страницы вакансий не нашёл")
    # отключить молчащие и сломанные
    for d, v in list(s["sites"].items()):
        quiet = (today - date.fromisoformat(v.get("last_hit") or v["added"])).days
        if v.get("fails", 0) >= MAX_FAILS or quiet > RETRY_DAYS:
            s["tried"][d] = today.isoformat()
            del s["sites"][d]
            print(f"Сайты агентств: {d} отключён (не открывается или нет вакансий)")
    save(s)
    if found:
        lines = ["🌐 <b>Нашёл страницы вакансий агентств</b> — теперь бот читает их сам, новые вакансии будут в ленте:"]
        for name, page, jobs in found:
            lines.append(f"• <a href=\"{html.escape(page)}\">{html.escape(name)}</a> — сейчас подходящих: {len(jobs)}")
        try:
            mid = bot.send("\n".join(lines), html_mode=True)
            if mid:
                day.setdefault("alert_ids", []).append(mid)
        except Exception as e:
            print(f"Сайты агентств: сообщение не ушло: {e}")
    return found


def get_agencies(bot):
    """Источник «Сайты агентств»: найденные страницы по кругу, до READ_PER_RUN за проверку."""
    s = load()
    sites = sorted(s["sites"].items())
    if not sites:
        return []
    start = s.get("pos", 0) % len(sites)
    batch = (sites[start:] + sites[:start])[:READ_PER_RUN]
    s["pos"] = start + len(batch)
    today = date.today().isoformat()
    jobs, fails = [], 0
    off_doms = _offshore_domains()
    known = known_domains(bot)
    for d, v in batch:
        if d in known:
            continue   # сайт уже читается отдельным источником (SITES) — не дублировать
        try:
            r = bot.http_get(v["page"], timeout=15)
            if r.status_code >= 400:
                raise RuntimeError(f"код {r.status_code}")
            links = job_links(bot, r.text, r.url or v["page"])
            v["fails"] = 0
        except Exception as e:
            v["fails"] = v.get("fails", 0) + 1
            fails += 1
            print(f"Сайты агентств: {d} — {e}")
            continue
        if links:
            v["last_hit"] = today
        base = set(v.get("base", []))
        for url, title in links:
            jid = job_id(url)
            if jid not in base:
                jobs.append({"id": jid, "title": f"{title} — {v['name']}", "url": url, "company": v["name"],
                             "offshore": d in off_doms})   # оффшорное агентство → в блок «🛢 Оффшор»
    save(s)
    if fails and fails == len(batch) and len(batch) >= 3:
        raise RuntimeError("ни один сайт агентства не открылся")
    return jobs
