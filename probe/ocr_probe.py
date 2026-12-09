import os, sys, io, subprocess, tempfile
os.environ.setdefault("TELEGRAM_TOKEN", "x"); os.environ.setdefault("TELEGRAM_CHAT_ID", "1")
sys.path.insert(0, os.getcwd())
import bot, ocr
from bs4 import BeautifulSoup
from PIL import Image, ImageOps
def tess(img, psm):
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        img.save(f.name)
        return ocr.clean(subprocess.run(["tesseract", f.name, "stdout", "-l", "eng+rus", "--psm", psm], capture_output=True).stdout.decode())
n = 0
for c in ["crewingua", "jobfor_seamen", "marinejobs", "seamenjob", "maritimeforum", "offshoreatsea", "job_for_seaman", "crewjoin", "seajobfinder", "vacanciess_at_sea"]:
    page = BeautifulSoup(bot.http_get(f"https://t.me/s/{c}").text, "html.parser")
    for m in page.select("div.tgme_widget_message[data-post]")[-8:]:
        ph = bot.post_photos(m)
        if not ph: continue
        box = m.select_one("div.tgme_widget_message_text")
        cap = box.get_text(" ", strip=True)[:80] if box else ""
        data = bot.http_get(ph[0]).content
        im = Image.open(io.BytesIO(data))
        w, h = im.size
        a = ocr.image_text(data)
        g = ImageOps.autocontrast(ImageOps.grayscale(im)).resize((w * 2, h * 2), Image.LANCZOS)
        b = tess(g, "3"); c11 = tess(g, "11")
        print(f"=== {m['data-post']} {w}x{h} {len(data)}B caption={cap!r}\n-- plain wanted={bot.wanted(a)}: {a[:200]!r}\n-- x2 wanted={bot.wanted(b)}: {b[:300]!r}\n-- psm11 wanted={bot.wanted(c11)}: {c11[:200]!r}\n")
        n += 1
print("всего", n)
