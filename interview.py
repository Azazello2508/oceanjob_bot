"""Вопросы к собеседованию на JDPO / DP Trainee: подсказки по-русски.
Их берут tracker.interview_text (/interview в чате) и приложение (вкладка «🎤 Интервью», через docs/jobs.json)."""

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
