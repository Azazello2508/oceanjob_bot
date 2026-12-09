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


JOIN_PER_RUN = 3
_JOINED_NOW = []


def join(name):
    """Вступить в группу/канал (один раз; не больше JOIN_PER_RUN за запуск, с паузой — защита от флуда)."""
    import time
    from telethon.tl.functions.channels import JoinChannelRequest
    st = _load(SESSION_FILE) or {}
    joined = st.setdefault("joined", [])
    if name in joined or len(_JOINED_NOW) >= JOIN_PER_RUN or st.get("flood_until", "") > datetime.now(timezone.utc).isoformat():
        return
    if _JOINED_NOW:
        time.sleep(15)
    try:
        client()(JoinChannelRequest(name))
    except Exception as e:
        secs = getattr(e, "seconds", 0)
        if secs:      # FloodWait: Telegram просит подождать — больше не вступаем до этого времени
            from datetime import timedelta
            st["flood_until"] = (datetime.now(timezone.utc) + timedelta(seconds=secs)).isoformat()
            _save(SESSION_FILE, st)
        print(f"Telegram: не вступил в @{name}: {e}")
        return
    _JOINED_NOW.append(name)
    joined.append(name)
    _save(SESSION_FILE, st)
    print(f"Telegram: вступил в @{name}")


# ---------- Закрытые группы по ссылкам-приглашениям (t.me/+…) ----------
PRIVATE_PREFIX = "id"   # закрытая группа без @имени хранится как «id<номер>»


def is_private(name):
    return name.startswith(PRIVATE_PREFIX) and name[len(PRIVATE_PREFIX):].isdigit()


def check_invite(code):
    """Что за группа по приглашению, без вступления: {"title", "members", "chat" (номер, если уже в ней)}."""
    from telethon.tl.functions.messages import CheckChatInviteRequest
    r = client()(CheckChatInviteRequest(code))
    chat = getattr(r, "chat", None)
    return {"title": getattr(r, "title", None) or getattr(chat, "title", "") or "",
            "members": getattr(r, "participants_count", 0) or getattr(chat, "participants_count", 0) or 0,
            "chat": getattr(chat, "id", None) if type(r).__name__ == "ChatInviteAlready" else None}


def join_invite(code):
    """Вступить по приглашению (учитывается в лимите вступлений JOIN_PER_RUN и FloodWait).
    Возвращает «id<номер>» группы или ""."""
    import time
    from telethon.tl.functions.messages import ImportChatInviteRequest
    st = _load(SESSION_FILE) or {}
    if len(_JOINED_NOW) >= JOIN_PER_RUN or st.get("flood_until", "") > datetime.now(timezone.utc).isoformat():
        return ""
    if _JOINED_NOW:
        time.sleep(15)
    try:
        upd = client()(ImportChatInviteRequest(code))
    except Exception as e:
        secs = getattr(e, "seconds", 0)
        if secs:
            from datetime import timedelta
            st["flood_until"] = (datetime.now(timezone.utc) + timedelta(seconds=secs)).isoformat()
            _save(SESSION_FILE, st)
        print(f"Telegram: не вступил по приглашению: {e}")
        return ""
    chats = getattr(upd, "chats", []) or []
    if not chats:
        return ""
    name = f"{PRIVATE_PREFIX}{chats[0].id}"
    _JOINED_NOW.append(name)
    st.setdefault("joined", []).append(name)
    _save(SESSION_FILE, st)
    print(f"Telegram: вступил в закрытую группу «{getattr(chats[0], 'title', '')}»")
    return name


def leave(name):
    """Выйти из группы (если она оказалась пустой для нас)."""
    from telethon.tl.functions.channels import LeaveChannelRequest
    try:
        client()(LeaveChannelRequest(_entity(name)))
    except Exception as e:
        print(f"Telegram: не вышел из {name}: {e}")


_DIALOGS = []


def _entity(name):
    """@имя → как есть; «id<номер>» → группа из списка диалогов аккаунта (у закрытых групп нет имени)."""
    if not is_private(name):
        return name
    cid = int(name[len(PRIVATE_PREFIX):])
    if not _DIALOGS:
        _DIALOGS.extend(client().get_dialogs(limit=500))
    for d in _DIALOGS:
        if getattr(d.entity, "id", None) == cid:
            return d.entity
    raise ValueError(f"группы {name} нет среди диалогов аккаунта")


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
    if join_first and not is_private(name):
        join(name)
    out = []
    for m in client().iter_messages(_entity(name), limit=limit):
        if m.date < since or (stop_at and m.id <= stop_at):
            break
        text = m.message or ""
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
