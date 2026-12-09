"""Текст с картинок и PDF в постах Telegram (многие крюинги выкладывают вакансию картинкой).

Распознаёт программа tesseract (английский + русский), PDF — pdftotext; их ставит вахта (check.yml, apt).
Если программ нет (например, офлайн-тест) — функции просто возвращают "".
Распознанное хранится в ocr_cache.json 3 дня, чтобы одну картинку не читать дважды;
за один запуск bot.py — не больше OCR_BUDGET картинок/файлов (одна картинка ≈ 1–3 с)."""

import json
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

CACHE_FILE = Path("ocr_cache.json")
OCR_BUDGET = 30        # картинок/файлов за запуск
KEEP_DAYS = 3
MAX_BYTES = 8_000_000  # больше — не скачиваем
TEXT_KEEP = 1500

_cache = None
_used = 0


def available():
    return bool(shutil.which("tesseract"))


def _load():
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(CACHE_FILE.read_text())
        except Exception:
            _cache = {}
    return _cache


def save():
    """Сохранить кэш (вызывает bot.py в конце проверки), старше KEEP_DAYS — выкинуть."""
    if _cache is None:
        return
    cut = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    data = {k: v for k, v in _cache.items() if v[0] >= cut}
    try:
        CACHE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=0))
    except Exception as e:
        print(f"Не сохранил ocr_cache.json: {e}")


def clean(text):
    """Мусор распознавания (одиночные знаки, пустые строки) — убрать."""
    lines = []
    for line in (text or "").splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip(" |_~—-•*")
        if len(re.findall(r"[A-Za-zА-Яа-яЁё0-9]", line)) >= 3:
            lines.append(line)
    return "\n".join(lines)[:TEXT_KEEP]


def _run(cmd, timeout=90):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return r.stdout.decode("utf-8", "ignore")
    except Exception as e:
        print(f"OCR: {cmd[0]} не сработал: {e}")
        return ""


def image_text(data):
    """Текст с картинки (байты jpg/png)."""
    if not data or not available():
        return ""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "img"
        p.write_bytes(data)
        return clean(_run(["tesseract", str(p), "stdout", "-l", "eng+rus", "--psm", "3"]))


def pdf_text(data):
    """Текст из PDF: сначала как текст (pdftotext), если это скан — распознать первые 2 страницы."""
    if not data:
        return ""
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "f.pdf"
        p.write_bytes(data)
        text = clean(_run(["pdftotext", "-l", "3", "-layout", str(p), "-"])) if shutil.which("pdftotext") else ""
        if len(text) >= 80 or not available() or not shutil.which("pdftoppm"):
            return text
        _run(["pdftoppm", "-r", "150", "-l", "2", "-png", str(p), str(Path(d) / "pg")])
        return "\n".join(image_text(x.read_bytes()) for x in sorted(Path(d).glob("pg*.png")))[:TEXT_KEEP]


def cached(key):
    v = _load().get(key)
    return v[1] if v else None


def text_for(key, fetch, kind="image"):
    """Текст вложения key (например «tg:канал/123»): из кэша, иначе скачать fetch() → байты и распознать.
    "" — пусто или лимит на этот запуск исчерпан."""
    global _used
    c = cached(key)
    if c is not None:
        return c
    if _used >= OCR_BUDGET or not available():
        return ""
    _used += 1
    try:
        data = fetch()
        if not data or len(data) > MAX_BYTES:
            text = ""
        else:
            text = pdf_text(data) if kind == "pdf" else image_text(data)
    except Exception as e:
        print(f"OCR {key}: не скачал/не распознал: {e}")
        return ""
    _load()[key] = [datetime.now(timezone.utc).strftime("%Y-%m-%d"), text]
    return text
