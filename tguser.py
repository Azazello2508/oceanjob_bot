"""Чтение Telegram-групп и каналов без веб-страницы — под аккаунтом владельца (Telethon).

Зачем: у групп и у каналов с выключенным веб-просмотром нет страницы t.me/s/ИМЯ, а бота в чужие
группы не пускают. Читать их может только обычный пользователь — поэтому бот входит в отдельный
Telegram-аккаунт владельца (второй номер), сам вступает в группы и каналы из USER_CHANNELS
(не больше 3 за проверку, с паузой) и только читает — ничего не пишет.

Ключи приложения — секреты GitHub TG_API_ID и TG_API_HASH (my.telegram.org → API development tools);
облачный пароль, если он есть, — секрет TG_PASSWORD. Вход — командами в чате бота:
/tglogin +номер → Telegram присылает код → /tgcode 1 2 3 4 5 (через пробелы, иначе Telegram
заблокирует код как «пересланный»). Ключ входа хранится в tg_session.enc, зашифрован ключом
из TELEGRAM_TOKEN (репозиторий открытый). Выйти: /tglogout или Telegram → Настройки → Устройства.
"""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

SESSION_FILE = Path("tg_session.enc")   # ключ входа (StringSession), зашифрован
LOGIN_FILE = Path("tg_login.enc")       # незаконченный вход: номер, phone_code_hash, временная сессия

# Группы и каналы без веб-страницы (убраны из bot.CHANNELS 09.12.2026)
USER_CHANNELS = [
    # группы
    "crewtrud", "MarineOdessa", "Official_SSA", "Seamanwork", "sea111work", "RBGroupVacancies",
    # каналы с выключенным веб-просмотром
    "CREW_ARIA", "Merchant_Fleet", "Offshore_Vacancies", "Yacht_Vacancies",
    "merchantFleetJob", "passengerFleetJob", "stellamarine_public",
    # 12.12.2026: группы, где бот уже находил вакансии (оффшор, JDPO) при проверке под аккаунтом
    "offshoreoffer", "ukrcrewingsgroup", "sealander_crewing",
    # группы, подключённые раньше через /addchannel как каналы — веб-страницы нет, с 09.12 не читались (12.12.2026)
    # (UkrCrewingGroup убрана 17.12.2026: группы с таким именем больше нет — каждый день тратила попытку вступления)
    "crewingservices",
    # официальный Telegram-канал crewell.net (ссылка на главной сайта) — легальная замена закрытым спискам crewell (12.12.2026)
    "seavacancies",
]


def _fernet():
    """Ключ шифрования из двух секретов сразу (токен бота + api_hash): чтобы открыть вход,
    нужно знать оба — одного утёкшего токена мало."""
    import base64
    import hashlib
    from cryptography.fernet import Fernet
    secret = os.environ.get("TELEGRAM_TOKEN", "") + "|" + os.environ.get("TG_API_HASH", "")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("oceanjob-tguser:" + secret).encode()).digest()))


def _keys():
    api_id, api_hash = os.environ.get("TG_API_ID", "").strip(), os.environ.get("TG_API_HASH", "").strip()
    return (int(api_id), api_hash) if api_id.isdigit() and api_hash else (None, None)


def has_keys():
    return _keys()[0] is not None


def _load(path):
    if not path.exists():
        return None
    data = path.read_bytes()
    try:
        try:
            return json.loads(_fernet().decrypt(data))
        except Exception:
            import match    # файл, записанный до 09.12.2026 (ключ только из токена) — перешифруем при записи
            return json.loads(match._fernet().decrypt(data))
    except Exception as e:
        print(f"Telegram-вход: {path} не расшифровался (сменился токен?): {e}")
        return None


def _save(path, data):
    path.write_bytes(_fernet().encrypt(json.dumps(data).encode()))


def available():
    """Можно ли читать группы: есть ключи приложения и выполнен вход."""
    return has_keys() and bool((_load(SESSION_FILE) or {}).get("s"))


def _client(session=""):
    from telethon.sync import TelegramClient
    from telethon.sessions import StringSession
    api_id, api_hash = _keys()
    c = TelegramClient(StringSession(session), api_id, api_hash,
                       device_model="SeaJobTracker", app_version="1.0", system_version="GitHub")
    c.connect()
    return c


# ---------- Вход (команды в чате) ----------
def start_login(phone):
    """Шаг 1: Telegram присылает код в приложение владельца."""
    if not has_keys():
        return ("Нет ключей приложения. Добавь в GitHub → Settings → Secrets → Actions секреты "
                "<code>TG_API_ID</code> и <code>TG_API_HASH</code> (my.telegram.org → API development tools).")
    phone = "+" + "".join(ch for ch in phone if ch.isdigit())
    if len(phone) < 8:
        return "Напиши номер так: <code>/tglogin +995555123456</code>"
    c = _client()
    try:
        sent = c.send_code_request(phone)
        _save(LOGIN_FILE, {"phone": phone, "hash": sent.phone_code_hash, "s": c.session.save()})
    finally:
        c.disconnect()
    return ("📨 Telegram прислал тебе код входа (в чат «Telegram»).\n"
            "Пришли его сюда <b>через пробелы</b>, вот так: <code>/tgcode 1 2 3 4 5</code>\n"
            "Без пробелов Telegram заметит код в переписке и заблокирует его. Сообщение с кодом я сразу удалю.")


def finish_login(code):
    """Шаг 2: код из приложения (и облачный пароль из секрета TG_PASSWORD, если он включён)."""
    from telethon.errors import SessionPasswordNeededError
    st = _load(LOGIN_FILE)
    if not st:
        return "Сначала <code>/tglogin +номер</code>."
    code = "".join(ch for ch in code if ch.isdigit())
    c = _client(st["s"])
    try:
        try:
            if code:
                c.sign_in(st["phone"], code, phone_code_hash=st["hash"])
            else:
                raise SessionPasswordNeededError(None)
        except SessionPasswordNeededError:
            pwd = os.environ.get("TG_PASSWORD", "")
            if not pwd:
                st["s"] = c.session.save()
                _save(LOGIN_FILE, st)
                return ("🔐 У тебя включён облачный пароль. Сюда его не присылай. Добавь его в GitHub секретом "
                        "<code>TG_PASSWORD</code> (Settings → Secrets → Actions) и напиши <code>/tgcode</code> без цифр.")
            c.sign_in(password=pwd)
        me = c.get_me()
        _save(SESSION_FILE, {"s": c.session.save(), "since": datetime.now(timezone.utc).isoformat()})
        LOGIN_FILE.unlink(missing_ok=True)
    finally:
        c.disconnect()
    return (f"✅ Вошёл в Telegram как {me.first_name or ''}. Теперь читаю {len(USER_CHANNELS)} групп и закрытых каналов "
            "(вступаю в них сам, по 3 за проверку; ничего не пишу).\nВыйти: <code>/tglogout</code>.")


def logout():
    st = _load(SESSION_FILE)
    if st and has_keys():
        try:
            c = _client(st["s"])
            c.log_out()
        except Exception as e:
            print(f"Telegram-выход: {e}")
    SESSION_FILE.unlink(missing_ok=True)
    LOGIN_FILE.unlink(missing_ok=True)
    return "Вышел из Telegram. Группы больше не читаю."


# ---------- Чтение ----------
_CLIENT = None


def client():
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = _client((_load(SESSION_FILE) or {}).get("s", ""))
        if not _CLIENT.is_user_authorized():
            _CLIENT.disconnect()
            _CLIENT = None
            raise RuntimeError("вход в Telegram больше не действует — /tglogin")
    return _CLIENT


def close():
    global _CLIENT
    if _CLIENT is not None:
        _CLIENT.disconnect()
        _CLIENT = None


JOIN_PER_DAY = 3   # владелец 13.12.2026: «пусть в 3 вступает» (было 1) — не больше 3 в сутки, не увеличивать без просьбы
JOIN_GAP_H = 2     # и не чаще одного вступления в 2 часа — паузы, чтобы не выглядеть ботом
_JOINED_NOW = []
JOIN_RESULTS = []   # (имя, итог, причина) за запуск — discover.join_now пишет их в join_report.json


def _join_blocked(st, now, gap_h=None):
    """Причина, по которой сейчас вступать нельзя (лимит владельца: 3 в сутки, пауза 2 часа, FloodWait), или ""."""
    from datetime import timedelta
    today = now.strftime("%Y-%m-%d")
    gap_h = JOIN_GAP_H if gap_h is None else gap_h
    limit = JOIN_PER_DAY + st.get("join_extra", {}).get(today, 0)   # разовая прибавка — только по слову владельца
    if st.get("join_day", {}).get(today, 0) >= limit:
        return f"сегодня уже {limit} вступлений"
    if st.get("flood_until", "") > now.isoformat():
        return "Telegram просит подождать (FloodWait)"
    if gap_h and st.get("join_last", "") > (now - timedelta(hours=gap_h)).isoformat():
        return f"пауза {JOIN_GAP_H} ч после прошлого вступления"
    return ""


def can_join(gap_h=None):
    return not _join_blocked(_load(SESSION_FILE) or {}, datetime.now(timezone.utc), gap_h)


def _count_join(st, now):
    today = now.strftime("%Y-%m-%d")
    st["join_last"] = now.isoformat()
    st["join_day"] = {today: st.get("join_day", {}).get(today, 0) + 1}   # считаем и неудачную попытку
    _save(SESSION_FILE, st)


def _flood(st, e):
    secs = getattr(e, "seconds", 0)
    if secs:      # FloodWait: Telegram просит подождать — больше не вступаем до этого времени
        from datetime import timedelta
        st["flood_until"] = (datetime.now(timezone.utc) + timedelta(seconds=secs)).isoformat()
        _save(SESSION_FILE, st)


def _log(st, kind, text):
    """Журнал вступлений по дням (UTC): {"ok": [...], "err": [...]} — для сторожа (discover.watchdog), 7 дней."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log = st.setdefault("join_log", {})
    log.setdefault(today, {"ok": [], "err": []})[kind].append(text)
    for d in sorted(log)[:-7]:
        del log[d]
    _save(SESSION_FILE, st)


def join_log():
    return (_load(SESSION_FILE) or {}).get("join_log", {})


def joined():
    return {c.lower() for c in (_load(SESSION_FILE) or {}).get("joined", [])}


# Группы, которых больше нет (имя свободно / удалена / закрыта) — убираются из очереди, чтобы не тратить попытки
DEAD_RE = re.compile(r"No user has|Nobody is using|username.*(not occupied|invalid)|Cannot find any entity|"
                     r"ChannelPrivate|channel.*(private|invalid)|banned", re.I)


def dead():
    return {k.lower() for k in (_load(SESSION_FILE) or {}).get("dead", {})}


def _dead(st, name, e):
    st.setdefault("dead", {})[name.lower()] = f"{datetime.now(timezone.utc):%Y-%m-%d} {str(e)[:80]}"
    _log(st, "err", f"@{name}: группы больше нет — убрал из очереди")
    print(f"Telegram: @{name} больше нет — убрал из очереди ({e})")


def join(name, gap_h=None):
    """Вступить в группу/канал (один раз; не больше JOIN_PER_DAY в сутки — защита аккаунта от блокировки).
    Возвращает: "joined" (вступил), "already" (уже был), "dead" (группы нет), "blocked" (лимит), "error", "" (не нужно)."""
    from telethon.tl.functions.channels import JoinChannelRequest
    if is_private(name):
        return ""         # закрытая группа — вступили по приглашению (join_invite)
    st = _load(SESSION_FILE) or {}
    jl = st.setdefault("joined", [])
    now = datetime.now(timezone.utc)
    if name in jl or name.lower() in dead():
        return ""
    why = _join_blocked(st, now, gap_h)
    if why:
        JOIN_RESULTS.append((name, "blocked", why))
        return "blocked"
    try:
        ent = client().get_entity(name)   # группы с таким именем нет — попытку из лимита не тратим (17.12.2026)
    except Exception as e:
        _flood(st, e)                     # FloodWait на поиск имени — тоже ждём
        JOIN_RESULTS.append((name, "error", f"{type(e).__name__} {str(e)[:100]}"))
        if DEAD_RE.search(f"{type(e).__name__} {e}") or isinstance(e, ValueError):
            _dead(st, name, e)
            return "dead"
        print(f"Telegram: @{name} не открылась: {e}")
        return "error"
    if getattr(ent, "left", True) is False:      # уже состоим (вступили раньше вручную) — попытку не тратим
        JOIN_RESULTS.append((name, "already", ""))
        jl.append(name)
        _save(SESSION_FILE, st)
        return "already"
    _count_join(st, now)
    try:
        client()(JoinChannelRequest(ent))
    except Exception as e:
        _flood(st, e)
        if type(e).__name__ == "InviteRequestSentError":   # группа принимает по одобрению админа — заявка отправлена
            jl.append(name)
            st.setdefault("requested", {})[name.lower()] = now.strftime("%Y-%m-%d")
            _log(st, "ok", f"@{name} (заявка, ждёт одобрения админа)")
            JOIN_RESULTS.append((name, "requested", ""))
            print(f"Telegram: @{name} — заявка на вступление отправлена, ждёт одобрения")
            return "requested"
        if DEAD_RE.search(f"{type(e).__name__} {e}"):
            _dead(st, name, e)
            return "dead"
        _log(st, "err", f"@{name}: {type(e).__name__} {str(e)[:80]}")
        JOIN_RESULTS.append((name, "error", f"{type(e).__name__} {str(e)[:100]}"))
        print(f"Telegram: не вступил в @{name}: {e}")
        return "error"
    _JOINED_NOW.append(name)
    JOIN_RESULTS.append((name, "joined", ""))
    jl.append(name)
    _log(st, "ok", f"@{name}")
    print(f"Telegram: вступил в @{name}")
    return "joined"


# ---------- Закрытые группы по ссылкам-приглашениям t.me/+… (17.12.2026: код из PR #13 потерялся при слиянии) ----------
PRIVATE_RE = re.compile(r"id\d+")
_ENT = {}


def is_private(name):
    """Закрытая группа хранится как «id<номер>» (у неё нет имени @…)."""
    return bool(PRIVATE_RE.fullmatch(name or ""))


def entity(name):
    """Для закрытой группы — объект чата из диалогов аккаунта, для обычной — само имя."""
    if not is_private(name):
        return name
    if name not in _ENT:
        cid = int(name[2:])
        for d in client().iter_dialogs(limit=500):
            if getattr(d.entity, "id", None) == cid:
                _ENT[name] = d.entity
                break
        else:     # 19.12.2026: группы нет в списке диалогов — достаём её по сохранённому приглашению
            h = ((_load(SESSION_FILE) or {}).get("inv_of") or {}).get(name)
            if h:
                check_invite(h)
            if name not in _ENT:
                raise RuntimeError(f"закрытой группы {name} нет среди чатов аккаунта")
    return _ENT[name]


def check_invite(h):
    """Посмотреть приглашение, не вступая: {title, members, id (если уже в группе), already, broadcast}."""
    from telethon.tl.functions.messages import CheckChatInviteRequest
    r = client()(CheckChatInviteRequest(h))
    chat = getattr(r, "chat", None)
    if chat is not None:      # ChatInviteAlready — уже состоим; ChatInvitePeek — можно только посмотреть (не вступили!)
        _ENT[f"id{chat.id}"] = chat
        already = type(r).__name__ != "ChatInvitePeek"   # 19.12.2026: «посмотреть» считалось вступлением — группа
        return {"title": getattr(chat, "title", "") or "",    # потом пропадала («нет среди чатов аккаунта»)
                "members": getattr(chat, "participants_count", 0) or 0,
                "id": chat.id, "already": already, "peek": not already,
                "broadcast": bool(getattr(chat, "broadcast", False))}
    return {"title": getattr(r, "title", "") or "", "members": getattr(r, "participants_count", 0) or 0,
            "id": None, "already": False, "peek": False, "broadcast": bool(getattr(r, "broadcast", False))}


def remember_invite(name, h, member=False):
    """Закрытая группа ↔ её приглашение (чтобы найти группу, даже если её нет в списке диалогов);
    member=True — аккаунт в ней уже состоит (ChatInviteAlready) — записать в joined."""
    st = _load(SESSION_FILE) or {}
    st.setdefault("inv_of", {})[name] = h
    if member and name not in st.setdefault("joined", []):
        st["joined"].append(name)
    _save(SESSION_FILE, st)


def join_invite(h, gap_h=None):
    """Вступить по приглашению (тот же лимит: 3 в сутки, пауза 2 ч). Возвращает «id<номер>» или ""."""
    from telethon.tl.functions.messages import ImportChatInviteRequest
    st = _load(SESSION_FILE) or {}
    now = datetime.now(timezone.utc)
    why = _join_blocked(st, now, gap_h)
    if why:
        print(f"Telegram: по приглашению пока не вступаю — {why}")
        return ""
    _count_join(st, now)
    try:
        upd = client()(ImportChatInviteRequest(h))
    except Exception as e:
        _flood(st, e)
        if type(e).__name__ == "InviteRequestSentError":   # группа по одобрению админа — заявка отправлена
            st.setdefault("requested", {})[h[:8]] = now.strftime("%Y-%m-%d")
            _log(st, "ok", f"приглашение {h[:6]}… (заявка, ждёт одобрения админа)")
            JOIN_RESULTS.append((f"+{h[:6]}", "requested", ""))
            print("Telegram: по приглашению — заявка отправлена, ждёт одобрения админа")
            return "?"
        JOIN_RESULTS.append((f"+{h[:6]}", "error", f"{type(e).__name__} {str(e)[:100]}"))
        _log(st, "err", f"приглашение {h[:6]}…: {type(e).__name__} {str(e)[:80]}")
        print(f"Telegram: не вступил по приглашению: {e}")
        return ""
    chat = upd.chats[0]
    name = f"id{chat.id}"
    _ENT[name] = chat
    _JOINED_NOW.append(name)
    st.setdefault("joined", []).append(name)
    st.setdefault("inv_of", {})[name] = h
    JOIN_RESULTS.append((f"«{getattr(chat, 'title', '')}»", "joined", name))
    _log(st, "ok", f"«{getattr(chat, 'title', '')}» (закрытая, по приглашению)")
    print(f"Telegram: вступил по приглашению в «{getattr(chat, 'title', '')}» ({name})")
    return name


def leave(name):
    from telethon.tl.functions.channels import LeaveChannelRequest
    try:
        client()(LeaveChannelRequest(entity(name)))
        print(f"Telegram: вышел из {name}")
    except Exception as e:
        print(f"Telegram: не вышел из {name}: {e}")


def search(query, limit=20):
    """Поиск Telegram (как строка поиска в приложении): публичные группы и каналы по названию.
    [(username, «группа»/«канал», участников)]."""
    from telethon.tl.functions.contacts import SearchRequest
    res = client()(SearchRequest(q=query, limit=limit))
    out = []
    for ch in res.chats:
        name = getattr(ch, "username", None)
        if name and (getattr(ch, "broadcast", False) or getattr(ch, "megagroup", False)):
            out.append((name, "канал" if ch.broadcast else "группа", getattr(ch, "participants_count", 0) or 0))
    return out


LINKS = {}     # группа → [(номер, адрес скрытой ссылки)] — discover ищет в них приглашения t.me/+…
MEDIA = {}     # (группа, номер) → вложение (картинка или PDF) — для распознавания текста (ocr.py)


def media_kind(m):
    """"image" — фото или картинка-файл, "pdf" — PDF, "" — ничего подходящего."""
    if getattr(m, "photo", None):
        return "image"
    doc = getattr(m, "document", None)
    mime = getattr(doc, "mime_type", "") or ""
    if mime == "application/pdf":
        return "pdf"
    if mime in ("image/jpeg", "image/png", "image/webp"):
        return "image"
    return ""


def download(media):
    """Скачать вложение в память (байты); большие файлы не качаем."""
    doc = getattr(media.msg, "document", None)
    if doc is not None and (getattr(doc, "size", 0) or 0) > 8_000_000:
        return b""
    return client().download_media(media.msg, file=bytes)


def messages(name, since, stop_at=0, limit=150, join_first=True):
    """Посты/сообщения за сегодня: [(номер, текст, время, @источник пересылки или "")], новые сверху."""
    if name.lower() in dead():
        return []
    if join_first:
        join(name)
    out = []
    for m in client().iter_messages(entity(name), limit=limit):
        if m.date < since or (stop_at and m.id <= stop_at):
            break
        text = m.message or ""
        for e in (m.entities or []):      # скрытые ссылки («Вступить» → t.me/+…) — для поиска закрытых групп
            if getattr(e, "url", None):
                LINKS.setdefault(name, []).append((m.id, e.url))
        kind = media_kind(m)
        if kind:
            MEDIA[(name, m.id)] = SimpleNamespace(msg=m, kind=kind)
        if not text.strip() and not kind:
            continue
        fwd = ""
        f = m.fwd_from
        if f and getattr(f, "from_id", None) is not None and getattr(f.from_id, "channel_id", None):
            try:
                fwd = getattr(client().get_entity(f.from_id), "username", "") or ""
            except Exception:
                fwd = ""
        out.append((m.id, text, m.date, fwd))
    return out
