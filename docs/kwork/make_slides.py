"""Собирает слайды для портфолио Kwork из скриншотов docs/screenshots/*.png.

Запуск (нужен Pillow):  python docs/kwork/make_slides.py
Результат: docs/kwork/01_cover.png … 06_mobile.png, 1800×1200 (3:2, как карточка Kwork).
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "docs" / "screenshots"
OUT = ROOT / "docs" / "kwork"
W, H = 1800, 1200

FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FALLBACK = "DejaVuSans.ttf"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for path in ((FONT_BOLD if bold else FONT_REG), FALLBACK):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


TEAL_1, TEAL_2 = (13, 148, 136), (4, 120, 87)
INK = (15, 23, 42)


def background() -> Image.Image:
    """Бирюзовый градиент по диагонали + мягкие световые пятна."""
    bg = Image.new("RGB", (W, H))
    px = bg.load()
    for y in range(H):
        for x in range(0, W, 2):
            t = (x / W * 0.6 + y / H * 0.4)
            c = tuple(int(TEAL_1[i] + (TEAL_2[i] - TEAL_1[i]) * t) for i in range(3))
            px[x, y] = c
            if x + 1 < W:
                px[x + 1, y] = c
    glow = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(glow)
    d.ellipse((-300, -400, 900, 600), fill=70)
    d.ellipse((1200, 700, 2200, 1600), fill=50)
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    bg = Image.composite(Image.new("RGB", (W, H), (94, 234, 212)), bg, glow.point(lambda v: v // 2))
    # тонкая сетка из точек
    d = ImageDraw.Draw(bg)
    for y in range(30, H, 48):
        for x in range(30, W, 48):
            d.point((x, y), fill=(45, 170, 155))
    return bg


def rounded(im: Image.Image, r: int) -> Image.Image:
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r, fill=255)
    out = im.convert("RGBA")
    out.putalpha(mask)
    return out


def shadow_paste(canvas: Image.Image, im: Image.Image, xy: tuple[int, int], r: int = 18, blur: int = 28, offset: int = 18, alpha: int = 110):
    x, y = xy
    sh = Image.new("RGBA", (im.width + blur * 4, im.height + blur * 4), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((blur * 2, blur * 2, blur * 2 + im.width, blur * 2 + im.height), r, fill=(2, 44, 34, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(sh, (x - blur * 2, y - blur * 2 + offset))
    canvas.alpha_composite(rounded(im, r), (x, y))


def browser(shot: Image.Image, width: int) -> Image.Image:
    """Скриншот в рамке окна браузера (без адреса и вкладок)."""
    scale = width / shot.width
    body = shot.resize((width, int(shot.height * scale)), Image.LANCZOS)
    bar = 40
    frame = Image.new("RGB", (width, body.height + bar), (241, 245, 249))
    d = ImageDraw.Draw(frame)
    for i, c in enumerate([(248, 113, 113), (251, 191, 36), (52, 211, 153)]):
        d.ellipse((18 + i * 24, bar // 2 - 7, 32 + i * 24, bar // 2 + 7), fill=c)
    d.line((0, bar - 1, width, bar - 1), fill=(226, 232, 240))
    frame.paste(body, (0, bar))
    return frame


def phone(shot: Image.Image, width: int) -> Image.Image:
    scale = width / shot.width
    body = shot.resize((width, int(shot.height * scale)), Image.LANCZOS)
    pad = 14
    ph = Image.new("RGBA", (width + pad * 2, body.height + pad * 2 + 28), (0, 0, 0, 0))
    d = ImageDraw.Draw(ph)
    d.rounded_rectangle((0, 0, ph.width - 1, ph.height - 1), 46, fill=(15, 23, 42))
    d.rounded_rectangle((ph.width // 2 - 50, 10, ph.width // 2 + 50, 26), 8, fill=(30, 41, 59))
    ph.alpha_composite(rounded(body, 26), (pad, pad + 28))
    return ph


def text_block(d: ImageDraw.ImageDraw, x: int, y: int, title: str, subtitle: str | None, width: int, title_size: int = 64):
    ft = font(title_size, True)
    for line in wrap(d, title, ft, width):
        d.text((x, y), line, font=ft, fill="white")
        y += int(title_size * 1.22)
    if subtitle:
        y += 18
        fs = font(30)
        for line in wrap(d, subtitle, fs, width):
            d.text((x, y), line, font=fs, fill=(204, 251, 241))
            y += 42
    return y


def wrap(d: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            test = f"{cur} {word}".strip()
            if d.textlength(test, font=f) <= width:
                cur = test
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def chip(d: ImageDraw.ImageDraw, x: int, y: int, text: str, size: int = 28, dark: bool = False) -> int:
    f = font(size, True)
    w = int(d.textlength(text, font=f)) + 44
    h = size + 30
    d.rounded_rectangle((x, y, x + w, y + h), h // 2, fill=(255, 255, 255) if not dark else (6, 78, 59),
                        outline=None)
    d.text((x + 22, y + h // 2), text, font=f, fill=(4, 120, 87) if not dark else "white", anchor="lm")
    return w


def brand(d: ImageDraw.ImageDraw, x: int, y: int):
    """Логотип: белая плашка и значок «обновление» (две дуги со стрелками), как в интерфейсе."""
    d.rounded_rectangle((x, y, x + 56, y + 56), 14, fill="white")
    cx, cy, r = x + 28, y + 28, 14
    d.arc((cx - r, cy - r, cx + r, cy + r), 200, 340, fill=TEAL_1, width=4)
    d.arc((cx - r, cy - r, cx + r, cy + r), 20, 160, fill=TEAL_1, width=4)
    d.polygon([(cx + r + 6, cy - 9), (cx + r - 6, cy - 9), (cx + r, cy - 1)], fill=TEAL_1)
    d.polygon([(cx - r - 6, cy + 9), (cx - r + 6, cy + 9), (cx - r, cy + 1)], fill=TEAL_1)
    d.text((x + 72, y + 28), "PriceSync", font=font(32, True), fill="white", anchor="lm")


def load(name: str) -> Image.Image:
    return Image.open(SHOTS / f"{name}.png").convert("RGB")


def slide_cover():
    c = background().convert("RGBA")
    d = ImageDraw.Draw(c)
    brand(d, 90, 80)
    y = text_block(d, 90, 210, "Цены и остатки из Excel и 1С в интернет-магазин", None, 680, 66)
    y += 28
    fs = font(31)
    for line in wrap(d, "WooCommerce и OpenCart. Предпросмотр «было / станет», защита от опечаток, откат в один клик.", fs, 640):
        d.text((90, y), line, font=fs, fill=(204, 251, 241))
        y += 46
    y += 46
    for t in ("1 397 позиций за 6 секунд", "Excel · CSV · Google Таблицы · 1С", "Расписание, отчеты, Telegram"):
        chip(d, 90, y, t, 26)
        y += 78
    shot = browser(load("run_preview"), 1000)
    shot = shot.crop((0, 0, shot.width, min(shot.height, 760)))
    shadow_paste(c, shot.convert("RGBA"), (790, 170))
    ph = phone(load("m_dashboard"), 300)
    shadow_paste(c, ph, (1450, 590), r=46)  # низ телефона уходит за край слайда
    c.convert("RGB").save(OUT / "01_cover.png", optimize=True)


def slide_simple(name: str, title: str, subtitle: str, shot_name: str, crop: tuple[int, int, int, int] | None = None, bullets: list[str] | None = None):
    c = background().convert("RGBA")
    d = ImageDraw.Draw(c)
    text_block(d, 90, 70, title, subtitle, 1620, 60)
    shot = load(shot_name)
    if crop:
        shot = shot.crop(crop)
    if bullets:
        fr = browser(shot, 1180)
        fr = fr.crop((0, 0, fr.width, min(fr.height, 870)))
        shadow_paste(c, fr.convert("RGBA"), (90, 300))
        bx, by = 1330, 320
        fb = font(30, True)
        fs = font(26)
        for b in bullets:
            head, _, tail = b.partition("|")
            d.ellipse((bx, by + 12, bx + 16, by + 28), fill="white")
            d.text((bx + 32, by), head, font=fb, fill="white")
            by += 44
            for line in wrap(d, tail, fs, 380):
                d.text((bx + 32, by), line, font=fs, fill=(204, 251, 241))
                by += 36
            by += 34
    else:
        fr = browser(shot, 1620)
        fr = fr.crop((0, 0, fr.width, min(fr.height, 860)))
        shadow_paste(c, fr.convert("RGBA"), (90, 300))
    c.convert("RGB").save(OUT / name, optimize=True)


def slide_apply():
    c = background().convert("RGBA")
    d = ImageDraw.Draw(c)
    text_block(d, 90, 70, "Запись на сайт пакетами, отчет и откат", "Прогресс в реальном времени, повтор при сбоях хостинга, снимок «до» у каждого запуска", 1620, 60)
    top = browser(load("run_progress").crop((256, 90, 1280, 380)), 1000)
    shadow_paste(c, top.convert("RGBA"), (90, 310))
    bottom = browser(load("run_applied").crop((256, 0, 1280, 813)), 1000)
    bottom = bottom.crop((0, 0, bottom.width, 600))
    shadow_paste(c, bottom.convert("RGBA"), (710, 560))
    c.convert("RGB").save(OUT / "04_apply_rollback.png", optimize=True)


def slide_mobile():
    c = background().convert("RGBA")
    d = ImageDraw.Draw(c)
    text_block(d, 90, 70, "Удобно и со смартфона", "Адаптивный интерфейс: таблицы превращаются в карточки, меню в боковую панель", 1620, 60)
    x = 170
    for n in ("m_dashboard", "m_run", "m_inbox"):
        ph = phone(load(n), 420)
        ph = ph.crop((0, 0, ph.width, min(ph.height, 870)))
        shadow_paste(c, ph, (x, 300), r=46)
        x += 520
    c.convert("RGB").save(OUT / "06_mobile.png", optimize=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    slide_cover()
    slide_simple("02_columns.png", "Колонки распознаются сами", "Шапка и разделы прайса пропускаются, артикулы и остатки «>50», «много» приводятся к одному виду",
                 "mapping", bullets=["Excel и CSV|XLSX, XLS, CSV в Windows-1251 и UTF-8", "Google Таблицы|по обычной ссылке, по расписанию", "1С|стандартный обмен CommerceML", "Шаблоны|колонки и правила цен для каждого поставщика"])
    slide_simple("03_typos.png", "Опечатки поставщика не попадут на сайт", "Резкие скачки цены и совпадения по названию ждут подтверждения, остальное применяется в один клик",
                 "run_warning", crop=(256, 340, 1280, 813))
    slide_apply()
    slide_simple("05_dashboard.png", "Расписание, история и экономия времени", "Дашборд, ежедневная загрузка прайса по ссылке, обмены с 1С и полный журнал запусков",
                 "dashboard")
    slide_mobile()
    print("ok:", sorted(p.name for p in OUT.glob("*.png")))
