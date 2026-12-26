"""Проверяет новые вакансии Chief Officer на crewell.net и присылает их в Telegram."""

import hashlib
import sys
import time
import html
import json
import os
from datetime import date, datetime, timedelta, timezone
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import crewings
import discover
import interview
import sitefinder
import features
import match
import ocr
import tguser

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# Какие должности искать (без учёта регистра)
KEYWORDS = [
    "chief officer", "c/o", "chief mate", "jdpo",
    "1st officer", "first officer", "first mate", "1st mate",   # так Chief Officer часто называют в UK
    "ch.mate", "ch mate", "ch/mate", "ch.off", "ch/off", "c/off",   # сокращения Chief Officer
    "2nd mate", "second mate", "2/off",                           # 2-й помощник
    "second officer", "2nd officer", "2/o", "sdpo", "dpo",
    # младшие DP-должности и DP-стажировки — особенно важны
    "jdpo", "junior dpo", "jr dpo", "jr. dpo",
    "junior dp operator", "junior dp officer", "junior dynamic positioning", "jnr dpo", "jr.dpo", "junior-dpo", "j/dpo", "j.dpo", "dpo junior", "dpo (junior)", "младший dpo", "младший dp", "младший дпо",   # все написания Junior DPO
    "trainee dpo", "dpo trainee", "dp trainee",
    "trainee dp", "dp basic", "basic dp", "dp induction", "induction dp", "dp sea time", "dp seatime",
    "dp sea-time", "sea time dp", "dp familiarization", "dp limited", "dp operator",
    "2off", "2nd off", "2/off",
    # оффшорные сокращения
    "co/dpo", "co/sdpo", "2o/dpo", "ch/off", "choff",
    # русские названия
    "старпом", "старший помощник", "ст. помощник", "ст.помощник",
]
KEYWORDS_VERSION = 8

# Должности, которые нужны ТОЛЬКО в вакансиях с UK Work Permit: 3-й помощник и матрос AB.
# Без UK-разрешения они в список не попадают, иначе список зальют матросские вакансии.
# «AB» ищем только заглавными буквами, чтобы не путать с обычными словами.
UK_RANK_RE = re.compile(
    r"(?i:\b(?:third|3rd)[\s-]+(?:officer|mate)\b|\b3/o\b|\b3off\b|\b3rd[\s-]+off\b|\b3/off\b"
    r"|\bable[\s-]*bodied\b|\bable[\s-]+seaman\b|\bable[\s-]+seamen\b|\bAB[\s-]+seaman\b|\bA/B\b"
    r"|\bable[\s-]*(?:body|seafarers?)\b|\bA\.B\.(?!\w)|\bматрос\w*(?!\s*(?:2|II|второго))|\bmatros\b"
    r"|\boow\b|\bmates?\b|\bdeckhands?\b|\b3o\b|\b3[\s-]+off\b)"
    r"|\bABs?\b(?!\s*[&.])")

# 3-й помощник: берём, если вакансия оффшорная (просьба владельца 11.12.2026) или с UK permit
THIRD_RE = re.compile(r"\b(?:third|3rd)[\s-]*(?:officer|mate|off)\b|\b3/o\b|\b3/?off\b|\b3o\b|\boow\b", re.I)   # OOW — вахтенный помощник

# «CO for C-CSOV», «MST, CO, 3O»: Chief Officer сокращением CO (только заглавными, чтобы не путать с CO2 и «Co.»)
CO_RE = re.compile(r"(?<![\w/&.-])CO(?![\w/&.-])")
# «URGENT - 2O - AHT», «Position: 2O»: 2nd Officer сокращением 2O (ALPHA CREW, 14.12.2026 — такие посты терялись)
SO_RE = re.compile(r"(?<![\w/&.-])2O(?![\w&.-])", re.I)
# Другие написания должностей (17.12.2026, владелец: «ты точно все вариации читаешь?»): сокращения с точками и пробелами,
# опечатки, слитно/через дефис, по-русски и по-украински. canon() дописывает к тексту стандартное название
# («2-й пом.» → «2nd officer»), дальше его видят KEYWORDS, RANKS, THIRD_RE и признаки JDPO/DP.
_OFF = r"(?:of+i?c+e?r|off\b\.?|mate\b)"   # не «of»: «second of December»
RANK_ALIASES = [
    # Chief Officer: «Chief Off.», «Ch. Officer», «Ch Off», «Ch. Mate», «Cheif Officer», «Chief Oficer», «Chiefofficer», «C.O.»
    (re.compile(r"\bch(?:ie|ei|i|e)?f?[\s./-]*" + _OFF, re.I), "chief officer"),
    (re.compile(r"(?<![\w.])C\.O\.(?!\w)"), "chief officer"),
    (re.compile(r"\bc\.?off\b", re.I), "chief officer"),   # «COFF WAGE 6850 USD»
    # старпом: «ст. пом.», «ст.помощник», «старшего помощника», укр. «старший помічник»
    (re.compile(r"(?<!\w)ст\.?\s*пом(?:\.|ощ|ічн|\b)|старш\w*\s+пом(?:ощн|ічн)", re.I), "chief officer"),
    # 2nd Officer: «2-nd Officer», «2 nd officer», «2ndOfficer», «2nd Oficer», «2nd/O», «Sec. Officer», «Secnd officer», «Second Off.»
    (re.compile(r"\b2\s*-?\s*nd\s*[./-]?\s*(?:" + _OFF[3:-1] + r"|o\b)", re.I), "2nd officer"),
    (re.compile(r"\bsec(?:ond|nd)?\.?\s*" + _OFF, re.I), "2nd officer"),
    # «2 OFF - 3800 USD», «2/0 3/E», «2/О» (русская О)
    (re.compile(r"(?<![\w/.,$€£-])2\s*off\b|(?<![\w/.])2\s*/\s*[0оО](?![\w/.])", re.I), "2nd officer"),
    (re.compile(r"(?<![\w/.,$€£-])3\s*off\b|(?<![\w/.])3\s*/\s*[0оО](?![\w/.])", re.I), "3rd officer"),
    # 2-й помощник: «второй помощник», «2-й пом.», «2 пом», «II помощник», укр. «другий помічник», «2-й помічник»
    (re.compile(r"(?:(?<!\w)(?:2|ii|іі)|втор\w*|друг\w*)\s*-?\s*(?:й|ой|ий|ого|го)?\s*пом(?:\.|ощ|ічн|\b)", re.I), "2nd officer"),
    # 3rd Officer: «3-rd Officer», «3rdOfficer», «Third Off.», «третий помощник», «3-й пом.», укр. «третій помічник»
    (re.compile(r"\b3\s*-?\s*rd\s*[./-]?\s*(?:" + _OFF[3:-1] + r"|o\b)|\bthird\.?\s*" + _OFF, re.I), "3rd officer"),
    (re.compile(r"(?:(?<!\w)(?:3|iii|ііі)|трет\w*)\s*-?\s*(?:й|ий|ій|его|ього|го)?\s*пом(?:\.|ощ|ічн|\b)", re.I), "3rd officer"),
    # вахтенный помощник / Officer of the Watch — как 3rd Officer: берём на оффшоре
    # («Officer of the Watch» — только как должность в начале строки: в тексте вакансий механиков «report to the Officer of Watch»)
    (re.compile(r"^\W*(?:officer\s+(?:of|on)\s+(?:the\s+)?watch|watch[\s-]*keeping\s+officer)|вахтен\w*\s+пом|вахтов\w*\s+пом", re.I | re.M), "oow"),
    # Junior DPO: «Jnr. DPO», «J-DPO», «Jr DP Officer», «Junior DP-Operator», «Junior Officer (DPO)», «молодший DPO», «мл. DPO»
    (re.compile(r"(?<!\w)(?:junior|jun\.?|jnr\.?|jr\.?|j|мл\.?|младш\w*|молодш\w*)[\s./-]*(?:dpo|дпо|dp[\s-]*o(?:f+i?c+e?r|perator)|дп[\s-]*оператор)\b"
                r"|junior\s+(?:deck\s+)?officer\W{1,4}(?:dpo|dp)\b", re.I), "jdpo"),
    # Senior DPO: «Senior DPO», «Snr DPO», «Sr. DPO», «S-DPO», «Senior DP Officer»
    (re.compile(r"(?<!\w)(?:senior|snr\.?|sr\.?)[\s./-]*(?:dpo|dp[\s-]*o(?:f+i?c+e?r|perator))\b|(?<!\w)s[-./]dpo\b", re.I), "sdpo"),
    # DPO: «DP Officer», «DP-Operator», «Dynamic Positioning Officer/Operator», «D.P.O.», «ДПО», «ДП оператор»
    (re.compile(r"\bdp[\s-]*(?:of+i?c+e?r|operator)\b|dynamic(?:al)?\s+positioning\s+(?:of+i?c+e?r|operator)|\bd\.p\.o\b"
                r"|(?<!\w)дп[\s-]*оператор", re.I), "dpo"),   # не «ДПО» — это «доп. проф. образование»
]


def _tr(rx):
    """Турецкие буквы в регулярке: «i» ловит и i/ı/İ/I, «s» — s/ş и т.п. (у İ нижний регистр — два знака, re.I не спасает)."""
    m = {"i": "[iıİI]", "s": "[sşŞS]", "u": "[uüÜU]", "o": "[oöÖO]", "c": "[cçÇC]", "g": "[gğĞG]"}
    return re.sub(r"(?<!\\)[isuocg]", lambda x: m[x.group()], rx)   # не трогает \s, \b и т.п.


# Турецкие названия (17.12.2026, владелец хочет вакансии турецкого оффшора). На турецких судах: Kaptan → İkinci Kaptan
# (= старпом) → Üçüncü Kaptan (= 2-й пом.) → Dördüncü Kaptan (= 3-й пом.); в объявлениях чаще «Birinci/Baş Zabit»,
# «2. Zabit», «3. Zabit», «Vardiya Zabiti». Машинные («Makine Zabiti», «Makine Vardiya Zabiti», «2. Mühendis») — нет.
_NOT_ENG = _tr(r"(?<!makine )(?<!makina )(?<!makine-)")
# порядковые: «2.», «2-ci», «2 ci», «3-cü», «2nci» (тур. и азерб.); без точки/окончания цифра не считается
_N = r"(?<![\w.,])%d\s*(?:\.|-?\s*n?c[iıuü](?!\w))\s*"
_KPT = r"(?:kaptan|kapitan|kpt(?!\w)\.?)"   # «İKİNCİ KPT», азерб. «2 ci Kapitan»
RANK_ALIASES += [
    (re.compile(_NOT_ENG + r"(?:" + _tr(r"\bbirinci\s*") + "|" + _N % 1 + "|" + _tr(r"\bbas\s*-?\s*") + r")zabit", re.I), "chief officer"),
    (re.compile(r"(?:" + _tr(r"\bikinci\s*") + "|" + _N % 2 + r")" + _KPT, re.I), "chief officer"),
    (re.compile(_NOT_ENG + r"(?:" + _tr(r"\bikinci\s*") + "|" + _N % 2 + r")zabit", re.I), "2nd officer"),
    (re.compile(r"(?:" + _tr(r"\buc\w*nc\w\s*") + "|" + _N % 3 + r")" + _KPT, re.I), "2nd officer"),
    (re.compile(_NOT_ENG + r"(?:" + _tr(r"\buc\w*nc\w\s*") + "|" + _N % 3 + r")zabit", re.I), "3rd officer"),
    (re.compile(r"(?:" + _tr(r"\bd\w*rd\w*nc\w\s*") + "|" + _N % 4 + r")" + _KPT, re.I), "3rd officer"),
    (re.compile(_NOT_ENG + _tr(r"(?:guverte\s+)?vardiya\s+zabit"), re.I), "oow"),
    (re.compile(_tr(r"\bdp\s*-?\s*(?:operat\w*r|zabit)"), re.I), "dpo"),
    (re.compile(_tr(r"\busta\s+gemici"), re.I), "able seaman"),
]
# «açık deniz» = offshore, «sondaj gemisi/platformu» = буровое судно/платформа, «dinamik konumlandırma» = DP
# + «römorkör» (буксир), «destek gemisi» (судно обеспечения), «sismik/araştırma gemisi», «boru döşeme» (трубоукладчик),
# «dalış destek» (DSV), «platform ikmal» (PSV)
TR_OFFSHORE_RE = re.compile(_tr(r"\ba\w{1,2}k\s+deniz|\bsondaj\s+(?:gemi|platform|kule)|dinamik\s+konum|r\w*mork\w*r|destek\s+gemi"
                                r"|sismik|ara\w*rma\s+gemi|boru\s+d\w*seme|dal\w*\s+destek|platform\s+ikmal"), re.I)


# состав экипажа, а не вакансия: «International crew (Russian Master / Ch. Eng / Ch. Off)», «Master, Ch Off, 3rd off on the bridge»
CREW_MIX_RE = re.compile(r"crew\s*\([^)]*\)|^[^\n]*\bon the bridge\b[^\n]*$", re.I | re.M)


def canon(text):
    """Текст + стандартные названия должностей, найденных в других написаниях (см. RANK_ALIASES)."""
    extra, look = [], CREW_MIX_RE.sub(" ", text)
    for rx, name in RANK_ALIASES:
        if name not in extra and rx.search(look):
            extra.append(name)
    return text + ("\n[" + "; ".join(extra) + "]" if extra else "")


# Слабый признак UK: просто слово UK / British в названии («AB UK», «Crew Vacancies (UK)»)
UK_WORD_RE = re.compile(r"\b(?:uk|u\.k\.|british|united kingdom)\b", re.I)
UK_AB_CI_RE = re.compile(r"\bABs?\b", re.I)
# Не палубные должности: в общих правилах («crew», «UK») такие вакансии не берём
NON_DECK_RE = re.compile(r"engineer|\beto\b|\bcook\b|steward|catering|chef|motorman|oiler|wiper|electrician|"
                         r"fitter|welder|plumber|mechanic|technician|superintendent|surveyor|manager|\bhr\b", re.I)

# «Crew for an offshore project (UK work permit required)»: общий набор экипажа с UK permit
UK_CREW_RE = re.compile(r"\b(?:crew|deck|all ranks|candidates)\b", re.I)


TRAINEE_RE = re.compile(r"\btrainee|traineeship|cross[- ]?over\b", re.I)
ENGINE_TRAINEE_RE = re.compile(r"engine|engineer|eto\b|electric|motorman|oiler|cook|steward|rov\b|catering|"
                               r"financ|account|analyst|graduate|planner|project|commercial|\bhse\b|\bhr\b|\boffice\b|onshore|data", re.I)


def wanted(text, uk_site=False):
    """Нужна ли вакансия: подходит должность из KEYWORDS, либо (3-й помощник / AB) в вакансии с UK permit.
    uk_site=True — площадка, где UK-разрешение подразумевается (см. uk_note в SITES)."""
    text = canon(text)
    if any(k in text.lower() for k in KEYWORDS):
        return True
    if CO_RE.search(text) or SO_RE.search(text):
        return True
    if THIRD_RE.search(text) and is_offshore(text) and not re.search(r"yacht|яхт", text, re.I):
        return True   # 3rd Officer в оффшоре — всегда
    if TRAINEE_RE.search(text) and is_offshore(text) and not NON_DECK_RE.search(text) and not ENGINE_TRAINEE_RE.search(text):
        return True   # стажёры в оффшор («Offshore Vessel Trainee Positions») — вход в оффшор, 12.12.2026
    if (is_non_dp(text) and re.search(r"officer|\bmate\b|\boow\b|\b[23c]/o\b|помощник|штурман|старпом", text, re.I)
            and not NON_DECK_RE.search(text) and not ENGINE_TRAINEE_RE.search(text)):
        return True   # палубный офицер на non-DP оффшорном судне — всегда (владелец 12.12.2026)
    if NON_DECK_RE.search(text):
        return bool(UK_RANK_RE.search(text)) and (uk_site or bool(uk_permit(text)))
    if uk_permit(text) and UK_CREW_RE.search(text):
        return True   # общий набор экипажа с UK permit, должность в названии не указана
    if UK_WORD_RE.search(text) and (UK_RANK_RE.search(text) or UK_AB_CI_RE.search(text) or UK_CREW_RE.search(text)):
        return True   # «AB UK», «Crew Vacancies for ... (UK)»
    return bool(UK_RANK_RE.search(text)) and (uk_site or bool(uk_permit(text)))


# Турция (17.12.2026, владелец: «пусть будет отдельно, запутаюсь»): вакансии турецких каналов и с турецкими признаками
# в тексте — в приложении на отдельном экране «🇹🇷 Турция» (j["tr"] в docs/jobs.json), не в оффшоре/торговом
TR_CHANNELS = ["denizcilim", "elektroteknikofficer", "viramaritime"]
# не «joining in Turkey», «Port of join: Istanbul», «Nationalities: Turkish» — это не турецкий работодатель
TR_TEXT_RE = re.compile(_tr(r"\bsakarya\b|\btpao\b|\bkaradeniz\b|turk(?:ish|iye)?[\s-]+(?:owner|company|flag|offshore|shipowner|operator|crewing)"
                            r"|aran\w*yor|\bzabit|\bkaptan\b|\bkpt\b|\bdenizci|\bgemi\b|\bbayrak|t\.\s*c\.\s*vatanda|\bturk\s+coc"), re.I)


# Западная Африка и Каспий (17.12.2026, владелец: «выдели для них ячейку», «только оффшорные»): по месту работы
# в тексте — j["region"] = "waf" / "casp" в docs/jobs.json, в приложении свои экраны «🌍 Африка» и «🌊 Каспий»
# (только оффшорные вакансии; торговые этих регионов — не «мои»: my_rank()).
WAF_RE = re.compile(
    r"\b(?:nigeria|lagos|port\s*harcourt|onne|escravos|bonga|agbami|angola|luanda|soyo|cabinda|lobito|ghana|takoradi|jubilee\s+field"
    r"|equatorial\s+guinea|malabo|guinea[\s-]bissau|conakry|senegal|dakar|sangomar|mauritania|nouakchott|ivory\s+coast"
    r"|c[oô]te\s+d.?ivoire|abidjan|cameroon|douala|kribi|gabon|port[\s-]gentil|libreville|congo|pointe[\s-]noire"
    r"|namibia|walvis\s+bay|west(?:ern)?\s+africa|w\.\s?africa|waf|gulf\s+of\s+guinea"
    r"|нигери|ангол|гана\b|габон|сенегал|камерун|конго|намиби|(?:западн\w+|зап\.)\s+африк)\w*", re.I)
# Каспий — только не российский (Астрахань/Махачкала — не нужен): Азербайджан, Казахстан, Туркменистан
CASP_RE = re.compile(
    r"\b(?:caspian|baku|azerbaijan\b|kazakhstan|aktau|atyrau|kashagan|tengiz|turkmen|kuryk|shah\s+deniz|absheron|sangachal"
    r"|каспи|баку\b|азербайджан(?:е|\b)|казахстан|актау|атырау|туркмен|курык|кашаган|bakı|xəzər|ақтау)\w*", re.I)
CASP_RU_RE = re.compile(r"астрахан|махачкал|дербент|оля\b|флаг\s+рф|российск\w+\s+(?:флаг|компани)|рубл", re.I)
# «Граждане Украины, Грузии, Азербайджана», «Nationality: Ukrainian, Azerbaijani», «Nigerian nationals» — не место работы
REGION_NATION_RE = re.compile(r"(?:граждан\w*|рассматрива\w*|national\w*|citizen\w*|candidates|crew\s+from|паспорт\w*)[^.\n]{0,70}$", re.I)


def _region_hit(rx, text):
    for m in rx.finditer(text):
        if REGION_NATION_RE.search(text[max(0, m.start() - 90):m.start()]):
            continue
        if re.match(r"(?i)nigerian?\s+(?:national|citizen|crew|seafarer)|angolan\s+national|ghanaian\s+national|azerbaijani|kazakh\b", m.group(0) + text[m.end():m.end() + 12]):
            continue
        return True
    return False


def job_region(j):
    """«waf» — Западная Африка, «casp» — Каспий (не российский), иначе «» — по месту работы в тексте вакансии."""
    text = " ".join([j.get("title") or "", (j.get("full") or "")[:800], j.get("place") or ""])
    text = re.sub(r"\s—\s[^—\n]*(?:LLC|Ltd|Agency|Limited)\b", " ", text)   # «— Caspian Marine Agency LLC» — имя агентства
    if _region_hit(CASP_RE, text) and not CASP_RU_RE.search(text):
        return "casp"
    if _region_hit(WAF_RE, text):
        return "waf"
    return ""
# оффшорная вакансия с работой в Турции («Crew for Tug Boat (Turkey)», «PSV in Türkiye», «Filyos») — тоже на экран «Турция»
TR_PLACE_RE = re.compile(_tr(r"\bturk(?:ey|iye)\b|\bistanbul\b|\bizmir\b|\bmersin\b|\btuzla\b|\bfilyos\b|\bzonguldak\b"), re.I)
TR_NATION_RE = re.compile(r"(?:nationalit\w*|citizenship|гражданств\w*|preferred\s+citizenship|port\s+of\s+join\w*|joining)\s*(?:in|:)?[^\n|]*", re.I)


def is_turkish(j):
    """Вакансия турецкого рынка: из турецкого канала, с турецкими словами/работодателем или оффшор с работой в Турции."""
    src = (j.get("source") or "").lower()
    if any("@" + c.lower() in src for c in TR_CHANNELS):
        return True
    t = " ".join([j.get("title") or "", (j.get("full") or "")[:600], j.get("company") or "", j.get("place") or ""])
    t = TR_NATION_RE.sub(" ", t)   # «Nationalities: Turkish», «joining in Turkey» — не про место работы
    return bool(TR_TEXT_RE.search(t) or ((j.get("offshore") or j.get("non_dp")) and TR_PLACE_RE.search(t)))


# Публичные Telegram-каналы с вакансиями: имя канала из ссылки t.me/ИМЯ
CHANNELS = [
    "maritimeforum", "seajobfinder", "onboard_su", "marinejobs",
    "crewingua", "jobfor_seamen", "seamenjob", "andreeyVstart", "job_for_seaman",
    "marineman_ltd",
    # Marine MAN по флотам/странам (16.12.2026, владелец: «глубже ищи»): 2–3 поста на CO/2O в неделю, торговый флот;
    # молчащие бот отключит сам через 14 дней
    "marinemanwetfleet", "marinemanindia", "marinemanindonesia",
    "balticcareer", "BSMCSCUKRAINE", "olive_crew", "allcrewing",
    "JobForMariners", "seamenvacancy", "merchantNavyrealjob",
    "shipscreweu", "supermariner_ua", "SM_job_center", "offshorecv", "offshorevacancies",
    "help_seafarers", "OffshoreFleetJob", "ALPHACREW", "OnlyOffshore", "roster_marine",
    "OnlyYacht", "truemalina_offshore", "Crew_Radar", "Sea_format", "univis_crewing", "cruiseshipjobs", "marinejobz", "rekamore_su", "ukrcrewing_official", "TSMexp", "marinecareerorg", "findseajobs", "morehod_ru", "offshoreatsea", "gm_seaman_cv", "cvcrewcom", "vesselsea", "cvsenderseaman",
    "oceancrewjobs", "crs_vacancies",
    # @cwyjh и @teamspirit — группы, у них нет открытой веб-страницы, читать нельзя
    "pervoemorskoe", "ecrewing",  # добавлены: проверены, публичные, с вакансиями
    "SeaViewMaritime", "hotoffshorejobs", "alla_mariner_vacancies",  # каналы, на которые ссылается maritimeforum
    "marine_vacancy", "teamLSCofficial",  # NEXMAR (оффшор, бывает UK PSV) и LSC — зонд 09.12.2026
    "danicacrewing",  # Danica Crewing Specialists (6,6 тыс. подписчиков) — зонд 09.12.2026
    # турецкие каналы (17.12.2026, владелец хочет турецкий рынок): 20–50 постов в неделю, по-турецки/по-азербайджански
    # («İKİNCİ KPT», «2. Kaptan», «2 ci Kapitan» — см. турецкие RANK_ALIASES); в приложении — отдельный экран «🇹🇷 Турция»
    *TR_CHANNELS,
    "ariesnav", "rabota_v_more4", "denmax_ua", "mariscrew_jobs",  # 12.12.2026: бот предлагал/проверял, 4–8 постов на CO/2O в неделю
    # 21.12.2026 (владелец: «ищи ещё»): каналы крюингов, найденные на сайтах агентств из справочника; 5–14 постов на CO/2O в неделю, в основном торговый флот
    "armatorcrewing", "iqrew_management", "osg_sm", "ultramarinvacancies", "asapcrewing",
    "VshipsOffshoreOpenings",  # V.Ships Offshore (официальный, 21.12.2026): только оффшор, ~2–3 поста в неделю, 2/O DPO AHTS
    "raymarinecrewing", "shiprecruitelegram",  # Ray Marine Crewing: на него ссылаются 8 подключённых каналов (64 раза), ~6 постов на CO/2O в неделю; SHIPRECRUIT — тоже ~6 — 12.12.2026
    # Убраны 12.12.2026 — молчат больше месяца: galaxymaritimeua, oilrigs, vshipsoffshore, sidantey, ismira_agency,
    # shipjobsindia, SeaSeaWorks (проверка всех каналов на серверах GitHub).
    # Убраны 09.12.2026 — веб-страницы t.me/s/ нет, читать нельзя:
    # группы: crewtrud, MarineOdessa, Official_SSA, Seamanwork, sea111work, RBGroupVacancies;
    # каналы с выключенным веб-просмотром: CREW_ARIA, Merchant_Fleet, Offshore_Vacancies, Yacht_Vacancies (jobatsea),
    # merchantFleetJob, passengerFleetJob (crewings.me), seavacancies (crewell), stellamarine_public.
]
# Каналы, подключённые из чата командой /addchannel (их находит discover.py)
CHANNELS += [c for c in discover.extra_channels() if c.lower() not in {x.lower() for x in CHANNELS}]
CHANNELS = [c for c in CHANNELS if c.lower() not in discover.removed_channels()]
# группы без веб-страницы (в т.ч. подключённые через /addchannel) читаются только вторым аккаунтом (tguser)
CHANNELS = [c for c in CHANNELS if c.lower() not in {u.lower() for u in tguser.USER_CHANNELS}]   # убранные через /removechannel

# Страницы crewell: старшие офицеры (Chief Officer) и вахтенные (2nd Officer)
CREWELL_URLS = [
    "https://crewell.net/en/vacancies/?positionGroup=109",
    "https://crewell.net/en/vacancies/?positionGroup=110",
]

# Файл, где запоминаем уже отправленные вакансии
SEEN_FILE = Path("seen.json")

HEADERS = {"User-Agent": "Mozilla/5.0 (oceanjob_bot; personal job alerts)"}

# ---------- Сеть: повторные попытки ----------
# Сайты иногда «моргают» (обрыв связи, ошибка 502/503). Вместо того чтобы сразу считать
# источник сломанным, пробуем ещё раз — с паузой 2 с, потом 4 с.
SESSION = requests.Session()
_retry = Retry(total=2, connect=2, read=1, status=2, backoff_factor=2,
               status_forcelist=[500, 502, 503, 504], allowed_methods=["GET"], raise_on_status=False)
SESSION.mount("https://", HTTPAdapter(max_retries=_retry))
SESSION.mount("http://", HTTPAdapter(max_retries=_retry))


def http_get(url, **kw):
    """requests.get с повторными попытками и нашим User-Agent."""
    kw.setdefault("headers", HEADERS)
    kw.setdefault("timeout", 30)
    return SESSION.get(url, **kw)


def tg(method, timeout=30, tries=6, **kw):
    """Запрос к Telegram с повторами. Обрыв связи и ошибки 5xx — ждём (5, 10, 20… с) и пробуем снова;
    «слишком часто» (429) — ждём столько, сколько просит Telegram. Возвращает последний ответ."""
    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    r, err = None, None
    for attempt in range(tries):
        try:
            r = requests.post(url, timeout=timeout, **kw)
            err = None
        except (requests.ConnectionError, requests.Timeout) as e:
            err = e
            print(f"Telegram ({method}): нет связи, попытка {attempt + 1}: {e}")
            time.sleep(min(5 * 2 ** attempt, 60))
            continue
        if r.status_code == 429:
            try:
                wait = int(r.json().get("parameters", {}).get("retry_after", 5))
            except Exception:
                wait = 5
            print(f"Telegram просит подождать {wait} с")
            time.sleep(min(wait, 60) + 1)
            continue
        if r.status_code >= 500:
            print(f"Telegram ({method}): ошибка сервера {r.status_code}, попытка {attempt + 1}")
            time.sleep(min(5 * 2 ** attempt, 60))
            continue
        return r
    if r is None:
        raise err
    return r


def load_seen():
    if SEEN_FILE.exists():
        return set(json.loads(SEEN_FILE.read_text()))
    return None  # первый запуск


def save_seen(seen):
    SEEN_FILE.write_text(json.dumps(sorted(seen), indent=0))


def get_crewell():
    """Возвращает список вакансий: [{'id', 'title', 'url'}], новые сверху.
    С 03.12.2026 страницы списка вакансий отвечают серверам GitHub 403 (зонд 09.12.2026), а главная
    открывается: в ней лежат свежие вакансии (блоки «новые», «радар», «срочные», «топ», ~30 штук).
    Проверка идёт каждые 15 минут, поэтому главной хватает, чтобы не пропускать новые."""
    links, blocked = [], 0
    for page in CREWELL_URLS:
        r = http_get(page, timeout=30)
        if r.status_code != 200:
            blocked += 1
            continue
        links += BeautifulSoup(r.text, "html.parser").find_all("a", href=True)
    jobs, ids = [], set()
    for a in links:
        m = re.search(r"/vacancies/(\d+)/?$", a["href"])
        title = a.get_text(" ", strip=True)
        if not m or not title or "apply" in title.lower():
            continue
        job_id = "crewell-" + m.group(1)
        if job_id in ids:
            continue
        if wanted(title):
            ids.add(job_id)
            url = a["href"]
            if url.startswith("/"):
                url = "https://crewell.net" + url
            jobs.append({"id": job_id, "title": title, "url": url})
    if blocked:
        r = http_get("https://crewell.net/en/", timeout=30)
        r.raise_for_status()
        jobs += crewell_home(r.text, ids)
        if not jobs and not re.search(r'data-vacancies="', r.text):
            raise RuntimeError("страницы вакансий закрыты (403), а на главной нет списка вакансий")
    return sorted(jobs, key=lambda j: -num(j["id"]))


def crewell_home(page, ids=()):
    """Вакансии из главной crewell.net: атрибуты data-vacancies с JSON
    {"new": [{"t": должность, "v": судно, "s": зарплата, "j": посадка, "h": "/en/vacancies/469960/"}, ...], ...}."""
    jobs, ids = [], set(ids)
    for raw in re.findall(r'data-vacancies="([^"]+)"', page):
        try:
            blocks = json.loads(html.unescape(raw))
        except ValueError:
            continue
        for items in blocks.values():
            for x in items if isinstance(items, list) else []:
                m = re.search(r"/vacancies/(\d+)", x.get("h") or "")
                rank = (x.get("t") or "").strip()
                if not m or not rank or "crewell-" + m.group(1) in ids or not wanted(rank):
                    continue
                ids.add("crewell-" + m.group(1))
                title = " · ".join(p for p in (rank, x.get("v"), x.get("s"), x.get("j")) if p and p != "Negotiable")
                jobs.append({"id": "crewell-" + m.group(1), "title": title,
                             "url": f"https://crewell.net/en/vacancies/{m.group(1)}/"})
    return jobs


# Оффшорный раздел ukrcrewing (фильтр «Offshore fleet», v_fleet=2) по должностям: Chief Officer, 1st Officer,
# 2nd Officer, 3rd Officer, Junior Officer. Зонд 17.12.2026: 30 оффшорных вакансий украинских крюингов
# (Alpha Crew и др.: CO AHT/AHTS/jack-up/DSV, 2/O ROV/cable/PSV) с судном, зарплатой и датой; на главной их почти нет.
UKRCREWING_OFFSHORE = [f"https://ukrcrewing.com.ua/en/vacancy?v_fleet=2&v_position={n}" for n in (2, 216, 26, 27, 98)]
UKR_POSTED_RE = re.compile(r"(\d\d)\.(\d\d)\.(\d\d)\s*$")


def ukr_rows(html, ids, offshore=False, today=None):
    """Строки таблицы вакансий ukrcrewing → вакансии. Оффшорный раздел: и 3rd/Junior Officer, без старых
    (последняя дата в строке — когда размещена; старше MAX_AGE_DAYS — не берём)."""
    today = today or datetime.now(LOCAL_TZ).date()
    jobs = []
    for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        m = re.search(r"/vacancy/(\d+)", a["href"])
        title = a.get_text(" ", strip=True)
        if not m or not title:
            continue
        job_id = "ukrcrewing-" + m.group(1)
        if job_id in ids or not (wanted(title) or offshore and re.search(r"(?i)3rd officer|junior officer", title)):
            continue
        row = a.find_parent("tr")  # строка таблицы: судно, срок, дата, зарплата
        if row:
            title = row.get_text(" · ", strip=True)
        if offshore:
            pm = UKR_POSTED_RE.search(title)
            try:
                if pm and date(2000 + int(pm.group(3)), int(pm.group(2)), int(pm.group(1))) < today - timedelta(days=MAX_AGE_DAYS):
                    continue
            except ValueError:
                pass
        ids.add(job_id)
        j = {"id": job_id, "title": title, "url": f"https://ukrcrewing.com.ua/en/vacancy/{m.group(1)}"}
        if offshore:
            j["offshore"] = True
        jobs.append(j)
    return jobs


def get_ukrcrewing():
    """Блок «New Vacancies» на главной ukrcrewing (10 самых свежих) + оффшорный раздел по должностям."""
    ids = set()
    jobs = ukr_rows(http_get("https://ukrcrewing.com.ua/en", timeout=30).text, ids)
    for page in UKRCREWING_OFFSHORE:
        try:
            jobs += ukr_rows(http_get(page, timeout=30).text, ids, offshore=True)
        except Exception as e:
            print("ukrcrewing offshore:", page, e)
    return jobs


# ---------- Сайты оффшорных компаний (проверены зондом 08.12.2026) ----------
# Вакансии отдаются готовым списком (JSON или простая страница), браузер не нужен.
# Берём должности из KEYWORDS, а также программы для новичков (cadet / trainee / junior officer).
COMPANY_EXTRA_RE = re.compile(r"cadet|junior officer|deck officer|third mate|3rd mate|3rd officer|styrmann|oow\b|"
                              r"(?:marine|nautical|deck|dp)\w* (?:trainee|traineeship)", re.I)
REACHMEE = {   # компания → страница списка вакансий ReachMee
    "Olympic": "https://web103.reachmee.com/ext/I018/1563/main?site=6&validator=0707eb08f6ffa471b5eaaf299dd1170f&lang=UK",
    "Havila Shipping": "https://web103.reachmee.com/ext/I005/1007/main?site=7&validator=a63f5a4b750fe5a3f5c29be35ceb0fe0&lang=UK",
}


# Оффшорные компании, чьи сайты читает бот: их открытые вакансии всегда в ленте дня
# (не только новые) и они в списке «👀 слежу» (новая вакансия → 🔔 со звуком).
# V.Group и BSM сюда не входят: там в основном танкеры и балкеры, были бы сотни оповещений.
TRACKED_COMPANIES = ["DOF", "Olympic", "Havila Shipping", "Allseas", "Subsea7", "Boskalis", "Windcat",
                     "Bourbon", "Van Oord", "Jan De Nul", "Kuok Maritime (POSH)"]


def company_wanted(title):
    return wanted(title) or bool(COMPANY_EXTRA_RE.search(title)) and not NON_DECK_RE.search(title)


def get_companies():
    """DOF (Workable), Olympic и Havila (ReachMee), Allseas, Subsea7, Boskalis — прямо с сайтов компаний."""
    jobs, errors = [], []

    def add(company, jid, title, url):
        if company_wanted(title):
            jobs.append({"id": f"co-{jid}", "title": f"{title} — {company}", "url": url, "company": company})

    try:   # DOF: Workable, по 10 вакансий на страницу
        body, token, n = {"query": "", "location": [], "department": [], "worktype": [], "remote": []}, None, 0
        while n < 15:
            r = SESSION.post("https://apply.workable.com/api/v3/accounts/dof/jobs", timeout=30, headers=HEADERS,
                             json=dict(body, token=token) if token else body)
            r.raise_for_status()
            d = r.json()
            for x in d.get("results", []):
                add("DOF", "dof-" + x["shortcode"], x["title"], f"https://apply.workable.com/dof/j/{x['shortcode']}/")
            token, n = d.get("nextPage"), n + 1
            if not token:
                break
    except Exception as e:
        errors.append(f"DOF: {e}")
    for company, url in REACHMEE.items():
        try:
            soup = BeautifulSoup(http_get(url, timeout=30).text, "html.parser")
            for a in soup.select("a[href*='job_id']"):
                m = re.search(r"job_id=(\d+)", a["href"])
                add(company, f"{company.split()[0].lower()}-{m.group(1)}", a.get_text(" ", strip=True), a["href"])
        except Exception as e:
            errors.append(f"{company}: {e}")
    try:
        d = http_get("https://www.allseas.com/en/career/api-data-list", timeout=30).json()
        for x in d["vacancyList"]["vacancy"]:
            if (x.get("fieldOfExpertise") or {}).get("id") == "Offshore":
                add("Allseas", "allseas-" + x["id"], x["title"], f"https://www.allseas.com/en/careers/offshore?id=4#{x['id']}")
    except Exception as e:
        errors.append(f"Allseas: {e}")
    try:
        for page in ("", "25/"):
            t = http_get("https://careers.subsea7.com/go/All-Offshore-Jobs/9310855/" + page, timeout=30).text
            for href, jid, title in re.findall(r'href="(/job/[^"]+/(\d+)/)"[^>]*>([^<]+)<', t):
                add("Subsea7", "subsea7-" + jid, html.unescape(re.sub(r"\s+", " ", title).strip()),
                    "https://careers.subsea7.com" + href)
    except Exception as e:
        errors.append(f"Subsea7: {e}")
    try:   # Boskalis отдаёт 9 самых свежих — при проверке каждые 15 минут этого хватает
        d = http_get("https://careers.boskalis.com/api/vacancy/?sort=created&sortDir=DESC", timeout=30).json()
        for x in d.get("vacancies", []):
            add("Boskalis", f"boskalis-{x['id']}", x["title"], "https://careers.boskalis.com/vacancies/" + x["slug"])
    except Exception as e:
        errors.append(f"Boskalis: {e}")
    try:   # V.Group (V.Ships): ~300 вакансий, много Chief/2nd Officer (зонд 08.12.2026)
        d = http_get("https://vgroup.pinpointhq.com/postings.json", timeout=60).json()
        for x in d.get("data", []):
            add("V.Group", f"vgroup-{x['id']}", x["title"].strip(), x.get("url") or
                "https://vgroup.pinpointhq.com" + x.get("path", ""))
    except Exception as e:
        errors.append(f"V.Group: {e}")
    try:   # BSM (Bernhard Schulte): Teamtailor RSS, большей частью береговые — фильтр оставит морские
        root = ET.fromstring(http_get("https://bsm.teamtailor.com/jobs.rss", timeout=30).content)
        for it in root.iter("item"):
            link = it.findtext("link") or ""
            m = re.search(r"/jobs/(\d+)", link)
            if m:
                add("BSM", "bsm-" + m.group(1), (it.findtext("title") or "").strip(), link)
    except Exception as e:
        errors.append(f"BSM: {e}")
    try:   # Windcat: суда обслуживания ветропарков (CTV)
        d = http_get("https://windcat.recruitee.com/api/offers/", timeout=30).json()
        for x in d.get("offers", []):
            add("Windcat", f"windcat-{x['id']}", x["title"], x.get("careers_url") or "https://windcat.recruitee.com/")
    except Exception as e:
        errors.append(f"Windcat: {e}")
    for e in errors:
        print(f"Сайты компаний — {e}")
    if errors and not jobs and len(errors) >= 5:
        raise RuntimeError("; ".join(errors)[:300])
    seen_ids = set()
    return [j for j in jobs if not (j["id"] in seen_ids or seen_ids.add(j["id"]))]


# Простые сайты: страницы со списком вакансий и шаблон ссылки на одну вакансию
SITES = {
    "martide.com": {
        "pages": ["https://www.martide.com/en/jobs/chief-officer",
                  "https://www.martide.com/en/jobs/second-officer"],
        "pattern": r"/en/jobs/[\w-]+-(\d+)/?$",
        "base": "https://www.martide.com",
        "slug_title": r"/en/jobs/([\w-]+)-\d+/?$",   # текст ссылки — «Details & apply» (зонд 09.12.2026)
    },
    "seacareer.com": {
        "pages": ["https://www.seacareer.com/chief-officer-sdpo-jobs/",
                  "https://www.seacareer.com/deck-officer-jobs/",
                  "https://www.seacareer.com/junior-deck-officer-jobs/",
                  "https://www.seacareer.com/offshore-jobs/",
                  "https://www.seacareer.com/master-mate-jobs/", "https://www.seacareer.com/master-sdpo-jobs/",
                  "https://www.seacareer.com/deck-rating-jobs/"],   # AB — только с UK permit в тексте (ab_uk)
        "ab_uk": ("deck-rating",),
        "pattern": r"/i(\d+)/[\w-]+/?$",
        "base": "https://www.seacareer.com",
    },
    "crewlinker.com": {
        "pages": ["https://www.crewlinker.com/job-openings"],
        "pattern": r"/job-posting/(\d+)",
        "base": "https://www.crewlinker.com",
    },
    "seajobs.ru": {
        "pages": ["https://www.seajobs.ru/ru/vacancies?page=1",
                  "https://www.seajobs.ru/ru/vacancies?page=2"],
        "pattern": r"/vacancy/(\d+)",
        "base": "https://seajobs.ru",
    },
    "oceancrew.org": {
        "pages": [f"https://oceancrew.org/vacancies/offshore/{r}"
                  for r in ["chief-officer", "sdpo", "2nd-officer", "dpo", "3rd-officer", "cadets",
                            "full-crew", "ab", "deck-hands"]]
                 # буровые суда (17.12.2026: там наборы экипажа на drillship в Западной Африке — Ivory Coast и т.п.)
                 + [f"https://oceancrew.org/vacancies/drilling/{r}" for r in ["full-crew", "sdpo", "dpo", "2nd-officer", "3rd-officer"]],
        "pattern": r"/vacancies/(?:offshore|drilling)/(?:chief-officer|sdpo|2nd-officer|dpo|3rd-officer|cadets|full-crew|ab|deck-hands)/([\w-]+_\d{2}-\d{2}-\d{4})",
        "base": "https://oceancrew.org",
    },
    "maritime-union.com": {
        "pages": ["https://maritime-union.com/jobs",
                  "https://maritime-union.com/jobs?p=2",
                  "https://maritime-union.com/jobs/dpo",
                  # разделы (зонд 09.12.2026): оффшор, старпомы, SDPO, AHTS, PSV — по 20 свежих в каждом
                  "https://maritime-union.com/jobs/offshore", "https://maritime-union.com/jobs/chief-officer",
                  "https://maritime-union.com/jobs/sdpo", "https://maritime-union.com/jobs/ahts",
                  "https://maritime-union.com/jobs/psv",
                  # 3-и и 2-е помощники — там Third Officer JDPO на OSV/SOV (вход в оффшор)
                  "https://maritime-union.com/jobs/third-officers", "https://maritime-union.com/jobs/second-officers",
                  # по типам оффшорных судов (зонд 11.12.2026, по 20 свежих): исследовательские (survey), DSV, OSV,
                  # ERRV (UK), сейсмика (бывают «Offshore Vessel Trainee»), строительные (CSV, pipelay)
                  "https://maritime-union.com/jobs/survey", "https://maritime-union.com/jobs/dsv",
                  "https://maritime-union.com/jobs/osv", "https://maritime-union.com/jobs/errv",
                  "https://maritime-union.com/jobs/seismic-vessel", "https://maritime-union.com/jobs/construction-vessel",
                  "https://maritime-union.com/jobs/deck-officers", "https://maritime-union.com/jobs/supply-vessel",
                  # AB (матросы, 15.12.2026): берём только вакансии с UK permit / визовой поддержкой в тексте — ab_uk
                  "https://maritime-union.com/jobs/ab", "https://maritime-union.com/jobs/deck-ratings"],
        "ab_uk": ("/jobs/ab", "/jobs/deck-ratings"),
        "pattern": r"/job/(\d+)",
        "base": "https://maritime-union.com",
    },
    "jobatsea.online": {          # агрегатор (зонд 09.12.2026): RSS — 100 свежих, много оффшора: Select Offshore,
        # OffshoreCrew AS, Anglo-Eastern Offshore, OJ Crew, WRS, TOS; бывают «UK Work Permit». Страницы сайта — 403.
        "pages": ["https://jobatsea.online/rss/all/"],
        "rss": True,
        "pattern": r"/job/(\d+)/",
        "clean": r"^\[[\w -]+\]\s*",   # «[Full-time] », «[Urgent] »
        "base": "https://jobatsea.online",
    },
    "crewplanet.eu": {            # CrewPlanet (зонд 09.12.2026): RSS ~150 вакансий, бывают 3rd Officer JDPO на OSV
        "pages": ["https://crewplanet.eu/v2/en/vacancies/feed/rss"],
        "rss": True,
        "pattern": r"/vacId/(\d+)",
        "base": "https://crewplanet.eu",
    },
    "seafarerjobs.com": {
        "pages": ["https://www.seafarerjobs.com/hot-jobs"],
        "pattern": r"/hot-jobs/(\d+)",
        "base": "https://www.seafarerjobs.com",
        "card_title": "article",  # текст ссылки — «More», название — первая строка карточки (зонд 09.12.2026)
    },
    "rigzone.com": {
        "pages": [f"https://www.rigzone.com/oil/jobs/search/?sk={q}"
                  for q in ["chief+officer", "chief+mate", "second+officer", "dpo"]],
        "pattern": r"/oil/jobs/postings/(\d+)_",
        "base": "https://www.rigzone.com",
    },
    # --- площадки с UK Work Permit ---
    # findajob.dwp.gov.uk убран 12.12.2026: серверам GitHub отвечает 503 на все запросы (≈50 с впустую каждый запуск)
    "northstarshipping.co.uk": {  # North Star (Абердин): SOV, CSV, PSV
        "pages": ["https://careers.northstarshipping.co.uk/jobs"],
        "pattern": r"/jobs/(\d+)-",
        "base": "https://careers.northstarshipping.co.uk",
        "uk_note": "North Star Shipping (UK): проверь условия по праву работать в UK",
    },
    "serco.com": {                 # Serco Marine Services (UK): суда обеспечения ВМФ, буксиры, оффшор — Master, 2nd Officer
        # (зонд 11.12.2026: SuccessFactors, поиск в HTML; много не морских «Officer» — берём только с морским словом)
        "pages": [f"https://apply-now.serco.com/search/?q={q}" for q in ["shipboard", "2nd+officer", "chief+officer", "chief+mate"]],
        "pattern": r"/job/[^/]+/(\d+)/",
        "base": "https://apply-now.serco.com",
        "company": "Serco Marine Services",
        "marine_only": True,
        "uk_note": "Serco (UK): нужно право работать в UK, часто проверка допуска MoD",
    },
    "briggsmarine.com": {          # Briggs Marine (Шотландия, UK): мультикаты, рабочие суда, Mate / OOW / Chief Officer
        # (зонд 11.12.2026: 13 вакансий, из них Mate - UK WIDE; ссылка — вся карточка, название в <h2>)
        "pages": ["https://careers.briggsmarine.com/vacancies"],
        "pattern": r"/job/(\d+)",
        "base": "https://careers.briggsmarine.com",
        "title_tag": "h2",
        "company": "Briggs Marine",
        "uk_note": "Briggs Marine (UK): нужно право работать в UK, проверь условия",
    },
    "imarest.org": {               # IMarEST (UK, институт морских инженеров): доска вакансий, в т.ч. Global Marine
        # (кабельные суда, Chief Officer, 2nd Officer/DPO, 8/8 недель) — зонд 09.12.2026, ~10 вакансий
        "pages": ["https://www.imarest.org/marine-jobs.html"],
        "pattern": r"/job/([\w-]+)\.html",
        "base": "https://www.imarest.org",
        "offshore": True,
    },
    "wilhelmsen-wsm": {            # Wilhelmsen Ship Management: ~290 вакансий на careers-page.com (Manatal), 20 на страницу;
        # в основном торговый флот (CO на газовозы, балкеры, контейнеровозы), бывают AHTS/PSV и DP-шаттлы — зонд 09.12.2026
        "pages": [f"https://careers-page.com/wsmjobs?page={p}" for p in range(1, 16)],
        "pattern": r"/wsmjobs/job/(\w+)",
        "base": "https://careers-page.com",
        "company": "Wilhelmsen Ship Management",
        "untemplate": True,   # 12.12.2026: названия вакансий перестали читаться (0 вакансий) — список в <template>
    },
    "gloap.net": {                # Gloap (Украина): агрегатор крюингов, ~30 свежих CO и 2/3 Officer на страницу, с зарплатой,
        # датой посадки и гражданством; в основном торговый флот, бывают буксиры/кабельные баржи — зонд 10.12.2026
        "pages": ["https://gloap.net/en/vacancy/f/r_462/", "https://gloap.net/en/vacancy/f/r_433,435,489,611/",
                  "https://gloap.net/en/vacancy/f/r_472,487,515/"],   # DPO, JDPO, SDPO (10.12 пусто — ждём),
        "pattern": r"/en/vacancy/item/(\d+)/",
        "base": "https://gloap.net",
        "clean": r"\s*Date created.*$",
    },
    "csm-baltija": {              # CSM Baltija (Рига): careers-page.com (Manatal), бывают AHTS DP2 — зонд 10.12.2026
        "pages": ["https://careers-page.com/csm-baltija-sia", "https://careers-page.com/csm-baltija-sia?page=2"],
        "pattern": r"/csm-baltija-sia/job/(\w+)",
        "base": "https://careers-page.com",
        "company": "CSM Baltija",
        "untemplate": True,
    },
    "ariacrew.com": {             # CREW ARIA: сайт того же Telegram-канала (@CREW_ARIA без веб-просмотра) — ~35 свежих
        # вакансий на главной, много оффшора (2/O DPO, C/O SDPO, AHTS, PSV), с зарплатой; разделы сайта грузятся
        # скриптом, читается только главная — зонд 10.12.2026. У части карточек-картинок нет текста — название из адреса.
        "pages": ["https://ariacrew.com/eng"],
        "pattern": r"ariacrew\.com/eng/[\w-]+/[\w-]+-(\d+)$",
        "base": "https://ariacrew.com",
        "clean": r"\s*\u200b.*$",
        "slug_fallback": r"/eng/([\w-]+)/",
    },
    # tschudishipmanagement.com убран 12.12.2026: списка вакансий на сайте больше нет, только вход в портал кандидатов
    "clyderecruit.com": {         # Clyde Marine Recruitment (UK): AB, Chief Officer, «with UK work permit»
        "pages": ["https://www.clyderecruit.com/jobs/", "https://www.clyderecruit.com/jobs/page/2/",
                  "https://www.clyderecruit.com/jobs/page/3/",
                  "https://www.clyderecruit.com/jobs/rank/deck-officer/",
                  "https://www.clyderecruit.com/jobs/rank/deck-rating/"],
        "pattern": r"/job/([\w-]+)/?$",
        "base": "https://www.clyderecruit.com",
        "uk_note": "Clyde Marine (UK): нужно право работать в UK, проверь условия",
    },
    "seajobs.pro": {              # 400+ офшорных вакансий: Chief Officer / 2nd Officer / AB на PSV, AHTS, OSV
        "pages": ["https://seajobs.pro/jobs/vessel/offshore", "https://seajobs.pro/jobs?q=chief+officer",
                  "https://seajobs.pro/jobs?q=second+officer"],
        "pattern": r"/jobs/([\w-]+-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
        "base": "https://seajobs.pro",
    },
    "portalmorski.pl": {          # польский крюинг-портал: C-CSOV, AHTS, «UK/EU residents only»
        "pages": ["https://crewing.portalmorski.pl/en/sea-jobs/", "https://crewing.portalmorski.pl/en/sea-jobs/page/2/",
                  "https://crewing.portalmorski.pl/en/sea-jobs/page/3/"],
        "pattern": r"/en/sea-jobs/([\w-]+)/?$",
        "base": "https://crewing.portalmorski.pl",
    },
    "ainostri.ro": {              # румынский портал: разделы «Maritim» и «Offshore»
        "pages": ["https://www.ainostri.ro/oferte/maritim", "https://www.ainostri.ro/oferte/maritim/pagina-2",
                  "https://www.ainostri.ro/oferte/offshore"],
        "pattern": r"/oferte/(?:maritim|offshore)/([\w-]+-\d+)/?$",
        "base": "https://www.ainostri.ro",
    },
    "scm-crew.com": {             # SCM: крюинг, «Горячие вакансии» (Chief Officer на PCTC и др.)
        "pages": ["https://scm-crew.com/"],
        # ссылки без «/» в начале: vacancies/vessel-vacancies/dry-cargo-fleet/pctc/910/1059.html (зонд 09.12.2026)
        "pattern": r"(?:^|/)vacancies/vessel-vacancies/[\w/-]+?/(\d+/\d+)\.html",
        "base": "https://scm-crew.com/",
    },
    "faststream.com": {           # Faststream Recruitment (UK, Глазго/Абердин)
        "pages": ["https://www.faststream.com/jobs", "https://www.faststream.com/disciplines/cruise-jobs/cruise-deck-jobs",
                  "https://www.faststream.com/jobs/oil-and-gas-jobs",
                  # 12.12.2026: разделы из меню сайта — палубный экипаж (там AB с UK work permit) и «в море»
                  "https://www.faststream.com/jobs/crewing-deck-jobs", "https://www.faststream.com/jobs/at-sea-1"],
        "pattern": r"/job/([\w-]+)/?$",
        "base": "https://www.faststream.com",
        "uk_note": "Faststream (UK): проверь условия по праву работать в UK",
    },
    # --- оффшорные судовладельцы и агентства (добавлены 21.11.2026) ---
    "vanoord.com": {              # Van Oord: камнеукладчики, кабелеукладчики, jack-up, земснаряды (DP)
        "pages": ["https://careers.vanoord.com/vacancies?n=100"],
        "pattern": r"/vacancies/([\w-]+-\d+(?:en|nl)?)/?$",
        "base": "https://careers.vanoord.com",
        "offshore": True,
        "company": "Van Oord",
    },
    "bourbonoffshore.com": {      # Bourbon: PSV, AHTS, crew boats
        "pages": [f"https://bourbon-career.talent-soft.com/job/list-of-all-jobs.aspx?page={n}&LCID=2057"
                  for n in range(1, 7)],
        "pattern": r"/job/job-[\w-]+_(\d+)\.aspx",
        "base": "https://bourbon-career.talent-soft.com",
        "offshore": True,
        "company": "Bourbon",
    },
    "kuokmaritime.com": {         # Kuok Maritime Group (POSH): AHTS, PSV, MUV
        "pages": ["https://kuokmaritimegroup.teamtailor.com/jobs"],
        "pattern": r"/jobs/(\d+)-[\w-]+",
        "base": "https://kuokmaritimegroup.teamtailor.com",
        "offshore": True,
        "company": "Kuok Maritime (POSH)",
    },
    "ipspowerfulpeople.com": {    # IPS: агентство — оффшор, ветропарки, дноуглубление, буксиры
        "pages": ["https://ipspowerfulpeople.com/vacancies/",
                  "https://ipspowerfulpeople.com/vacancies/expertises-renewables-offshore/",
                  "https://ipspowerfulpeople.com/vacancies/expertises-oil-gas/",
                  "https://ipspowerfulpeople.com/vacancies/expertises-dredging-or-towage/"],
        "pattern": r"/vacancies/[\w-]+/(\d{4}-\d+)/[\w-]+/?$",
        "base": "https://ipspowerfulpeople.com",
        "offshore": True,
    },
    "jandenul.com": {             # Jan De Nul: оффшорные установочные суда и земснаряды
        "pages": [f"https://jobs.jandenul.com/jobs?page={n}" for n in range(1, 5)],
        "pattern": r"^/jobs/([a-z0-9][a-z0-9-]{7,})$",
        "base": "https://jobs.jandenul.com",
        "offshore": True,
        "company": "Jan De Nul",
    },
    "worldwide-rs.com": {         # WRS: агентство, раздел Maritime (оффшорные суда, баржи, ROV)
        "pages": ["https://jobs.worldwide-rs.com/marine/"],
        "pattern": r"/jobs/[\w-]+-(\d+)/?$",
        "base": "https://jobs.worldwide-rs.com",
        "skip_titles": ["view job"],
        "offshore": True,
    },
    # --- площадки, где встречаются JDPO / DP Trainee (добавлены 21.11.2026) ---
    "findseajobs.com": {          # агрегатор; есть 3rd/2nd Officer/JDPO на PSV, SOV, CLV
        "pages": ["https://findseajobs.com/seajobs/"] + [f"https://findseajobs.com/seajobs/{n}/"
                                                          for n in (4, 5, 8, 73, 69, 80)]
                 # подборки по метке (12.12.2026): ~30 свежих DPO/SDPO (AHTS, MPSV, DSV, CSOV, Accommodation)
                 + [f"https://findseajobs.com/tags/{t}/" for t in ("dpo", "sdpo")],   # чаще не надо: сайт отвечает 202-заглушкой
        "pattern": r"/seajobs/(\d+)\.html",
        "base": "https://findseajobs.com",
        "clean": r"^[A-Z0-9] (?=[A-Z0-9])",   # перед названием стоит буква-значок компании
    },
    "ojcrew.com": {               # OJ Crew (Литва): оффшор, W2W, AHTS; бывают 2nd Officer JDPO
        "pages": ["https://ojcrew.com/all-vacancies/"],
        "pattern": r"ojcrew\.com/vacancies/([\w-]+)/?$",
        "base": "https://ojcrew.com",
        "slug_title": True,       # в ссылке написано «Apply now», название берём из адреса
    },
    # 17.12.2026: Deckilo — агрегатор вакансий агентств (Ryan Ship Mgmt, Navis, Alpha Crew, OJ Crew, Lowland и др.),
    # страницы по должностям, свежие сверху; robots.txt разрешает. Оффшорные CO/SDPO не берём (владелец 16.12).
    "deckilo.com": {
        "pages": [f"https://www.deckilo.com/en/jobs/{r}"
                  for r in ("second-officer-jdpo", "jdpo", "second-officer-dpo", "second-officer", "third-officer",
                            "officer-of-the-watch", "chief-officer", "able-seaman")],
        "ab_uk": ("able-seaman",),
        "pattern": r"/en/offer/([0-9a-f-]{36})",
        "base": "https://www.deckilo.com",
        "title_attr": "offer-title",   # в ссылке вся карточка; название — <span data-testid="offer-title" title=…>
        "new_only": "New",        # только карточки с меткой «New» (свежие; старые висят там месяцами)
    },
    # 17.12.2026: TOS People (Нидерланды, jobs.tospeople.com) — оффшор (AHTS/PSV DP2, FSIV, ERRV), буксиры, дредеры;
    # много береговых (по-нидерландски) и «экипаж на PSV» — должности в кратком описании карточки (`wanted_full`).
    # Старые объявления висят месяцами — номера растут, берём только новые (SEQUENTIAL). robots.txt разрешает всё.
    "jobs.tospeople.com": {
        "pages": [f"https://jobs.tospeople.com/en?page={p}" for p in (1, 2, 3)],
        "pattern": r"/en/job-posting/(\d+)/",
        "base": "https://jobs.tospeople.com",
        "title_tag": "span",      # первый <span> карточки — название; дальше место, раздел и краткое описание
        "wanted_full": True,      # должность ищем во всей карточке (название + описание)
        "company": "TOS",
    },
    # 17.12.2026: Rynda Crewing (crewing.rynda.io) — доска крюингов (в основном Россия/СНГ, торговый флот, бывают
    # DPO/OOW), судно и дата посадки в адресе вакансии; robots.txt разрешает /en/jobs. Две серии номеров (свои ~800 и
    # импортированные «ext» ~53000), поэтому не SEQUENTIAL: при подключении всё висящее помечается виденным, дальше — только новые.
    "crewing.rynda.io": {
        "pages": [f"https://crewing.rynda.io/en/jobs/{r}"
                  for r in ("dpo-dynamic-positioning-operator", "officer-of-the-watch-oow", "second-officer",
                            "third-officer", "chief-officer")],
        "pattern": r"/en/jobs/[a-z0-9-]+-(\d+)$",
        "base": "https://crewing.rynda.io",
        "slug_title": r"/en/jobs/([a-z0-9-]+)-\d+$",   # «second-officer-crude-oil-tanker-23-december-2026»
        "clean": r"\s+Ext$",
    },
    "deltamarinecrewing.nl": {    # Delta Marine Crewing (Нидерланды): оффшор, CTV, 3rd Officer/JDPO
        "pages": ["https://deltamarinecrewing.nl/en/category/vacatures-en/"],
        "pattern": r"deltamarinecrewing\.nl/en/([a-z0-9-]{12,})/?$",
        "base": "https://deltamarinecrewing.nl",
        "offshore": True,
    },
    "balticcareer.eu": {          # BalticCareer (крюинг): 2nd Officer / DPO на DSV, танкеры, круизные
        "pages": ["https://balticcareer.eu/jobs/"],
        "pattern": r"balticcareer\.eu/jobs/([\w-]+)/?$",
        "base": "https://balticcareer.eu",
        "clean": r"(?i)\s*balticcareer\s+posted.*$",   # в ссылке после названия идёт «BalticCareer Posted 5 minutes ago»
    },
    # --- добавлены 08.12.2026 (проверены зондом на серверах GitHub) ---
    "atlasnextwave.com": {        # Atlas NextWave: оффшор/марин, есть «(UK Work Permit)» и Chief Officer DPO
        "pages": ["https://atlasnextwave.com/jobs/job-category/offshore-marine/"]
                 + [f"https://atlasnextwave.com/jobs/job-category/offshore-marine/page/{n}/" for n in (2, 3, 4)],
        "pattern": r"atlasnextwave\.com/job/([\w-]+)/?$",
        "base": "https://atlasnextwave.com",
        "clean": r"(?<=\d{4})\s.*$",   # в ссылке после «страна • тип • дата» идёт описание — убираем
        "offshore": True,
    },
    "spinnaker-global.com": {     # Spinnaker (UK): в основном береговые, но бывают морские офицеры
        "pages": ["https://spinnaker-global.com/jobseekers/search/"]
                 + [f"https://spinnaker-global.com/jobseekers/search/page/{n}/" for n in (2, 3)],   # новые — вверху
        "pattern": r"spinnaker-global\.com/job/(\d+-[\w-]+?)/?$",
        "base": "https://spinnaker-global.com",
        "slug_title": True,       # текст ссылки — «View Job», название берём из адреса
        "clean": r"^\d+\s+|\s+\d+$",   # «96060 Chief Officer Dp2 Psv 96060» → «Chief Officer Dp2 Psv»
    },
}

# Для площадок с marine_only: вакансия берётся, только если в ней есть морское слово
MARINE_WORDS = ["vessel", "ship", "marine", "maritime", "offshore", "seafarer", "deck officer", "psv", "sov",
                "ctv", "tug", "seaman", "sdpo", "jdpo", "ahts", "fpso", "dp2", "dp1", "dp3", "mpsv", "osv", "wind farm"]


# Тексты ссылок, которые не являются названием вакансии
JUNK_TITLES = {"details & apply", "details", "apply", "view", "view & apply »", "view & apply",
               "read more", "more", "подробнее"}
# На этих сайтах у вакансий номера идут по порядку: новая вакансия = номер больше прежних
SEQUENTIAL = {"crewell", "gloap.net", "ariacrew.com", "ukrcrewing", "seajobs.ru", "seacareer.com", "maritime-union.com",
              "crewlinker.com", "rigzone.com", "seafarerjobs.com",
              "northstarshipping.co.uk", "ainostri.ro", "findseajobs.com", "jobs.tospeople.com",
              "bourbonoffshore.com", "kuokmaritime.com", "spinnaker-global.com"}


CDATA_RE = re.compile(r"<!\[CDATA\[|\]\]>")


def rss_item(item):
    """Один <item> RSS → (ссылка, название) для <a>. Описание кладём в PAGE_TEXT — это полный текст вакансии
    (зарплата, UK, «без оффшорного опыта»), страницу потом открывать не нужно (у jobatsea она отдаёт 403)."""
    def tag(name):
        m = re.search(rf"<{name}\b[^>]*>(.*?)</{name}>", item, re.S)
        return CDATA_RE.sub("", m.group(1)).strip() if m else ""
    link = html.unescape(tag("link"))
    desc = tag("description")
    if link and desc:
        text = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(desc)))
        PAGE_TEXT[link] = re.sub(r"\s+", " ", text).strip()
    return html.escape(link, quote=True), tag("title")


SEEN_NOW = set()      # seen.json текущего запуска (заполняет main) — чтобы не открывать одну вакансию AB дважды
AB_CHECKED = set()    # «ab|<id>»: вакансии AB, которые уже открывали (main кладёт их в seen.json)
AB_BUDGET = 12        # сколько новых вакансий AB открывать за запуск


def ab_uk_inside(site, page, job_id, title, url):
    """Раздел «AB / Deck Ratings» (ключ SITES ab_uk — части адресов таких разделов): в названии часто только
    «Able Seaman» или «Offshore Crew Vacancies», а UK permit — внутри. Новую вакансию раздела открываем один раз
    и берём, только если в тексте есть и AB/матрос, и UK permit / визовая поддержка
    (владелец 15.12.2026: «AB с UK пермитом — тщательнее»; «без permit — это ошибка»)."""
    global AB_BUDGET
    mark = f"ab|{job_id}"
    if (not any(p in page for p in site.get("ab_uk", ())) or mark in SEEN_NOW or mark in AB_CHECKED
            or AB_BUDGET <= 0):
        return False
    AB_BUDGET -= 1
    AB_CHECKED.add(mark)
    return bool(deep_uk_check(url)) and bool(UK_RANK_RE.search(title + " " + PAGE_TEXT.get(url, "")))


def entry_in_text(title, text):
    """Вакансия палубного офицера, у которой «вход в оффшор» виден только в описании:
    DP Trainee / JDPO / DP Induction или «без оффшорного опыта», cross-over, программа стажёров.
    Возвращает найденные слова («no offshore experience») или ''."""
    if not text or not DEEP_RANK_RE.search(title):
        return ""
    low = text.lower()
    hit = next((w for w in JUNIOR_DP_WORDS if w in low), "")
    m = match.ENTRY_RE.search(text)
    return hit or (m.group(0).lower() if m else "")


def get_site(name):
    """Собирает вакансии с сайта из SITES: ищет ссылки по шаблону и фильтрует по словам."""
    site = SITES[name]
    jobs, ids, bad = [], set(), 0
    for page in site["pages"]:
        resp = http_get(page, timeout=30)
        if resp.status_code >= 400:   # 403/503 раньше выглядели как «работает, 0 вакансий»
            bad += 1
            continue
        html = resp.text
        if site.get("untemplate"):   # careers-page.com: список внутри <template> — BeautifulSoup не отдаёт его текст
            html = re.sub(r"</?template[^>]*>", "", html)
        if site.get("rss"):   # RSS-лента → обычные ссылки <a>; описание вакансии запоминаем как её полный текст
            html = "".join('<a href="%s">%s</a>' % rss_item(it) for it in re.findall(r"<item\b.*?</item>", html, re.S))
        anchors = BeautifulSoup(html, "html.parser").find_all("a", href=True)
        for a in anchors:
            m = re.search(site["pattern"], a["href"])
            title = a.get_text(" ", strip=True)
            if m and site.get("slug_title"):   # True — название из номера в адресе, строка — свой шаблон
                sm = re.search(site["slug_title"], a["href"]) if isinstance(site["slug_title"], str) else m
                title = (sm or m).group(1).replace("-", " ").strip().title()
            if m and not title and site.get("slug_fallback"):   # карточка-картинка без текста: должность из адреса
                sm = re.search(site["slug_fallback"], a["href"])
                title = " ".join(w.upper() if w in ("dpo", "sdpo", "jdpo") else w if w[0].isdigit() else w.capitalize()
                                 for w in sm.group(1).split("-")) if sm else ""
            if m and site.get("title_tag") and a.find(site["title_tag"]):   # в ссылке и название, и описание
                title = a.find(site["title_tag"]).get_text(" ", strip=True)
            if m and site.get("card_title") and a.find_parent(site["card_title"]):
                parts = a.find_parent(site["card_title"]).get_text("|", strip=True).split("|")
                title = parts[0] + (f" · Joining {parts[parts.index('Joining Date:') + 1]}"
                                    if "Joining Date:" in parts[:-1] else "")
            if m and site.get("title_attr"):   # deckilo: название в атрибуте title, без метки «New»
                el = a.find(attrs={"data-testid": site["title_attr"]})
                title = (el.get("title") or el.get_text(" ", strip=True)) if el else title
            if m and site.get("new_only") and not a.find(string=re.compile(r"^\s*%s\s*$" % site["new_only"])):
                continue           # без метки «New» — вакансия висит давно (владелец: не старше 2 дней)
            if site.get("clean"):
                title = re.sub(site["clean"], "", title)
            if (not m or not title or title.lower() in JUNK_TITLES
                    or title.lower() in site.get("skip_titles", ()) or title.lower().startswith("read more about")):
                continue
            job_id = f"{name}-{m.group(1)}"
            # Ищем слова и в тексте ссылки, и в самом адресе (там часто есть должность)
            where = (title + " " + a["href"].replace("-", " ")).lower()
            url = a["href"] if a["href"].startswith("http") else site["base"] + a["href"]
            if job_id in ids:
                continue
            if not (site.get("digest") or wanted((a.get_text(" ", strip=True) if site.get("wanted_full") else title)
                                                 + " " + a["href"].replace("-", " "),
                                                 uk_site=bool(site.get("uk_note")))
                    or (site.get("offshore") and THIRD_RE.search(where))):   # 3rd Officer на оффшорном сайте
                entry = entry_in_text(title, PAGE_TEXT.get(url, ""))   # 3rd Officer и т.п. — но вход в оффшор
                if entry:
                    title += f" (в описании: {entry})"
                elif ab_uk_inside(site, page, job_id, title, url):
                    title += " (в описании: UK permit)"
                else:
                    continue
            if site.get("marine_only") and not any(w in where for w in MARINE_WORDS):
                continue
            ids.add(job_id)
            img = a.find("img", alt=True) if site.get("title_attr") else None   # deckilo: логотип агентства = компания
            jobs.append({"id": job_id, "title": title, "url": url,
                         "company": (img["alt"].strip() if img else "") or site.get("company", "")})
    if bad == len(site["pages"]):
        raise ValueError(f"сайт не открывается (ответ {resp.status_code})")
    return jobs


# ---------- LinkedIn ----------
# Открытая страница поиска вакансий LinkedIn (без входа в аккаунт), вакансии за последнюю неделю, весь мир.
# LinkedIn может не отвечать серверам GitHub — тогда источник просто пропускается.
LINKEDIN_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
# LinkedIn отвечает «слишком часто» (429), если задать много вопросов подряд, и быстро запоминает сервер,
# который спрашивает часами (зонд 08.12.2026). Поэтому LinkedIn опрашивает отдельная задача linkedin.yml
# раз в час на новом сервере (linkedin.py → linkedin_cache.json), а бот берёт вакансии из этого файла.
# Зонд 09.12.2026: гостевой поиск LinkedIn не понимает кавычки — «Junior DPO» давал вакансии по защите данных,
# «DP Operator» и «Dynamic Positioning Officer/Operator» — заводских операторов и кадровиков. Заменены на запросы
# с типом судна / DP2, которые реально дают палубных офицеров (2nd Officer DPO, Third Officer DPO, DPO - OOW).
LINKEDIN_QUERIES = ['Junior DPO vessel', '"DP Trainee"', '"2nd Officer" offshore', '"Chief Officer" offshore vessel',
                    '2nd Officer DP2', 'Third Officer DP2', '"Third Officer" offshore', '"Chief Mate" offshore',
                    'Deck Officer DP2', '"2nd Officer" DPO', '"Second Mate" DP', '"Junior Officer" offshore',
                    '"Chief Officer" DPO', 'deck officer DP vessel offshore', '2nd Officer SOV', '"Second Officer" vessel',
                    'Deck Officer offshore wind', '"Deck Officer" offshore',
                    'Chief Officer AHTS', '2nd Officer AHTS anchor handling', 'Chief Officer DSV',
                    '2nd Officer CSOV', 'Deck Officer construction vessel subsea', 'Chief Officer ERRV',
                    'Deck Officer drillship', 'Chief Officer seismic vessel', 'Officer well intervention vessel',
                    'Chief Officer non DP', 'Officer non-DP AHTS',
                    # турецкий оффшор (17.12.2026, просьба владельца): Sakarya / Чёрное море
                    'Deck Officer offshore Turkey', 'DPO Black Sea vessel',
                    # Западная Африка и Каспий (17.12.2026, просьба владельца; только оффшор)
                    'DPO West Africa vessel', '2nd Officer Nigeria offshore', 'Officer Angola offshore vessel',
                    'DPO Caspian', 'Deck Officer Azerbaijan offshore', 'Officer Kazakhstan vessel Caspian',
                    # где набирать DP-часы (17.12.2026, владелец меняет флот: 2/O, 3/O, стажёр DPO)
                    'Trainee DPO', '3rd Officer DPO', 'Junior Officer DP vessel', 'DP trainee offshore vessel']
LINKEDIN_PER_RUN = 3   # если вызвать fetch_linkedin() без списка запросов
LINKEDIN_PAUSE = 12    # секунд между запросами
LINKEDIN_CACHE = Path("linkedin_cache.json")   # пишет linkedin.py (задача linkedin.yml)
# DP Basic / Induction / Trainee часто написаны не в названии, а внутри вакансии. Поэтому у палубных
# вакансий с неподходящим названием бот открывает описание и ищет там эти слова (понемногу за проверку).
LINKEDIN_JOB_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/"
LINKEDIN_DECK_RE = re.compile(r"officer|\bmate\b|\bdeck|\bdp\b|dynamic pos|trainee|cadet|navigat|offshore|vessel|"
                              r"seafarer|marine crew", re.I)
LINKEDIN_CHECKED_FILE = Path("linkedin_checked.json")   # какие описания уже открывали (пишет сам бот)
LINKEDIN_DEEP_PER_RUN = 4


def linkedin_deep(job_id, state):
    """Открывает описание вакансии и возвращает найденное слово («dp basic», «dp induction»...) или ''."""
    if job_id in state["checked"] or state["left"] <= 0:
        return ""
    state["left"] -= 1
    time.sleep(LINKEDIN_PAUSE / 2)
    r = http_get(LINKEDIN_JOB_URL + job_id, timeout=30)
    if r.status_code != 200:
        state["left"] = 0    # LinkedIn не отдаёт описания — в эту проверку больше не пробуем
        return ""
    state["checked"].append(job_id)
    low = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True).lower()
    return next((w for w in JUNIOR_DP_WORDS if w in low), "")


# «Second Officer», «Chief Officer» бывают и не морскими (охрана, банки, авиация). Если в названии
# и компании нет морских слов — открываем описание и проверяем, что вакансия действительно на судно.
LINKEDIN_MARINE_RE = re.compile(r"stcw|vessel|\bships?\b|shipboard|seafar|\bcoc\b|certificate of competenc|offshore|"
                                r"maritime|\bmarine\b|nautical|bridge watch|\bdp[123]?\b|tanker|bulk carrier|cargo", re.I)


# Слова в описании, по которым вакансия считается оффшорной / с DP
LINKEDIN_OFFSHORE_RE = re.compile(r"\boffshore\b|\bpsv\b|\bahts\b|\bosv\b|\bmpsv\b|\bdsv\b|\bc?sov\b|\bdp[ -]?[123]\b|"
                                  r"dynamic positioning|\bs?dpo\b|anchor handling|subsea|wind ?farm|jack-?up|"
                                  r"drill ?ship|\bfpso\b|pipe ?lay|cable ?lay|walk to work|\bw2w\b", re.I)


def linkedin_kind(job_id, state):
    """По описанию вакансии: 'o' — оффшор/DP, 'm' — морская, но не оффшор, '' — не морская.
    None — проверить сейчас не удалось (попробуем в следующую проверку)."""
    if job_id in state["kind"]:
        return state["kind"][job_id]
    if state["left"] <= 0:
        return None
    state["left"] -= 1
    time.sleep(LINKEDIN_PAUSE / 2)
    r = http_get(LINKEDIN_JOB_URL + job_id, timeout=30)
    if r.status_code != 200:
        state["left"] = 0
        return None
    text = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
    state["kind"][job_id] = "o" if LINKEDIN_OFFSHORE_RE.search(text) else "m" if LINKEDIN_MARINE_RE.search(text) else ""
    return state["kind"][job_id]


# «DPO» на LinkedIn — чаще всего Data Protection Officer, такие вакансии отбрасываем
LINKEDIN_SKIP_RE = re.compile(r"data protection|privacy|gdpr|datenschutz|donn[ée]es|legal|compliance|lawyer"
                              r"|airline|aircraft|aviation|pilot|flight|airbus|boeing", re.I)   # и лётные «First/Second Officer»
# SDPO в разделе LinkedIn не нужен (кроме случаев, когда это вакансия старпома или 2-го помощника: «CO/SDPO»)
LINKEDIN_SDPO_RE = re.compile(r"sdpo|senior dp", re.I)
LINKEDIN_CARDS = []   # вакансии LinkedIn с нужными должностями за проверку — для справочника крюингов
# Названия, которые бывают только морскими. «Second/Chief Officer» сюда не входят — их проверяем отдельно.
LINKEDIN_SURE = ["chief mate", "first mate", "1st mate", "second mate", "2nd mate",
                 "jdpo", "dynamic position", "dp operator"]


def get_linkedin():
    """Вакансии LinkedIn из linkedin_cache.json (его пишет linkedin.py раз в час на отдельном сервере)."""
    LINKEDIN_CARDS.clear()
    try:
        cache = json.loads(LINKEDIN_CACHE.read_text())
    except Exception:
        raise RuntimeError("нет linkedin_cache.json — задача linkedin.yml ещё не отработала")
    age = datetime.now(timezone.utc) - datetime.fromisoformat(cache["ok"])
    if age > timedelta(hours=12):
        raise RuntimeError(f"LinkedIn не отвечал {age.total_seconds() // 3600:.0f} ч")
    LINKEDIN_CARDS.extend(cache.get("cards", []))
    return cache.get("jobs", [])


# Официальные API досок вакансий UK (12.12.2026, владелец: «найди легальный способ»). Работают, только если
# владелец завёл бесплатные ключи и положил их в секреты GitHub: ADZUNA_APP_ID + ADZUNA_APP_KEY
# (developer.adzuna.com), REED_API_KEY (reed.co.uk/developers). Нет ключей — источника просто нет.
# У Adzuna бесплатный лимит маленький, поэтому спрашиваем не чаще раза в 3 часа (кэш — jobapi_cache.json).
JOBAPI_QUERIES = ["chief officer vessel", "second officer vessel", "deck officer", "chief mate",
                  "dynamic positioning", "DPO offshore", "able seaman", "offshore mate"]
JOBAPI_CACHE = Path("jobapi_cache.json")
JOBAPI_EVERY = timedelta(hours=3)


def jobapi_keys():
    return {k: os.environ.get(k, "") for k in ("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "REED_API_KEY")}


def jobapi_take(title, desc, url):
    """Морская ли вакансия и нужна ли владельцу (по названию и короткому описанию из API)."""
    text = f"{title} {desc}"
    if not LINKEDIN_MARINE_RE.search(text):
        return False      # «Chief Officer» в банке, «Deck Officer» в порту без судна и т.п.
    PAGE_TEXT[url] = re.sub(r"\s+", " ", desc).strip()
    return wanted(title) or wanted(text) and bool(re.search(r"officer|mate|\bdpo\b|seaman|\bab\b|deck", title, re.I))


def fetch_jobapi():
    keys, jobs, errors, ids = jobapi_keys(), [], [], set()

    def add(jid, title, url, company, desc):
        if jid not in ids and url and jobapi_take(title, desc, url):
            ids.add(jid)
            jobs.append({"id": jid, "title": title, "url": url, "company": company, "desc": desc[:600]})

    if keys["ADZUNA_APP_ID"] and keys["ADZUNA_APP_KEY"]:
        for q in JOBAPI_QUERIES:
            try:
                r = http_get("https://api.adzuna.com/v1/api/jobs/gb/search/1", timeout=30, params={
                    "app_id": keys["ADZUNA_APP_ID"], "app_key": keys["ADZUNA_APP_KEY"], "what": q,
                    "results_per_page": 50, "max_days_old": 7, "sort_by": "date", "content-type": "application/json"})
                r.raise_for_status()
                for x in r.json().get("results", []):
                    add(f"api-adz-{x.get('id')}", x.get("title", ""), x.get("redirect_url", ""),
                        (x.get("company") or {}).get("display_name", ""), x.get("description", ""))
            except Exception as e:
                errors.append(f"Adzuna «{q}»: {str(e)[:80]}")
    if keys["REED_API_KEY"]:
        for q in JOBAPI_QUERIES:
            try:
                r = http_get("https://www.reed.co.uk/api/1.0/search", timeout=30, auth=(keys["REED_API_KEY"], ""),
                             params={"keywords": q, "resultsToTake": 100})
                r.raise_for_status()
                for x in r.json().get("results", []):
                    add(f"api-reed-{x.get('jobId')}", x.get("jobTitle", ""), x.get("jobUrl", ""),
                        x.get("employerName", ""), x.get("jobDescription", ""))
            except Exception as e:
                errors.append(f"Reed «{q}»: {str(e)[:80]}")
    return jobs, errors


def get_jobapi():
    """Вакансии из API Adzuna / Reed (UK) — из кэша, обновление раз в 3 часа."""
    try:
        cache = json.loads(JOBAPI_CACHE.read_text())
    except Exception:
        cache = {}
    fresh = cache.get("ok") and datetime.now(timezone.utc) - datetime.fromisoformat(cache["ok"]) < JOBAPI_EVERY
    if not fresh:
        jobs, errors = fetch_jobapi()
        if errors and not jobs:
            raise RuntimeError("; ".join(errors[:3]))
        cache = {"ok": datetime.now(timezone.utc).isoformat(), "jobs": jobs}
        JOBAPI_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
    for j in cache.get("jobs", []):
        PAGE_TEXT.setdefault(j["url"], j.get("desc", ""))
    return [{k: v for k, v in j.items() if k != "desc"} for j in cache.get("jobs", [])]


# Поиск в интернете через Tavily (16.12.2026, владелец: «чтобы бот сам искал в интернете»). Бесплатно 1000 поисков
# в месяц без карты (app.tavily.com), ключ — секрет TAVILY_API_KEY. Нет ключа — источника нет.
# Лимит: раз в 3 часа по 4 запроса по кругу, не больше 30 в день и 950 в месяц (кэш — websearch_cache.json).
# Берём только страницы одной вакансии (не «1 234 Chief Officer jobs»), опубликованные за последние 2 дня.
WEB_QUERIES = [   # без оффшорного Chief Officer / Chief Mate (16.12.2026, владелец: «чифа в оффшор можно не искать»)
    "trainee DPO vacancy DP logbook", "3rd officer JDPO vacancy offshore", "DP sea time trainee deck officer vacancy",   # DP-часы, 17.12.2026
    "2nd officer DPO offshore vacancy", "junior DPO offshore seafarer job", "able seaman AB UK work permit seafarer job",
    "third officer DPO offshore seafarer job", "DP trainee deck officer vacancy", "2nd officer UK work permit vessel",
    "second officer PSV vacancy", "able seaman UK visa sponsorship offshore", "DPO UK work permit vacancy",
    "2nd officer non-DP AHTS vacancy", "trainee DPO offshore job", "3rd officer UK work permit vessel",
    "2nd officer CSOV offshore wind vacancy", "2nd officer ERRV vacancy UK", "второй помощник DP вакансия",
    "2nd mate DP2 vessel crew vacancy", "3rd officer AHTS vacancy", "second officer DSV construction vessel vacancy",
    "junior DPO trainee vacancy North Sea", "AB UK visa sponsorship vessel crew", "3rd mate offshore supply vessel job",
    "2nd officer survey vessel vacancy", "DP induction trainee DPO vacancy", "третий помощник оффшор вакансия",
    # турецкий оффшор (17.12.2026): месторождение Sakarya, Чёрное море; турецкие названия должностей
    "2nd officer DPO offshore vessel Turkey vacancy", "DPO Black Sea offshore vessel vacancy",
    "ikinci zabit offshore gemi iş ilanı", "DP operatör gemi iş ilanı", "vardiya zabiti açık deniz destek gemisi ilan",
    # Западная Африка и Каспий (17.12.2026): только оффшор
    "2nd officer DPO West Africa vessel vacancy", "DPO Nigeria offshore vessel vacancy", "2nd officer Angola offshore vacancy",
    "junior DPO Ghana offshore vacancy", "2nd officer DPO Caspian vessel vacancy", "DPO Azerbaijan offshore vessel vacancy",
    "deck officer Kazakhstan Caspian offshore vacancy", "второй помощник Каспий оффшор вакансия",
]
WEB_CACHE = Path("websearch_cache.json")
WEB_EVERY, WEB_BATCH, WEB_DAY_MAX, WEB_MONTH_MAX = timedelta(hours=3), 4, 30, 950
WEB_SKIP_HOSTS = ["linkedin.com", "facebook.com", "instagram.com", "x.com", "twitter.com", "youtube.com",
                  "tiktok.com", "reddit.com", "t.me", "crewell.net", "indeed.com", "glassdoor.com", "glassdoor.co.uk"]
# страницы-подборки поисковиков вакансий, а не одна вакансия
WEB_LIST_RE = re.compile(r"\b\d[\d,.]*\+?\s+(?:\w+\s+){0,4}(?:jobs|vacancies|вакансий|вакансии)\b|\bjobs? (?:in|near|at) \w|"
                         r"\bjobs?\s*[-|(]|vacancies\s*[-|(]|\bjob search\b|\bhiring now\b|\bsalary\b|\bsalaries\b|"
                         r"\bhow to become\b|\bjob description\b|\bcareer guide\b|^jobs?\b|\bjobs$|\bвакансии$", re.I)


def web_hosts_skip():
    hs = {re.sub(r"^www\.", "", h) for h in re.findall(r"https?://([^/\"' ]+)", repr(SITES))}
    return (WEB_SKIP_HOSTS + sorted(hs))[:150]


def web_take(title, content, url):
    """Одна ли это вакансия на нужную владельцу должность (по заголовку и куску текста из поиска)."""
    title = re.sub(r"\s+", " ", title or "").strip()
    if not title or not url or WEB_LIST_RE.search(title):
        return False
    path = re.sub(r"^https?://[^/]+", "", url).rstrip("/")
    if not path or re.search(r"[?&](?:q|keywords?|search|what)=", url, re.I):
        return False      # главная страница сайта или выдача поиска
    text = f"{title} {content}"
    if not LINKEDIN_MARINE_RE.search(text) and not re.search(r"судн|оффшор|флот", text, re.I):
        return False
    return wanted(title)      # должность — в заголовке (иначе проходили «HSE Officer» на оффшорной стройке)


def fetch_websearch(queries, key):
    jobs, errors, since = [], [], (datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)).strftime("%Y-%m-%d")
    skip = web_hosts_skip()
    for q in queries:
        try:
            r = SESSION.post("https://api.tavily.com/search", timeout=40, headers={"Authorization": f"Bearer {key}"},
                             json={"query": q, "search_depth": "basic", "max_results": 20, "start_date": since,
                                   "include_published_date": True, "exclude_domains": skip})
            if r.status_code >= 400:
                raise ValueError(f"ответ {r.status_code}: {r.text[:80]}")
            for x in r.json().get("results", []):
                url, title, content = x.get("url", ""), x.get("title", ""), x.get("content", "") or ""
                pub = (x.get("published_date") or "")[:10]
                if pub and pub < since:
                    continue
                if web_take(title, content, url):
                    jid = "web-" + hashlib.md5(url.encode()).hexdigest()[:12]
                    host = re.sub(r"^(?:https?://)?(?:www\.)?([^/]+).*", r"\1", url)
                    jobs.append({"id": jid, "title": re.sub(r"\s+", " ", title).strip()[:160], "url": url,
                                 "company": host, "desc": re.sub(r"\s+", " ", content).strip()[:600], "q": q})
        except Exception as e:
            errors.append(f"«{q}»: {str(e)[:100]}")
    return jobs, errors


def get_websearch():
    """Вакансии из поиска в интернете (Tavily) — из кэша; новые запросы раз в 3 часа в пределах бесплатного лимита."""
    key = os.environ.get("TAVILY_API_KEY", "")
    try:
        cache = json.loads(WEB_CACHE.read_text())
    except Exception:
        cache = {}
    now = datetime.now(timezone.utc)
    today, month = now.strftime("%Y-%m-%d"), now.strftime("%Y-%m")
    if cache.get("day") != today:
        cache["day"], cache["used"] = today, 0
    if cache.get("month") != month:
        cache["month"], cache["month_used"] = month, 0
    due = not cache.get("ok") or now - datetime.fromisoformat(cache["ok"]) >= WEB_EVERY
    n = min(WEB_BATCH, WEB_DAY_MAX - cache["used"], WEB_MONTH_MAX - cache["month_used"])
    if key and due and n > 0:
        i = cache.get("i", 0) % len(WEB_QUERIES)
        queries = [WEB_QUERIES[(i + k) % len(WEB_QUERIES)] for k in range(n)]
        found, errors = fetch_websearch(queries, key)
        cache["i"] = (i + n) % len(WEB_QUERIES)
        cache["used"] += n
        cache["month_used"] += n
        cache["ok"] = now.isoformat()
        old = {j["id"]: j for j in cache.get("jobs", [])}
        for j in found:
            old.setdefault(j["id"], {**j, "found": today})
        cutoff = (now - timedelta(days=MAX_AGE_DAYS)).strftime("%Y-%m-%d")
        cache["jobs"] = [j for j in old.values() if j.get("found", today) >= cutoff]
        WEB_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
        if errors and not found and len(errors) == len(queries):
            raise RuntimeError("; ".join(errors[:2]))
    for j in cache.get("jobs", []):
        PAGE_TEXT.setdefault(j["url"], j.get("desc", ""))
    return [{k: v for k, v in j.items() if k not in ("desc", "q", "found")} for j in cache.get("jobs", [])]


# Карты сайта (sitemap.xml), которые сайты сами публикуют для поисковиков, и robots.txt их разрешает
# (12.12.2026, владелец: «найди легальный способ»). Название вакансии берём из адреса, свежесть — из <lastmod>.
# OSM Thome: список вакансий на сайте грузится скриптом, а в sitemap — все вакансии (offshore AHTS/FSV/SOV, 2/O, C/O).
# Rigzone (GoogleSSLSiteMapForJobPostings) проверен — за 3 дня ни одной морской, «CO» там — штат Колорадо; не подключён.
SITEMAPS = {
    "osmthome": {"url": "https://jobs.osmthome.com/sitemap.xml", "company": "OSM Thome", "days": 3,
                 "slug": r"/jobs/\d+/([^/?#]+)"},
    # 26.12.2026: Marine Insight 360 — доска вакансий крюингов (Marine Man, Eurocrew, Armator…; похоже на crewell).
    # Страницы вакансий закрыты Cloudflare, карта сайта открыта (robots.txt разрешает), ~1500 вакансий, ~40 в день
    # на CO/2O — почти все торговые и без зарплаты в названии, поэтому берём только оффшорные (`offshore_only`):
    # «second officer on offshore support vessel», «chief officer on aht» (~1 в день)
    "marineinsight360": {"url": "https://marineinsight360.com/sitemaps/jobs.xml", "company": "Marine Insight 360",
                         "days": 2, "slug": r"/careers/([^/?#]+)", "offshore_only": True},
}


def get_sitemap(name):
    sm = SITEMAPS[name]
    r = http_get(sm["url"], timeout=40)
    if r.status_code >= 400:
        raise ValueError(f"sitemap не открывается (ответ {r.status_code})")
    since = (datetime.now(timezone.utc) - timedelta(days=sm["days"])).strftime("%Y-%m-%d")
    jobs = []
    for item in re.findall(r"<url>(.*?)</url>", r.text, re.S):
        loc, lm = re.search(r"<loc>\s*([^<\s]+)", item), re.search(r"<lastmod>\s*([^<\s]+)", item)
        if not loc or not lm or lm.group(1)[:10] < since:
            continue
        url = html.unescape(loc.group(1))
        m = re.search(sm["slug"], url)
        if not m:
            continue
        title = re.sub(r"\s+", " ", re.sub(r"[-_]+", " ", m.group(1))).strip()
        title = re.sub(r"\b2o\b", "2/O", re.sub(r"\bco\b", "C/O", title))
        # «ablebody seafarer ab offshore psv united kingdom» — AB на британском судне (нужно право работать в UK):
        # «UK» в названии → вакансия попадает в блок UK (владелец 15.12.2026: AB с UK permit — тщательнее)
        title = re.sub(r"\bunited kingdom\b", "UK", re.sub(r"\bablebody\b", "Able body", title))
        if sm.get("offshore_only") and not is_offshore(title):
            continue
        if wanted(title):
            jid = re.sub(r"\W+", "-", url.split("//", 1)[-1])[-80:]
            jobs.append({"id": f"{name}-{jid}", "title": title[:1].upper() + title[1:], "url": url,
                         "company": sm["company"]})
    return jobs


def fetch_linkedin(queries=None):
    """Спрашивает LinkedIn. Вакансии: [{'id', 'title', 'url', 'company', 'place'}], ответило запросов, всего."""
    jobs, ids, errors = [], set(), []
    LINKEDIN_CARDS.clear()
    try:
        saved = json.loads(LINKEDIN_CHECKED_FILE.read_text())
    except Exception:
        saved = []
    if isinstance(saved, list):          # старый формат файла — просто список
        saved = {"checked": saved}
    state = {"checked": saved.get("checked", []), "kind": saved.get("kind", {}), "left": LINKEDIN_DEEP_PER_RUN}
    nxt = saved.get("next", 0) % len(LINKEDIN_QUERIES)
    rotate = queries is None
    if rotate:
        queries = [LINKEDIN_QUERIES[(nxt + i) % len(LINKEDIN_QUERIES)] for i in range(LINKEDIN_PER_RUN)]
    asked, answered = 0, 0
    for n, q in enumerate(queries):
        if n:
            time.sleep(LINKEDIN_PAUSE)   # не частим
        r = http_get(LINKEDIN_URL, timeout=30,
                         params={"keywords": q, "location": "Worldwide", "geoId": "92000000",
                                 "f_TPR": "r604800", "sortBy": "DD", "start": 0})   # за неделю, новые сверху
        if r.status_code != 200:
            errors.append(str(r.status_code))
            if r.status_code == 429 and rotate:
                print(f"LinkedIn: «слишком часто» на запросе {q} — продолжу в следующую проверку")
                break
            asked += 1
            print(f"LinkedIn: {q} → {r.status_code}")
            if r.status_code == 429:
                time.sleep(LINKEDIN_PAUSE * 3)   # переждать
            continue
        asked += 1
        answered += 1
        for card in BeautifulSoup(r.text, "html.parser").find_all("li"):
            a = card.find("a", href=re.compile(r"/jobs/view/"))
            m = re.search(r"/jobs/view/(?:[^/?]*-)?(\d+)", a["href"]) if a else None
            if not m:
                continue
            text = lambda tag, cls: (lambda x: x.get_text(" ", strip=True) if x else "")(
                card.find(tag, class_=re.compile(cls)))
            title = text("h3", "title") or a.get_text(" ", strip=True)
            company, place = text("h4", "subtitle"), text("span", "location")
            job_id = "linkedin-" + m.group(1)
            where = (title + " " + company).lower()
            if job_id in ids or not title or LINKEDIN_SKIP_RE.search(where):
                continue
            tm = card.find("time")   # дата публикации на LinkedIn: старше MAX_AGE_DAYS (2 дня) — не берём (владелец 12.12.2026)
            if tm and re.fullmatch(r"\d{4}-\d\d-\d\d", tm.get("datetime") or "") and \
                    tm["datetime"] < (datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)).strftime("%Y-%m-%d"):
                continue
            if LINKEDIN_SDPO_RE.search(title) and not any(w in title.lower() for w in CO_WORDS + SO_WORDS):
                continue
            if not wanted(title):
                # Название не подошло — у палубных вакансий смотрим описание: нет ли там DP Basic / Induction / Trainee
                if not LINKEDIN_DECK_RE.search(where) or NON_DECK_RE.search(title):
                    continue
                try:
                    hit = linkedin_deep(m.group(1), state)
                except Exception as e:
                    print(f"LinkedIn: не открылось описание {m.group(1)}: {e}")
                    hit = ""
                if not hit:
                    continue
                title += f" ({hit.upper().replace('BASIC', 'Basic').replace('INDUCTION', 'Induction').replace('TRAINEE', 'Trainee')} — в описании)"
            # Раздел LinkedIn — только DP и оффшор. Обычные Chief Mate / Second Officer торгового
            # и круизного флота не берём.
            low_t = title.lower()
            dp_title = bool(is_junior_dp(title) or re.search(r"dynamic position|dp operator|\bdp[ -]?[123]\b", low_t)
                            or ("dpo" in low_t and (re.search(r"officer|mate", low_t)
                                                    or any(w in where for w in MARINE_WORDS))))
            if "dpo" in low_t and not dp_title:
                continue                         # голое «DPO» без морских слов — почти всегда защита данных
            if not dp_title and not is_offshore(title + " " + company):
                try:
                    kind = linkedin_kind(m.group(1), state)   # смотрим описание вакансии
                except Exception as e:
                    print(f"LinkedIn: не открылось описание {m.group(1)}: {e}")
                    kind = None
                if kind != "o":
                    continue
            # В справочник крюингов идут компании только с нужными должностями — теми же, что в списке
            if company:
                h4 = card.find("h4", class_=re.compile("subtitle"))
                link = h4.find("a", href=True) if h4 else None
                LINKEDIN_CARDS.append({"id": m.group(1), "company": company, "title": title, "place": place,
                                       "link": link["href"].split("?")[0] if link else ""})
            ids.add(job_id)
            jobs.append({"id": job_id, "title": " · ".join(x for x in [title, company, place] if x),
                         "url": "https://www.linkedin.com/jobs/view/" + m.group(1),
                         "company": company, "place": place})
    try:
        LINKEDIN_CHECKED_FILE.write_text(json.dumps({
            "next": (nxt + asked) % len(LINKEDIN_QUERIES) if rotate else nxt,
            "checked": state["checked"][-3000:],
            "kind": dict(list(state["kind"].items())[-3000:])}))
    except Exception as e:
        print(f"LinkedIn: не сохранил список проверенных описаний: {e}")
    return jobs, answered, len(queries)


def fingerprint(text):
    """«Отпечаток» текста вакансии: одинаков у одного и того же поста в разных каналах.
    Убираем ссылки, @имена, эмодзи и знаки — оставляем буквы и цифры."""
    t = re.sub(r"https?://\S+|@\w+", " ", text.lower())
    t = re.sub(r"[^\w]+", " ", t).strip()
    if len(t) < 60:  # слишком короткий текст — легко спутать разные вакансии
        return None
    return "fp-" + hashlib.md5(t[:300].encode()).hexdigest()[:16]


# Самый большой номер поста, увиденный в каждом канале за эту проверку
LAST_POST = {}
# Все посты, прочитанные в каналах за эту проверку (для справочника крюингов)
ALL_POSTS = {}
# Пересланные посты: канал → [(номер поста, из какого канала переслан)] — для поиска новых каналов
FORWARDS = {}
JOIN_EXTRA = 0     # join_now.txt со строкой «extra=N» — разово ещё N вступлений сегодня сверх 3
JOIN_NOW = False   # join_now.txt: второй аккаунт вступает в подходящие группы сразу (discover.join_now)
LINKS = {}         # канал → [(номер поста, скрытая ссылка-приглашение t.me/+…)] — для discover (закрытые группы)
# До какого номера поста листать канал назад (если сегодня канал уже читали)
STOP_AT = {}


def num(job_id):
    """Номер вакансии/поста из её id (последнее число)."""
    nums = re.findall(r"\d+", job_id)
    return int(nums[-1]) if nums else 0


def today_start():
    """Начало текущих суток по времени Батуми."""
    now = datetime.now(LOCAL_TZ)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def get_channel(name, max_pages=6):
    """Читает посты публичного канала (веб-страница t.me/s/ИМЯ) за сегодняшний день.
    Страница показывает ~20 последних постов, поэтому листаем назад, пока не дойдём до вчера."""
    url = f"https://t.me/s/{name}"
    messages = []
    for _ in range(max_pages):
        html_page = http_get(url, timeout=30).text
        page = BeautifulSoup(html_page, "html.parser").select("div.tgme_widget_message[data-post]")
        if not page:
            break
        messages += page
        times = [t["datetime"] for t in BeautifulSoup(html_page, "html.parser").select("time[datetime]")]
        oldest_time = min((datetime.fromisoformat(t) for t in times), default=None)
        if oldest_time is None or oldest_time < today_start():
            break
        if STOP_AT.get(name) and min(num(m["data-post"]) for m in page) <= STOP_AT[name]:
            break  # дальше — посты, которые бот уже видел
        url = f"https://t.me/s/{name}?before={min(num(m['data-post']) for m in page)}"
    if not messages:
        raise ValueError("у канала нет открытой веб-страницы или он закрытый")
    LAST_POST[f"tg:{name}"] = max(num(m["data-post"]) for m in messages)
    jobs, ids = [], set()
    for msg in messages:
        post = msg["data-post"]  # вида "имя/12345"
        box = msg.select_one("div.tgme_widget_message_text")
        photos = post_photos(msg)
        if (not box and not photos) or post in ids:
            continue
        ids.add(post)
        text = box.get_text("\n", strip=True) if box else ""
        if photos and not wanted(text):
            t = msg.select_one("a.tgme_widget_message_date time[datetime]") or msg.select_one("time[datetime]")
            if t and datetime.fromisoformat(t["datetime"]) >= today_start():
                text = with_ocr(text, [(f"tg:{post}#{i}", lambda u=u: http_get(u, timeout=30).content, "image")
                                       for i, u in enumerate(photos[:OCR_PER_POST])])
        if not text:
            continue
        ALL_POSTS.setdefault(name, []).append((num(post), text))
        for a in (box.select("a[href]") if box else []):   # скрытые ссылки-приглашения в закрытые группы (t.me/+…)
            if re.search(r"t\.me/(?:\+|joinchat/)", a["href"]):
                LINKS.setdefault(name, []).append((num(post), a["href"]))
        fwd = msg.select_one("a.tgme_widget_message_forwarded_from_name[href]")
        m = re.search(r"t\.me/([A-Za-z]\w{3,31})", fwd["href"]) if fwd else None
        if m:
            FORWARDS.setdefault(name, []).append((num(post), m.group(1)))
        if wanted(text):
            t = msg.select_one("a.tgme_widget_message_date time[datetime]") or msg.select_one("time[datetime]")
            jobs.append({
                "id": "tg-" + post,
                "title": text[:1500] + ("…" if len(text) > 1500 else ""),
                "found": [k for k in KEYWORDS if k in text.lower()],
                "url": "https://t.me/" + post,
                "fp": fingerprint(text),
                "date": datetime.fromisoformat(t["datetime"]).isoformat() if t else None,
            })
    jobs.sort(key=lambda j: num(j["id"]), reverse=True)  # новые сверху
    return jobs


OCR_PER_POST = 2     # картинок с одного поста (альбом)
OCR_MARK = "🖼 С картинки:"
PHOTO_URL_RE = re.compile(r"background-image:\s*url\(['\"]?([^'\")]+)")


def post_photos(msg):
    """Ссылки на картинки поста на веб-странице канала (фото и альбомы)."""
    out = []
    for a in msg.select("a.tgme_widget_message_photo_wrap[style]"):
        m = PHOTO_URL_RE.search(a["style"])
        if m and m.group(1).startswith("https://"):
            out.append(m.group(1))
    return out


def with_ocr(text, items):
    """Добавляет к тексту поста распознанный текст вложений [(ключ, скачать, "image"/"pdf")]."""
    try:
        got = [ocr.text_for(key, fetch, kind) for key, fetch, kind in items]
    except Exception as e:
        print(f"OCR: {e}")
        return text
    got = "\n".join(g for g in got if g)
    return (text + "\n" if text else "") + f"{OCR_MARK}\n{got}" if got else text


def get_user_channel(name):
    """Группа или канал без веб-страницы — читает под аккаунтом владельца (tguser.py), за сегодня."""
    import tguser
    msgs = tguser.messages(name, today_start(), STOP_AT.get(name, 0))
    if msgs:
        LAST_POST[f"tg:{name}"] = max(m[0] for m in msgs)
    jobs = []
    for mid, text, when, fwd in msgs:
        post = f"{name}/{mid}"
        link = f"https://t.me/c/{name[2:]}/{mid}" if tguser.is_private(name) else "https://t.me/" + post
        media = tguser.MEDIA.get((name, mid))
        if media and not wanted(text):
            text = with_ocr(text, [(f"tg:{post}", lambda m=media: tguser.download(m), media.kind)])
        if not text:
            continue
        ALL_POSTS.setdefault(name, []).append((mid, text))
        if fwd:
            FORWARDS.setdefault(name, []).append((mid, fwd))
        if wanted(text):
            jobs.append({
                "id": "tg-" + post,
                "title": text[:1500] + ("…" if len(text) > 1500 else ""),
                "found": [k for k in KEYWORDS if k in text.lower()],
                "url": link,
                "fp": fingerprint(text),
                "date": when.isoformat(),
            })
    return jobs


def send(text, html_mode=False, markup=None, strict=False, loud=False):
    """Отправляет сообщение. Если Telegram его не принял — пробует разбить или упростить,
    чтобы из-за одной ошибки не пропал весь список. strict=True — не упрощать, а сообщить об ошибке."""
    data = {"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": "true"}
    if html_mode:
        data["parse_mode"] = "HTML"
    if markup:
        data["reply_markup"] = json.dumps(markup)
    if not loud:
        data["disable_notification"] = "true"   # список приходит тихо; со звуком — только срочные оповещения
    r = tg("sendMessage", data=data)
    if not r.ok and strict:
        raise RuntimeError(r.text[:200])
    if not r.ok:
        desc = r.json().get("description", r.text) if r.headers.get("content-type", "").startswith("application/json") else r.text
        print(f"Telegram не принял сообщение ({len(text)} знаков): {desc}")
        cut = text.rfind("\n\n", 0, len(text) // 2 + 1)
        if cut > 0 and len(text) > 500:          # слишком длинное — делим пополам по пустой строке
            send(text[:cut], html_mode, loud=loud)
            return send(text[cut:], html_mode, loud=loud)
        if html_mode:                            # проблема с разметкой — отправляем простым текстом
            return send(html.unescape(re.sub(r"<[^>]+>", "", text)), False, loud=loud)
        r.raise_for_status()
    global LAST_SENT
    LAST_SENT = r.json()["result"]["message_id"]
    return LAST_SENT


LAST_SENT = 0
KEEP_IDS = []   # сообщения, которые чистка чата не трогает (справочник крюингов)


def clear_chat(from_id, to_id):
    """Удаляет из чата все сообщения с номерами from_id..to_id (и бота, и ваши).
    Telegram позволяет удалять только сообщения младше 48 часов — остальные пропускаются."""
    keep = set(KEEP_IDS)
    ids = [i for i in range(max(1, from_id), to_id + 1) if i not in keep]
    for i in range(0, len(ids), 100):
        batch = ids[i:i + 100]
        try:
            r = tg("deleteMessages", json={"chat_id": CHAT_ID, "message_ids": batch})
            ok = r.json().get("ok")
        except Exception as e:
            print(f"Пакетное удаление не сработало: {e}")
            ok = False
        if not ok:
            for mid in batch:
                delete(mid)


def delete(message_id):
    try:
        tg("deleteMessage", tries=3, data={"chat_id": CHAT_ID, "message_id": message_id})
    except Exception as e:
        print(f"Не удалось удалить сообщение {message_id}: {e}")


# ---------- История: когда вакансию увидели впервые («вечные» вакансии) ----------
HISTORY_FILE = Path("history.json")   # отпечаток/ссылка → дата первого появления (пишет сам бот)
HISTORY = {}


def load_history():
    try:
        HISTORY.update(json.loads(HISTORY_FILE.read_text()))
    except Exception:
        pass


def history_keys(job, fp, tkey, words):
    """Ключи «уже видел» для истории: ссылка/отпечаток, а ещё — чтобы та же вакансия, перепощенная на другой день
    (другие ссылки, хэштеги, подпись) или на другом сайте, не считалась новой (владелец 12.12.2026: «не повторялись»):
    набор слов поста (≥ 20 слов), подробное название сайта, должность + судно + зарплата + компания."""
    keys = [fp or job["url"]]
    if len(words) >= 20:
        keys.append("w|" + hashlib.md5(" ".join(sorted(words)).encode()).hexdigest()[:16])
    if tkey:
        keys.append("t|" + tkey)
    i = summarize(job["title"])
    sal = (i.get("salary") or "").replace(" ", "")
    co = (job.get("company") or i.get("company") or "").lower().strip()
    if i.get("rank") and i.get("vessel") and re.search(r"\d{3}", sal) and co:
        keys.append("k|" + "|".join([i["rank"].lower(), i["vessel"].split(",")[0].lower(), sal, co]))
    # Перепост канала на другой день или в другом канале (@marine_vacancy, @off23_vacancy) — другой текст и подпись,
    # но те же должность, судно, ставка/контракт и посадка (владелец 17.12.2026: «это я уже видел, а стоит как новая»)
    if "t.me/" in job["url"] and i.get("rank") and i.get("vessel"):
        pay = re.sub(r"\D", "", i.get("salary") or "")
        pay = pay if len(pay) >= 3 else ""
        cut = lambda x: re.split(r"[,;]|\.\s|\s(?:joining|join|cv|contact|send)\b", (x or "").lower())[0].replace(" ", "")[:16]
        con = cut(i.get("contract"))
        if pay or con:
            keys.append("r|" + "|".join([i["rank"].lower(), i["vessel"].split(",")[0].lower(), pay, con, cut(i.get("joining"))]))
    return keys


def seen_before(job, fp, tkey, words, today):
    """Дата первого появления вакансии (самая ранняя по всем ключам) — и запоминает её под всеми ключами."""
    keys = history_keys(job, fp, tkey, words)
    first = min([HISTORY[k] for k in keys if k in HISTORY] + [today])
    for k in keys:
        HISTORY[k] = min(HISTORY.get(k, first), first)
    return first


def save_history():
    cut = (datetime.now(LOCAL_TZ) - timedelta(days=120)).strftime("%Y-%m-%d")
    keep = {k: v for k, v in HISTORY.items() if v >= cut}
    HISTORY_FILE.write_text(json.dumps(keep, separators=(",", ":")))


# ---------- Срочные оповещения о лучших вакансиях ----------
ALERT_SCORE = 85      # оценка «подходит мне», с которой вакансия приходит отдельным сообщением со звуком
ALERTS_PER_RUN = 5


def job_key(url):
    """Короткий ключ вакансии для кнопок и ссылок (тот же, что tracker.key)."""
    return hashlib.sha1(url.encode()).hexdigest()[:10]


def send_alerts(day):
    """Новые вакансии с высокой оценкой (или от компаний из списка «следить») — сразу отдельным сообщением."""
    prof, mkt = match.load_profile(), match.market(features.load_stats())
    settings = features.load_settings()
    today = datetime.now(LOCAL_TZ).date()
    classify(day)
    cands = []
    for j in day["jobs"]:
        if not j["new"] or j.get("alerted") or features.hidden_reason(j, settings, today) or is_old(j) or stale(j) \
                or offshore_chief(j):
            continue   # 📌 повтор вакансии прошлых дней и устаревшие — без звука
        ev = j["ev"] = match.evaluate(j, prof, mkt, today)
        # со звуком: высокая оценка, компания из списка или главная должность из анкеты (JDPO)
        if (ev["score"] >= ALERT_SCORE or ev["watch"] or ev.get("focus")) and not ev["blocked"] and not ev["flag"]:
            cands.append((ev["score"], j, ev))
    for score, j, ev in sorted(cands, key=lambda x: -x[0])[:ALERTS_PER_RUN]:
        why = "\n".join(ev["reasons"][:4])
        text = f"🔔 <b>Подходит тебе: {score}/100</b>\n{card_line(j)}\n\n<i>{html.escape(why)}</i>"
        k = job_key(j["url"])
        buttons = {"inline_keyboard": [[{"text": "✅ Откликнулся", "callback_data": f"ap:{k}"},
                                        {"text": "🔍 Проверить компанию", "callback_data": f"ck:{k}"}]]}
        try:
            mid = send(text, html_mode=True, loud=True, markup=buttons)
            day.setdefault("alert_ids", []).append(mid)
            j["alerted"] = True
        except Exception as e:
            print(f"Не отправил оповещение: {e}")


# ---------- Здоровье источников ----------
# health.json (пишет сам бот): для каждого источника — когда он последний раз открылся.
# Если источник, который раньше работал, не открывается 2 дня подряд — сообщаем один раз,
# а когда он заработает снова — тоже сообщаем.
HEALTH_FILE = Path("health.json")
HEALTH_DAYS = 2


def load_health():
    try:
        return json.loads(HEALTH_FILE.read_text())
    except Exception:
        return {}


def health_ok(health, key, label, today, report):
    h = health.setdefault(key, {})
    if h.get("warned"):
        report.append(f"✅ {label} — снова работает")
        h.pop("warned")
    h["ok"] = today
    h.pop("fail_since", None)


def health_fail(health, key, label, today, report):
    h = health.setdefault(key, {})
    h.setdefault("fail_since", today)
    if not h.get("ok") or h.get("warned"):
        return                     # ещё ни разу не работал (о таком уже сказано) или уже предупредили
    days = (datetime.fromisoformat(today) - datetime.fromisoformat(h["ok"])).days
    if days >= HEALTH_DAYS:
        d = h["ok"]
        report.append(f"⚠️ {label} — не открывается уже {days} дн. (последний раз работал {d[8:10]}.{d[5:7]})")
        h["warned"] = True


# ---------- Список вакансий за день ----------
DAY_FILE = Path("day.json")
LOCAL_TZ = timezone(timedelta(hours=4))   # время Батуми
LIST_EVERY = timedelta(minutes=45)        # как часто обновлять список
MAX_LEN = 3800                            # лимит Telegram — 4096 знаков на сообщение


def load_day():
    if DAY_FILE.exists():
        return json.loads(DAY_FILE.read_text())
    return {"date": "", "jobs": [], "msg_ids": [], "last_list": ""}


def save_day(day):
    for j in day["jobs"]:              # оценка пересчитывается при каждом показе — в файл не пишем
        for k in ("ev", "score"):
            j.pop(k, None)
    DAY_FILE.write_text(json.dumps(day, ensure_ascii=False, indent=0))


def short(text, limit=160):
    """Первая содержательная строка поста — для краткого списка."""
    for line in text.splitlines():
        line = line.strip(" -•*🔥⚓️🚢⚡️❗️")
        if len(line) > 3:
            text = line
            break
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


OFFSHORE_WORDS = ["offshore", "оффшор", "офшор", "psv", "ahts", "aht ", "aht,", "osv", "mpsv", "dsv",
                  "fsv", "fcs", "crew boat", "supply vessel", "anchor handl", "dp1", "dp2", "dp3",
                  "dp-1", "dp-2", "dp-3", "dpo", "sdpo", "jdpo", "dp trainee", "dp basic", "dp induction", "jack-up", "jack up", "rig ", "platform",
                  "subsea", "rov", "wind farm", "ctv", "sov ", "walk to work", "w2w", "oil & gas",
                  "survey vessel", "cable lay", "pipe lay", "standby vessel", "erv", "fpso", "28/28",
                  "21/21", "35/35", "/day", "per day", "day rate"]


JUNIOR_DP_WORDS = ["junior officer/dpo", "junior officer / dpo", "jdpo", "junior dpo", "jr dpo", "jr. dpo",
                   "junior dp operator", "junior dp officer", "junior dynamic positioning", "jnr dpo", "jr.dpo", "junior-dpo", "j/dpo", "j.dpo", "dpo junior", "dpo (junior)", "младший dpo", "младший dp", "младший дпо", "trainee dpo", "dpo trainee", "dp trainee",
                   "trainee dp", "dp basic", "basic dp", "dp induction", "induction dp", "dp sea time",
                   "dp seatime", "dp sea-time", "sea time dp", "dp familiarization", "dp limited",
                   "jdpo", "dp trainee"]


# 3-й помощник с DPO на DP-судне — это и есть младший DPO («3rd Officer/DPO», «3rd Mate/DPO on MPSV DP3»)
THIRD_DPO_RE = re.compile(r"(?:3rd|third)\s*(?:officer|mate|off\.?)\s*(?:[/&,(+-]|and|\s)\s*j?dpo\b|\b3/o\s*[/&,(+-]?\s*j?dpo\b", re.I)


def is_junior_dp(text):
    t = canon(text).lower()
    return any(w in t for w in JUNIOR_DP_WORDS) or bool(THIRD_DPO_RE.search(t))


DP_OFFICER_RANK_RE = re.compile(r"\b(2nd|second|3rd|third|2/o|3/o|2o|3o|2off|3off|oow)\b|"
                                r"второй помощник|2-й помощник|третий помощник|3-й помощник|вахтенный помощник", re.I)
DP_WORD_RE = re.compile(r"\bs?dpo\b|\bdp\b|\bdp[ -]?[123]\b|dynamic position", re.I)


DUP_WORD_RE = re.compile(r"[a-zа-яё0-9]{3,}")
DUP_SIM = 0.6            # доля общих слов (от всех слов двух постов), при которой это одна вакансия
DUP_RANKS = {"master", "captain", "chief", "second", "third", "2nd", "3rd", "1st", "first", "officer", "mate",
             "engineer", "eto", "dpo", "sdpo", "jdpo", "bosun", "cook", "капитан", "старпом", "помощник", "механик"}


def word_set(text):
    """Слова поста без ссылок и @имён — для сравнения похожих постов из разных групп."""
    return set(DUP_WORD_RE.findall(re.sub(r"https?://\S+|@\w+|t\.me/\S+", " ", (text or "").lower())))


_WORDS = {}              # url → слова поста (чтобы не считать заново)


def near_dup(words, jobs, source=""):
    """Пост из другой группы, почти совпадающий по словам с уже найденным (другая подпись, хэштеги, контакты),
    или None. Числа (зарплата, даты, год постройки) и должности должны совпадать — иначе это шаблон канала
    с разными вакансиями."""
    if len(words) < 20:
        return None
    nums = {w for w in words if any(c.isdigit() for c in w)}
    ranks = {w for w in words if w in DUP_RANKS}
    for j in jobs:
        if j["source"] == source or not j["source"].startswith("Telegram"):
            continue
        w = _WORDS.get(j["url"])
        if w is None:
            w = _WORDS[j["url"]] = word_set(j.get("full") or j["title"])
        if len(w) < 20 or {x for x in w if any(c.isdigit() for c in x)} != nums or {x for x in w if x in DUP_RANKS} != ranks:
            continue
        if len(words & w) / len(words | w) >= DUP_SIM:
            return j
    return None


def add_also(job, label):
    """Пометка «также в: …» у вакансии, которую нашли ещё в одном источнике."""
    if label != job["source"] and label not in job.setdefault("also", []):
        job["also"].append(label)


def title_key(title):
    """Подробное название вакансии без знаков и « — компания»; '' если название слишком общее для сравнения."""
    k = re.sub(r"[^a-z0-9]+", " ", short(title).lower()).strip()
    return k if len(k) >= 32 else ""


# Non-DP судно (просьба владельца 12.12.2026: «очень серьёзно шерсти non-DP»): оффшорные AHTS, буксиры, supply,
# LCT, crew boat без системы DP — вход в оффшор без DP-сертификата. «Non DP» — это не DP-судно.
NON_DP_RE = re.compile(r"non[\s\-–]*d\.?p\b|\bno[\s\-]+dp\b|\bdp\s+(?:is\s+)?not\s+(?:required|needed|necessary|mandatory)|"
                       r"without\s+dp\b|\bnon[\s\-]*dynamic\s+position|без\s+(?:dp|дп)\b|не\s+(?:dp|дп)\b", re.I)


def is_non_dp(text):
    return bool(NON_DP_RE.search(text or ""))


# AHT / AHTS / буксир / supply, где DP нигде не упомянуто, владелец считает non-DP (14.12.2026: «2O - AHT»
# ALPHA CREW искал в разделе non-DP). Если в тексте есть DP, DPO, DP2, dynamic positioning — это не non-DP.
NON_DP_VESSEL_RE = re.compile(r"\btugs?\b|буксир|supply\s+(?:vessel|boat|ship)", re.I)
ANY_DP_RE = re.compile(r"\b[sj]?dpo\b|\bdp\b|\bdp[ -]?[123]\b|dynamic(?:al(?:ly)?)?\s+position|\bдп\b", re.I)


def is_quiet_non_dp(text, full=""):
    both = (text or "") + " " + (full or "")
    return bool((AHT_RE.search(text or "") or NON_DP_VESSEL_RE.search(text or "")) and not ANY_DP_RE.search(both))


# Где можно набирать DP-часы (17.12.2026, владелец меняет флот: «нужны 2/O, 3/O, даже AB — но только с возможностью
# строить DP-часы»). По правилам Nautical Institute DP-дни пишутся в логбук держателю офицерского диплома (II/1–II/3)
# на мостике во время DP-операций; рядовой — только в утверждённой программе стажёров. Поэтому:
# 2/O, 3/O, OOW, JDPO, стажёр на DP-судне (без требования полного DP-сертификата) — да. AB — нет (владелец 17.12.2026:
# AB только в UK-секторе, это уже есть). CO, капитан, SDPO и машина — нет.
DP_TRAIN_RE = re.compile(r"dp[\s-]*trainee|trainee[\s-]*(?:2/o\s*|2nd\s+officer\s*|3rd\s+officer\s*|3/o\s*)?[/\s-]*dpo\b|dpo[\s-]*trainee|"
                         r"trainee[\s-]+dp\b|dp[\s-]*log[\s-]*book|dp\s*(?:sea[\s-]*)?(?:time|hours|days)\b|dp\s+watch|"
                         r"dp\s+familiari[sz]ation|(?:min(?:imum)?\.?|only)\s*dp\s*(?:basic|induction)|"
                         r"dp\s*(?:basic|induction)\s*(?:is\s+)?(?:enough|sufficient|accepted|minimum)|"
                         r"(?:набор|набрать|наработ\w*)\s+dp|dp[\s-]*(?:часы|дни|стаж)|стаж[её]р\w*\s+dpo?", re.I)
FULL_DP_RE = re.compile(r"\bs?dpo\b|dp\s*(?:unlimited|limited|full|certificate|cert\b|licen)|(?:unlimited|full|valid)\s+dp\b|"
                        r"dp\s*operator\s*cert", re.I)
DP_HOURS_RANK_RE = re.compile(r"\b(?:2nd|second|3rd|third|junior)\s*(?:officer|mate|off)\b|\b[23]/o\b|\b[23]o\b|\boow\b|"
                              r"trainee|jdpo|второй помощник|третий помощник|вахтенный помощник", re.I)
AB_RANK_RE = re.compile(r"\bAB\b|able[\s-]*(?:bodied|seam[ae]n|seafarer)|матрос", re.I)


def dp_hours(j):
    """Можно набирать DP-часы: см. DP_TRAIN_RE. Пометка «🕹 DP-часы» в чате и приложении."""
    if j.get("non_dp"):
        return False
    i = j.get("info") or {}
    rank = i.get("rank") or summarize(j["title"]).get("rank", "")
    head = canon(j["title"] + " " + rank + " " + " ".join(j.get("found") or []))
    if ENGINE_TRAINEE_RE.search(rank or j["title"]) or CHIEF_RE.search(rank) and not DP_HOURS_RANK_RE.search(rank):
        return False   # машина, берег, старпом/капитан — не про DP-часы помощника
    if AB_RANK_RE.search(rank or j["title"]) and not DP_HOURS_RANK_RE.search(rank or j["title"]):
        return False   # AB владельцу нужен только с UK permit (17.12.2026) — это уже есть, DP-часы AB не пишутся
    text = head + " " + (j.get("full") or "")
    if DP_TRAIN_RE.search(head) or (DP_TRAIN_RE.search(text) and DP_HOURS_RANK_RE.search(head)):
        return True    # прямо сказано: DP trainee / DP-часы / логбук / DP-вахта
    if j.get("junior_dp"):
        return True
    rank_line = re.sub(r"(?i)\bj(?:unior\s*)?dpo\b|dpo\s*trainee|trainee\s*dpo", " ", rank + " " + j["title"])
    dp_vessel = j.get("dp_officer") or (j.get("offshore") and ANY_DP_RE.search(i.get("vessel", "") + " " + (j.get("full") or "")))
    return bool(dp_vessel and DP_HOURS_RANK_RE.search(head) and not FULL_DP_RE.search(rank_line)
                and not re.search(r"(?i)dp\s*(?:unlimited|full)|(?:unlimited|full)\s+dp|valid\s+dp\s*cert", j.get("full") or ""))


def is_dp_officer(text):
    """2-й/3-й помощник на DP-судне: вакансии, на которые можно пробовать подаваться с DP Induction."""
    text = NON_DP_RE.sub(" ", canon(text))   # «2nd Officer Non DP AHTS» — не DP-судно
    return bool(DP_OFFICER_RANK_RE.search(text) and DP_WORD_RE.search(text))


# AHT / AHTS (Anchor Handling Tug / Tug Supply) во всех написаниях: «AHT», «AHTS/PSV», «A/H tug», «AHTSV»
AHT_RE = re.compile(r"\ba\.?h\.?t\.?s?\.?v?\b(?![-']?\d)|anchor[\s-]*handl|\ba/h[\s-]*tug|tug[\s/-]*supply", re.I)

# Весь спектр оффшорных судов: (название в карточке, подзаголовок в блоке «🛢 Оффшор», признаки)
OFF_AHT, OFF_PSV, OFF_BUILD, OFF_RIG, OFF_WIND = ("AHTS / AHT", "PSV / OSV / MPSV / ERRV",
                                                  "Стройка · DSV / IMR / трубы / кабель / съёмка",
                                                  "Буровые / FPSO / Jack-up / шаттлы", "Ветропарки · SOV / CTV / WTIV / crew boat")
OFFSHORE_TYPES = [(n, g, re.compile(rx, re.I)) for n, g, rx in [
    ("AHTS", OFF_AHT, r"\ba\.?h\.?t\.?s\.?v?\b|anchor[\s-]*handling[\s-]*tug[\s-]*supply|tug[\s/-]*supply"),
    ("AHT", OFF_AHT, r"\ba\.?h\.?t\b(?![-'.]?\d)|anchor[\s-]*handl|\ba/h[\s-]*tug"),
    ("PSV", OFF_PSV, r"\bpsv\b|platform supply|offshore supply vessel"),
    ("OSV", OFF_PSV, r"\bosv\b|offshore support vessel"),
    ("MPSV", OFF_PSV, r"\bmpsv\b|multi[\s-]*purpose support vessel"),
    ("MUV", OFF_PSV, r"\bmuv\b|multi[\s-]*utility vessel"),
    ("ERRV", OFF_PSV, r"\berrv?\b|\bssv\b|stand[\s-]?by (?:safety |rescue )?vessel|emergency response (?:rescue )?vessel"),
    ("CSV", OFF_BUILD, r"\b(?:csv|ocv)\b|construction support vessel|(?:offshore |dp\s?[23] )?construction vessel|subsea construction"),
    ("DSV", OFF_BUILD, r"\bdsv\b|div(?:ing|e) support|saturation div"),
    ("ROVSV / IMR", OFF_BUILD, r"\brovsv\b|\bimr\b|rov support|inspection,? maintenance (?:and|&) repair"),
    ("Pipelay", OFF_BUILD, r"pipe[\s-]?lay|\bplv\b|reel[\s-]?lay"),
    ("Cable layer", OFF_BUILD, r"cable[\s-]?lay|\bclv\b|cable (?:ship|vessel)|\btrencher\b"),
    ("Heavy lift / crane", OFF_BUILD, r"crane vessel|heavy[\s-]?lift vessel|\bhlv\b|sheerleg|derrick (?:barge|vessel)"),
    ("Well intervention", OFF_BUILD, r"well[\s-]?intervention|stimulation vessel|\blwiv\b|\brlwi\b"),
    ("Seismic / survey", OFF_BUILD, r"seismic|survey vessel|research vessel|hydrographic|geotechnical vessel"),
    ("Drillship / semi-sub", OFF_RIG, r"drill[\s-]?ship|semi[\s-]?sub|\bmodu\b|drilling (?:rig|unit|vessel)"),
    ("Jack-up / liftboat", OFF_RIG, r"jack[\s-]?up|lift[\s-]?boat"),
    ("FPSO / FSO", OFF_RIG, r"\bfpso\b|\bfso\b|\bfpu\b|\bflng\b|floating production"),
    ("Shuttle tanker", OFF_RIG, r"shuttle tanker|\bdpst\b"),
    ("Flotel", OFF_RIG, r"flotel|accommodation (?:vessel|barge|unit|platform)"),
    ("SOV / CSOV", OFF_WIND, r"\bc?sov\b|service operation vessel|walk[\s-]*to[\s-]*work|\bw2w\b"),
    ("CTV", OFF_WIND, r"\bctv\b|crew transfer vessel"),
    ("WTIV", OFF_WIND, r"\bwtiv\b|turbine installation vessel|wind (?:turbine )?installation"),
    ("Crew boat / FSV", OFF_WIND, r"crew[\s-]?boat|\bfsv\b|fast (?:supply|crew) (?:vessel|boat)|\bfcs\b"),
]]


def offshore_types(text):
    """Названия оффшорных судов из текста вакансии (по порядку списка, без повторов)."""
    return [n for n, _, rx in OFFSHORE_TYPES if rx.search(text or "")]


def is_aht(text):
    return bool(AHT_RE.search(text or ""))


def is_offshore(text):
    """Оффшор ли это. Короткие слова (ROV, ERV, rig…) ищем только целиком,
    чтобы не путать с «provide», «service», «origin» и т.п."""
    if is_aht(text) or offshore_types(text) or TR_OFFSHORE_RE.search(text):
        return True
    t = " " + text.lower() + " "
    for w in OFFSHORE_WORDS:
        w = w.strip()
        if len(w) <= 4 and re.fullmatch(r"[a-z0-9]+", w):
            if re.search(rf"\b{re.escape(w)}\b", t):
                return True
        elif w in t:
            return True
    return False


# ---------- UK Work Permit ----------
_UK = r"(?:uk|u\.k\.|united kingdom|british|британск\w*|великобритани\w*)"
_EU = r"(?:[\s/&,-]*(?:or|and|и|/)?[\s/&,-]*(?:eu|eea|ес)\b)?"
UK_PERMIT_RE = re.compile(
    rf"\b{_UK}{_EU}[\s\-/]*(?:(?:work|seafarers?|seam[ae]n|employment)[\s-]*|рабоч\w+\s*)?(?:permit|visa|passport|sponsor\w*|right[\s-]*to[\s-]*work|"
    rf"resident\w*|national\w*|citizen\w*|settled|разрешени\w*|виз\w*|паспорт\w*)"
    rf"|right[\s-]*to[\s-]*work\s*(?:in|for)?\s*(?:the\s*)?{_UK}"
    rf"|\b{_UK}[\s\-/]*w\.?\s?/?\s?p\.?(?![a-z])"   # «UK WP», «UKWP», «UK W/P», «UK-WP» (AB, 15.12.2026)
    rf"|(?:right|eligib\w*|permission|permitted|authori[sz]ed|entitled|allowed)\s+to\s+(?:live\s+and\s+)?work\s+(?:in|for)\s+(?:the\s+)?{_UK}"
    rf"|(?:permit|visa|виза|разрешение)\s*(?:for|in|to|в|на)?\s*(?:the\s*)?{_UK}\b"
    r"|skilled worker visa|indefinite leave to remain|settled status|\bilr\b"
    r"|certificate of sponsorship|licen[cs]ed sponsor|sponsor licen[cs]e",
    re.I)


# Отрицание рядом: вакансия БЕЗ UK permit владельцу не нужна («именно с work permit, не без», 12.12.2026)
UK_NO_RE = re.compile(r"\b(?:no|not|without|cannot|can't|unable to|nor)\b[\w\s-]{0,18}$|(?:^|\s)(?:не|без|нет)\s[\w\s-]{0,18}$", re.I)
UK_NO_AFTER_RE = re.compile(r"[\s,.-]*(?:is\s+|are\s+|will\s+)?(?:not\s+(?:provided|available|offered|sponsored|required|needed|necessary)|n/a\b|не\s+(?:предоставл|оформля|дают|нужн|требу))", re.I)
# Визовая поддержка без слова UK рядом («visa sponsorship available», «CoS provided»), но вакансия в UK —
# слово UK / United Kingdom есть в тексте (AB с UK permit, владелец 15.12.2026: «тщательнее»)
UK_SPONSOR_RE = re.compile(r"visa\s+sponsor\w*|sponsorship\s+(?:is\s+)?(?:available|provided|offered|possible)|"
                           r"sponsor\w*\s+(?:your\s+|the\s+|a\s+)?(?:work\s+)?visa|"
                           r"(?-i:\bCoS\b)|certificate\s+of\s+sponsorship|tier[\s-]*2\b|skilled\s+worker|визов\w+\s+поддерж\w*|спонсор\w*\s+виз\w*", re.I)
UK_ANY_RE = re.compile(r"\b(?:uk|u\.k\.|united kingdom|british|great britain|scotland|england|wales)\b|великобритан|британ|шотланд", re.I)


def uk_permit(text):
    """Если в тексте есть упоминание UK Work Permit / визы / права на работу в UK —
    возвращает короткую цитату вокруг него (чтобы видеть, требуют это или помогают оформить)."""
    text = text or ""
    m = UK_PERMIT_RE.search(text)
    if not m and UK_ANY_RE.search(text):
        m = UK_SPONSOR_RE.search(text)
    if not m or UK_NO_RE.search(text[max(0, m.start() - 30):m.start()]) or UK_NO_AFTER_RE.match(text[m.end():m.end() + 30]):
        return ""   # «no UK visa sponsorship», «without UK work permit», «UK visa not provided» — это не про permit
    a, b = max(0, m.start() - 45), min(len(text), m.end() + 45)
    snippet = re.sub(r"\s+", " ", text[a:b]).strip(" .,;:-–|•")
    return ("…" if a else "") + snippet + ("…" if b < len(text) else "")


FULL_KEEP = 1200   # сколько знаков полного текста вакансии хранить в day.json (для оценки и требований)
DEEP_BUDGET = 60   # сколько страниц вакансий с сайтов открываем за один запуск
PAGE_TEXT = {}     # тексты уже открытых страниц вакансий
# Слова в ОПИСАНИИ вакансии, по которым оффшорная офицерская вакансия попадает в раздел JDPO / DP:
# значит, берут с начальным DP-курсом. «JDPO» и «trainee» здесь не ищем — они встречаются
# в блоках «похожие вакансии» на тех же страницах и давали бы ложные срабатывания.
DEEP_DP_WORDS = ["dp induction", "induction dp", "dp basic", "basic dp", "dp limited", "dp familiari"]
DEEP_RANK_RE = re.compile(r"officer|\bmate\b|\boow\b|\bdpo\b|2/o|3/o", re.I)


def deep_dp_note(job, key):
    """Если в описании вакансии сайта упомянут DP Induction / DP Basic — возвращает пометку для названия."""
    text = PAGE_TEXT.get(job["url"], "").lower()
    where = job["title"] + " " + job["url"].replace("-", " ")
    if (not text or is_junior_dp(job["title"]) or not DEEP_RANK_RE.search(job["title"])
            or not (is_offshore(where) or SITES.get(key, {}).get("offshore"))):
        return ""
    hit = next((w for w in DEEP_DP_WORDS if w in text), "")
    return f" ({hit.replace('dp', 'DP').replace('induction', 'Induction').replace('basic', 'Basic')} — в описании)" if hit else ""


# Куски страницы, где нет текста вакансии: меню, шапка, подвал, куки, формы входа
JUNK_TAGS = ["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg", "iframe", "button", "select"]
JUNK_CLASS_RE = re.compile(r"\b(?:nav|navbar|menu|header|footer|cookie|consent|sidebar|breadcrumb|modal|login|signup|"
                           r"share|social|related|similar|newsletter|banner)\b", re.I)
BODY_CLASS_RE = re.compile(r"job[-_ ]?(?:description|details?|content|body|text|info)|vacancy[-_ ]?(?:description|details?|content|body|text)?|"
                           r"posting[-_ ]?(?:description|content|body)|description|entry-content|post-content", re.I)
BLOCKED_RE = re.compile(r"just a moment|enable javascript and cookies|access denied|attention required|"
                        r"something went wrong|we can't find the internet|are you a robot|403 forbidden", re.I)


# В тексте настоящей вакансии есть хоть что-то из этого; в меню сайта и «войдите, чтобы увидеть» — нет
JOB_TEXT_RE = re.compile(r"officer|\bmate\b|master|captain|\bdpo\b|vessel|salary|joining|rank|"
                         r"помощник|старпом|зарплат|посадк|судно|styrmann|stuurman", re.I)
MARTIDE_JUNK_RE = re.compile(r"we can't find the internet\s*attempting to reconnect\s*something went wrong!?\s*"
                             r"hang in there while we get back on track", re.I)


def page_text(page):
    """Текст самой вакансии со страницы сайта — без меню, шапки и подвала. '' — если это заглушка защиты от ботов."""
    for strict in (True, False):   # сначала убираем меню/шапку по классам; если пусто — только теги
        soup = BeautifulSoup(page, "html.parser")
        for t in soup(JUNK_TAGS):
            t.decompose()
        if strict:
            for t in soup.find_all(attrs={"class": JUNK_CLASS_RE}) + soup.find_all(attrs={"id": JUNK_CLASS_RE}):
                if t.name not in ("body", "html", "main", "article") and not t.decomposed:
                    t.decompose()
        best = ""
        for el in ([soup.find(attrs={"itemprop": "description"})] + soup.find_all(attrs={"class": BODY_CLASS_RE})
                   + soup.find_all(attrs={"id": BODY_CLASS_RE}) + [soup.find("article"), soup.find("main")]):
            if el is not None:
                txt = el.get_text(" ", strip=True)
                if len(txt) > len(best) and len(txt) >= 150:
                    best = txt
                    if el.name not in ("main", "article"):
                        break          # нашёлся блок с описанием вакансии — он точнее, чем вся «main»
        text = re.sub(r"\s+", " ", best or (soup.body or soup).get_text(" ", strip=True)).strip()
        text = MARTIDE_JUNK_RE.sub("", text).strip()
        if (len(text) < 600 and BLOCKED_RE.search(text)) or not JOB_TEXT_RE.search(text):
            return ""   # заглушка, стена входа или страница без вакансии (только меню сайта)
        if len(text) >= 60:
            return text
    return ""


def deep_uk_check(url):
    """Открывает страницу вакансии на сайте и ищет в её полном тексте UK Work Permit.
    На сайтах в списке виден только заголовок, а условия — внутри вакансии."""
    global DEEP_BUDGET
    if url in PAGE_TEXT:          # текст уже есть (например, описание из RSS) — страницу не открываем
        return uk_permit(PAGE_TEXT[url])
    if DEEP_BUDGET <= 0:
        return ""
    DEEP_BUDGET -= 1
    try:
        r = http_get(url, timeout=15)
        text = page_text(r.text) if r.status_code < 400 else ""
        if not text:
            return ""              # заглушка защиты от ботов / ошибка — не выдаём её за текст вакансии
        PAGE_TEXT[url] = text      # тот же текст потом смотрим на «DP Induction / DP Basic»
        return uk_permit(text)
    except Exception as e:
        print(f"Не открылась страница вакансии {url}: {e}")
        return ""


# ---------- Краткая карточка вакансии ----------
RANKS = [("Chief Officer", ["chief officer", "c/o", "chief mate", "1st officer", "first officer",
                             "first mate", "1st mate", "choff", "ch/off", "co/dpo", "co/sdpo",
                            "старпом", "старший помощник", "ст. помощник", "ст.помощник"]),
         ("2nd Officer", ["second officer", "2nd officer", "2/o", "2off", "2nd off", "2/off", "2o/dpo",
                          "second mate", "2nd mate"]),
         ("JDPO", ["jdpo", "junior dpo", "jr dpo", "jr. dpo", "junior dp operator", "junior dp officer", "junior dynamic positioning", "jnr dpo", "jr.dpo", "junior-dpo", "j/dpo", "j.dpo", "dpo junior", "dpo (junior)", "младший dpo", "младший dp", "младший дпо"]),
         ("DP Trainee", ["trainee dpo", "dpo trainee", "dp trainee", "trainee dp", "dp sea time",
                         "dp seatime", "dp sea-time", "sea time dp"]),
         ("3rd Officer", ["third officer", "3rd officer", "third mate", "3rd mate", "3/o", "3off", "3rd off", "3/off"]),
         ("OOW", ["oow"]),
         ("SDPO", ["sdpo"]), ("DPO", ["dpo", "dp operator"]),
         ("DP Basic/Induction", ["dp basic", "basic dp", "dp induction", "induction dp",
                                 "dp familiarization", "dp limited"]),
         ("Deck Officer", ["deck officer"])]
VESSEL_TYPES = [("VLCC", ["vlcc"]), ("Aframax", ["aframax"]), ("Suezmax", ["suezmax"]),
                ("LPG", ["lpg"]), ("LNG", ["lng"]), ("Chemical tanker", ["chemical", "chem tanker", "oil/chem", "химовоз"]),
                ("Crude oil tanker", ["crude"]), ("Product tanker", ["product tanker"]),
                ("Tanker", ["tanker", "танкер"]), ("Bulk carrier", ["bulk", "балкер"]),
                ("Container", ["container", "контейнеровоз"]), ("General cargo", ["general cargo", "сухогруз"]),
                ("MPP", ["mpp", "multi-purpose", "multipurpose"]), ("Ro-Ro", ["ro-ro", "roro", "ro/ro"]),
                ("PCTC", ["pctc", "car carrier", "pcc"]), ("Reefer", ["reefer", "рефрижер"]),
                ("Tug", ["tug", "буксир"]), ("Dredger", ["dredg", "земснаряд"]),
                ("Cruise", ["cruise"]), ("Passenger", ["passenger", "пассажир"]), ("Barge", ["barge", "баржа"])]
FIELD_RE = {
    "salary": r"(?:salary|wage|оклад|зарплата|з/п|зп)\s*[:\-–]?\s*([^\n]{2,40})",
    "joining": r"(?:joining(?: date)?|join date|embarkation|посадка|дата посадки)\s*[:\-–]?\s*([^\n]{2,30})",
    "contract": r"(?:contract(?: duration)?|duration|rotation|контракт|ротация)\s*[:\-–]?\s*([^\n]{1,25})",
}
MONEY_RE = r"((?:[$€]\s?\d[\d\s,.]*(?:\s*[-–]\s*[$€]?\s?\d[\d\s,.]*)?)|(?:\d[\d\s,.]{2,}(?:\s*[-–]\s*\d[\d\s,.]*)?\s*(?:usd|eur|\$|€|руб|₽)(?:\s*/\s*day|\s*per day|\s*/\s*month)?))"


def clean(v, limit=30):
    v = re.sub(r"[*_`]+", "", v).strip(" .,;:-–|•")
    v = re.sub(r"^(is|are|from|:)\s+", "", v, flags=re.I)
    return v if len(v) <= limit else v[:limit].rstrip() + "…"


def summarize(text, found=None, contact=None):
    """Достаёт из текста вакансии главное: должность, судно, зарплату, посадку, контракт, крюинг."""
    low = " " + canon(text).lower() + " "
    info = {}
    ranks = [name for name, ws in RANKS if any(w in low for w in ws)]
    if CO_RE.search(text) and "Chief Officer" not in ranks:
        ranks.insert(0, "Chief Officer")
    if SO_RE.search(text) and "2nd Officer" not in ranks:
        ranks.insert(1 if "Chief Officer" in ranks else 0, "2nd Officer")
    if "DPO" in ranks and ({"SDPO", "JDPO", "DP Trainee"} & set(ranks)):
        ranks.remove("DPO")
    if re.search(r"(?i:\bable[\s-]*bodied\b|\bable[\s-]+seam[ae]n\b|\bable[\s-]*(?:body|seafarers?)\b|\bA/B\b|\bAB[\s-]+seaman\b"
                 r"|\bматрос\w*(?!\s*(?:2|II|второго)))|\bABs?\b(?!\s*[&.])|\bA\.B\.(?!\w)",
                 text):
        ranks.append("AB")
    if "OOW" in ranks and len(ranks) > 1:
        ranks.remove("OOW")   # «OOW» — только если конкретной должности нет
    if "Deck Officer" in ranks and len(ranks) > 1:
        ranks.remove("Deck Officer")   # «Deck Officer» — только если конкретной должности нет
    # DP-должность не обрезать: «CO DPO, 2/O, 3/O, 2O-DPO» → иначе «DPO» терялся за 3-й должностью,
    # и в приложении вакансии не было под «JDPO / DPO» (Columbia Aurus, 17.12.2026)
    dp_cut = [r for r in ranks[3:] if r in ("JDPO", "DP Trainee", "SDPO", "DPO")][:1]
    info["rank"] = " / ".join(ranks[:3] + dp_cut)
    vessels = offshore_types(text) + [name for name, ws in VESSEL_TYPES if any(w in low for w in ws)]
    if "AHTS" in vessels and "AHT" in vessels:
        vessels.remove("AHT")
    if "Tug" in vessels and any(v.startswith("AHT") for v in vessels):
        vessels.remove("Tug")
    if "Tanker" in vessels and len(vessels) > 1:
        vessels.remove("Tanker")
    info["vessel"] = ", ".join(vessels[:2])
    for key, rx in FIELD_RE.items():
        m = re.search(rx, text, re.I)
        if m:
            info[key] = clean(m.group(1))
    if "salary" not in info:
        m = re.search(MONEY_RE, text, re.I)
        if m:
            info["salary"] = clean(m.group(1))
    em = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    if em:
        info["email"] = em.group(0).rstrip(".")
    channels = {c.lower() for c in CHANNELS}
    tg = [h for h in re.findall(r"(?<![\w.])@(\w{4,})", text)
          if h.lower() not in channels and not h.lower().endswith("bot")]
    if tg:
        info["tg"] = tg[0]
    m = re.search(r"[\w.+-]+@([\w-]+\.[\w.-]+)", text)
    if m and m.group(1).lower() not in FREE_MAIL:
        info["company"] = m.group(1).lower()
    else:
        for line in text.splitlines()[:6]:
            if re.search(r"\b(llc|ltd|inc|crew|marine|shipping|maritime|management|ооо|ао)\b", line, re.I):
                line = re.sub(r"^(компания|company)\s+|\s*(приглашает|invites|is looking|ищет).*$", "", line.strip(), flags=re.I)
                info["company"] = clean(line, 35)
                break
    return {k: v for k, v in info.items() if v}


LETTER_FILE = Path("letter.txt")


VESSEL_FULL = {"LPG": "LPG Carrier", "LNG": "LNG Carrier", "VLCC": "VLCC Tanker", "Aframax": "Aframax Tanker",
               "Suezmax": "Suezmax Tanker", "Container": "Container Vessel", "General cargo": "General Cargo Vessel",
               "Tug": "Tug", "Reefer": "Reefer Vessel", "Passenger": "Passenger Vessel", "Cruise": "Cruise Vessel",
               "Bulk carrier": "Bulk Carrier", "Chemical tanker": "Chemical Tanker",
               "Crude oil tanker": "Crude Oil Tanker", "Product tanker": "Product Tanker",
               "Crew boat": "Crew Boat", "Tanker": "Tanker", "Dredger": "Dredger", "Barge": "Barge"}


_PROFILE = None


def profile():
    """Анкета владельца (читается один раз за запуск)."""
    global _PROFILE
    if _PROFILE is None:
        _PROFILE = match.load_profile()
    return _PROFILE


def apply_rank(i):
    """Одна должность для письма: если в вакансии их несколько — сначала главная из анкеты, потом по важности."""
    ranks = [r.strip() for r in (i.get("rank") or "").split("/") if r.strip()]
    focus = profile().get("focus") or ""
    for want in ([focus] if focus else []) + ["Chief Officer", "SDPO", "2nd Officer", "3rd Officer", "JDPO", "DPO", "DP Trainee", "DP Basic", "AB"]:
        for r in ranks:
            if r.startswith(want):
                return r
    return ranks[0] if ranks else "Officer"


def apply_vessel(i):
    v = (i.get("vessel") or "").split(",")[0].strip()
    return VESSEL_FULL.get(v, v)


def letter_text(j, i):
    text = LETTER_FILE.read_text(encoding="utf-8").strip() if LETTER_FILE.exists() else ""
    fill = {"rank": apply_rank(i), "vessel": apply_vessel(i) or "your vessel",
            "company": i.get("company") or "", "url": j["url"]}
    for k, v in fill.items():
        text = text.replace("{" + k + "}", v)
    return text


MAIL_PAGE = "https://azazello2508.github.io/oceanjob_bot/mail.html"


def mail_url(j, i):
    """Ссылка на docs/mail.html с данными для письма под эту вакансию (личных данных в ссылке нет)."""
    from urllib.parse import urlencode
    if not i.get("email"):
        return ""
    ev = j.get("ev") or {}
    kind = ("j" if j.get("junior_dp") else "") + ("e" if ev.get("entry") else "") + ("d" if j.get("dp_officer") else "")
    q = {"to": i["email"], "r": apply_rank(i), "v": apply_vessel(i)}
    co = (j.get("company") or i.get("company") or "").strip()
    if co:
        q["co"] = co[:40]
    if kind:
        q["k"] = kind
    return MAIL_PAGE + "?" + urlencode(q)


def gmail_link(j, i):
    """Ссылка «📧 написать в Gmail»: открывает приложение Gmail на телефоне с готовым письмом.
    Telegram не пропускает прямые ссылки на почтовые приложения, поэтому идём через
    маленькую страницу-переходник (docs/mail.html), она и открывает Gmail."""
    from urllib.parse import urlencode
    if not i.get("email"):
        return ""
    href = mail_url(j, i)
    return f' · <a href="{html.escape(href)}">📧 Gmail</a>'


def letter_link(j, i):
    """Ссылка «✉️ отклик»: открывает Telegram с готовым текстом письма."""
    from urllib.parse import quote
    text = letter_text(j, i)
    if not text:
        return ""
    if i.get("tg"):  # есть Telegram рекрутера — откроется чат с ним и готовым текстом
        href = f"https://t.me/{i['tg']}?text={quote(text)}"
        label = f"✉️ написать @{i['tg']}"
    else:            # иначе — окно «Поделиться», текст можно отправить или скопировать
        href = f"https://t.me/share/url?url={quote(j['url'])}&text={quote(text)}"
        label = "✉️ отклик"
    return f' · <a href="{html.escape(href)}">{html.escape(label)}</a>'


OFFSHORE_GROUPS = [("🛢 Оффшор · " + g, [n.lower() for n, gg, _ in OFFSHORE_TYPES if gg == g])
                   for g in (OFF_AHT, OFF_PSV, OFF_BUILD, OFF_RIG, OFF_WIND)]
OFFSHORE_GROUPS[0][1].extend(["anchor handl", "a/h tug", "tug supply"])
OFFSHORE_GROUPS[1][1].extend(["supply"])
OFFSHORE_GROUPS[2][1].extend(["diving", "survey", "rov", "cable", "pipe"])
OFFSHORE_GROUPS[3][1].extend(["rig", "platform", "barge", "jack up"])
OFFSHORE_GROUPS[4][1].extend(["wind", "crewboat", "fcs"])
OFFSHORE_GROUPS.append(("🛢 Оффшор · Буксиры", ["tug"]))

MERCHANT_GROUPS = [
    ("🔥 Газовозы (LPG/LNG)", ["lpg", "lng", "gas carrier"]),
    ("⛽ Танкеры", ["tanker", "vlcc", "aframax", "suezmax", "chemical", "crude", "product", "oil/chem"]),
    ("🪨 Балкеры", ["bulk"]),
    ("📦 Контейнеровозы", ["container"]),
    ("🏗 Генгруз / MPP / Coaster", ["general cargo", "mpp", "multi", "coaster", "cement", "heavy lift"]),
    ("🚗 Ro-Ro / PCTC", ["ro-ro", "roro", "pctc", "car carrier"]),
    ("❄️ Рефрижераторы", ["reefer"]),
    ("🛳 Пассажирские / круиз / яхты", ["passenger", "cruise", "yacht", "ferry"]),
    ("⚓ Буксиры / землечерпалки / баржи", ["tug", "dredg", "barge"]),
]


# ?v=<отпечаток app.html>: Telegram держит страницу приложения в кэше, и после изменения app.html владелец видел старую версию
# (13.12.2026). Новый адрес при каждом изменении страницы — Telegram загружает её заново.
try:
    import hashlib as _hl
    _APP_V = _hl.md5((Path(__file__).parent / "docs" / "app.html").read_bytes()).hexdigest()[:8]
except Exception:
    _APP_V = "0"
APP_URL = "https://azazello2508.github.io/oceanjob_bot/app.html?v=" + _APP_V
APP_DATA = Path("docs/jobs.json")   # данные для страницы-приложения (пишет сам бот)
TOP_MAX = 8                         # сколько вакансий в «⭐ Главное»


def classify(day):
    """Проставляет каждой вакансии признаки: оффшор, JDPO/DP, помощник на DP-судне, «важность»."""
    for j in day["jobs"]:
        j.setdefault("offshore", is_offshore(j["title"]))
        if not j["offshore"] and (j.get("company") in TRACKED_COMPANIES or is_offshore((j.get("info") or {}).get("vessel", ""))):
            j["offshore"] = True   # DOF, Olympic, Kuok… — оффшорная компания, даже если в названии нет «offshore»
        t = j["title"] + " " + " ".join(j.get("found") or []) + " " + (j.get("info") or {}).get("rank", "")
        j["junior_dp"] = is_junior_dp(t)
        j["dp_officer"] = not j["junior_dp"] and is_dp_officer(t)
        j["non_dp"] = is_non_dp(t + " " + (j.get("full") or "")) and not j["junior_dp"]
        if not j["non_dp"] and not j["junior_dp"] and is_quiet_non_dp(t + " " + (j.get("info") or {}).get("vessel", ""),
                                                                         j.get("full") or ""):
            j["non_dp"] = True   # AHT / буксир / supply без слова DP — non-DP (владелец 14.12.2026)
        if j["non_dp"]:
            j["offshore"] = True   # «non-DP» пишут только про оффшорные суда (AHTS, supply, LCT, crew boat)
        j["dp_hours"] = dp_hours(j)   # можно набирать DP-часы (2/O, 3/O, JDPO, стажёр на DP-судне)


MAX_AGE_DAYS = 2   # вакансии старше — нигде не показываем (12.12.2026 было 5; 13.12.2026 владелец: «больше 2 дней — убирать»)
_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|янв|фев|мар|апр|мая|май|июн|июл|авг|сен|окт|ноя|дек)[a-zа-я]*\.?"
DATE_RE = re.compile(rf"\b(\d{{1,2}})[./](\d{{1,2}})[./](20\d\d)\b|\b(20\d\d)-(\d\d)-(\d\d)\b|\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MON})\s+(20\d\d)\b", re.I)
POSTED_RE = re.compile(r"(?:опубликован\w*|размещен\w*|дата публикации|posted(?:\s+on)?|published|date posted|date created)\s*:?\s*", re.I)
AGO_RE = re.compile(r"\b(\d+)\s+(days?|weeks?|months?|years?|дн\w*|недел\w*|месяц\w*|мес\.?|год\w*|лет)\s+(?:ago|назад)", re.I)
URL_DATE_RE = re.compile(r"_(\d{2})-(\d{2})-(20\d\d)/?(?:[?#].*)?$")
JOIN_CTX_RE = re.compile(r"(?:joining|join date|date of joining|embarkation|embark|landing date|посадк\w*)\s*(?:date)?\s*:?\s*(?:from\s+)?$", re.I)


def parse_date(m):
    try:
        if m.group(1):
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if m.group(4):
            return date(int(m.group(4)), int(m.group(5)), int(m.group(6)))
        mo = next(v for k, v in features.MONTHS.items() if m.group(8).lower().startswith(k))
        return date(int(m.group(9)), mo, int(m.group(7)))
    except (ValueError, StopIteration):
        return None


def stale(j, today=None):
    """Вакансия устарела (больше MAX_AGE_DAYS): бот видит её дольше 2 дней (📌 висящие, компании из списка),
    на странице дата публикации старше 2 дней («Опубликовано», «Posted», «3 weeks ago»)
    или посадка уже прошла больше 2 дней назад («Joining: 25.11.2026»). У seajobs.ru дата после «Проверенная компания» —
    не посадка и не публикация (у всех их вакансий одна и та же), её не трогаем."""
    today = today or datetime.now(LOCAL_TZ).date()
    edge = today - timedelta(days=MAX_AGE_DAYS)
    fs = j.get("first_seen") or ""
    if fs and fs < edge.isoformat():
        return True
    m = URL_DATE_RE.search(j.get("url") or "")   # oceancrew.org: дата публикации в адресе «…_09-12-2026»
    if m:
        try:
            if date(int(m.group(3)), int(m.group(2)), int(m.group(1))) < edge:
                return True
        except ValueError:
            pass
    text = (j.get("full") or j.get("title") or "")
    for m in AGO_RE.finditer(text):
        n, u = int(m.group(1)), m.group(2).lower()
        days = n * (365 if u[0] in "yгл" else 30 if u[0] in "mм" and not u.startswith("min") else 7 if u[0] in "wн" else 1)
        if days > MAX_AGE_DAYS:
            return True
    joins = []
    for m in DATE_RE.finditer(text):
        d = parse_date(m)
        if not d:
            continue
        before = text[max(0, m.start() - 40):m.start()]
        if POSTED_RE.search(before[-25:]) and POSTED_RE.search(before[-25:]).end() == len(before[-25:]):
            if d < edge:
                return True   # опубликована давно
        elif JOIN_CTX_RE.search(before):
            joins.append(d)
    jn = (j.get("info") or {}).get("joining") or ""
    joins += [d for d in (parse_date(m) for m in DATE_RE.finditer(jn)) if d]
    return bool(joins) and max(joins) < edge   # посадка давно прошла


def is_old(j):
    """Вакансия впервые попалась боту не сегодня (висит с прошлых дней: сайты компаний, повторы)."""
    fs = j.get("first_seen") or ""
    return bool(fs) and fs < datetime.now(LOCAL_TZ).strftime("%Y-%m-%d")


COMPANY_JUNK_RE = re.compile(r"\b(need|needed|required?|urgent|vacanc|position|jobs?|candidates?|crew for|"
                             r"onboard|hiring|looking|приглаша|требу|ваканси)\b", re.I)
NOT_OFFICER_RE = re.compile(r"\b(ordinary seam[ae]n|o/?s\b|oiler|wiper|motorman|cook|steward|fitter|messman|"
                            r"engineer|electrician|eto|bosun|pumpman|матрос|моторист|повар|механик)", re.I)


def nice_company(j, i):
    """Компания для карточки без мусора: «Company: X» → X, ссылка → домен, заголовок поста → не компания."""
    raw = (j.get("company") or i.get("company") or "").strip()
    raw = re.sub(r"^(company|компания|employer)\s*[:\-–]\s*", "", raw, flags=re.I)
    raw = re.sub(r"\s*\((via|через)[^)]*\)?…?$", "", raw, flags=re.I).strip()
    m = re.match(r"https?://(?:www\.)?([^/\s]+)", raw)
    if m:
        raw = m.group(1)
    if COMPANY_JUNK_RE.search(raw) or (len(raw) > 12 and raw.isupper() and " " in raw):
        raw = ""
    return raw.rstrip("…").strip()


def is_junk(j):
    """Мусор для списка в чате (в приложении остаётся): «только для своих» и вакансии не на штурмана."""
    if (j.get("ev") or {}).get("blocked"):
        return True
    rank = ((j.get("info") or {}).get("rank") or "") or summarize(j["title"]).get("rank", "")
    return not rank and not j.get("found") and bool(NOT_OFFICER_RE.search(j["title"])) \
        and not re.search(r"officer|mate|dpo|помощник|штурман", j["title"], re.I)


NON_DP_OFFICER_RE = re.compile(r"officer|\bmate\b|\boow\b|\bc/o\b|\b[23]/o\b|master|captain|помощник|штурман|старпом|капитан", re.I)
MY_RANKS_RE = re.compile(r"Chief Officer|2nd Officer|JDPO|DP Trainee|SDPO|\bDPO\b|DP Basic")


# Оффшорный Chief Officer владельцу не нужен (16.12.2026: «для оффшора убери, для торгового флота оставь»).
CHIEF_RE = re.compile(r"chief (?:officer|mate)|\bC/O\b|\bCh\.? ?Mate|(?<![\w/&.-])CO(?![\w/&.-])|старпом|старш\w+ помощн", re.I)
OTHER_RANK_RE = re.compile(r"2nd|second|3rd|third|\b[23]/?O\b|junior|JDPO|trainee|второй|третий", re.I)
AB_RANK_RE = re.compile(r"\bAB\b|able sea|матрос", re.I)   # AB владельцу нужен только с UK permit
MERCH_VESSEL_RE = re.compile(r"tanker|LNG|LPG|bulk|container|ro-?ro|car carrier|reefer|general cargo|cruise|passenger|ferry", re.I)
OFF_VESSEL_RE = re.compile(r"AHT|PSV|OSV|MPSV|ERRV|SSV|DSV|SOV|W2W|CTV|WTIV|jack|drill|semi|MODU|FPSO|FSO|FPU|shuttle|cable|pipe|"
                           r"survey|seismic|tug|MUV|flotel|crew boat|supply|dredg|heavy|IMR|ROV|well", re.I)


def offshore_chief(j):
    """Chief Officer / Chief Mate на оффшорном судне (только эта должность). Торговый флот — как раньше.
    Оффшор — как в приложении (isOff): танкер/балкер в поле «судно» без оффшорного типа — торговый."""
    i = j.get("info") or {}
    rank = i.get("rank") or summarize(j["title"]).get("rank", "")
    if not CHIEF_RE.search(rank) or OTHER_RANK_RE.search(rank + " " + j["title"]) or j.get("junior_dp"):
        return False   # «CO / 2/O», «Chief Officer or 2nd Officer» — 2/O владельцу нужен
    if j.get("uk") and AB_RANK_RE.search(rank + " " + j["title"]):
        return False   # «CO / AB» с UK permit — AB с UK нужен; без UK «/ AB» старпома не спасает (17.12.2026)
    if not (j.get("offshore") or j.get("non_dp")):
        return False
    v = i.get("vessel", "")
    return not (MERCH_VESSEL_RE.search(v) and not OFF_VESSEL_RE.search(v.replace("shuttle tanker", "shuttle")))


def my_rank(j):
    """Вакансия на должность владельца: Chief Officer, 2nd Officer, JDPO / DP (или UK, или «вход в оффшор»).
    3rd Officer / AB / кадеты без UK и без DP — в чат не идут (остаются в приложении)."""
    i = j.get("info") or {}
    rank = i.get("rank") or summarize(j["title"]).get("rank", "")
    if not MY_RANKS_RE.search(rank) and NON_DECK_RE.search(j["title"]):
        return False   # «Mud Engineer», «Crane Operator» с UK — не палубная должность
    if offshore_chief(j):
        return False   # оффшорный старпом — не нужен (16.12.2026); в приложении — только в «Все вакансии»
    if job_region(j) and not (j.get("offshore") or j.get("non_dp")):
        return False   # Западная Африка / Каспий — только оффшор, торговый флот там не нужен (владелец 17.12.2026)
    if is_turkish(j) and not (j.get("offshore") or j.get("non_dp")):
        return False   # турецкий торговый флот — не нужен, только турецкий оффшор (владелец 17.12.2026)
    # AB (матрос) — только с UK Work Permit (просьба владельца 11.12.2026): j["uk"]
    return bool(MY_RANKS_RE.search(rank) or j.get("uk") or j.get("junior_dp") or j.get("dp_officer")
                or (j.get("offshore") and THIRD_RE.search(rank + " " + j["title"]))   # 3rd Officer в оффшоре
                or (j.get("offshore") and TRAINEE_RE.search(j["title"]) and not ENGINE_TRAINEE_RE.search(j["title"]))
                or (j.get("ev") or {}).get("entry")
                or j.get("dp_hours")   # можно набирать DP-часы: 2/O, 3/O, JDPO, стажёр на DP-судне (владелец 17.12.2026)
                # non-DP оффшор (AHTS, tug, supply без DP) — любой палубный офицер, всегда в чат (владелец 12.12.2026)
                or (j.get("non_dp") and bool(NON_DP_OFFICER_RE.search(rank + " " + j["title"]))
                    and not ENGINE_TRAINEE_RE.search(j["title"])))


def dup_key(j):
    i = features.tidy_info(j.get("info") or summarize(j["title"]))
    v = (i.get("vessel") or "").split(",")[0].strip().lower()
    return (i.get("rank") or "").lower(), v, i.get("salary", ""), i


def merge_dups(jobs):
    """Одна и та же вакансия несколько раз: репост в другом канале в пределах 20 минут
    (та же должность, судно, зарплата) или одинаковые карточки одного сайта (gloap: 3× «Chief Officer · Container»).
    Остаётся одна карточка, остальные — ссылками в ней («ещё: …»). Возвращает новый список."""
    keep = []
    for j in sorted(jobs, key=lambda x: -len(json.dumps(x.get("info") or {}))):   # самые подробные — первыми
        rank, v, sal, i = dup_key(j)
        t = datetime.fromisoformat(j["time"]).timestamp()
        tg = j["source"].startswith("Telegram")
        host = None
        for k in keep:
            r2, v2, s2, i2 = dup_key(k)
            if not rank or rank != r2 or v != v2 or (sal and s2 and sal != s2) or is_old(j) != is_old(k):
                continue
            t2 = datetime.fromisoformat(k["time"]).timestamp()
            if tg and k["source"].startswith("Telegram") and k["source"] != j["source"] and v and abs(t - t2) <= 1200:
                host = k
                break
            if (not tg and k["source"] == j["source"] and sal == s2 and (v or j["title"] == k["title"]) and i.get("joining") == i2.get("joining")
                    and nice_company(j, i) == nice_company(k, i2)):
                host = k
                break
        if host:
            host.setdefault("_more", []).append(j)
            host["new"] = host["new"] or j["new"]
        else:
            keep.append(dict(j))
    return keep


def card_line(j, why=False):
    """Карточка в две строки: 1) отметки, время, должность, судно, зарплата, посадка;
    2) компания · канал/сайт · ссылки. why=True — третьей строкой главные причины оценки."""
    e = html.escape
    ev = j.get("ev") or {}
    i = features.tidy_info(j.get("info") or summarize(j["title"]))
    if not i.get("rank"):   # вакансия найдена до того, как бот научился понимать «Second Mate», «Deck Officer»
        i["rank"] = summarize(j["title"]).get("rank", "")
    old = is_old(j)
    when = datetime.fromisoformat(j["time"]).astimezone(LOCAL_TZ).strftime("%H:%M")
    if old:   # открытая вакансия, которую бот уже показывал в прошлые дни, — не выдаём её за свежую
        when = f"📌 с {j['first_seen'][8:10]}.{j['first_seen'][5:7]}"
    # одна отметка состояния: ❌/🚩 важнее оценки; 🆕 и 🔁 у висящих (📌) не ставим — и так ясно
    mark = ("🚩 " if ev.get("flag") else "❌ " if ev.get("blocked")
            else f"⭐{ev['score']} " if ev.get("score", 0) >= 70 else "")
    mark += (("🆕 " if j["new"] and not old else "") + ("🔁 " if j.get("repeat") and not old else "")
             + ("🇬🇧 " if j.get("uk") else "") + ("🚪 " if ev.get("entry") else "")
             + ("⚓non-DP " if j.get("non_dp") else "") + ("🕹DP-часы " if j.get("dp_hours") else "")
             # в приложении такие вакансии — на своём экране, а не в «Оффшор» (владелец 18.12.2026 не нашёл Lowland/Намибия)
             + {"waf": "🌍Африка ", "casp": "🌊Каспий "}.get(job_region(j), "") + ("🇹🇷Турция " if is_turkish(j) else ""))
    rank = i.get("rank") or ", ".join(j.get("found") or []) or "Вакансия"
    bits = [f"<b>{e(rank)}</b>"] + ([e(i["vessel"])] if i.get("vessel") else [])
    if i.get("salary"):
        bits.append(f"💰 {e(i['salary'])}")
    if i.get("joining"):
        bits.append(f"📅 {e(i['joining'])}")
    company = nice_company(j, i)
    # название вакансии — только если оно что-то добавляет к должности (не «CHIEF OFFICER» и не «… — DOF»)
    title = re.sub(r"\s+[—–-]\s+" + re.escape(company) + r"\s*$", "", j["title"].strip(), flags=re.I) if company else j["title"].strip()
    plain = lambda t: re.sub(r"[^a-zа-я0-9]+", " ", t.lower()).strip()
    if not i.get("vessel") and not i.get("salary") and plain(title) not in (plain(rank), plain(rank.replace("/", " "))):
        bits.append(f"<i>{e(short(title, 60))}</i>")
    src = j["source"].replace("Telegram: ", "")
    if src in ("Сайты компаний", "Сайты агентств"):
        src = ""   # компания и так указана
    company = company or src or "—"
    where = f"<b>{e(company[:32])}</b>" if company != src else e(company[:32])
    if src and company.lower() != src.lower():
        where += f" · {e(src[:32])}"
    line = (f"{mark}{when} · " + " · ".join(bits) + f"\n   {where} · <a href=\"{e(j['url'])}\">открыть</a>"
            + gmail_link(j, i))
    more = j.get("_more") or []
    other_src = [m for m in more if m["source"] != j["source"]]
    same_src = [m for m in more if m["source"] == j["source"]]
    if same_src:
        line += " · ещё такие же: " + ", ".join(f'<a href="{e(m["url"])}">{n}</a>' for n, m in enumerate(same_src[:6], 2))
    also = [a.replace("Telegram: ", "") for a in j.get("also") or []]
    links = [f'<a href="{e(m["url"])}">{e(m["source"].replace("Telegram: ", ""))}</a>' for m in other_src[:4]]
    links += [e(a) for a in also if a not in {m["source"].replace("Telegram: ", "") for m in other_src}][:max(0, 4 - len(links))]
    if links:
        extra = len(other_src) + len(also) - len(links)
        line += "\n   <i>также в: " + ", ".join(links) + (f" и ещё {extra}" if extra > 0 else "") + "</i>"
    if why and ev.get("reasons"):
        line += "\n   <i>" + e(" · ".join(ev["reasons"][:3])) + "</i>"
    return line


def render(day):
    """Список в чате: шапка (с кнопками), «⭐ Главное», затем крупные свёрнутые блоки.
    Возвращает список сообщений; кнопки к шапке добавляет publish()."""
    # Фильтры владельца (/exclude, /salary, /joining): скрытые вакансии остаются в day.json,
    # просто не показываются — если фильтр снять, они вернутся в список
    settings = features.load_settings()
    today = datetime.now(LOCAL_TZ).date()
    shown = [j for j in day["jobs"] if not features.hidden_reason(j, settings, today) and not stale(j)]
    hid = [j for j in day["jobs"] if features.hidden_reason(j, settings, today) or stale(j)]
    n_hidden = len(hid)
    n_stale = sum(not features.hidden_reason(j, settings, today) for j in hid)
    hid_day = dict(day, jobs=hid)   # скрытые можно открыть в приложении (владелец 22.12.2026)
    classify(hid_day)
    day = dict(day, jobs=shown)
    classify(day)
    prof, mkt = match.load_profile(), match.market(features.load_stats())
    for j in shown + hid:
        j["ev"] = match.evaluate(j, prof, mkt, today)
    app_day = day                  # приложению — всё, как было
    junk = [j for j in shown if is_junk(j)]
    # в чате — только сегодняшнее и только на мои должности; висящие с прошлых дней (📌) и прочее — в 📱
    hanging = [j for j in shown if not is_junk(j) and is_old(j)]
    other = [j for j in shown if not is_junk(j) and not is_old(j) and not my_rank(j)]
    listed = merge_dups([j for j in shown if not is_junk(j) and not is_old(j) and my_rank(j)])
    n_dups = len(shown) - len(junk) - len(hanging) - len(other) - len(listed)
    shown = listed
    # порядок в каждом блоке: сегодняшние → висящие с прошлых дней (📌); среди сегодняшних
    # сначала ⭐ (оценка 70+), потом остальные — по времени, свежие выше; висящие — по оценке
    order = lambda j: (is_old(j), j["ev"]["score"] < 70, -j["ev"]["score"] if is_old(j) else 0,
                       -datetime.fromisoformat(j["time"]).timestamp())

    lin = sorted([j for j in shown if j["source"] == "LinkedIn"], key=order)
    others = [j for j in shown if j["source"] != "LinkedIn"]
    uk = sorted([j for j in others if j.get("uk")], key=order)
    plain = [j for j in others if not j.get("uk")]
    jdp = sorted([j for j in plain if j["junior_dp"] or j["dp_officer"]], key=order)
    off = sorted([j for j in plain if j["offshore"] and not (j["junior_dp"] or j["dp_officer"])], key=order)
    rest = sorted([j for j in plain if not j["offshore"] and not (j["junior_dp"] or j["dp_officer"])], key=order)
    n_new = sum(j["new"] for j in shown)
    n_old = sum(is_old(j) for j in shown)

    def sub_name(j, groups, other):
        v = ((j.get("info") or {}).get("vessel") or "").lower() + " " + j["title"].lower()
        return next((n for n, ws in groups if any(w in v for w in ws)), other)

    def grouped(js, groups, other):
        """Блок с подзаголовками по типам судов: [(подзаголовок, [вакансии])]."""
        sub = {}
        for j in js:
            sub.setdefault(sub_name(j, groups, other), []).append(j)
        return [(n, sub[n]) for n, _ in groups + [(other, [])] if sub.get(n)]

    off_groups = [(n.replace("🛢 Оффшор · ", ""), ws) for n, ws in OFFSHORE_GROUPS]
    blocks = []   # (заголовок, [(подзаголовок или "", [вакансии])])
    if jdp:
        blocks.append(("🎓 JDPO / DP-ДОЛЖНОСТИ", [("", jdp)]))
    if uk:
        blocks.append(("🇬🇧 UK WORK PERMIT", [("", uk)]))
    uk_empty = ("\n<b>🇬🇧 UK WORK PERMIT — пока 0</b>\n<i>Сегодня UK-вакансий ещё не было, пришлю, как только появятся"
                + (f" (вчера было {day['uk_prev']})" if day.get("uk_prev") else "") + ".</i>") if not uk else ""
    if lin:
        blocks.append(("🔗 LINKEDIN · ОФФШОР / DP", [("", lin)]))
    if off:
        blocks.append(("🛢 ОФФШОР", grouped(off, off_groups, "тип судна не указан")))
    if rest:
        blocks.append(("🚢 ТОРГОВЫЙ ФЛОТ", grouped(rest, MERCHANT_GROUPS, "❔ тип не указан")))

    date_ru = f"{day['date'][8:10]}.{day['date'][5:7]}"
    head = (f"⚓ <b>Вакансии · {date_ru}</b>\n━━━━━━━━━━━━━━\n"
            + (f"🆕 <b>{n_new} новых</b> · " if n_new else "") + f"всего <b>{len(shown)}</b>\n"
            + " · ".join(x for x in [f"🎓 JDPO/DP <b>{len(jdp)}</b>" if jdp else "",
                                     f"🇬🇧 UK <b>{len(uk)}</b>",
                                     f"🛢 Оффшор <b>{len(off)}</b>" if off else "",
                                     f"🚢 Торговый <b>{len(rest)}</b>" if rest else ""] if x) + "\n"
            + (f"📱 в приложении ещё: {len(hanging)} открытых с прошлых дней" if hanging else "")
            + (f"{', ' if hanging else '📱 в приложении ещё: '}{len(other)} на другие должности (3rd Officer, AB…)" if other else "")
            + ("\n" if hanging or other else "")
            + ("🙈 скрыто: " + ", ".join(x for x in [f"{n_stale} старше {MAX_AGE_DAYS} дней" if n_stale else "",
                                                     f"{n_hidden - n_stale} твоими фильтрами" if n_hidden > n_stale else ""] if x)
               + " (📱 → ⚙️ Ещё → Скрытые)\n" if n_hidden else "")
            + (f"🧹 убрал повторы: {n_dups}" + (f", «только для своих» и не штурман: {len(junk)}" if junk else "")
               + " (всё есть в 📱)\n" if n_dups or junk else "")
            + f"<i>обновлено в {datetime.now(LOCAL_TZ):%H:%M}</i>" + uk_empty)
    parts = [head]

    # «Главное» — лучшие по оценке «подходит мне» (без ❌ и 🚩); новые — вперёд при равной оценке
    good = [j for j in shown if j["ev"]["score"] >= 60 and not j["ev"]["blocked"] and not j["ev"]["flag"]]
    # сегодняшние — вперёд, висящие с прошлых дней (📌) — после них, чтобы «Главное» не было одним и тем же
    top = sorted(good, key=lambda j: (is_old(j), -j["ev"]["score"], not j["new"]))[:TOP_MAX]
    if top:
        nn = sum(j["new"] for j in top)
        title = "⭐ <b>Лучшее для тебя</b>" + (f" · 🆕 {nn}" if nn else "")
        hint = "" if prof.get("filled") else "\n<i>оценка по настройкам по умолчанию — заполни анкету: /profile</i>"
        parts.append(title + hint + "\n━━━━━━━━━━━━━━\n" + "\n\n".join(card_line(j, why=True) for j in top))

    # Длина так, как её считает Telegram: без тегов и ссылок, эмодзи = 2 знака (UTF-16)
    visible = lambda t: len(html.unescape(re.sub(r"<[^>]+>", "", t)).encode("utf-16-le")) // 2
    for name, subs in blocks:
        total = sum(len(js) for _, js in subs)
        nn = sum(x["new"] for _, js in subs for x in js)
        overview = " · ".join(f"{n} {len(js)}" for n, js in subs if n)
        title = f"<b>{name} — {total}</b>" + (f" · 🆕 {nn}" if nn else "") + (f"\n<i>{overview}</i>" if overview else "")
        lines = []
        for n, js in subs:
            if n:
                lines.append(f"<b>▸ {n}</b>")
            lines += [card_line(j) + "\n" for j in js]   # пустая строка между карточками — легче читать
        chunk, k = [], 0

        def flush(chunk, k):
            t = title if not k else f"<b>{name}</b> · продолжение {k + 1}"
            return t + "\n<blockquote expandable>" + "\n".join(chunk).rstrip() + "</blockquote>"
        for c in lines:
            trial = flush(chunk + [c], k)
            if chunk and (visible(trial) > MAX_LEN or len(trial) > 8000 or trial.count("<a ") > 90):
                parts.append(flush(chunk, k))
                chunk, k = [], k + 1
            chunk.append(c)
        if chunk:
            parts.append(flush(chunk, k))
    export_app(app_day, settings, hid)
    return parts


PHONE_RE = re.compile(r"(?<![\w/=.])\+\d[\d\s().-]{7,16}\d")


def phone_of(j):
    """Телефон / WhatsApp из текста вакансии (только с «+» и кодом страны, чтобы не путать с номерами постов)."""
    m = PHONE_RE.search((j.get("title") or "") + "\n" + (j.get("full") or ""))
    return re.sub(r"[^\d+]", "", m.group(0).replace("(0)", "")) if m and 10 <= len(re.sub(r"\D", "", m.group(0))) <= 15 else ""


def export_app(day, settings, hid=()):
    """docs/jobs.json — данные для страницы-приложения (docs/app.html на GitHub Pages)."""
    from urllib.parse import urlencode
    jobs, hidden_jobs = [], []
    hid_ids = {id(j) for j in hid}
    # старше 2 дней — в отдельный список «Скрытые» (вкладка «⚙️ Ещё»); репосты — одной карточкой
    for j in merge_dups([x for x in day["jobs"] if not stale(x)]) + list(hid):
        i = features.tidy_info(j.get("info") or summarize(j["title"]))
        mail = mail_url(j, i)
        more = [m["source"] for m in j.get("_more") or [] if m["source"] != j["source"]]
        if more:
            j["also"] = list(dict.fromkeys((j.get("also") or []) + more))
        (hidden_jobs if id(j) in hid_ids else jobs).append({"rank": i.get("rank") or "Вакансия", "vessel": i.get("vessel", ""),
                     "salary": i.get("salary", ""), "usd": features.salary_usd_month(i.get("salary")),
                     "joining": i.get("joining", ""), "contract": i.get("contract", ""),
                     "company": (j.get("company") or i.get("company") or "")[:40],
                     "source": j["source"].replace("Telegram: ", ""), "place": j.get("place", ""),
                     "url": j["url"], "mail": mail, "uk": j.get("uk", ""), "text": j["title"][:300],
                     "time": j["time"], "new": bool(j["new"]), "repeat": bool(j.get("repeat")),
                     "also": [a.replace("Telegram: ", "") for a in j.get("also", [])][:8],
                     "off": bool(j["offshore"]), "dp": bool(j["junior_dp"] or j["dp_officer"]),
                     "jdpo": bool(j["junior_dp"]), "nondp": bool(j.get("non_dp")), "dph": bool(j.get("dp_hours")), "score": j["ev"]["score"], "why": j["ev"]["reasons"],
                     "blocked": j["ev"]["blocked"], "flag": j["ev"]["flag"], "watch": j["ev"]["watch"],
                     "entry": j["ev"].get("entry", False), "key": job_key(j["url"]),
                     "first_seen": j.get("first_seen", ""),
                     # «мои должности» (как в чате, но и висящие с прошлых дней) — в приложении сверху
                     "mine": my_rank(j) and not is_junk(j), "old": is_old(j),
                     "tr": is_turkish(j),   # экран «🇹🇷 Турция» (17.12.2026)
                     "region": job_region(j),   # экраны «🌍 Африка» / «🌊 Каспий» (17.12.2026)
                     # контакты крюинга одной кнопкой в приложении (12.12.2026)
                     "email": i.get("email", ""), "tg": i.get("tg", ""), "phone": phone_of(j)})
        if id(j) in hid_ids:   # почему скрыта: exclude / salary / joining — фильтр владельца, old — старше 2 дней
            hidden_jobs[-1]["hide"] = features.hidden_reason(j, settings) or "old"
    stats = features.load_stats()
    now = datetime.now(LOCAL_TZ)
    try:
        bot_name = json.loads(Path("commands.json").read_text()).get("username", "")
    except Exception:
        bot_name = ""
    data = {"date": day["date"], "updated": now.isoformat(timespec="minutes"), "hidden": len(hidden_jobs), "bot": bot_name,
            "settings": {k: settings.get(k) for k in ("exclude", "min_salary", "joining_days")},
            "stats": features.summary(stats, features.week_of(now))
            or features.summary(stats, features.week_of(now - timedelta(days=7))),
            "jobs": jobs, "hidden_jobs": hidden_jobs,
            "interview": {"sections": interview.SECTIONS, "ask": interview.INTERVIEW_ASK}}
    try:
        APP_DATA.parent.mkdir(exist_ok=True)
        APP_DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    except Exception as e:
        print(f"Не сохранил данные для приложения: {e}")


def keyboard(web_app=True):
    """Кнопки под шапкой. web_app — открывать страницу внутри Telegram (работает в личном чате);
    если Telegram такую кнопку не принял — обычная ссылка."""
    btn = lambda text, frag: ({"text": text, "web_app": {"url": APP_URL + frag}} if web_app
                              else {"text": text, "url": APP_URL + frag})
    return {"inline_keyboard": [[btn("📱 Открыть все вакансии", "")],
                                [btn("📊 Зарплаты", "#stats"), btn("⚙️ Фильтры", "#settings")]]}


def publish(day, report=None):
    parts = render(day) if day["jobs"] else ["📋 Вакансий за сегодня пока нет."]
    new_ids = []
    if report:  # отчёт об источниках — отдельным сообщением перед списком
        new_ids.append(send("Источники:\n" + html.escape("\n".join(report)), html_mode=True))
        time.sleep(1.5)
    for n, part in enumerate(parts):
        if n == 0 and day["jobs"]:
            try:
                new_ids.append(send(part, html_mode=True, markup=keyboard(True), strict=True))
            except Exception as e:
                print(f"Кнопка-приложение не прошла ({e}), отправляю обычной ссылкой")
                new_ids.append(send(part, html_mode=True, markup=keyboard(False)))
        else:
            new_ids.append(send(part, html_mode=True))
        time.sleep(1.5)   # не частим, чтобы не упереться в лимит Telegram
    # Удаляем из чата всё, что было до нового списка: старые списки, сообщения прошлых дней
    clear_chat(day.get("cleared_upto", 0) + 1, min(new_ids) - 1)
    day["cleared_upto"] = min(new_ids) - 1
    day["msg_ids"] = new_ids
    for j in day["jobs"]:
        j["new"] = False
    day["last_list"] = datetime.now(timezone.utc).isoformat()


# ---------- Справочник крюингов ----------
CO_WORDS = ["chief officer", "c/o", "chief mate", "choff", "ch/off", "co/dpo", "co/sdpo",
            "старпом", "старший помощник", "ст. помощник", "ст.помощник"]
SO_WORDS = ["second officer", "2nd officer", "2/o", "2off", "2nd off", "2/off", "2o/dpo"]
VESSELS = {"Bulk": ["bulk", "балкер"], "Tanker": ["tanker", "танкер", "vlcc", "aframax"],
           "Chemical": ["chem"], "LPG/LNG": ["lpg", "lng", "gas carrier", "газовоз"],
           "Container": ["container", "контейнер"], "General cargo": ["general cargo", "mpp", "сухогруз"],
           "Offshore": ["psv", "ahts", "aht ", "aht,", "aht/", "anchor handl", "offshore", "dp2", "dp1", "оффшор", "mpsv", "dsv"],
           "Tug": ["tug", "буксир"], "Ro-Ro/PCTC": ["ro-ro", "roro", "pctc", "car carrier"],
           "Reefer": ["reefer", "рефрижер"], "Passenger": ["passenger", "cruise", "пассажир"],
           "Dredger": ["dredg", "земснаряд"]}
FREE_MAIL = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "mail.ru", "ukr.net",
             "yandex.ru", "i.ua", "icloud.com", "bk.ru", "inbox.ru", "list.ru", "meta.ua", "yandex.ua"}


def send_stats(stats, week):
    """Отправляет статистику зарплат; сообщение не стирается при обновлении списка (до следующей недели)."""
    text = features.report(stats, week)
    if not text:
        return
    mid = send(text, html_mode=True)
    if stats.get("msg") and stats["msg"] != mid:
        delete(stats["msg"])          # прошлая статистика (если она моложе 48 ч, иначе останется в истории)
    stats["msg"] = mid


def main():
    seen = load_seen() or set()
    SEEN_NOW.update(seen)
    force_now = Path("force.txt").exists()   # «обнови сейчас»: файл кладут вручную
    if force_now:
        Path("force.txt").unlink()
    global JOIN_NOW
    global JOIN_EXTRA
    if Path("join_now.txt").exists():        # «вступи в группы сейчас» (короткие паузы вместо 2 ч, лимит 3 в сутки)
        m = re.search(r"extra\s*=\s*(\d)", Path("join_now.txt").read_text())
        JOIN_EXTRA = int(m.group(1)) if m else 0   # «и ещё в 2 вступи» — разово сверх 3, только по слову владельца
        Path("join_now.txt").unlink()
        JOIN_NOW = force_now = True
    crew = crewings.load()
    if Path("send_crewings.txt").exists():   # «пришли справочник сейчас»
        Path("send_crewings.txt").unlink()
        crew["send_now"] = True
    if crew.get("file_msg"):
        KEEP_IDS.append(crew["file_msg"])
    if features.load_stats().get("msg"):     # статистика зарплат держится в чате неделю
        KEEP_IDS.append(features.load_stats()["msg"])
    day = load_day()
    load_history()
    today = datetime.now(LOCAL_TZ).strftime("%Y-%m-%d")
    new_day = day["date"] != today
    if new_day:
        # Новый день: очищаем чат за прошлые дни и начинаем новый список
        day = {"date": today, "jobs": [], "msg_ids": [], "last_list": "",
               "uk_prev": sum(1 for j in day["jobs"] if j.get("uk")),
               "cleared_upto": day.get("cleared_upto", 0), "force": True}
    KEEP_IDS.extend(day.get("alert_ids", []))   # оповещения дня чистка не трогает (на новый день — удаляются)
    try:                                         # ответы на /addchannel и т.п. (commands.py) — тоже до конца дня
        KEEP_IDS.extend(k[0] for k in json.loads(Path("commands.json").read_text()).get("keep", []) if k[1] == today)
    except Exception:
        pass

    # (ключ, подпись, функция, начало id вакансий этого источника)
    sources = [("crewell", "crewell.net", get_crewell, "crewell-"),
               ("ukrcrewing", "ukrcrewing.com.ua", get_ukrcrewing, "ukrcrewing-"),
               ("companies", "Сайты компаний", get_companies, "co-")]
    sources += [(n, n, lambda n=n: get_site(n), f"{n}-") for n in SITES]
    sources += [(n, n, lambda n=n: get_sitemap(n), f"{n}-") for n in SITEMAPS]
    sources += [("linkedin", "LinkedIn", get_linkedin, "linkedin-")]
    if any(jobapi_keys().values()):      # API Adzuna / Reed — только если владелец завёл ключи
        sources += [("jobapi", "Adzuna / Reed (UK)", get_jobapi, "api-")]
    if os.environ.get("TAVILY_API_KEY"):   # поиск в интернете — только если владелец завёл ключ Tavily
        sources += [("websearch", "Поиск в интернете", get_websearch, "web-")]
    sources += [("agencies", "Сайты агентств", lambda: sitefinder.get_agencies(sys.modules[__name__]), "ag-")]
    user_list = []
    try:
        import tguser
        if tguser.available():      # группы и закрытые каналы — под аккаунтом владельца
            gone = discover.removed_channels() | tguser.dead()   # убранные и несуществующие группы
            user_list = [c for c in tguser.USER_CHANNELS + discover.user_channels() if c.lower() not in gone]
    except Exception as e:
        print(f"Telegram под аккаунтом недоступен: {e}")
    user_low = {c.lower() for c in user_list}
    # группа без веб-страницы (например, подключённая через /addchannel) читается только под аккаунтом
    sources += [(f"tg:{c}", f"Telegram: @{c}", lambda c=c: get_channel(c), f"tg-{c}/")
                for c in CHANNELS if c.lower() not in user_low]
    titles = discover.load_state().get("titles", {})   # закрытые группы «id<номер>» — по названию
    sources += [(f"tg:{c}", f"Telegram: «{titles[c]}»" if c in titles else f"Telegram: @{c}",
                 lambda c=c: get_user_channel(c), f"tg-{c}/")
                for c in dict.fromkeys(user_list)]

    # Проверка идёт каждые 15 минут; справочник крюингов — раз в ~40 минут («полная» проверка).
    # LinkedIn — каждую проверку, но всего по 3 запроса (по кругу), чтобы он не блокировал
    last_full = datetime.fromisoformat(day["last_full"]) if day.get("last_full") else None
    full_run = force_now or last_full is None or datetime.now(timezone.utc) - last_full >= timedelta(minutes=40)
    if full_run:
        day["last_full"] = datetime.now(timezone.utc).isoformat()
    else:
        print("Быстрая проверка: без справочника крюингов (LinkedIn — по 3 запроса каждую проверку)")
    sent = 0
    report = []  # отчёт об источниках (новые, сломались, заработали) — придёт одним сообщением
    health = load_health()
    for key, label, fetch, prefix in sources:
        # Версия набора ключевых слов. При смене слов увеличиваем её — тогда
        # все источники подключаются заново и старые посты не присылаются разом.
        marker = f"source-v{KEYWORDS_VERSION}-" + key
        hw_old = [x for x in seen if x.startswith(f"hw|{key}|")]
        covered = f"cov|{key}|{today}" in seen
        if key.startswith("tg:") and covered and hw_old:
            STOP_AT[key[3:]] = int(hw_old[0].rsplit("|", 1)[1])
        try:
            jobs = fetch()
        except Exception as e:  # один сломавшийся источник не должен ломать остальные
            print(f"Ошибка в источнике {label}: {e}")
            health_fail(health, key, label, today, report)
            if marker not in seen and "fail-" + key not in seen:
                report.append(f"❌ {label} — не открылся (сообщу об этом один раз)")
                seen.add("fail-" + key)
            continue
        print(f"{label}: найдено {len(jobs)}")
        health_ok(health, key, label, today, report)

        is_channel = key.startswith("tg:")
        first_time = marker not in seen
        if first_time:
            was_connected = any(x.startswith("source-v") and x.endswith("-" + key) for x in seen)
            if not was_connected:
                report.append(f"✅ {label} — подходящих постов сейчас: {len(jobs)}")
            seen.add(marker)

        site_max = max([num(x) for x in seen if x.startswith(prefix)] or [0])
        day_urls = {j["url"] for j in day["jobs"]}
        day_fps = {j.get("fp") for j in day["jobs"] if j.get("fp")}
        # Одна и та же вакансия на разных сайтах (ojcrew = portalmorski, агрегаторы) или дважды на одном —
        # узнаём по одинаковому подробному названию (короткие вроде «Chief Officer» не сравниваем)
        day_tkeys = {title_key(j["title"]) for j in day["jobs"] if not j["source"].startswith("Telegram")}
        for job in reversed(jobs):  # от старых к новым
            known = job["id"] in seen
            if is_channel:
                # У постов в каналах есть дата — берём всё, что опубликовано сегодня
                when = datetime.fromisoformat(job["date"]) if job.get("date") else None
                if not when or when < today_start():
                    continue
            else:
                # У сайтов даты нет — «сегодняшняя» = впервые увидели сегодня.
                # При первом подключении сайта его старые вакансии не берём.
                always = job.get("company") in TRACKED_COMPANIES   # открытые вакансии компании — всегда в ленте
                if first_time and not was_connected and not always:
                    continue
                if known and not always and job["id"] not in day.get("today_ids", []):
                    continue
                if not known and not always and key in SEQUENTIAL and num(job["id"]) <= site_max:
                    continue  # старая вакансия, которую сайт снова показал — не сегодняшняя
                when = datetime.now(timezone.utc)
            fp = job.get("fp")
            tkey = "" if is_channel else title_key(job["title"])
            words = word_set(job["title"]) if is_channel else set()
            twin = (next((x for x in day["jobs"] if x["url"] == job["url"]), None) if job["url"] in day_urls else None) \
                or (next((x for x in day["jobs"] if x.get("fp") == fp), None) if fp and fp in day_fps else None) \
                or (next((x for x in day["jobs"] if tkey and title_key(x["title"]) == tkey
                          and not x["source"].startswith("Telegram")), None) if tkey and tkey in day_tkeys else None) \
                or (near_dup(words, day["jobs"], label) if is_channel else None)
            if twin is not None or job["url"] in day_urls or (fp and fp in day_fps) or (tkey and tkey in day_tkeys):
                if twin is not None:
                    add_also(twin, label)    # та же вакансия ещё в одной группе / на другом сайте
                continue
            # Канал повторил вакансию, которую уже публиковал в прошлые дни — в списке она будет,
            # но с пометкой «🔁 повтор», чтобы было видно, что это не свежая вакансия
            repeat = bool(fp and fp in seen and not any(fp == x.get("fp") for x in day["jobs"])
                          and is_channel and not known)
            # UK Work Permit: в постах каналов весь текст уже есть, на сайтах догружаем страницу
            uk = (uk_permit(job["title"])
                  or (deep_uk_check(job["url"]) if not is_channel and key != "linkedin"
                      and (not known or job.get("company") in TRACKED_COMPANIES) else "")
                  or ("" if is_channel else SITES.get(key, {}).get("uk_note", ""))
                  or ("UK в названии вакансии" if not is_channel and UK_WORD_RE.search(job["title"]) else ""))
            if not is_channel:
                job["title"] += deep_dp_note(job, key)
            # Полный текст (пост канала или открытая страница сайта): условия и признаки мошенников
            full = job["title"] if is_channel else job["title"] + " — " + PAGE_TEXT.get(job["url"], "")
            first_seen = seen_before(job, fp, tkey, words, today)
            day["jobs"].append({
                "full": re.sub(r"\s+", " ", full)[:FULL_KEEP],
                "req": match.requirements(full), "flags": match.red_flags(full),
                "first_seen": first_seen,
                "uk": uk,
                "title": short(job["title"]), "url": job["url"], "source": label,
                "found": job.get("found") or [], "fp": fp,
                "offshore": bool(is_offshore(job["title"] + " " + job["url"].replace("-", " "))
                                 or SITES.get(key, {}).get("offshore") or job.get("offshore")),
                "info": summarize(job["title"] + " " + job["url"].split("/")[-1].replace("-", " ")),
                "company": job.get("company", ""), "place": job.get("place", ""),
                "new": not known, "repeat": repeat,
                "time": when.astimezone(timezone.utc).isoformat(),
            })
            day_urls.add(job["url"])
            if tkey:
                day_tkeys.add(tkey)
            if fp:
                day_fps.add(fp)
            if not known:
                sent += 1
        seen.update(j["id"] for j in jobs)
        seen.update(j["fp"] for j in jobs if j.get("fp"))
        seen.update(AB_CHECKED)
        # Запоминаем самый новый пост и то, что сегодня канал уже прочитан целиком
        top = max([LAST_POST.get(key, 0)] + [num(j["id"]) for j in jobs]
                  + [int(x.rsplit("|", 1)[1]) for x in hw_old])
        seen.difference_update(hw_old)
        seen.add(f"hw|{key}|{top}")
        seen.difference_update({x for x in seen if x.startswith(f"cov|{key}|")})
        seen.add(f"cov|{key}|{today}")


    # Компании, которые пишут «можно без оффшорного опыта», запоминаем — их вакансии потом выше
    try:
        fresh = [j for j in day["jobs"] if j.get("new") and not j.get("entry_seen")]
        match.remember_entry(fresh, today)
        match.remember_companies(fresh, today)
        for j in day["jobs"]:
            if j.get("new"):
                j["entry_seen"] = True
    except Exception as e:
        print(f"Компании «вход в оффшор»: {e}")
    send_alerts(day)

    # Список обновляем раз в 45 минут, и только если появились новые вакансии
    settings = features.load_settings()
    has_new = any(j["new"] and not features.hidden_reason(j, settings, datetime.now(LOCAL_TZ).date())
                  for j in day["jobs"])
    last = datetime.fromisoformat(day["last_list"]) if day["last_list"] else None
    due = last is None or datetime.now(timezone.utc) - last >= LIST_EVERY - timedelta(minutes=10)
    published = False
    if (has_new and due) or report or day.pop("force", False) or force_now:
        try:
            publish(day, report)
            published = True
            print("Список обновлён")
        except Exception as e:  # даже если отправка не удалась — найденные вакансии сохраняем
            print(f"Не удалось отправить список: {e}")
    if not published and day["jobs"]:
        # Приложение обновляем при КАЖДОЙ проверке, не раз в 45 минут вместе со списком:
        # иначе 🔔 о новой вакансии уже в чате, а в приложении её ещё нет (12.12.2026)
        try:
            import copy
            render(copy.deepcopy(day))
        except Exception as e:
            print(f"Не обновил данные приложения: {e}")

    now = datetime.now(LOCAL_TZ)
    this_week = now.strftime("%G-%V")
    if full_run:
        crewings.update(sys.modules[__name__], crew, ALL_POSTS, seconds=240)
        try:
            discover.run(sys.modules[__name__], day)   # новые каналы, на которые ссылаются в постах
        except Exception as e:
            print(f"Поиск новых каналов: {e}")
        try:
            sitefinder.run(sys.modules[__name__], crew, day)   # страницы вакансий на сайтах агентств
        except Exception as e:
            print(f"Поиск сайтов агентств: {e}")
    if (now.weekday() == 0 and now.hour >= 9 and crew["last_file"] != this_week
            and crew["companies"]) or crew.pop("send_now", False):
        try:
            if crew.get("file_msg"):            # старый файл убираем, чтобы не путаться
                delete(crew["file_msg"])
                if crew["file_msg"] in KEEP_IDS:
                    KEEP_IDS.remove(crew["file_msg"])
            crew["file_msg"] = crewings.send_file(sys.modules[__name__], crew)
            crew["last_file"] = this_week
        except Exception as e:
            print(f"Не удалось отправить справочник: {e}")
    # Справочник всегда закреплён вверху чата
    if crew.get("file_msg") and crew.get("pinned") != crew["file_msg"]:
        try:
            r = tg("pinChatMessage", data={"chat_id": CHAT_ID, "message_id": crew["file_msg"],
                                           "disable_notification": "true"})
            if r.ok:
                crew["pinned"] = crew["file_msg"]
            else:
                print(f"Не удалось закрепить справочник: {r.text}")
        except Exception as e:
            print(f"Не удалось закрепить справочник: {e}")
    crewings.save(crew)

    # Статистика зарплат: копим за неделю, по понедельникам (после 9:00) присылаем итог прошлой недели
    stats = features.load_stats()
    features.collect(stats, day["jobs"], now)
    last_week = features.week_of(now - timedelta(days=7))
    if (now.weekday() == 0 and now.hour >= 9 and stats.get("last_sent") != last_week
            and settings.get("weekly_stats", True) and stats["weeks"].get(last_week)):
        try:
            send_stats(stats, last_week)
            stats["last_sent"] = last_week
        except Exception as e:
            print(f"Не удалось отправить статистику: {e}")
    features.save_stats(stats)

    if LAST_SENT:
        day["last_msg_id"] = LAST_SENT
    save_day(day)
    save_seen(seen)
    save_history()
    ocr.save()
    if "tguser" in sys.modules:
        try:
            sys.modules["tguser"].close()
        except Exception:
            pass
    HEALTH_FILE.write_text(json.dumps(health, ensure_ascii=False, indent=0, sort_keys=True))
    print(f"Новых вакансий: {sent}")


if __name__ == "__main__":
    main()
