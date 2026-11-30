"""Google Play store graphics for the customer and rider apps.

Writes, per app, into apk_production/store-assets/<app>/ (gitignored):
  icon-512.png               512x512 RGB, full-bleed square (Play applies the mask)
  feature-graphic-1024x500.png  1024x500 RGB, no alpha

The icons reuse the apps' own launcher generators (customer_app/tool/
generate_brand_assets.py and rider_app/tool/gen_brand_assets.py), so the
artwork is exactly the launcher's: the adaptive foreground on the launcher
green #2D5528, cropped to the 72 dp area a device shows.

Brand inputs come from design/incoming/brand-2026-11-23/ (gitignored).
Run from backend/ (Pillow is in its env):

    uv run python -I ../design/tools/store_assets/make_store_assets.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
BRAND = ROOT / "design/incoming/brand-2026-11-23"
OUT = ROOT / "apk_production/store-assets"

GREEN = (0x2D, 0x55, 0x28)  # launcher background, sampled from the official round logo
GREEN_DEEP = (0x22, 0x42, 0x1E)  # darker shade of the same green, for depth only
GREEN_SOFT = (0x37, 0x65, 0x31)  # lighter shade, decorative circles
GOLD = (0xFF, 0xC8, 0x3D)  # customer.color.accent.gold (design/tokens/customer.tokens.json)
WHITE = (255, 255, 255)
FONT_BOLD = Path("C:/Windows/Fonts/segoeuib.ttf")  # Roboto is the app font but not installed here
FONT_REG = Path("C:/Windows/Fonts/segoeui.ttf")


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- icons
def customer_icon() -> Image.Image:
    gen = load(ROOT / "customer_app/tool/generate_brand_assets.py", "cust_gen")
    logo = gen.Logo(BRAND / "fb-logo.jpg")
    # Same full-bleed render as the iOS AppIcon in that generator: the round
    # logo's white marks at 90% on the launcher green (mark position is the
    # official logo's own).
    n = 512
    return logo.render(n, n * 0.9, bg=GREEN, rgb=True)


def rider_icon() -> Image.Image:
    gen = load(ROOT / "rider_app/tool/gen_brand_assets.py", "rider_gen")
    mark = gen.trimmed_wordmark(BRAND)
    fg = gen.foreground(mark, 768)  # 108 units
    n = fg.width
    crop = fg.crop(tuple(round(n * v / 108) for v in (18, 18, 90, 90)))  # visible 72 units
    sq = Image.new("RGBA", crop.size, GREEN + (255,))
    sq.alpha_composite(crop)
    return sq.resize((512, 512), Image.LANCZOS).convert("RGB")


# ---------------------------------------------------------------- feature graphic
SS = 2
W, H = 1024 * SS, 500 * SS


def white_face() -> Image.Image:
    im = Image.open(BRAND / "jivo-logo.png").convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    out = Image.new("RGBA", im.size, WHITE + (0,))
    out.putalpha(im.getchannel("A"))
    return out


def wrap(draw, text, font, width):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def feature(title: str, tagline: str, badge: str | None) -> Image.Image:
    img = Image.new("RGB", (W, H), GREEN)
    d = ImageDraw.Draw(img)
    # soft vertical depth: green -> slightly deeper at the bottom
    for y in range(H):
        t = y / H
        c = tuple(round(GREEN[i] + (GREEN_DEEP[i] - GREEN[i]) * t * 0.8) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    # decorative circles, partly off canvas (no content there)
    # (kept clear of the text block: top-right disc, bottom-right ring)
    d.ellipse((794 * SS, -200 * SS, 1154 * SS, 160 * SS), fill=GREEN_SOFT)
    d.ellipse((900 * SS, 360 * SS, 1120 * SS, 580 * SS), outline=GOLD, width=6 * SS)

    # left: the official Jivo face/wordmark in white
    face = white_face()
    fw = 330 * SS
    fh = round(fw * face.height / face.width)
    face = face.resize((fw, fh), Image.LANCZOS)
    fx, fy = 80 * SS, (H - fh) // 2
    img.paste(face, (fx, fy), face)

    # divider
    dx = 452 * SS
    d.rounded_rectangle((dx, 150 * SS, dx + 4 * SS, 350 * SS), radius=2 * SS, fill=GOLD)

    # right: title + tagline (all text >= 80 px from every edge)
    tx = 492 * SS
    max_w = 1024 * SS - tx - 90 * SS
    f_title = ImageFont.truetype(str(FONT_BOLD), 84 * SS)
    f_tag = ImageFont.truetype(str(FONT_REG), 34 * SS)
    f_badge = ImageFont.truetype(str(FONT_BOLD), 22 * SS)
    tag_lines = wrap(d, tagline, f_tag, max_w)
    title_h = 84 * SS
    line_h = 46 * SS
    badge_h = 40 * SS if badge else 0
    gap = 26 * SS
    block = (badge_h + 22 * SS if badge else 0) + title_h + gap + line_h * len(tag_lines)
    y = (H - block) // 2
    if badge:
        bw = d.textlength(badge, font=f_badge) + 36 * SS
        d.rounded_rectangle((tx, y, tx + bw, y + badge_h), radius=badge_h // 2, fill=GOLD)
        d.text((tx + bw / 2, y + badge_h / 2), badge, font=f_badge, fill=GREEN_DEEP, anchor="mm")
        y += badge_h + 22 * SS
    d.text((tx - 4 * SS, y + title_h / 2), title, font=f_title, fill=WHITE, anchor="lm")
    y += title_h + gap
    for line in tag_lines:
        d.text((tx, y + line_h / 2), line, font=f_tag, fill=WHITE, anchor="lm")
        y += line_h
    return img.resize((1024, 500), Image.LANCZOS)


def bottle(name: str, height: int) -> Image.Image:
    """A product photo from images/ (committed), trimmed and scaled to height."""
    im = Image.open(ROOT / "images" / name).convert("RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    return im.resize((round(im.width * height / im.height), height), Image.LANCZOS)


def customer_feature(title: str, tagline: str) -> Image.Image:
    """Customer graphic: text left, the Jivo Natural Minerals bottles right."""
    img = Image.new("RGB", (W, H), GREEN)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        c = tuple(round(GREEN[i] + (GREEN_DEEP[i] - GREEN[i]) * t * 0.8) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    # soft disc behind the bottles, gold ring accent
    d.ellipse((640 * SS, 40 * SS, 1060 * SS, 460 * SS), fill=GREEN_SOFT)
    d.ellipse((-150 * SS, 440 * SS, 70 * SS, 660 * SS), outline=GOLD, width=6 * SS)

    # bottles: 500 ml in front-left, 250 ml behind-right (within 30 px of top/bottom)
    big = bottle("500Ml water bottel new.png", 440 * SS)
    small = bottle("250Ml water bottel new.png", 350 * SS)
    img.paste(small, (860 * SS, (470 - 350) * SS), small)
    img.paste(big, (720 * SS, 30 * SS), big)

    # left: white Jivo logo, title, tagline (>= 80 px from the edges)
    x = 80 * SS
    max_w = 600 * SS
    face = white_face()
    fw = 190 * SS
    fh = round(fw * face.height / face.width)
    face = face.resize((fw, fh), Image.LANCZOS)
    f_title = ImageFont.truetype(str(FONT_BOLD), 80 * SS)
    f_tag = ImageFont.truetype(str(FONT_REG), 34 * SS)
    tag_lines = wrap(d, tagline, f_tag, 540 * SS)
    title_h, line_h = 80 * SS, 46 * SS
    block = fh + 30 * SS + title_h + 14 * SS + 6 * SS + 22 * SS + line_h * len(tag_lines)
    y = (H - block) // 2
    img.paste(face, (x, y), face)
    y += fh + 30 * SS
    d.text((x - 4 * SS, y + title_h / 2), title, font=f_title, fill=WHITE, anchor="lm")
    y += title_h + 14 * SS
    d.rounded_rectangle((x, y, x + 72 * SS, y + 6 * SS), radius=3 * SS, fill=GOLD)
    y += 6 * SS + 22 * SS
    for line in tag_lines:
        assert d.textlength(line, font=f_tag) <= max_w
        d.text((x, y + line_h / 2), line, font=f_tag, fill=WHITE, anchor="lm")
        y += line_h
    return img.resize((1024, 500), Image.LANCZOS)


def save(img: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(path, optimize=True)


def main() -> None:
    save(customer_icon(), OUT / "customer/icon-512.png")
    save(rider_icon(), OUT / "rider/icon-512.png")
    save(
        customer_feature("Jivo Quick", "Jivo Natural Mineral Water \u2014 delivered in minutes"),
        OUT / "customer/feature-graphic-1024x500.png",
    )
    save(
        feature("Jivo Rider", "Deliver Jivo orders. Earn on your schedule.", "FOR DELIVERY PARTNERS"),
        OUT / "rider/feature-graphic-1024x500.png",
    )
    for p in sorted(OUT.glob("*/*.png")):
        im = Image.open(p)
        print(f"{p.relative_to(ROOT)}  {im.size[0]}x{im.size[1]}  {im.mode}  {p.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
