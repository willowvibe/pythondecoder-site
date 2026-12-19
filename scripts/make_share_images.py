#!/usr/bin/env python3
"""Make the link-preview images (1200x630 PNG) shown when a page is shared on
LinkedIn, WhatsApp, X and the like.

Needs Pillow, so it is run by hand, not by the daily build:

    pip install pillow
    python3 scripts/make_share_images.py

It writes assets/og/site.png and assets/og/work-<slug>.png for each case study
in data/case_studies.json. Commit the images; scripts/build.py links them.
Fonts: Inter and JetBrains Mono if installed, else DejaVu, else Pillow's default.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "og"
W, H = 1200, 630

INK, INK2, LINE = (10, 14, 26), (17, 23, 41), (38, 48, 74)
TEXT, DIM, YELLOW, BLUE = (230, 233, 242), (139, 147, 173), (255, 212, 59), (121, 176, 224)

FONT_DIRS = [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".fonts",
             Path("/Library/Fonts"), Path("C:/Windows/Fonts")]


def find_font(names: list[str]) -> Path | None:
    for d in FONT_DIRS:
        if not d.exists():
            continue
        for name in names:
            hits = sorted(d.rglob(name))
            if hits:
                return hits[0]
    return None


MONO_BOLD = find_font(["JetBrainsMono-ExtraBold.ttf", "JetBrainsMono-Bold.ttf", "DejaVuSansMono-Bold.ttf"])
MONO = find_font(["JetBrainsMono-Regular.ttf", "DejaVuSansMono.ttf"])
SANS = find_font(["Inter-Regular.otf", "Inter-Regular.ttf", "DejaVuSans.ttf"])


def font(path: Path | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return ImageFont.truetype(str(path), size) if path else ImageFont.load_default(size)


def wrap(draw: ImageDraw.ImageDraw, text: str, f, width: int, max_lines: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=f) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,;:") + "…"
    return lines


def base() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)
    # soft blue glow, top right
    glow = Image.new("RGB", (W, H), INK)
    gd = ImageDraw.Draw(glow)
    for i in range(40, 0, -1):
        r = i * 18
        shade = tuple(int(INK[k] + (75, 139, 190)[k] * 0.012 * (41 - i) / 4) for k in range(3))
        gd.ellipse((W - 200 - r, -200 - r, W - 200 + r, -200 + r), fill=shade)
    img = Image.blend(img, glow, 0.6)
    d = ImageDraw.Draw(img)
    d.rectangle((0, H - 10, W, H), fill=YELLOW)
    # brand line
    f = font(MONO_BOLD, 34)
    x, y = 72, 64
    d.text((x, y), ">>>", font=f, fill=YELLOW)
    x += d.textlength(">>> ", font=f)
    d.text((x, y), "python", font=f, fill=TEXT)
    x += d.textlength("python", font=f)
    d.text((x, y), ".decode", font=f, fill=YELLOW)
    x += d.textlength(".decode", font=f)
    d.text((x, y), "()", font=f, fill=TEXT)
    d.text((72, H - 70), "pythondecoder.com", font=font(MONO, 26), fill=DIM)
    return img, d


def site_image() -> Image.Image:
    img, d = base()
    big = font(MONO_BOLD, 70)
    d.text((72, 190), "Decoding Python", font=big, fill=TEXT)
    d.text((72, 285), "by building real things.", font=big, fill=YELLOW)
    lead = font(SANS, 32)
    for i, line in enumerate(wrap(d, "Data pipelines and AI apps, built in the open, measured, and explained on YouTube. By Harish.", lead, 1000, 2)):
        d.text((72, 410 + i * 46), line, font=lead, fill=DIM)
    return img


def case_image(c: dict) -> Image.Image:
    img, d = base()
    d.text((72, 150), "// case study", font=font(MONO, 28), fill=DIM)
    title = font(MONO_BOLD, 66)
    d.text((72, 195), c["name"], font=title, fill=TEXT)
    lead = font(SANS, 32)
    for i, line in enumerate(wrap(d, c["headline"], lead, 1050, 2)):
        d.text((72, 290 + i * 46), line, font=lead, fill=DIM)
    top = c["results"][0]
    box = (72, 410, 1128, 520)
    d.rounded_rectangle(box, radius=16, fill=INK2, outline=LINE, width=2)
    val = font(MONO_BOLD, 54)
    d.text((100, 428), top["value"], font=val, fill=YELLOW)
    vx = 100 + d.textlength(top["value"], font=val) + 28
    lab = font(MONO, 26)
    for i, line in enumerate(wrap(d, top["label"], lab, 1100 - vx, 2)):
        d.text((vx, 442 + i * 34), line, font=lab, fill=DIM)
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    site_image().save(OUT / "site.png", optimize=True)
    cases = json.loads((ROOT / "data" / "case_studies.json").read_text(encoding="utf-8"))
    for c in cases:
        case_image(c).save(OUT / f"work-{c['slug']}.png", optimize=True)
    print(f"wrote {1 + len(cases)} images to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
