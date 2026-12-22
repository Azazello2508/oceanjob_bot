"""Офлайн-проверка бота: без интернета и без отправки в Telegram.
Запуск: python tests/test_offline.py  (из корня репозитория). Падает с ошибкой, если что-то сломано."""

import json
import tempfile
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
bot.APP_DATA = Path(tempfile.mkdtemp()) / "jobs.json"   # тест не должен затирать настоящий docs/jobs.json (11.12.2026: приложение опустело)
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
        status_code = 200
    bot.http_get = lambda url, **kw: _R()
    jobs = bot.get_site(name)
    titles = [j["title"] for j in jobs]
    print(f"{name}: {titles}")
    assert titles and all("cook" not in t.lower() and "superintendent" not in t.lower() for t in titles), titles
    assert all("We are looking" not in t for t in titles), "описание не обрезано"
bot.http_get = real_get

# --- сайты компаний (образцы ответов, как их видел зонд 08.12.2026) ---
class _J:
    def __init__(self, data=None, text=""):
        self._d, self.text = data, text
    def json(self):
        return self._d
    def raise_for_status(self):
        pass
WORKABLE = {"results": [{"shortcode": "DE0FBB5559", "title": "Junior Officer/DPO"},
                        {"shortcode": "D421100D20", "title": "Chief Officer"},
                        {"shortcode": "1F6B8282EA", "title": "Skandi Mongstad ETO 05.01.27"},
                        {"shortcode": "B8A91C3309", "title": "Expressions of Interest - Marine Cadetship and Traineeships"}]}
REACH = '<a href="https://web103.reachmee.com/ext/I005/1007/job?site=7&job_id=431">2nd Officer/DPO, Havila Phoenix</a>' \
        '<a href="https://web103.reachmee.com/ext/I005/1007/job?site=7&job_id=9">Chief Engineer (Maskinsjef)</a>'
ALLSEAS = {"vacancyList": {"vacancy": [{"id": "1009", "title": "Third Mate", "fieldOfExpertise": {"id": "Offshore"}},
                                       {"id": "1584", "title": "Project Engineer", "fieldOfExpertise": {"id": "Onshore_Design"}}]}}
S7 = '<a href="/job/Paris-Legal-Trainee/1348178155/" class="jobTitle-link">Legal Trainee</a>'
BOS = {"vacancies": [{"id": 1, "title": "Chief Officer DP2", "slug": "chief-officer-dp2"}, {"id": 2, "title": "HR Stage", "slug": "hr"}]}
VG = {"data": [{"id": "1", "title": "Chief Officer for Product Tanker – end January (Hiring office: India)",
                "url": "https://vgroup.pinpointhq.com/en/postings/abc"},
               {"id": "2", "title": "Accounts Officer", "url": "https://vgroup.pinpointhq.com/en/postings/def"}]}
BSM = b"""<rss><channel><item><title>2nd Officer DP - PSV</title><link>https://bsm.teamtailor.com/jobs/1-2nd-officer</link></item>
<item><title>Fleet Personnel Officer</title><link>https://bsm.teamtailor.com/jobs/2-fpo</link></item></channel></rss>"""
WC = {"offers": [{"id": 5, "title": "Deckhand (CTV)", "careers_url": "https://windcat.recruitee.com/o/deckhand"}]}
def _fake_get(url, **kw):
    if "teamtailor" in url:
        r = _J(); r.content = BSM; return r
    return _J(ALLSEAS if "allseas" in url else BOS if "boskalis" in url else VG if "pinpoint" in url
              else WC if "recruitee" in url else None,
              REACH if "reachmee" in url else S7 if "subsea7" in url else "")
bot.http_get, real_post = _fake_get, bot.SESSION.post
bot.SESSION.post = lambda url, **kw: _J(WORKABLE)
cj = bot.get_companies()
bot.SESSION.post = lambda url, **kw: _J(WORKABLE)
ct = __import__("tracker").companies_text()
assert ct.index("Junior Officer/DPO") < ct.index("Chief Officer DP2"), ct
bot.http_get, bot.SESSION.post = real_get, real_post
titles = [j["title"] for j in cj]
print("Сайты компаний:", titles)
assert any("Junior Officer/DPO — DOF" == t for t in titles) and not any("ETO" in t or "Legal" in t or "HR" in t for t in titles), titles
assert any("Cadetship" in t for t in titles) and any("Third Mate" in t for t in titles) and any("Chief Officer DP2" in t for t in titles)
assert any(t.startswith("Chief Officer for Product Tanker") for t in titles) and "2nd Officer DP - PSV — BSM" in titles
assert not any("Accounts" in t or "Fleet Personnel" in t or "Deckhand" in t for t in titles), titles
assert bot.is_junior_dp("Junior Officer/DPO — DOF") and match.entry_signal("Marine Cadetship and Traineeships")

# --- LinkedIn: отдельная задача пишет linkedin_cache.json, бот читает ---
import linkedin  # noqa: E402
bot.LINKEDIN_CACHE = Path(tempfile.mkdtemp()) / "li.json"
bot.fetch_linkedin = lambda q: ([{"id": "linkedin-1", "title": "2nd Officer DPO · iPS", "url": "u"}], 7, 18)
linkedin.main()
assert [j["id"] for j in bot.get_linkedin()] == ["linkedin-1"]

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
# пересылки весят 2, выход каналов считается, не-каналы больше не проверяются, сильный канал подключается сам
_tmp = Path(tempfile.mkdtemp())
discover.STATE_FILE, discover.EXTRA_FILE = _tmp / "d.json", _tmp / "e.json"
st = discover.load_state()
discover.scan(st, {"chan1": [(10, "2nd Officer DPO PSV"), (11, "реклама")]}, {"chan1"}, "2026-12-08",
              {"chan1": [(10, "FwdOffshoreJobs")]}, bot.wanted)
assert st["mentions"]["fwdoffshorejobs"]["n"] == 2 and st["yield"]["chan1"]["2026-12-08"] == 1, st
discover.save_state(st)
class _B:
    LOCAL_TZ, CHANNELS, ALL_POSTS, FORWARDS, wanted = bot.LOCAL_TZ, ["chan1"], {}, {}, staticmethod(bot.wanted)
    sent = []
    @staticmethod
    def send(text, **kw):
        _B.sent.append(text); return 1
real_check = discover.check
discover.check = lambda b, n: {"jobs": 14, "jdpo": 3, "off": 6, "posts": 40}
day_d = {}
discover.run(_B, day_d)
discover.check = real_check
assert "FwdOffshoreJobs" in discover.extra_channels() and "Подключил" in _B.sent[0], _B.sent
discover.remove_channel("FwdOffshoreJobs")
assert "fwdoffshorejobs" in discover.removed_channels() and not discover.extra_channels()

# --- DP-стаж, отклики, проверка компании (на временных файлах — настоящие не трогаем) ---
import tempfile  # noqa: E402
import tracker   # noqa: E402
TMP = Path(tempfile.mkdtemp())
match.PROFILE_FILE, tracker.APPS_FILE, match.NOTES_FILE = TMP / "p.enc", TMP / "a.enc", TMP / "n.json"
assert "/dp +28" in commands.handle("/dp", "", s)[0]
commands.handle("/dp", "45", s); commands.handle("/dp", "+20", s)
pr = match.load_profile()
assert pr["dp_days"] == 65 and pr["dp_cert"] == "induction", pr
commands.handle("/dp", "sim", s); commands.handle("/dp", "+10", s)
pr = match.load_profile()
assert pr["dp_cert"] == "simulator" and pr["dp_days2"] == 10
assert "<b>15</b> из 60" in match.dp_progress(pr), match.dp_progress(pr)   # 10 + 5 лишних из шага 2
day_jobs = [{"title": "JDPO PSV hr@seacor.com", "url": "https://e.x/jd", "source": "Telegram: x", "company": "Seacor",
             "info": {"rank": "JDPO", "vessel": "PSV", "email": "hr@seacor.com"}, "flags": ["просят деньги"],
             "full": "No offshore experience required", "new": True}]
tracker.find_job = lambda k: day_jobs[0] if k == tracker.key("https://e.x/jd") else None
k = tracker.key("https://e.x/jd")
assert "Записал" in commands.handle("/start", "ap_" + k, s)[0]
assert "Seacor" in tracker.applied_list()
a = tracker.load_apps()
a[k]["date"] = "2026-11-01"; tracker.save_apps(a)
rem = tracker.reminders()
assert len(rem) == 1 and "📧 Повторное письмо" in json.dumps(rem[0][1], ensure_ascii=False), rem
assert not tracker.reminders(), "второе напоминание — только через 14 дней"
assert "отказ" in commands.callback(f"st:{k}:n")
match.remember_companies(day_jobs, "2026-12-07")
tracker._site_ok = lambda d: True
rep = tracker.company_report(job=day_jobs[0])
assert "просят деньги" in rep and "осторожен" in rep, rep
assert "Программы" in commands.handle("/trainee", "", s)[0]

# --- рынок JDPO за неделю ---
st2 = {"weeks": {}, "last_sent": ""}
features.collect(st2, [dict(day_jobs[0], junior_dp=True, info={"rank": "JDPO", "vessel": "PSV", "salary": "$6000"})],
                 datetime(2026, 12, 7))
assert "Seacor" in features.jdpo_report(st2, "2026-50") and "$6 000" in features.jdpo_report(st2, "2026-50")

# --- письмо под вакансию ---
jm = dict(day_jobs[0], junior_dp=True, ev={"entry": True})
url = bot.mail_url(jm, jm["info"])
assert "k=je" in url and "co=Seacor" in url and "r=JDPO" in url, url

# --- статистика ---
stats = {"weeks": {}, "last_sent": ""}
features.collect(stats, day["jobs"], datetime(2026, 12, 7))
features.report(stats, "2026-50")

print("Все проверки пройдены ✅")

# --- компании с сайтов: всегда в ленте и в списке «слежу» ---
import commands
assert set(j["company"] for j in cj if j["company"] in bot.TRACKED_COMPANIES) >= {"DOF", "Allseas", "Boskalis"}
assert all(bot.SITES[k].get("company") in bot.TRACKED_COMPANIES
           for k in ("vanoord.com", "bourbonoffshore.com", "jandenul.com", "kuokmaritime.com"))
_pw = dict(match.DEFAULT_PROFILE, watch=commands.WATCH_COMPANIES)
assert match.evaluate({"title": "Second Mate H/F", "company": "Bourbon"}, _pw, {})["watch"]
assert match.evaluate({"title": "Chief Officer — DOF"}, _pw, {})["watch"]
print("Отслеживаемые компании ✅")

# --- «только для своих» (Internal Applicants) ---
_ev = match.evaluate({"title": "Skandi Asserter - 2nd Officer (Internal Applicants only) — DOF"}, match.DEFAULT_PROFILE, {})
assert _ev["blocked"] and any("своих" in r for r in _ev["reasons"]), _ev
assert not match.evaluate({"title": "Internal Auditor"}, match.DEFAULT_PROFILE, {})["blocked"]
print("Internal ✅")

# --- сайты агентств: поиск страницы вакансий и чтение ---
import sitefinder, tempfile, os
_old_sf = sitefinder.STATE_FILE
sitefinder.STATE_FILE = Path(tempfile.mkdtemp()) / "sites_auto.json"
HOME = '<a href="/about">About</a><a href="/careers/vacancies/">Vacancies</a><a href="https://facebook.com/x">fb</a>'
VAC = ('<a href="/careers/vacancies/chief-officer-dp2-psv-123">Chief Officer DP2 PSV</a>'
       '<a href="/careers/vacancies/junior-dpo-77">Junior DPO for CSOV</a>'
       '<a href="/careers/vacancies/cook-5">Cook</a><a href="https://other.com/job/2nd-officer">2nd Officer</a>')
VAC2 = VAC + '<a href="/careers/vacancies/2nd-officer-dp-99">2nd Officer DP PSV</a>'
class _H:
    def __init__(self, t, u): self.text, self.url, self.status_code = t, u, 200
_pages = {"https://agency-x.com/": HOME, "https://agency-x.com/careers/vacancies/": VAC}
bot.http_get = lambda url, **kw: _H(_pages.get(url, ""), url)
_crew = {"companies": {"agency-x.com": {"website": "www.agency-x.com", "name": "Agency X", "off": 40, "total": 90},
                       "tiny.com": {"website": "tiny.com", "name": "Tiny", "off": 0, "total": 2},
                       "ipspowerfulpeople.com": {"website": "ipspowerfulpeople.com", "off": 100, "total": 150}}}
_sent = []
_real_send = bot.send
bot.send = lambda text, **kw: _sent.append(text) or 1
_day = {}
_found = sitefinder.run(bot, _crew, _day)
assert [f[0] for f in _found] == ["Agency X"], _found       # tiny — мало вакансий, ips — уже в SITES
assert len(_found[0][2]) == 2 and "Agency X" in _sent[0], _found
assert sitefinder.get_agencies(bot) == []                    # то, что висело при находке, не присылаем
_pages["https://agency-x.com/careers/vacancies/"] = VAC2
_ag = sitefinder.get_agencies(bot)
assert [j["title"] for j in _ag] == ["2nd Officer DP PSV — Agency X"], _ag
assert sitefinder.candidates(bot, _crew, sitefinder.load(), date.today()) == []   # повторно не ищет
bot.send, bot.http_get = _real_send, real_get
sitefinder.STATE_FILE = _old_sf
print("Сайты агентств ✅")

# --- открытые заявки и собеседование ---
import tracker
_tc = tracker._crewings
tracker._crewings = lambda: {
    "alpha.com": {"website": "alpha.com", "name": "Alpha Offshore", "emails": ["cv@alpha.com"], "off": 120},
    "free@gmail.com": {"name": "Free", "emails": ["free@gmail.com"], "off": 500},
    "merchant.com": {"website": "merchant.com", "name": "Merchant", "emails": ["cv@merchant.com"], "off": 1}}
_st = {}
_ot = tracker.open_text(_st, date(2026, 12, 9))
assert "Alpha Offshore" in _ot and "Free" not in _ot and "Merchant" not in _ot and "k=o" in _ot.replace("&amp;", "&"), _ot
assert "alpha.com" in _st["open_sent"] and "Alpha" not in tracker.open_text(_st, date(2026, 12, 16))
tracker._crewings = _tc
_iv = tracker.interview_text("DOF")
assert len(_iv) == 2 and all(len(x) < 4000 for x in _iv) and "/interview_7" in _iv[0], [len(x) for x in _iv]
assert "Open application" in Path("docs/mail.html").read_text()
print("Открытые заявки и собеседование ✅")

# --- вкладка «🎤 Интервью» в приложении: вопросы приходят через docs/jobs.json ---
_app = Path("docs/app.html").read_text()
assert 'data-tab="interview"' in _app and "function drawInterview" in _app
import interview, commands
import html as _html
assert all(len(x) == 3 and all(x) for _, qs in interview.SECTIONS for x in qs)
for _n in range(1, len(interview.SECTIONS) + 1):
    _tp = commands.handle(f"/interview_{_n}", "", {})[0]
    assert all(len(x.encode("utf-16-le")) // 2 <= 4096 for x in _tp), [len(x) for x in _tp]
    assert all(_q in _html.unescape("".join(_tp)) for _q, _, _ in interview.SECTIONS[_n - 1][1])
print("Интервью в приложении ✅")

# --- строка 🇬🇧 UK в шапке списка есть всегда, даже когда UK-вакансий ещё нет ---
_d0 = {"date": "2026-12-09", "jobs": [], "uk_prev": 14}
_h = bot.render(_d0)[0]
assert "🇬🇧 UK <b>0</b>" in _h and "вчера было 14" in _h, _h
print("Строка UK ✅")

# --- акцент на оффшор: оффшорные агентства проверяются первыми ---
_cr = {"companies": {"big-merchant.com": {"website": "big-merchant.com", "off": 0, "total": 900},
                     "small-off.com": {"website": "small-off.com", "off": 6, "total": 8}}}
_sf_state = {"sites": {}, "tried": {}, "pos": 0}
assert [r[1] for r in sitefinder.candidates(bot, _cr, _sf_state, date.today())] == ["small-off.com", "big-merchant.com"]
print("Оффшор первым ✅")

# --- crewell: страницы вакансий закрыты (403), берём свежие с главной (data-vacancies) ---
import html as _html
_cw = {"new": [{"t": "Chief Officer", "v": "General Cargo Vessel", "s": "$5 500 / month", "j": "Joining 13.01.2027",
                "h": "/en/vacancies/469960/"},
               {"t": "Chief Engineer", "v": "Oil tanker", "s": "Negotiable", "j": "Joining ASAP", "h": "/en/vacancies/469963/"}],
       "radar": [{"t": "DPO", "v": "Construction vessel", "s": "Negotiable", "j": "Joining 16.12.2026",
                  "h": "/en/vacancies/469935/"},
                 {"t": "Chief Officer", "v": "General Cargo Vessel", "s": "$5 500 / month", "j": "Joining 13.01.2027",
                  "h": "/en/vacancies/469960/"}],
       "you": []}
_page = '<div data-vacancies="' + _html.escape(json.dumps(_cw).replace("/", "\\/"), quote=True) + '"></div>'
_cj = bot.crewell_home(_page)
assert [j["id"] for j in _cj] == ["crewell-469960", "crewell-469935"], _cj
assert _cj[0]["title"] == "Chief Officer · General Cargo Vessel · $5 500 / month · Joining 13.01.2027", _cj[0]
assert _cj[0]["url"] == "https://crewell.net/en/vacancies/469960/"
print("crewell с главной ✅")

# --- martide (текст ссылки «Details & apply») и scm-crew (ссылки без «/» в начале) ---
class _R:
    def __init__(self, t): self.text, self.status_code = t, 200
_pages = {
    "martide": '<a href="https://www.martide.com/en/jobs/inter-gulf-marine-anchor-handling-tug-supply-ahts-chief-officer-993045">Details &amp; apply</a>',
    "scm": '<a href="vacancies/vessel-vacancies/dry-cargo-fleet/pctc/910/1059.html"></a>'
           '<a href="vacancies/vessel-vacancies/dry-cargo-fleet/pctc/910/1060.html">Старший помощник на PCTC</a>',
}
_orig_get = bot.http_get
bot.http_get = lambda url, **kw: _R(_pages["martide" if "martide" in url else "scm"])
try:
    _m = bot.get_site("martide.com")
    assert _m and _m[0]["id"] == "martide.com-993045", _m
    assert _m[0]["title"] == "Inter Gulf Marine Anchor Handling Tug Supply Ahts Chief Officer", _m
    _s = bot.get_site("scm-crew.com")
    assert [j["url"] for j in _s] == ["https://scm-crew.com/vacancies/vessel-vacancies/dry-cargo-fleet/pctc/910/1060.html"], _s
finally:
    bot.http_get = _orig_get
print("martide и scm-crew ✅")

# --- seafarerjobs: текст ссылки «More», название берём из карточки ---
_pages["sj"] = ('<article class="job-card"><h3>Required Chief Officer for AHTS</h3><p>Joining Date:</p><p>14 Dec, 2026</p>'
                '<div class="card-footer"><a href="https://www.seafarerjobs.com/hot-jobs/1260">More</a></div></article>'
                '<article class="job-card"><h3>Required 4th Engr. for Bulk Carrier</h3>'
                '<div class="card-footer"><a href="https://www.seafarerjobs.com/hot-jobs/1254">More</a></div></article>')
bot.http_get = lambda url, **kw: _R(_pages["sj"])
try:
    _sj = bot.get_site("seafarerjobs.com")
    assert [(j["id"], j["title"]) for j in _sj] == [("seafarerjobs.com-1260",
                                                    "Required Chief Officer for AHTS · Joining 14 Dec, 2026")], _sj
finally:
    bot.http_get = _orig_get
print("seafarerjobs ✅")
# --- RSS-источники (jobatsea.online, crewplanet.eu): из ленты берутся нужные должности ---
# У jobatsea в <item> сначала description и link, потом title — каждая вакансия разбирается отдельно.
class _RssR:
    status_code, url = 200, ""
    text = ('<rss><channel><title>x</title><link>https://jobatsea.online/</link>'
            '<item rdf:about="a"><description>&lt;b&gt;Location:&lt;/b&gt; UK. Salary 300 EUR/day</description>'
            '<link>http://jobatsea.online/job/627299/2nd-officer-dpo/</link>'
            '<title>[Full-time] 2nd Officer DPO - CSOV DP3 at Select Offshore</title></item>'
            '<item rdf:about="b"><link>http://jobatsea.online/job/627292/cook/</link>'
            '<title>[Urgent] Cook at World Wide Crew</title></item>'
            '<item rdf:about="c"><description>Third Officer for SOV. No offshore experience required, '
            'DP training provided.</description><link>http://jobatsea.online/job/627400/3o-sov/</link>'
            '<title>[Full-time] 3rd Officer - SOV at Some Offshore</title></item>'
            '<item><title><![CDATA[Third Officer JDPO for OSV]]></title>'
            '<link>https://crewplanet.eu/v2/en/vacancies/search/card/vacId/79016</link></item></channel></rss>')
bot.http_get = lambda url, **kw: _RssR()
_ja = bot.get_site("jobatsea.online")
assert [j["id"] for j in _ja] == ["jobatsea.online-627299", "jobatsea.online-627400"], _ja
assert _ja[0]["title"].startswith("2nd Officer DPO") and _ja[0]["url"].endswith("/627299/2nd-officer-dpo/"), _ja
assert _ja[1]["title"].startswith("3rd Officer - SOV"), _ja[1]   # 3rd Officer в оффшоре (SOV) берётся всегда
assert "300 EUR" in bot.PAGE_TEXT[_ja[0]["url"]]                   # описание = полный текст вакансии
assert [j["id"] for j in bot.get_site("crewplanet.eu")] == ["crewplanet.eu-79016"]
bot.http_get = real_get
print("RSS-источники ✅")

# --- deckilo.com: только карточки с меткой «New», название из title, компания из логотипа ---
_dk = ('<a data-testid="offer-card" href="/en/offer/f5032b1d-4127-400b-bb16-4187f4288c1f"><img alt="Ryan Ship Management">'
       '<span title="Second Officer DPO on Fast Supply Intervention Vessel - 4 Months Contract" data-testid="offer-title">'
       '<span><span>Second Officer DPO on Fast Supply Intervention Vessel - 4 Months Contract</span>'
       '<span><div>New</div></span></span></span><span title="2/O DPO">2/O DPO</span></a>'
       '<a data-testid="offer-card" href="/en/offer/ac8bef90-549c-466e-a84a-5350d7861149"><img alt="Navis">'
       '<span title="2nd Officer / JDPO on CSOV DP3 in North Sea" data-testid="offer-title">'
       '<span><span>2nd Officer / JDPO on CSOV DP3 in North Sea</span></span></span></a>')
bot.http_get = lambda url, **kw: _R(_dk)
try:
    _d = bot.get_site("deckilo.com")
    assert [(j["id"], j["title"], j["company"]) for j in _d] == [
        ("deckilo.com-f5032b1d-4127-400b-bb16-4187f4288c1f",
         "Second Officer DPO on Fast Supply Intervention Vessel - 4 Months Contract", "Ryan Ship Management")], _d
finally:
    bot.http_get = real_get
print("deckilo ✅")

# --- jobs.tospeople.com: название — первый <span>, должность ищется и в описании карточки ---
_tos = ('<a href="/en/job-posting/10736/we-are-looking-for-crew-for-ahts-dp-2-psv-dp-2"><div><span>WE ARE LOOKING FOR CREW'
        ' FOR AHTS DP2</span><ul><li><span>Europe</span></li></ul><span>Master, Chief Officer, 2nd Officer DPO</span></div></a>'
        '<a href="/en/job-posting/10724/crewing-coordinator-zeeland"><div><span>Crewing Coordinator Zeeland</span>'
        '<span>Ben jij een organisatorisch sterke professional?</span></div></a>')
bot.http_get = lambda url, **kw: _R(_tos)
try:
    _t = bot.get_site("jobs.tospeople.com")
    assert [(j["id"], j["title"]) for j in _t] == [("jobs.tospeople.com-10736", "WE ARE LOOKING FOR CREW FOR AHTS DP2")], _t
finally:
    bot.http_get = real_get
print("TOS ✅")

# --- crewing.rynda.io: название из адреса (судно и дата посадки), хвост «Ext» срезается ---
_ry = ('<a href="/en/jobs/second-officer-crude-oil-tanker-23-december-2026-826">Second Officer ASAP $4,800 Monthly</a>'
       '<a href="/en/jobs/2nd-officer-ext-53183">2nd Officer</a><a href="/en/jobs/bosun-bulk-carrier-2-january-2027-836">Bosun</a>')
bot.http_get = lambda url, **kw: _R(_ry)
try:
    _y = bot.get_site("crewing.rynda.io")
    assert [(j["id"], j["title"]) for j in _y] == [("crewing.rynda.io-826", "Second Officer Crude Oil Tanker 23 December 2026"),
                                                  ("crewing.rynda.io-53183", "2Nd Officer")], _y
finally:
    bot.http_get = real_get
print("Rynda ✅")

# --- все написания Junior DPO ловятся и считаются JDPO ---
for _t in ["Junior DPO for PSV", "Jr DPO - CSOV", "Jnr DPO wanted", "Junior DP Operator on SOV", "Junior DP Officer",
           "Junior-DPO", "J/DPO on OSV", "DPO (Junior) DP2", "Младший DPO на PSV"]:
    assert bot.wanted(_t) and bot.is_junior_dp(_t), _t
print("Junior DPO ✅")

# --- 3-й помощник с DPO = младший DPO (🎯), а простые 2nd Officer DPO / 3rd Officer — нет ---
for _t in ["3rd Officer/DPO (2. Styrmann/DPO) — Olympic", "3rd Mate/DPO on MPSV DP3", "Third Officer JDPO for SOV",
           "3/O DPO on PSV", "3rd Officer & DPO"]:
    assert bot.is_junior_dp(_t), _t
for _t in ["2nd Officer / DPO", "3rd Officer for Bunkering Tankers", "Chief Officer DP2", "SDPO"]:
    assert not bot.is_junior_dp(_t), _t
assert bot.title_key("1st Officer SDPO to join AHTS — 400 USD/day net") == bot.title_key("1st Officer SDPO to join AHTS - 400 USD/day NET")
assert bot.title_key("Chief Officer") == ""
print("3rd Officer/DPO и одинаковые вакансии ✅")

# --- полный текст вакансии: без меню и заглушек; условия из текста ---
_html = ('<html><nav>Home Jobs Login Register Companies About</nav><header>Menu</header>'
         '<div class="job-description"><p>2nd Officer DP2 PSV. EU Passport required. Min. 24 months in rank. '
         'DP Induction certificate is a must. Salary 7000 USD, joining 15 Jan, contract 5/5 weeks, vessel PSV.</p></div>'
         '<footer>Cookies Privacy</footer></html>')
_txt = bot.page_text(_html)
assert "EU Passport" in _txt and "Login" not in _txt and "Cookies" not in _txt, _txt
assert bot.page_text("<html><title>Just a moment...</title>Enable JavaScript and cookies to continue</html>") == ""
_req = {r["kind"]: r["need"] for r in match.requirements(_txt)}
assert _req.get("nation") and _req.get("dp") == "induction" and _req.get("exp") == 2, _req
assert match.requirements("DP induction will be provided by the company") == []
assert {r["kind"] for r in match.requirements("Must hold a valid UK passport. 12 months sea time as 3/O")} == {"nation", "exp"}
print("Полный текст вакансии и условия ✅")

# --- группы и закрытые каналы под аккаунтом владельца (tguser): без ключей — выключено, посты → вакансии ---
import tguser  # noqa: E402
os.environ.pop("TG_API_ID", None)
assert not tguser.available()
_orig = tguser.messages
tguser.messages = lambda name, since, stop_at=0: [
    (77, "Required 2nd Officer / DPO for PSV, DP2, salary 7000 USD", datetime.now(timezone.utc), "Offshore_Vacancies"),
    (76, "Cook for bulk carrier", datetime.now(timezone.utc), "")]
_jobs = bot.get_user_channel("crewtrud")
tguser.messages = _orig
assert [j["id"] for j in _jobs] == ["tg-crewtrud/77"] and _jobs[0]["url"] == "https://t.me/crewtrud/77", _jobs
assert ("crewtrud" in bot.FORWARDS) and not set(tguser.USER_CHANNELS) & set(bot.CHANNELS)
print("Telegram под аккаунтом ✅")

# --- поиск Telegram со второго аккаунта: кандидаты, проверка группы без веб-страницы, подключение ---
import discover  # noqa: E402
_s = {"mentions": {}, "skip": {}, "notchan": {}, "removed": {}, "suggested": {}, "checked": {}}
tguser.available = lambda: True
tguser.search = lambda q, limit=20: [("OffshoreCrewJobs", "группа", 5000), ("crewtrud", "группа", 900)]
discover.tg_search(_s, {"crewtrud"}, "2026-12-09")
assert "offshorecrewjobs" in _s["mentions"] and "crewtrud" not in _s["mentions"] and _s["mentions"]["offshorecrewjobs"]["n"] == 2
_s["search_cnt"] = {"2026-12-09": discover.SEARCH_PER_DAY}
discover.tg_search(_s, set(), "2026-12-10")   # новый день — счётчик сбрасывается
assert _s["search_cnt"] == {"2026-12-10": 1}
tguser.messages = lambda name, since, stop_at=0, limit=150, join_first=True: [
    (i, "2nd Officer DPO for PSV, DP2 offshore", datetime.now(timezone.utc), "") for i in range(5)]
_r = discover.check_user(bot, "OffshoreCrewJobs")
assert _r["jobs"] == 5 and _r["via"] == "user" and _r["off"] == 5, _r
tguser.messages, tguser.available = _orig, lambda: False
print("Поиск Telegram ✅")
_s = {"mentions": {}, "skip": {}, "notchan": {}, "removed": {}, "suggested": {}, "checked": {"grp": {"jobs": 12, "jdpo": 2, "off": 0, "via": "user"}}}
discover.add_channel("Grp", _s)
assert _s["user_chans"] == ["Grp"]
print("Подключение группы без веб-страницы ✅")

# --- дубли: одна вакансия в нескольких группах — один раз, с пометкой «также в» ---
_a = ("Urgent! Chief Officer for PSV DP2 vessel, North Sea. Salary 9500 USD per month, contract 4/4 weeks, "
      "joining 20 December. Requirements: DP Unlimited, 3 years in rank on offshore vessels, valid STCW. "
      "Send CV to crew@example.com")
_b = _a.replace("Urgent! ", "#vacancy ").replace("crew@example.com", "jobs@example.com @SomeCrewing")
_day = [{"url": "https://t.me/a/1", "source": "Telegram: @a", "title": _a, "full": _a}]
_twin = bot.near_dup(bot.word_set(_b), _day, "Telegram: @b")
assert bot.near_dup(bot.word_set(_b), _day, "Telegram: @a") is None, "в одном канале — не дубль"
assert bot.near_dup(bot.word_set(_b.replace("9500", "8000")), _day, "Telegram: @b") is None, "другая зарплата — не дубль"
assert _twin is _day[0], "похожий пост не узнан"
assert bot.near_dup(bot.word_set("Cook for bulk carrier, salary 2000 USD, contract 6 months, joining asap in Rotterdam port"), _day) is None
bot.add_also(_twin, "Telegram: @b"); bot.add_also(_twin, "Telegram: @b"); bot.add_also(_twin, "Telegram: @a")
assert _twin["also"] == ["Telegram: @b"]
print("Дубли «также в» ✅")

# --- молчащие каналы: 14 дней без подходящих вакансий — отключить ---
_s = {"since": {"quiet": "2026-11-20", "good": "2026-11-20", "fresh": "2026-12-05"}, "removed": {},
      "yield": {"quiet": {"2026-11-21": 2}, "good": {"2026-12-08": 1}, "fresh": {}}}
assert discover.silent(_s, "2026-12-09") == ["quiet"], discover.silent(_s, "2026-12-09")
print("Молчащие каналы ✅")

# --- текст с картинок: пост-картинка без подписи становится вакансией ---
from bs4 import BeautifulSoup as _BS  # noqa: E402
import ocr  # noqa: E402
_msg = _BS('<div class="tgme_widget_message" data-post="x/5"><a class="tgme_widget_message_photo_wrap" '
           'style="width:800px;background-image:url(\'https://cdn4.telesco.pe/file/abc.jpg\')"></a></div>',
           "html.parser").div
assert bot.post_photos(_msg) == ["https://cdn4.telesco.pe/file/abc.jpg"], bot.post_photos(_msg)
_orig = ocr.text_for
ocr.text_for = lambda key, fetch, kind="image": "VACANCY\nChief Officer PSV DP2\nSalary 9000 USD"
_t = bot.with_ocr("", [("tg:x/5#0", lambda: b"", "image")])
ocr.text_for = _orig
assert _t.startswith(bot.OCR_MARK) and bot.wanted(_t), _t
assert ocr.clean("|| ~\nChief  Officer\n—\n") == "Chief Officer"
_c = ocr._cache
ocr._cache = {"k": ["2026-12-09", "готово"]}
assert ocr.text_for("k", lambda: 1 / 0) == "готово"   # из кэша, без скачивания
ocr._cache = _c
print("Текст с картинок ✅")

# --- AHT / AHTS — оффшор во всех написаниях ---
for _t in ["Chief Officer AHT", "2/O for AHTS/PSV DP2", "A.H.T.S vessel", "Anchor-Handling Tug", "Master A/H tug",
           "2nd Officer on AHT, Nigeria"]:
    assert bot.is_aht(_t) and bot.is_offshore(_t), _t
for _t in ["yacht", "what", "Ahtisaari", "chief officer bulk"]:
    assert not bot.is_aht(_t), _t
print("AHT / AHTS ✅")

# --- весь спектр оффшорных судов ---
for _t, _want in [("2nd Officer DPO for CSOV", "SOV / CSOV"), ("Chief Officer, Diving Support Vessel", "DSV"),
                  ("Master ERRV North Sea", "ERRV"), ("CO on WTIV", "WTIV"), ("2/O drillship DP3", "Drillship / semi-sub"),
                  ("Chief Mate FPSO", "FPSO / FSO"), ("DPO Shuttle Tanker", "Shuttle tanker"), ("2/O pipelay vessel", "Pipelay"),
                  ("Chief Officer cable laying vessel", "Cable layer"), ("CO liftboat GoM", "Jack-up / liftboat"),
                  ("2nd Officer IMR vessel", "ROVSV / IMR"), ("Chief Officer Flotel", "Flotel"), ("2/O CTV", "CTV")]:
    assert _want in bot.offshore_types(_t) and bot.is_offshore(_t), (_t, bot.offshore_types(_t))
assert bot.offshore_types("Chief Officer bulk carrier 82000 DWT") == []
assert bot.summarize("Chief Officer AHTS 12000 bhp tug")["vessel"] == "AHTS"
print("Оффшорные суда ✅")

# --- порядок в списке (11.12.2026): компания без мусора, повторы, «Second Mate», номер поста ≠ зарплата ---
assert bot.nice_company({"company": "https://oceancrew.org/vacancies/off…"}, {}) == "oceancrew.org"
assert bot.nice_company({}, {"company": "Company: E-CREWING (via Maritime-Zo…"}) == "E-CREWING"
assert bot.nice_company({}, {"company": "NEED FULL CREW FOR CRUDE OIL TANKER…"}) == ""
assert bot.summarize("Second Mate H/F").get("rank") == "2nd Officer"
# много должностей: DPO не теряется за 3-й (Columbia Aurus 17.12.2026 — не было под «JDPO / DPO» в приложении)
assert bot.summarize("Ranks required: i) MASTER DPO ii) CO DPO iii) 2/O iv) 3/O v) 2O- DPO unlimited")["rank"] \
    == "Chief Officer / 2nd Officer / 3rd Officer / DPO"
assert "salary" not in features.tidy_info({"salary": "@crewjoinbot 3976"})
_now = datetime.now(bot.LOCAL_TZ)
_t = lambda m: (_now.replace(hour=10, minute=0, second=0) + __import__("datetime").timedelta(minutes=m)).isoformat()
_jobs = [{"title": "CO AHTS", "url": "a", "source": "Telegram: @x", "time": _t(0), "new": True,
          "info": {"rank": "Chief Officer", "vessel": "AHTS", "salary": "$9000"}},
         {"title": "CO AHTS", "url": "b", "source": "Telegram: @y", "time": _t(5), "new": False,
          "info": {"rank": "Chief Officer", "vessel": "AHTS"}},
         {"title": "CO AHTS", "url": "c", "source": "Telegram: @z", "time": _t(90), "new": False,
          "info": {"rank": "Chief Officer", "vessel": "AHTS"}},
         {"title": "CO", "url": "d", "source": "gloap.net", "time": _t(0), "new": False,
          "info": {"rank": "Chief Officer", "vessel": "Container"}},
         {"title": "CO", "url": "e", "source": "gloap.net", "time": _t(0), "new": False,
          "info": {"rank": "Chief Officer", "vessel": "Container"}}]
_m = bot.merge_dups(_jobs)
assert len(_m) == 3, [j["url"] for j in _m]
assert [x["url"] for x in next(j for j in _m if j["url"] == "a")["_more"]] == ["b"]
assert "ещё такие же" in bot.card_line(dict(next(j for j in _m if j["url"] in "de"), ev={}))
print("Порядок в списке ✅")
assert bot.my_rank({"title": "Chief Officer AHTS", "info": {"rank": "Chief Officer"}})
assert not bot.my_rank({"title": "Third Mate", "info": {"rank": "3rd Officer"}})
assert bot.my_rank({"title": "Third Mate UK", "info": {"rank": "3rd Officer"}, "uk": "UK"})
print("Только мои должности ✅")
assert bot.wanted("Third Officer - PSV DP2")
assert bot.wanted("3rd Officer AHTS")
assert not bot.wanted("Third Officer bulk carrier")
assert bot.my_rank({"title": "Third Mate", "info": {"rank": "3rd Officer"}, "offshore": True})
print("3rd Officer в оффшоре ✅")
assert bot.my_rank({"title": "AB - Jack Up", "info": {"rank": "AB"}, "uk": "UK Work Permit"})
assert not bot.my_rank({"title": "AB - Jack Up", "info": {"rank": "AB"}, "offshore": True})
assert not bot.my_rank({"title": "Mud Engineer", "info": {"rank": "AB"}, "uk": "UK"})
print("AB только с UK ✅")
assert bot.is_non_dp("Second Officer Non DP AHTSS") and bot.is_non_dp("Chief Officer (Non-DP)") and bot.is_non_dp("DP not required")
assert not bot.is_non_dp("2nd Officer DPO AHTS DP2")
assert not bot.is_dp_officer("Second Officer Non DP AHTSS") and bot.is_dp_officer("Second Officer DP2 PSV")
_d = {"jobs": [{"title": "Mate - non DP tug supply", "info": {"rank": ""}}]}
bot.classify(_d)
assert _d["jobs"][0]["non_dp"] and _d["jobs"][0]["offshore"] and bot.my_rank(_d["jobs"][0])
assert "non-DP" in bot.card_line(dict(_d["jobs"][0], url="u", source="s", time="2026-12-12T10:00:00+04:00", new=True, ev={}))
print("Non-DP ✅")
assert bot.wanted("Mate non-DP tug supply") and bot.wanted("OOW non-DP PSV") and not bot.wanted("Chief Engineer non DP AHTS")
print("Non-DP в сборе ✅")
from datetime import date as _date
_t = _date(2026, 12, 12)
assert bot.stale({"first_seen": "2026-12-01"}, _t) and not bot.stale({"first_seen": "2026-12-10"}, _t) and bot.stale({"first_seen": "2026-12-09"}, _t)
assert bot.stale({"full": "Chief Officer. Joining: 25.11.2026 Salary 9000"}, _t)
assert not bot.stale({"full": "Planned joining dates: from 9 November 2026 to 6 February 2027"}, _t)
assert bot.stale({"full": "Chief Officer — 3 weeks ago"}, _t) and not bot.stale({"full": "Chief Officer — 2 days ago"}, _t)
assert bot.stale({"full": "Опубликовано 30 авг 2026"}, _t) and not bot.stale({"full": "Проверенная компания 30.08.2026 Riga Опубликовано 12 дек 2026"}, _t)
print("Не старше 2 дней ✅")
assert not bot.uk_permit("3rd Officer, no UK visa sponsorship") and not bot.uk_permit("AB without UK work permit")
assert bot.uk_permit("2nd Officer DPO — UK work permit provided")
print("UK только с permit ✅")
bot.HISTORY.clear()
_w = set("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())
assert bot.seen_before({"title": "Chief Officer AHTS", "url": "a"}, "fp1", "", _w, "2026-12-10") == "2026-12-10"
assert bot.seen_before({"title": "Chief Officer AHTS #repost", "url": "b"}, "fp2", "", _w, "2026-12-12") == "2026-12-10"
_a = "Chief Officer\nVessel: AHTS\nSalary: 220 USD/day\nContract: 2 months\nJoining: 20 Dec\nContact @agentA"
_b = "URGENT!!! Chief Officer for AHTS\nRate 220 USD/day, contract 2 months, joining 20 Dec. CV: @agentB"
assert bot.seen_before({"title": _a, "url": "https://t.me/x/1"}, "fp3", "", set(), "2026-12-15") == "2026-12-15"
_s = bot.summarize(_b)
if _s.get("contract") and _s.get("vessel"):   # перепост другим каналом через день — не новая (17.12.2026)
    assert bot.seen_before({"title": _b, "url": "https://t.me/y/2"}, "fp4", "", set(), "2026-12-16") == "2026-12-15", (bot.summarize(_a), _s)
print("Повтор на другой день — не новая ✅")
_t = "✅ URGENT - 2O - AHT - 150-162 USD/d\nPosition: 2O\nVessel: AHT\nJoining: beg of Jan\n#SECOND_OFFICER #AHT #OFFSHORE_FLEET"
assert bot.wanted(_t) and bot.is_offshore(_t) and bot.summarize(_t)["rank"] == "2nd Officer", _t
assert not bot.wanted("H2O tank cleaning") and bot.wanted("Cook, 2O, AB")
print("2O = 2nd Officer (ALPHA CREW) ✅")
assert bot.is_quiet_non_dp("2nd Officer AHT", "URGENT - 2O - AHT - 150-162 USD/d #AHT #OFFSHORE_FLEET")

# Другие написания должностей (17.12.2026): сокращения, опечатки, по-русски и по-украински
for _t, _r in [("CH OFF -7500$", "Chief Officer"), ("Ch. Officer", "Chief Officer"), ("Cheif Officer", "Chief Officer"),
               ("COFF WAGE 6850 USD", "Chief Officer"), ("Старшего помощника капитана", "Chief Officer"),
               ("Старший помічник", "Chief Officer"), ("2 OFF - 3800 USD", "2nd Officer"), ("2-nd Officer", "2nd Officer"),
               ("2/О 2800$", "2nd Officer"), ("Второй помощник капитана", "2nd Officer"), ("2-й пом.", "2nd Officer"),
               ("Другий помічник", "2nd Officer"), ("Sec. Officer", "2nd Officer"), ("Jnr. DPO", "JDPO"), ("J-DPO", "JDPO"),
               ("Senior DPO", "SDPO"), ("Dynamic Positioning Officer", "DPO"), ("DP Officer", "DPO")]:
    assert bot.wanted(_t) and bot.summarize(_t)["rank"] == _r, (_t, bot.summarize(_t))
assert bot.wanted("Третий помощник на PSV DP2") and bot.wanted("Вахтенный помощник на AHTS")
for _t in ["Третий помощник на балкер", "International crew (Russian Master / Ch. Eng / Ch. Off). El. Engineer wanted",
           "Mechanic offshore rig, report to the Officer of Watch", "Deckhand on motor yacht, OOW ticket, offshore",
           "Курсы ДПО для трактористов", "Joining on the second of December, cook wanted", "20% off all courses",
           "Master, Ch Off, 3rd off on the bridge"]:
    assert not bot.wanted(_t), _t
print("Другие написания должностей ✅")
assert not bot.is_quiet_non_dp("2nd Officer / DPO AHTS", "") and not bot.is_quiet_non_dp("CO AHTS DP2", "")
assert not bot.is_quiet_non_dp("Chief Officer PSV", "") and bot.is_quiet_non_dp("2nd Officer tug", "")
print("AHT / буксир без DP — non-DP ✅")

# AB с UK permit — разные написания (владелец 15.12.2026: «тщательнее»)
for _t in ["AB required, UK WP", "AB UKWP holders", "Able Seaman - UK W/P", "AB - right to live and work in the UK",
           "Able Seaman. Must be eligible to work in the UK", "AB Seaman, UK vessel, visa sponsorship available",
           "Able Seafarer, CoS provided, UK", "Требуется матрос с UK визой", "AB - UK seafarer visa provided"]:
    assert bot.uk_permit(_t) and bot.wanted(_t), _t
for _t in ["AB, UK work permit not required", "AB, no UK visa sponsorship", "AB for Norway, visa sponsorship available",
           "Матрос, английский язык, визовая поддержка", "AB, cos we need crew fast, UK"]:
    assert not bot.uk_permit(_t), _t
print("AB с UK permit — написания ✅")

# Поиск в интернете (Tavily) — только страницы одной вакансии, лимит запросов
assert bot.web_take("Chief Officer DP2 - PSV - North Sea", "Offshore vessel, rotation 4/4", "https://example.com/job/123")
assert bot.web_take("AB - UK work permit", "Able seaman for offshore vessel", "https://agency.co.uk/vacancy/ab-uk")
assert not bot.web_take("1,234 Chief Officer jobs in United Kingdom", "vessel", "https://example.com/jobs/chief-officer")
assert not bot.web_take("Chief Officer Jobs - Apply Now", "vessel", "https://example.com/c")
assert not bot.web_take("Chief Officer DP2", "vessel", "https://example.com/")
assert not bot.web_take("Chief Officer - Bank compliance", "finance team", "https://bank.com/job/1")
_res = {"results": [
    {"title": "2nd Officer DPO - CSOV", "url": "https://x.com.au/job/7", "content": "Offshore wind vessel", "published_date": ""},
    {"title": "Chief Officer DP2 AHTS", "url": "https://old.example/job/1", "content": "offshore vessel", "published_date": "2020-01-01"},
    {"title": "Chief Officer jobs (120)", "url": "https://list.example/jobs", "content": "vessel"}]}
class _TR:
    status_code = 200
    def json(self): return _res
_calls = []
real_post = bot.SESSION.post
bot.SESSION.post = lambda url, **kw: (_calls.append(kw["json"]["query"]), _TR())[1]
bot.WEB_CACHE = Path(tempfile.mkdtemp()) / "web.json"
os.environ["TAVILY_API_KEY"] = "test"
_wj = bot.get_websearch()
assert [j["title"] for j in _wj] == ["2nd Officer DPO - CSOV"] and _wj[0]["id"].startswith("web-"), _wj
assert len(_calls) == bot.WEB_BATCH
bot.get_websearch()                 # через минуту — из кэша, без новых запросов
assert len(_calls) == bot.WEB_BATCH
bot.SESSION.post = real_post
del os.environ["TAVILY_API_KEY"]
print("Поиск в интернете (Tavily) ✅")
assert not bot.web_take("HSE OFFICER at NMDC – The United Arab Emirates", "offshore construction vessel", "https://ae.jooble.org/jdp/1")
assert bot.web_take("Chief Officer for Non DP Crew Boat – Saudi Arabia - Jooble", "", "https://uk.jooble.org/jdp/7")

# Оффшорный Chief Officer не нужен, торговый — нужен (владелец 16.12.2026)
_oc = lambda t, off=True, v="": {"title": t, "offshore": off, "info": {"rank": bot.summarize(t).get("rank", ""), "vessel": v}}
assert bot.offshore_chief(_oc("Chief Officer DP2 - PSV - North Sea")) and not bot.my_rank(_oc("Chief Officer DP2 - PSV - North Sea"))
assert bot.offshore_chief(_oc("URGENT - CO - AHTS - 200 USD/d"))
assert not bot.offshore_chief(_oc("Chief Officer - Bulk Carrier", off=False)) and bot.my_rank(_oc("Chief Officer - Bulk Carrier", off=False))
assert not bot.offshore_chief(_oc("Chief Officer / 2nd Officer DPO - PSV"))
assert bot.offshore_chief(_oc("Chief Officer / AB - AHTS, PSV")) and not bot.my_rank(_oc("Chief Officer / AB - AHTS, PSV"))   # 17.12.2026
assert not bot.offshore_chief({**_oc("Chief Officer / AB - AHTS"), "uk": "UK work permit"})
assert not bot.offshore_chief(_oc("Chief Officer DP vessel", v="Oil/Chemical Tanker"))
assert not bot.offshore_chief(_oc("2nd Officer DPO - AHTS")) and bot.my_rank({**_oc("2nd Officer DPO - AHTS"), "dp_officer": True})
print("Оффшорный старпом — не нужен, торговый — нужен ✅")

# Закрытые группы по приглашениям и автоподключение групп второго аккаунта (17.12.2026)
import discover as _d
_s = {"upto": {}}
_d.scan_invites(_s, {"a": [(5, "join https://t.me/+AbCdEfGhIjKl12 now")]}, {"a": [(5, "https://t.me/+AbCdEfGhIjKl12")],
                "b": [(1, "https://t.me/joinchat/AbCdEfGhIjKl12")]}, "2026-12-17")
assert _s["invites"]["AbCdEfGhIjKl12"]["n"] == 2 and len(_s["invites"]["AbCdEfGhIjKl12"]["ch"]) == 2
assert _d.INVITE_TITLE_RE.search("Offshore Vacancies 🇺🇦") and not _d.INVITE_TITLE_RE.search("Крипта и трейдинг")
assert _d._strong({"jobs": 4, "jdpo": 0, "off": 0, "via": "user"}) and not _d._strong({"jobs": 4, "jdpo": 0, "off": 0})
import tguser as _tu
assert _tu.is_private("id1234567") and not _tu.is_private("crewtrud") and "UkrCrewingGroup" not in _tu.USER_CHANNELS
assert _d._strong({"jobs": 3, "jdpo": 1, "off": 3, "via": "user"}) and not _d._strong({"jobs": 2, "jdpo": 0, "off": 0, "via": "user"})
assert _tu.DEAD_RE.search("ValueError No user has \"ukrcrewinggroup\" as username")
assert not _tu.DEAD_RE.search("ConnectionError Connection to Telegram failed 5 time(s)")
# очередь второго аккаунта и «вступи сейчас» — на подменном tguser (без сети)
_tmp = Path(tempfile.mkdtemp()) / "sess.json"
_tu._load = lambda p, _f=_tmp: json.loads(_f.read_text()) if _f.exists() else None
_tu._save = lambda p, d, _f=_tmp: _f.write_text(json.dumps(d))
_tu._save(_tu.SESSION_FILE, {"joined": ["vak261"], "join_day": {"2000-01-01": 3}})
class _Ent:
    def __init__(self, left): self.left = left
class _Cl:
    def get_entity(self, n):
        if n == "gonegroup": raise ValueError(f'No user has "{n}" as username')
        return _Ent(n != "oldmember")
    def __call__(self, req): return None
_tu.client = lambda: _Cl()
_sq = {"checked": {"ocean_armada": {"jobs": 3, "jdpo": 1, "off": 3, "via": "user"},
                   "vesselwork1": {"jobs": 6, "jdpo": 0, "off": 0, "via": "user"},
                   "weak": {"jobs": 1, "jdpo": 0, "off": 0, "via": "user"}},
       "mentions": {}, "skip": {}, "removed": {}, "user_chans": []}
_q = _d.queue(_sq, ["vak261", "gonegroup", "oldmember"])
assert _q == ["gonegroup", "oldmember", "ocean_armada", "vesselwork1"], _q
_d._pause = lambda: None
try:
    import telethon  # noqa: F401
except ImportError:          # без telethon — подменный модуль с нужными именами
    import types
    for _m in ("telethon", "telethon.tl", "telethon.tl.functions", "telethon.tl.functions.channels",
               "telethon.tl.functions.messages"):
        sys.modules[_m] = types.ModuleType(_m)
    sys.modules["telethon.tl.functions.channels"].JoinChannelRequest = lambda e: e
_sent = []
class _B:
    LOCAL_TZ = bot.LOCAL_TZ
    def send(self, t, html_mode=False): _sent.append(t); return 1
_d.join_now(_B(), _sq, "2026-12-17", {}, user_list=["vak261", "gonegroup", "oldmember"])
assert "gonegroup" in _tu.dead() and {"oldmember", "ocean_armada", "vesselwork1"} <= _tu.joined()
assert "@ocean_armada" in _sent[0] and "@vesselwork1" in _sent[0] and "@oldmember" not in _sent[0], _sent
assert "группы больше нет" in _sent[0] and _sq["user_chans"] == ["ocean_armada", "vesselwork1"]
assert _tu.join("another", gap_h=0) == "joined" and _tu.join("more", gap_h=0) == "blocked"   # лимит 3 в сутки
_sq["checked"]["skcrewing1"] = {"jobs": 2, "jdpo": 0, "off": 0, "via": "user"}
_sq["checked"]["weak"]["jobs"] = 2
_sent.clear()
_d.join_now(_B(), _sq, "2026-12-17", {}, user_list=[], extra=2)   # «и ещё в 2 вступи» — разово сверх 3
assert {"skcrewing1", "weak"} <= _tu.joined() and _tu.join("evenmore", gap_h=0) == "blocked", _sent
_jr = json.loads(Path("join_report.json").read_text())
assert _jr["extra"] == 2 and any(r[1] == "joined" for r in _jr["results"])
Path("join_report.json").unlink()
print("Закрытые группы по приглашениям, очередь и «вступи сейчас» ✅")
# 19.12.2026: «посмотреть без вступления» (ChatInvitePeek) — не вступление; вступаем, только если 4+ вакансий
import types
_tm = sys.modules.get("telethon.tl.functions.messages")
if _tm is not None and not hasattr(_tm, "CheckChatInviteRequest"):
    _tm.CheckChatInviteRequest = lambda h: h
class ChatInvitePeek:
    def __init__(self, cid): self.chat = types.SimpleNamespace(id=cid, title="SM JobCenter | UA", participants_count=900)
_peek_jobs = {"id77": ["2nd Officer DPO PSV DP2"] * 5, "id88": ["2nd Officer bulk"]}
_tu.check_invite = (lambda h, _o=_tu.check_invite: _o(h))
_tu.client = lambda: (lambda req: ChatInvitePeek(77 if "Strong" in str(req) else 88))
_info = _tu.check_invite("Strong1234")
assert _info["peek"] and not _info["already"] and _info["id"] == 77
_tu.messages = lambda name, *a, **k: [(1, x, None, "") for x in _peek_jobs.get(name, [])]
_jl = []
_tu.join_invite = lambda h, g=None: (_jl.append(h), f"id{77 if 'Strong' in h else 88}")[1]
_tu.can_join = lambda g=None: True
_tu.leave = lambda n: _jl.append("leave " + n)
_tu.joined = lambda: {"id77"}
_tu.remember_invite = lambda n, h, member=False: None
_si = {"invites": {"Strong1234": {"n": 3, "ch": ["a", "b"], "last": "2026-12-19"},
                   "Weak5678": {"n": 3, "ch": ["a", "b"], "last": "2026-12-19"}},
       "inv_done": {"Strong1234": "2026-12-17 12 вак."}, "user_chans": ["id99", "vak261"]}
class _BB(_B):
    def __getattr__(self, n): return getattr(bot, n)
_n = _d.try_invites(_BB(), _si, "2026-12-19", True, limit=5, gap_h=0)
assert _n == 1 and _jl == ["Strong1234"], _jl            # слабую посмотрел и не вступал, сильную — вступил
assert "id77" in _si["user_chans"] and "id99" not in _si["user_chans"], _si["user_chans"]
assert "не вступал" in _si["inv_done"]["Weak5678"]
print("Приглашения: «посмотреть» ≠ «вступил» ✅")

# Турция (17.12.2026): турецкие/азербайджанские написания должностей, машинные — нет; экран «🇹🇷 Турция»
for _t, _r in [("TANKER | İKİNCİ KPT | 10000 usd", "chief officer"), ("2. Kaptan Aranıyor - LPG Carrier", "chief officer"),
               ("Birinci Zabit", "chief officer"), ("ÜÇÜNÇÜ KPT | 4000 usd", "2nd officer"), ("3. Kaptan (2nd Officer)", "2nd officer"),
               ("ACİL! İKİNCİ ZABİT, AHTS", "2nd officer"), ("2 ci Kapitana ehtiyyacım var", "chief officer"),
               ("3. ZABİT açık deniz", "3rd officer"), ("DP Operatörü aranıyor", "dpo")]:
    assert _r in bot.canon(_t).split("\n")[-1] and bot.wanted(_t), _t
for _t in ["Makine 2. Zabit", "MAKİNE VARDİYA ZABİTİ", "Baş Mühendis", "2 kaptan lazım"]:
    assert not bot.wanted(_t), _t
assert bot.is_offshore("3. Zabit, açık deniz destek gemisi") and not bot.is_offshore("İkinci Kaptan tanker")
assert bot.is_turkish({"title": "CO", "source": "Telegram: @denizcilim"}) and bot.is_turkish({"title": "2/O PSV, Sakarya field"})
assert not bot.is_turkish({"title": "2/O PSV, joining in Turkey, Nationalities: TURKISH, Port of join: Istanbul"})
assert match.NATION_RE.search("Bulk Carrier (Türk CoC)") and match.NATION_RE.search("T.C. vatandaşı olmak")
assert bot.is_offshore("İKİNCİ KPT, römorkör") and bot.is_offshore("3. Zabit, destek gemisi")
assert bot.is_turkish({"title": "Crew Positions for Tug Boat (Turkey)", "offshore": True})
assert not bot.is_turkish({"title": "2/O bulk, Turkey"}) and not bot.is_turkish({"title": "2/O PSV, joining in Turkey", "offshore": True})
print("Турецкие должности и экран «Турция» ✅")

# Западная Африка и Каспий (17.12.2026): регион по месту работы; гражданство и российский Каспий — не регион
assert bot.job_region({"title": "2nd Officer DPO, PSV DP2, Nigeria, 28/28"}) == "waf"
assert bot.job_region({"title": "FULL CREW | PSV, joining Abidjan"}) == "waf"
assert bot.job_region({"title": "Junior DPO, MPSV, offshore Angola (Luanda)"}) == "waf"
assert bot.job_region({"title": "Oow navigational watch non dp pipe laying barge azerbaijan"}) == "casp"
assert bot.job_region({"title": "2/O AHTS, Aktau, Kazakhstan"}) == "casp"
assert bot.job_region({"title": "Старпом на буксир, Каспийское море, посадка в п. Астрахань"}) == ""
assert bot.job_region({"title": "2/O bulk carrier. Граждане Украины, Грузии, Азербайджана."}) == ""
assert bot.job_region({"title": "2nd Officer, Chemical Tanker. Nationality: Ukrainian, Georgian, Azerbaijani"}) == ""
assert bot.job_region({"title": "CHF OFFICER for PSV — Caspian Marine Agency LLC"}) == ""
assert bot.job_region({"title": "2/O PSV North Sea, Nigerian nationals only"}) == ""
assert not bot.my_rank({"title": "2nd Officer, bulk carrier, Lagos", "offshore": False})
assert bot.my_rank({"title": "2nd Officer DPO, PSV, Lagos", "offshore": True})
print("Западная Африка и Каспий ✅")
assert bot.stale({"title": "DPO", "url": "https://oceancrew.org/vacancies/drilling/dpo/dpo-for-drillship_04-11-2026"})
assert not bot.stale({"title": "DPO", "url": "https://oceancrew.org/vacancies/drilling/dpo/dpo-for-drillship_" + datetime.now(bot.LOCAL_TZ).strftime("%d-%m-%Y")})
print("Дата в адресе oceancrew ✅")

# ukrcrewing: оффшорный раздел — строки таблицы, старые (размещены > 2 дней назад) не берём, 3rd Officer — да
_ukr = ('<table><tr><td><a href="/en/vacancy/374032?v_sort=0">Chief Officer</a></td><td>Anchor Handling Tug</td>'
        '<td>3 months</td><td>330-340</td><td>$</td><td>20.12.26</td><td>15.12.26</td></tr>'
        '<tr><td><a href="/en/vacancy/370001?v_sort=0">2nd Officer</a></td><td>OSV - Offshore Supply Vessel</td>'
        '<td>2 months</td><td>from 1</td><td>$</td><td>18.12.26</td><td>22.09.26</td></tr>'
        '<tr><td><a href="/en/vacancy/374122?v_sort=0">3rd Officer</a></td><td>PSV</td><td>2 months</td>'
        '<td>200</td><td>$</td><td>28.12.26</td><td>16.12.26</td></tr></table>')
_uj = bot.ukr_rows(_ukr, set(), offshore=True, today=bot.date(2026, 12, 17))
assert [j["id"] for j in _uj] == ["ukrcrewing-374032", "ukrcrewing-374122"], _uj
assert _uj[0]["offshore"] and "Anchor Handling Tug" in _uj[0]["title"] and _uj[0]["url"].endswith("/vacancy/374032")
assert bot.ukr_rows(_ukr, set(), today=bot.date(2026, 12, 17))[0]["id"] == "ukrcrewing-374032"   # главная: без даты-фильтра, без 3/O
print("ukrcrewing offshore ok")

# DP-часы (17.12.2026): 2/O / 3/O на DP-судне без требования DP-сертификата, JDPO, стажёр; AB — только если прямо сказано
def _dph(title, full=""):
    j = {"title": title, "full": full, "url": "x"}
    j["offshore"] = bot.is_offshore(title)
    t = title
    j["junior_dp"] = bot.is_junior_dp(t); j["dp_officer"] = not j["junior_dp"] and bot.is_dp_officer(t)
    j["non_dp"] = bot.is_non_dp(t + " " + full)
    return bot.dp_hours(j), j
assert _dph("2nd Officer for PSV DP2, North Sea")[0]
assert _dph("3rd Officer DP2 MPSV")[0]
assert _dph("Trainee DPO for CSOV")[0]
assert _dph("JDPO for OSV, Angola")[0]
assert not _dph("2nd Officer DPO for PSV DP2", "DP Unlimited certificate required")[0]
assert not _dph("2nd Officer Non DP AHTS")[0]
assert not _dph("Chief Officer DP2 PSV")[0]
assert not _dph("2nd Engineer DP2 PSV")[0]
assert not _dph("AB for DP2 PSV")[0]
assert not _dph("AB for DP2 PSV", "Possibility to gain DP sea time and open DP logbook")[0]   # AB — только UK (17.12.2026)
assert _dph("2nd Officer for MPSV", "Possibility to gain DP sea time and open DP logbook")[0]
assert _dph("2nd Officer bulk carrier")[0] is False
print("DP-часы ✅")

# --- 🙈 скрытые вакансии (старше 2 дней или убраны фильтрами) можно открыть в приложении (22.12.2026) ---
_now = datetime.now(bot.LOCAL_TZ)
_hj = lambda t, u, fs: {"title": t, "url": u, "source": "Telegram: @x", "time": _now.isoformat(), "new": False, "first_seen": fs}
_h = bot.render({"date": _now.strftime("%Y-%m-%d"), "jobs": [
    _hj("2nd Officer PSV DP2", "https://t.me/x/1", (_now - bot.timedelta(days=9)).strftime("%Y-%m-%d")),
    _hj("2nd Officer AHTS", "https://t.me/x/2", _now.strftime("%Y-%m-%d"))]})[0]
_dj = json.loads(bot.APP_DATA.read_text())
assert [j["url"] for j in _dj["jobs"]] == ["https://t.me/x/2"], _dj["jobs"]
assert [(j["url"], j["hide"]) for j in _dj["hidden_jobs"]] == [("https://t.me/x/1", "old")] and _dj["hidden"] == 1
assert "скрыто: 1 старше 2 дней" in _h and "PSV" not in _h, _h
print("Скрытые вакансии ✅")
