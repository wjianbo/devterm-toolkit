#!/usr/bin/env python3
import os, sys, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

width = int(os.getenv("PRINT_WIDTH", "384"))
size = int(os.getenv("FONT_SIZE", "24"))
spacing = int(os.getenv("LINE_SPACING", "14"))
if spacing < 0:
    sys.exit("LINE_SPACING must be non-negative")
margin = 12
if width <= 2 * margin or size <= 0:
    sys.exit("Invalid width or font size")
font_path = os.getenv("RETRO_FONT") or str(Path.home() / ".local/share/fonts/SpecialElite-Regular.ttf")
font = ImageFont.truetype(font_path, size)
text = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) == 2 else sys.stdin.read()
if len(sys.argv) > 2:
    sys.exit("Usage: print-pillow.py [file]")
if not text.strip():
    sys.exit("No text to print")
if any(ord(c) > 127 for c in text):
    print("Warning: Special Elite may not cover all characters; use print-retro.sh for CJK fallback.", file=sys.stderr)
probe = ImageDraw.Draw(Image.new("L", (1, 1)))
lines = []
for paragraph in text.expandtabs(4).splitlines():
    line = ""
    for char in paragraph:
        if line and probe.textlength(line + char, font=font) > width - 2 * margin:
            lines.append(line)
            line = ""
        line += char
    lines.append(line)
ascent, descent = font.getmetrics()
step = ascent + descent + spacing
image = Image.new("L", (width, 2 * margin + step * len(lines)), 255)
draw = ImageDraw.Draw(image)
for i, line in enumerate(lines):
    draw.text((margin, margin + i * step + ascent), line, font=font, fill=0, anchor="ls")
image = image.point(lambda p: 255 if p >= 128 else 0, mode="1")
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "retro.png"
    image.save(path)
    output = os.getenv("OUTPUT_PNG")
    if output:
        image.save(output)
    else:
        subprocess.run(["lp", "-d", os.getenv("PRINTER", "devterm_printer"), "-o", "orientation-requested=3", str(path)], check=True)
