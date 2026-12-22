"""Вопросы к собеседованию на JDPO / DP Trainee / 2nd–3rd Officer в оффшор.
Каждый вопрос — (вопрос, подсказка по-русски, пример ответа по-английски; в [скобках] — подставить своё).
Берут tracker.interview_parts (/interview в чате) и приложение (вкладка «🎤 Интервью», через docs/jobs.json → interview).
Факты сверены 22.12.2026: IMO MSC.1/Circ.1580, MTS DP Operations Guidance, схема Nautical Institute, чеклист 500 м Offshore Norge."""

DP_BASICS = [
    ("What is Dynamic Positioning and what are the main parts of a DP system?",
     "Удержание места и курса только своими движителями, без якорей. Части: питание (генераторы, щиты, UPS), движители и рули, "
     "управление (компьютеры, консоль, joystick), датчики (гиро, ветер, MRU), позиционные системы (DGNSS, акустика, лазер/радар, taut wire). "
     "DP управляет тремя движениями: surge, sway, yaw. Качку (roll, pitch, heave) только измеряет.",
     "DP automatically keeps the vessel's position and heading using her own thrusters. The system has power, thrusters, control computers, "
     "sensors and position references. It controls surge, sway and yaw; roll, pitch and heave are only measured."),
    ("Difference between DP1, DP2 and DP3?",
     "DP1 — один отказ может привести к потере позиции. DP2 — один отказ активного элемента (генератор, движитель, щит, компьютер) — нет. "
     "DP3 — то же, плюс пожар или затопление любого одного отсека, поэтому оборудование разнесено по отсекам, есть резервный пост DP. "
     "Позиционных систем: DP1 — минимум 2, DP2 и DP3 — минимум 3 независимые.",
     "On DP1 a single fault may cause loss of position. On DP2 a single fault of an active component must not. DP3 must also survive "
     "the loss of one whole compartment by fire or flooding, so equipment is physically separated."),
    ("What is a Worst Case Failure (WCF / WCFDI)?",
     "WCF — самый тяжёлый единичный отказ по FMEA (часто — потеря одной секции щита и всех её движителей). "
     "WCFDI — расчётное намерение проекта: что должно остаться после такого отказа. От него зависят погодные лимиты: "
     "работаем так, чтобы оставшихся движителей хватило.",
     "It is the single failure with the biggest effect on DP capability, for example losing one switchboard and the thrusters on it. "
     "We only work in conditions where the vessel can still hold position after that failure."),
    ("What is consequence analysis?",
     "Функция DP2/DP3: система постоянно считает, удержится ли судно, если WCF случится прямо сейчас. Если нет — тревога. "
     "Тревога ещё не значит, что позиция потеряна: пропал запас. Действия: доложить SDPO, остановить работу по ASOG, "
     "сменить курс к погоде, добавить генератор или отойти.",
     "It continuously checks that the vessel would stay in position after the worst case failure. If I get this alarm we have lost our "
     "redundancy margin, so I inform the SDPO and we follow the ASOG – improve the heading, add power or stop and move off."),
    ("What is FMEA and what is it used for?",
     "Анализ: что случится с DP при отказе каждого элемента. Доказывается испытаниями: proving trials (при постройке и после переделок) "
     "и ежегодные annual DP trials. JDPO должен знать из него: WCF, как разделены щиты и движители, какая конфигурация разрешена.",
     "The FMEA shows how each failure affects station keeping and what the worst case failure is. It is verified by proving trials and "
     "annual DP trials. When I join, I read it first to learn the redundancy groups of the vessel."),
    ("What is ASOG (or WSOG) / CAMO / TAM?",
     "ASOG — таблица пределов для конкретной работы: уход по позиции и курсу, нагрузка движителей, ветер, потеря ПРС — и что делать. "
     "WSOG — то же для буровых работ на скважине. CAMO — таблица, как настроить судно, чтобы один отказ не превысил WCF. "
     "TAM — режим по оценке риска, где отказ может оказаться тяжелее WCF; только для менее опасных работ.",
     "The ASOG gives the limits for one specific activity and the action for each colour. CAMO is the most robust configuration, used for "
     "critical work. TAM is a risk-based mode for less critical work. I would keep the ASOG next to the console during the job."),
    ("Explain the alert levels: green, blue/advisory, yellow, red.",
     "Зелёный — норма. Синий (advisory) — что-то изменилось, но пределы не нарушены: сообщить, оценить риск, решить, продолжать ли. "
     "Жёлтый — резерв потерян или предел близко: безопасно остановить работу, готовиться отойти. "
     "Красный — позиция теряется: прекратить немедленно и уходить. Переход в жёлтый или красный — это DP-инцидент, о нём докладывают.",
     "Green is normal. Blue means something has changed, so we inform and assess the risk. Yellow means stop the work safely and prepare to "
     "leave. Red means we are losing position: stop at once and move to a safe location. Any yellow or red is reported as a DP incident."),
    ("What is the DP capability plot and the DP footprint?",
     "Capability plot — расчёт: какой ветер с каждого направления судно выдержит, с целой системой и после WCF. "
     "Footprint — реальная картина: как судно «гуляло» вокруг точки за время наблюдения. Первое — теория, второе — проверка на практике.",
     "The capability plot is theoretical: the maximum wind from each direction, intact and after the worst case failure. "
     "The footprint is real: it shows how the vessel actually moved around the set point in given weather."),
    ("What control modes do you know?",
     "Manual (рычаги каждого движителя), Joystick (один рычаг, можно с авто-курсом), Auto DP (место и курс), Auto pilot / Auto track, "
     "Follow target (ROV, FPSO), Weathervane (курс по погоде, челночные танкеры). Главное — уметь мгновенно перейти на joystick или ручное.",
     "Manual, joystick, auto position, auto track, follow target and weathervane. Before critical work I make sure that I know how to take "
     "manual control without looking for the button, and that the changeover has been tested."),
    ("How is the power system arranged? What is an open or closed bus-tie?",
     "Щит разделён на секции, на каждой свои генераторы и движители. Bus-tie открыт — секции независимы: авария на одной не гасит другую. "
     "Закрыт — экономнее, но нужна защита, доказанная в FMEA. UPS держит консоли, компьютеры и датчики не меньше 30 минут.",
     "With an open bus-tie the switchboards are isolated, so a fault on one side cannot black out the other. A closed bus-tie saves fuel but "
     "needs proven protection. The UPS keeps the DP control system alive for at least 30 minutes."),
]

DP_REFS = [
    ("Which position reference systems do you know? Pros and cons?",
     "DGNSS/DGPS — везде, но тень от платформы, помехи, солнечная активность. HPR/HiPAP — акустика, не зависит от спутников, но шум винтов, "
     "пузырьки воздуха, глубина. Fanbeam/CyScan — лазер: точный, но боится дождя, тумана, солнца и чужих отражателей. "
     "RadaScan/RadaScan View — радар, погода мешает меньше. Taut wire — просто и надёжно, но малая глубина и течение.",
     "DGNSS works everywhere but can be shadowed near a platform. Acoustics are independent of satellites but sensitive to noise and "
     "aeration. Laser is accurate but affected by rain, fog and false reflections. Radar-based systems handle weather better. "
     "Taut wire is simple but limited by depth and current."),
    ("Why do you need three references, and is it OK to have three DGPS?",
     "Две расходятся — неясно, какая врёт; третья решает (voting, median check). Но три DGPS — это один принцип: общая помеха уведёт все сразу, "
     "и они «перевесят» верную систему. Нужны разные принципы: например DGNSS + лазер + радар.",
     "With three references the system can vote out the wrong one. But they must use different principles. Three DGNSS can fail together from "
     "one common cause and then outvote the correct system, so I would combine satellite with laser, radar or acoustics."),
    ("One reference starts to drift away from the others. What do you do?",
     "Не ждать тревоги: посмотреть разброс и вес (weighting) систем, сравнить с движением судна, гиро и ветром, глянуть в окно. "
     "Доложить SDPO, снять плохую систему (deselect), проверить, сколько осталось и что говорит ASOG. Записать в журнал. "
     "Нельзя: сбрасывать все системы сразу или перезапускать модель без понимания.",
     "I report it to the SDPO, compare it with the other references, the gyro and the visual picture, and deselect it if it is wrong. "
     "Then I check how many references remain and whether the ASOG status changes."),
    ("How does the DP system calculate position when references are lost?",
     "По математической модели (фильтр Калмана): система помнит силы, ветер и «течение» и недолго держит место по расчёту — dead reckoning / "
     "model control. Ошибка растёт с каждой минутой. Поэтому работу останавливают сразу, а не ждут, пока сигнал вернётся.",
     "It uses the mathematical model, built with a Kalman filter, for dead reckoning. It is good only for a short time because the error "
     "grows, so we stop the work, recover a reference or take manual control and move away."),
    ("Why does the DP system need time to settle, and what is 'DP current'?",
     "Модель учится: сравнивает расчёт с реальностью и всё непонятное (течение, волны, ошибки) складывает в «DP current». "
     "Обычно до начала работы ждут около 30 минут на точке; после большой смены курса — снова ждут. "
     "Поэтому «DP current» — не настоящее течение.",
     "The model has to learn the environment. DP current is really the sum of all unknown forces, not only the sea current. "
     "We normally let the vessel settle for about 30 minutes, or as the company procedure says, before moving in."),
    ("Which sensors feed the DP system and what if one fails?",
     "Гирокомпасы (курс), датчики ветра (feed-forward: система реагирует на порыв до сноса), MRU (качка — поправка на антенны и акустику). "
     "На DP2/DP3 их обычно по три. Отказ гиро — смотрим, что осталось, и ASOG. "
     "Датчик ветра врёт от вертолёта или в тени платформы — его снимают, иначе движители дадут ложный толчок.",
     "Gyros, wind sensors and motion reference units. For example, a helicopter or the platform can disturb a wind sensor, and the thrusters "
     "would react to false wind. I would tell the SDPO and deselect that sensor in time."),
]

DP_OPS = [
    ("What checks do you do before entering the 500 m zone?",
     "До входа, не внутри: DP-чеклист, проверка всех движителей и рулей, перехода auto → joystick → manual, аварийной остановки; ПРС и датчики; "
     "генераторы и щиты по CAMO; связь с платформой, машиной и палубой; погода и прогноз; автопилот выключен; "
     "разрешение платформы; план отхода. Два человека на мостике.",
     "Outside the zone I complete the checklist: thrusters and changeover to manual, references, sensors, power set-up, communications, weather "
     "and escape route. We enter only with permission from the installation and with the autopilot off."),
    ("How do you approach an installation safely?",
     "Никогда не ставить платформу путевой точкой и не идти носом прямо на неё. Идти по касательной, медленно (в ряде полей лимит 3–4 уз), "
     "встать на точку set-up (часто 1,5–2,5 длины судна), перейти в DP, дать системе устояться и подходить короткими шагами. "
     "Лучше подветренная сторона (drift-off): при отказе судно сносит ОТ платформы.",
     "I never steer directly at the installation. We come in at slow speed to a set-up position off the platform, go on DP, let it settle and "
     "then move in small steps. I prefer the lee side, so that if we lose power we drift away from the platform."),
    ("Difference between a drive-off and a drift-off?",
     "Drive-off — судно само уводят движители (ложная позиция, отказ движителя на полном ходу, ошибка оператора). Быстро, секунды. "
     "Drift-off — тяги не хватает (blackout, WCF, погода сильнее), сносит по ветру; времени чуть больше.",
     "In a drive-off the vessel is pushed away by her own thrusters, for example because of a false reference. In a drift-off she does not have "
     "enough thrust, for example after a blackout, and the weather moves her."),
    ("What would you do on a drive-off / drift-off?",
     "Drive-off: увидел рост скорости и нагрузки → сразу joystick/manual, убрать ложную тягу, при заклинившем движителе — emergency stop, увести судно в сторону от объекта. "
     "Drift-off: взять курс, при котором сносит мимо, использовать оставшиеся движители, машине — восстановить питание. "
     "В обоих случаях: красный сигнал, палуба и платформа предупреждены, капитан вызван, потом — запись и сохранение данных. JDPO — громко доложить и помогать SDPO.",
     "I call it out loud immediately. We take manual control, stop the wrong thruster if needed and move clear of the installation, raise the "
     "red alert, inform the deck, the platform and the Master. Afterwards we save the data and report the incident."),
    ("You lose all power close to a platform. What do you do?",
     "Красный сигнал, сообщить платформе и палубе (люди — в безопасное место), вызвать капитана и машину. UPS держит консоль: видно, куда и как быстро несёт. "
     "Аварийное восстановление питания, первый живой движитель — чтобы разойтись. Якорь рядом с платформой — опасно: трубы и кабели на дне.",
     "Red alert, warn the platform and clear the deck, call the Master and engine room. The DP console still works on UPS, so I watch the drift "
     "direction and report it. As soon as a thruster is back we use it to clear the installation. Anchoring is a last resort because of pipelines."),
    ("The weather is getting worse during cargo work alongside. What do you do?",
     "Следить не за ветром вообще, а за нагрузкой движителей и генераторов, уходами позиции, прогнозом и лимитами ASOG. "
     "Докладывать рано. Остановить, пока ещё спокойно: отсоединить шланги, закончить строп, отойти. Решение «стоп» может принять любой.",
     "I monitor thruster load, position excursions and the trend, not only the wind speed. I report early and we stop at the ASOG limit, "
     "disconnect hoses and move off in a controlled way. I would never wait for the alarm."),
    ("Is a DP vessel always 'restricted in her ability to manoeuvre'?",
     "Нет. По МППСС (правило 3g) — только когда сама работа ограничивает манёвр (водолазы, ROV, кабель, груз у платформы). "
     "Огни: красный-белый-красный; днём: шар-ромб-шар. Просто стоит в DP и ждёт — это судно на ходу.",
     "No. She is RAM only when the nature of her work restricts her, such as diving, ROV or cable work. Then she shows red-white-red lights or "
     "ball-diamond-ball. Just waiting on DP does not make her RAM."),
    ("What if you are on DP and another vessel is on a collision course?",
     "Рано вызвать по VHF (безопасная передача, свои ограничения), звук/свет, standby-судно, капитан и SDPO. Предупредить того, кто работает "
     "(водолазы, ROV, палуба), — им нужно время, чтобы закончить. Не ответили — уходить по плану.",
     "I call the Master and SDPO, contact the vessel early on VHF, use light and sound signals and ask the guard vessel for help. At the same "
     "time I warn the deck, ROV or divers, because they need time to recover before we can move."),
]

VESSELS = [
    ("What do you know about PSV operations?",
     "Доставка на платформу: палубный груз (контейнеры, трубы), навалочные (цемент, барит), жидкие (топливо, вода, буровой раствор, метанол). "
     "Важно: план палубы, крепление, остойчивость при частичной выгрузке, шланги (цвет, поплавки, проверка), люди не под грузом, мойка танков. "
     "Опыт торгового флота здесь — плюс: груз, остойчивость, MARPOL.",
     "A PSV carries deck cargo, dry bulk and liquids to installations. The main risks are suspended loads, hose handling, stability and "
     "working close to the platform. My cargo and stability background from [vessel types] helps me here."),
    ("What do you know about AHTS operations and their main danger?",
     "Постановка якорей буровой, буксировка. Главная опасность — остойчивость: натяжение троса сбоку может опрокинуть судно "
     "(Bourbon Dolphin, 2007). Знать: допустимые натяжения и углы, расчёт до работы, towing pins, аварийная отдача лебёдки, никого на палубе под нагрузкой.",
     "An AHTS handles rig anchors and tows. The biggest danger is loss of stability from high wire tension at the side, as in the Bourbon Dolphin "
     "accident. We calculate the limits before the job, know the emergency release and keep people clear of the wire."),
    ("What is special about DP for diving or ROV work?",
     "Водолаз и ROV связаны с судном: потеря позиции — угроза жизни. Водолазы — DP2 минимум (иногда заказчик требует DP3), световая DP-сигнализация на посту, "
     "длина шланга меньше расстояния до винтов. Нельзя менять курс, скорость или останавливать движитель без согласования с постом.",
     "Any loss of position can injure a diver or damage the ROV. So we need full redundancy, DP alert lights at dive control and closed-loop "
     "communication. I never move the vessel or change heading without agreement from dive or ROV control."),
    ("What do you know about walk-to-work / SOV operations?",
     "Судно держится у ветряка или платформы, люди идут по трапу с компенсацией качки. DPO следит за ходом трапа (gangway limits), качкой, "
     "местом и курсом. Перед переходом — зелёный свет от DPO и оператора трапа; жёлтый — людей на трап не пускать, готовиться отвести.",
     "The vessel stays on DP next to the turbine and technicians use a motion-compensated gangway. The DPO watches the position and gangway "
     "limits, and nobody crosses until the DPO and the gangway operator both confirm it is safe."),
]

SAFETY = [
    ("What is Stop Work Authority? Have you ever used it?",
     "Любой человек на борту может остановить опасную работу без наказания. В оффшоре спрашивают почти всегда. "
     "Приготовь СВОЙ настоящий случай: что увидел → остановил → что исправили → продолжили.",
     "Everyone can and must stop a job if it is unsafe. For example, on [vessel] I stopped [job] because [reason]. We held a new toolbox talk, "
     "fixed the problem and then continued safely."),
    ("What is a toolbox talk, a risk assessment and a permit to work?",
     "Risk assessment — заранее: опасности, меры, остаточный риск. Permit to work — письменное разрешение на опасную работу "
     "(огневые, высота, закрытые помещения). Toolbox talk — короткий разговор прямо перед работой: кто что делает, опасности, когда стоп. "
     "Условия изменились — остановиться и пересмотреть (management of change).",
     "The risk assessment identifies hazards and controls, the permit authorises the work, and the toolbox talk makes sure everybody "
     "understands the plan. If conditions change, we stop and reassess."),
    ("Any accidents, incidents or near misses you dealt with?",
     "Схема STAR: ситуация → задача → что сделал ты → результат и урок. Не говорить «никогда ничего не было»: звучит как «не докладываю». "
     "Не винить других. Подойдёт и мелкий near miss, если есть вывод.",
     "On [vessel] we had a near miss: [situation]. I [action]. Nobody was hurt. We reported it and changed [procedure], and it did not happen again."),
    ("What are the steps for entry into an enclosed space?",
     "Разрешение, изоляция, вентиляция, замер: кислород 20,9 % (не ниже нормы), горючие газы < 1 % LFL, токсичные — ниже нормы. "
     "Наблюдающий у входа, связь, спасательное снаряжение готово, постоянный замер. Упал человек — НЕ лезть за ним, поднять тревогу.",
     "Permit, isolation, ventilation and gas test for oxygen, flammable and toxic gases, an attendant at the entrance, communication and "
     "rescue gear ready. If someone collapses inside, the attendant raises the alarm and does not enter alone."),
    ("What would you do if the Master or SDPO makes a mistake?",
     "Проверяют, не промолчишь ли. Сказать сразу, спокойно и конкретно: факт + предложение. Не услышал — повторить громче; опасно — «Stop». "
     "Это bridge team management, а не спор о должности.",
     "I speak up at once, respectfully and with facts: 'Captain, the bow is moving two metres towards the platform.' If there is no response "
     "I repeat it, and if it is dangerous I say stop."),
]

CAREER = [
    ("Tell us about yourself and your sea experience.",
     "2 минуты, по плану: должность и диплом → сколько лет и какие суда → чем силён (груз, остойчивость, люди, инспекции) → DP-курс → "
     "почему именно эта работа. Не пересказывать всё резюме. Отрепетировать вслух с секундомером.",
     "I am a deck officer with [N] years at sea, the last [N] as [rank] on [vessel types]. I am strong in cargo, stability and safety "
     "management. I have completed [DP Induction], and now I want to build my career in DP, starting from a junior position."),
    ("Why do you want to move to offshore / DP?",
     "Конкретно, не «из-за денег»: точное управление судном, командная работа, техника, понятный путь JDPO → DPO → SDPO. "
     "Покажи, что уже сделал: курс, чтение FMEA/IMCA, разговоры с DPO.",
     "I enjoy precise ship handling and working as a team, and DP offers both. I have already [taken the DP Induction course / studied the IMCA "
     "guidance], and I see this as a long-term career, not one contract."),
    ("You are a senior officer. Why do you accept a lower rank? Will you leave soon?",
     "Главный страх нанимателя: заскучает и уйдёт, или будет командовать. Ответ: осознанный шаг, DP-стаж иначе не набрать, готов учиться у младших "
     "по возрасту. Плюс для них: по цене младшего получают опытного вахтенного.",
     "I know that in DP I am a beginner, and I am happy to learn from the DPO on watch, whatever their age. You get an experienced watchkeeper, "
     "and I get DP time. My plan is to stay and grow with the company."),
    ("You have no offshore experience. Why should we take you?",
     "Не извиняться. Признать → перевести на то, что умеешь: вахта, груз, остойчивость, ISM, инспекции, экипаж → показать подготовку → "
     "сказать, как быстро войдёшь в курс (первая неделя: FMEA, DP manual, ASOG).",
     "That is true, but I bring [N] years of safe watchkeeping, cargo and stability work, and safety management. In the first week I will study "
     "the DP manual, the FMEA and the ASOG. I learn fast, and I ask when I am not sure."),
    ("Where is your DP certificate / sea time status?",
     "Честно: этап и цифры (смотри /dp). Схема NI: Induction → 60 DP-дней и задания → Simulator → ещё 60 дней (не меньше 30 после тренажёра) → "
     "сертификат. День засчитывают от 2 часов на DP-вахте; дни до Induction — нет. Unlimited — стаж на DP2/DP3, Limited — на DP1.",
     "I have completed [the DP Induction] and logged [N] DP days. I still need [N] days, then the simulator course. My logbook is up to date and "
     "every entry is signed by the Master."),
    ("What is your role as Junior DPO on watch?",
     "Журнал и чеклисты, наблюдение за ПРС, нагрузкой, погодой и тревогами, связь, обзор вокруг. Каждое действие за пультом — под контролем DPO и вслух. "
     "Сменяться не в критический момент: сдача — позиция, курс, ПРС, генераторы, погода, ASOG, что впереди.",
     "I support the DPO: checklists, DP log, references, thruster load, weather, radio and lookout. I operate the desk under supervision and "
     "report any change at once. I never acknowledge an alarm without telling the DPO."),
    ("Describe a conflict or a difficult situation with the crew.",
     "STAR. Спокойный случай: разная культура, усталость, спор о работе. Поговорил наедине, выслушал, договорились, работа сделана. "
     "Нельзя ругать прошлую компанию или национальности.",
     "Two crew members had a conflict about [reason]. I spoke with each of them privately, listened, and we agreed clear duties. The work went on "
     "normally, and I followed it up during the contract."),
    ("What are your strengths and weaknesses?",
     "Сильное — с примером и к делу (спокоен под нагрузкой, аккуратен в бумагах). Слабое — настоящее, но не опасное, и что с ним делаешь. "
     "Не говорить «я перфекционист».",
     "I stay calm and I am careful with procedures. My weak point is that my DP practice is still limited, so I study the manuals and ask for "
     "as much supervised desk time as possible."),
    ("When are you available, and what salary do you expect?",
     "Точная дата и документы (паспорт, визы, медкомиссия, BOSIET/HUET — если есть). Зарплата: сначала спросить их вилку. "
     "Рынок — в /stats. Для первого места DP-стаж важнее ставки, но не соглашаться сразу: «зависит от ротации и DP-дней».",
     "I am available from [date] and my documents are valid. What is the usual rate for this position? I am flexible, because DP sea time and a "
     "long-term place are more important for me now."),
]

PHRASES = [
    ("You did not hear or understand the question.",
     "Не угадывать! Переспросить — нормально, на мостике это называется closed-loop communication.",
     "Sorry, the line is not clear. Could you repeat the question, please? – Do you mean [the position reference / the procedure]?"),
    ("You do not know the answer.",
     "Не выдумывать: выдумку сразу видно. Сказать честно → что знаешь → где посмотришь.",
     "I have not worked with this system yet, so I don't want to guess. I would check the DP manual and the FMEA, and ask the SDPO."),
    ("You need time to think.",
     "Пара секунд паузы лучше, чем «э-э-э».",
     "That is a good question. Let me think for a moment."),
    ("The end of the interview.",
     "Поблагодарить, повторить интерес, спросить о следующем шаге. В тот же день — короткое письмо «спасибо».",
     "Thank you for your time. I am very interested in this position. What is the next step, and when can I expect your answer?"),
]

SECTIONS = [
    ("⚙️ Основы DP", DP_BASICS),
    ("📡 Позиционные системы и датчики", DP_REFS),
    ("🚨 Работа у платформы и аварии", DP_OPS),
    ("🚢 Типы судов: PSV, AHTS, ROV, SOV", VESSELS),
    ("🦺 Безопасность", SAFETY),
    ("💬 О себе и карьере", CAREER),
    ("🆘 Фразы-выручалки", PHRASES),
]

INTERVIEW_ASK = [
    "What vessel and DP class? What work does she do (supply, subsea, walk-to-work)?",
    "Will the company sign my DP sea time in the logbook and support the DP simulator course?",
    "How many hours per watch will I spend at the DP desk? Is the vessel on DP most of the time?",
    "How many DPOs on board and is there a training plan for Junior DPOs?",
    "Rotation (e.g. 4/4, 5/5 weeks) and who pays travel?",
    "Is this a permanent position or a single contract? Am I paid during leave?",
    "Where does the vessel work, and which visas or offshore certificates (BOSIET, medical) do I need? Who pays for them?",
    "What is the usual time from Junior DPO to DPO in your company?",
]
