"""Офлайн-проверка бота: без интернета и без отправки в Telegram.
Запуск: python tests/test_offline.py  (из корня репозитория). Падает с ошибкой, если что-то сломано."""

import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
os.environ.setdefault("TELEGRAM_TOKEN", "test")
os.environ.setdefault("TELEGRAM_CHAT_ID", "1")

import bot        # noqa: E402
import commands   # noqa: E402
import features   # noqa: E402
import match      # noqa: E402

T = date(2026, 12, 7)

# --- зарплата ---
for text, want in [("$9000", 9000), ("8500-9500 USD", 9500), ("€350/day", 11340), ("9k", 9000),
                   ("9 000 $", 9000), ("USD 12,000", 12000), ("5000 руб", None), ("by agreement", None),
                   ("$ 11.000", 11000), ("28/28", None)]:
    got = features.salary_usd_month(text)
    assert got == want, f"зарплата {text!r}: {got} вместо {want}"

# --- дата посадки ---
for text, want in [("ASAP", T), ("15.12", date(2026, 12, 15)), ("10.01", date(2027, 1, 10)),
                   ("mid January", date(2027, 1, 15)), ("конец января", date(2027, 1, 25)),
                   ("known later", None), ("prompt", None)]:
    got = features.joining_date(text, T)
    assert got == want, f"посадка {text!r}: {got} вместо {want}"

# --- фильтры ---
job = {"title": "Chief Officer — Cruise vessel", "url": "x", "info": {"salary": "$7000", "joining": "15.03"}}
assert features.hidden_reason(job, {"exclude": ["cruise"]}, T) == "exclude"
assert features.hidden_reason(job, {"min_salary": 9000}, T) == "salary"
assert features.hidden_reason(job, {"min_salary": 6000}, T) == ""
assert features.hidden_reason(job, {"joining_days": 30}, T) == "joining"
assert features.hidden_reason({"title": "2nd Officer", "url": "y"}, {"min_salary": 9000, "joining_days": 5}, T) == "", \
    "вакансии без зарплаты и даты не должны скрываться"

# --- команды ---
s = dict(features.DEFAULT_SETTINGS, exclude=[])
assert commands.handle("/exclude", "Cruise, yacht", s)[1] and s["exclude"] == ["cruise", "yacht"]
assert commands.handle("/include", "cruise", s)[1] and s["exclude"] == ["yacht"]
assert commands.handle("/salary", "9k", s)[1] and s["min_salary"] == 9000
assert commands.handle("/salary", "off", s)[1] and s["min_salary"] == 0
assert not commands.handle("/salary", "много", s)[1]
assert commands.handle("/joining", "30", s)[1] and s["joining_days"] == 30
assert "Не знаю" in commands.handle("/xyz", "", s)[0]

# --- список: собирается из настоящего day.json, каждое сообщение в лимитах Telegram ---
day = json.loads(Path("day.json").read_text()) if Path("day.json").exists() else {"date": "2026-12-07", "jobs": []}
if not day["jobs"]:
    day["jobs"] = [{"title": "Chief Officer PSV DP2 salary $9000 joining ASAP", "url": "https://e.x/1",
                    "source": "test", "new": True, "time": datetime.now(timezone.utc).isoformat()}]
parts = bot.render(day)
visible = lambda t: len(bot.html.unescape(bot.re.sub(r"<[^>]+>", "", t)).encode("utf-16-le")) // 2
for p in parts:
    assert visible(p) <= 4096, f"сообщение длиннее лимита Telegram: {visible(p)}"
print(f"Список: {len(day['jobs'])} вакансий → {len(parts)} сообщений")

# --- новые сайты: разбор образцов страниц (как их видел зонд 08.12.2026) ---
SAMPLES = {
    "atlasnextwave.com": """<a href="https://atlasnextwave.com/job/chief-officer-dpo-3/">Chief Officer DPO Tunisia • Temporary •
        December 6th, 2026 We are looking for a Chief Officer with DP experience</a>
        <a href="https://atlasnextwave.com/job/ab-deckhand-uk-work-permit/">AB/ Deckhand (UK Work Permit) United Kingdom •
        Contract • January 1st, 2027 We are looking for</a>
        <a href="https://atlasnextwave.com/job/cook/">Cook United Kingdom • Contract • January 1st, 2027 chief officer</a>
        <a href="https://atlasnextwave.com/jobs/job-category/offshore-marine/page/2/#jobs">2</a>""",
    "spinnaker-global.com": """<a href="https://spinnaker-global.com/job/96057-crewing-superintendent-csov-europe-96057/">View Job</a>
        <a href="https://spinnaker-global.com/job/96060-chief-officer-dp2-psv-96060/">View Job</a>""",
}
real_get = bot.http_get
for name, sample in SAMPLES.items():
    class _R:
        text = sample
    bot.http_get = lambda url, **kw: _R()
    jobs = bot.get_site(name)
    titles = [j["title"] for j in jobs]
    print(f"{name}: {titles}")
    assert titles and all("cook" not in t.lower() and "superintendent" not in t.lower() for t in titles), titles
    assert all("We are looking" not in t for t in titles), "описание не обрезано"
bot.http_get = real_get

# --- подбор: анкета, требования, мошенники, оценка ---
P = match.clean_profile(match.parse_template(match.TEMPLATE))
assert P["ranks"] == ["Chief Officer", "2nd Officer", "JDPO"] and P["dp_cert"] == "induction" and "UK" in P["docs"], P
nat = lambda t: [match._nation_ok(r["text"], P) for r in match.requirements(t) if r["kind"] == "nation"]
assert nat("Only EU citizens.") == [False] and nat("Georgian nationals only") == [True]
assert nat("Only British or EU candidates") == [True] and nat("2nd Officer, any nationality") == []
assert match.red_flags("Bourbon hiring, write bourbon.jobs@gmail.com, processing fee 200 USD")
assert not match.red_flags("No placement fee. Bourbon")
good = {"title": "2nd Officer DPO PSV DP2", "info": {"rank": "2nd Officer", "vessel": "PSV", "salary": "$9000"},
        "offshore": True, "dp_officer": True, "company": "Bourbon", "req": [], "flags": []}
mkt = {("2nd Officer", 1): 6000}
ev = match.evaluate(good, P, mkt, T)
assert ev["score"] >= 85 and ev["watch"] and not ev["blocked"], ev
bad = dict(good, req=match.requirements("Only Indian nationals. US visa C1/D required"), company="")
ev2 = match.evaluate(bad, P, mkt, T)
assert ev2["blocked"] and ev2["score"] < ev["score"], ev2   # блок — только по гражданству
scam = dict(good, flags=["просят деньги"], company="")
assert match.evaluate(scam, P, mkt, T)["flag"]
assert commands.handle("/profile", "", s)[0].startswith("📝")
assert json.loads(match.unseal(match.seal(json.dumps({"ranks": ["AB"]}), match.public_key())))["ranks"] == ["AB"]

# --- JDPO — главный приоритет, выше Chief Officer ---
assert P["focus"] == "JDPO", P
jd = {"title": "JDPO PSV DP2", "info": {"rank": "JDPO", "vessel": "PSV"}, "offshore": True, "junior_dp": True,
      "req": [], "flags": []}
co = {"title": "Chief Officer PSV", "info": {"rank": "Chief Officer", "vessel": "PSV"}, "offshore": True,
      "req": [], "flags": []}
assert match.evaluate(jd, P, {}, T)["score"] > match.evaluate(co, P, {}, T)["score"] + 15
assert match.evaluate(jd, P, {}, T)["focus"] and not match.evaluate(co, P, {}, T)["focus"]

# --- вход в оффшор ---
for t in ["No offshore experience required", "Cross-over from merchant welcome", "DP course sponsored by company",
          "Graduate trainee programme", "рассматриваем без опыта в оффшоре", "обучение DP за счёт компании"]:
    assert match.entry_signal(t), t
for t in ["Min 2 years offshore experience required", "Chief Officer DP2 PSV, salary $9000"]:
    assert not match.entry_signal(t), t
e1 = dict(co, full="No offshore experience required", company="Seacor")
assert match.evaluate(e1, P, {}, T)["entry"] and match.evaluate(e1, P, {}, T)["score"] > match.evaluate(co, P, {}, T)["score"]
match.ENTRY_FILE = Path("/tmp/_entry_test.json"); match.ENTRY_FILE.unlink(missing_ok=True); match._ENTRY_COS = None
match.remember_entry([e1], "2026-12-07")
assert match.evaluate(dict(co, company="Seacor"), P, {}, T)["entry"]   # компанию запомнили
match.ENTRY_FILE.unlink(); match._ENTRY_COS = {}

# --- новые каналы ---
import discover  # noqa: E402
assert discover.clean_name("https://t.me/s/Offshore_Jobs_X") == "Offshore_Jobs_X" and discover.clean_name("@ab") == ""
st = {"mentions": {}, "upto": {}, "checked": {}, "suggested": {}, "skip": {}}
discover.scan(st, {"chan1": [(5, "Пишите @Crew_Manager_bot или смотрите t.me/OffJobsNew и @OffJobsNew"),
                             (6, "Ещё вакансии: @offjobsnew, email ivan@offjobsnew.com")]}, {"chan1"}, "2026-12-07")
assert list(st["mentions"]) == ["offjobsnew"] and st["mentions"]["offjobsnew"]["n"] == 2, st
discover.scan(st, {"chan1": [(6, "@offjobsnew")]}, {"chan1"}, "2026-12-07")
assert st["mentions"]["offjobsnew"]["n"] == 2, "пост посчитан дважды"
assert commands.handle("/addchannel", "", s)[0].startswith("Напишите")

# --- статистика ---
stats = {"weeks": {}, "last_sent": ""}
features.collect(stats, day["jobs"], datetime(2026, 12, 7))
features.report(stats, "2026-50")

print("Все проверки пройдены ✅")
