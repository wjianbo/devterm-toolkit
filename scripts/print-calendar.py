#!/usr/bin/env python3
import argparse, calendar, datetime, os, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

today = datetime.date.today()
p = argparse.ArgumentParser(description="Print a monthly thermal calendar")
p.add_argument("year", nargs="?", type=int, default=today.year)
p.add_argument("month", nargs="?", type=int, default=today.month)
p.add_argument("--output", help="Save PNG instead of printing")
p.add_argument("--legacy", action="store_true", help="Use original CUPS options")
p.add_argument("--notes", type=int, default=0)
p.add_argument("--theme", choices=["retro", "terminal"], default="retro")
p.add_argument("--habit", help="Habit name printed above the calendar")
a = p.parse_args()
if not 1 <= a.year <= 9999 or not 1 <= a.month <= 12 or not 0 <= a.notes <= 20:
    p.error("Invalid year, month or notes count")
width = int(os.getenv("PRINT_WIDTH", "384"))
if width < 224:
    p.error("PRINT_WIDTH must be at least 224")
from print_fonts import cjk_language, selected_font
style = os.getenv("PRINT_FONT", "auto")
language = cjk_language(a.habit or "")
def font(size, bold=False):
    if style != "auto":
        return selected_font(size, language, "serif" if style == "retro" and language else style)
    path = os.getenv("CALENDAR_FONT")
    if not path and a.theme == "retro":
        candidate = Path.home() / ".local/share/fonts/SpecialElite-Regular.ttf"
        if candidate.is_file():
            path = str(candidate)
        else:
            match = subprocess.check_output(["fc-match", "-f", "%{family}\n%{file}", "Special Elite"], text=True).splitlines()
            if "special elite" not in match[0].lower():
                p.error("Special Elite not installed; run scripts/install-font.sh or use --theme terminal")
            path = match[1]
    if not path:
        family = "Cascadia Code:style=Bold" if bold else "Cascadia Code"
        match = subprocess.check_output(["fc-match", "-f", "%{family}\n%{file}", family], text=True).splitlines()
        if "cascadia" not in match[0].lower():
            match = subprocess.check_output(["fc-match", "-f", "%{family}\n%{file}", "monospace:style=Bold" if bold else "monospace"], text=True).splitlines()
        path = match[1]
    return ImageFont.truetype(path, size)
scale = width / 384
def s(n): return round(n * scale)
weeks = calendar.Calendar(firstweekday=6).monthdayscalendar(a.year, a.month)
offset = 42 if a.habit else 0
height = s(offset + 136 + 51 * len(weeks) + (35 + 32 * a.notes if a.notes else 0))
im = Image.new("L", (width, height), 255)
d = ImageDraw.Draw(im)
regular, bold, title, small = font(s(25)), font(s(25), True), font(s(43), True), font(s(20))
def center(x,y,t,f,heavy=False):
    d.text((x,y),t,font=f,fill=0,anchor="mm",stroke_width=s(1) if heavy else 0)
def rule(y):
    d.line((s(12),y,width-s(12),y),fill=0,width=max(1,s(1)))
if a.habit:
    from print_fonts import cjk_language, cjk_font
    language = cjk_language(a.habit)
    for size in range(s(43), max(8, s(12))-1, -1):
        habit_font = cjk_font(size, language) if language and style == 'auto' else font(size)
        bounds = habit_font.getbbox(a.habit)
        if bounds[2] - bounds[0] <= width - s(24):
            break
    else:
        p.error("Habit name too long; use a shorter name")
    center(width//2,s(32),a.habit,habit_font)
    center(width//2,s(77),f"{a.year:04d}.{a.month:02d}",regular)
else:
    center(width//2,s(32),f"{a.year:04d}.{a.month:02d}",title)
rule(s(65+offset))
for i, name in enumerate(("Su","Mo","Tu","We","Th","Fr","Sa")):
    x = s(12)+(width-s(24))*(i+0.5)/7
    center(x,s(100+offset),name,small)
for row, week in enumerate(weeks):
    for i, day in enumerate(week):
        if day:
            x = s(12)+(width-s(24))*(i+0.5)/7
            center(x,s(143+offset+51*row),str(day),bold if i in (0, 6) else regular)
bottom = s(offset+136+51*len(weeks)-12)
rule(bottom)
if a.notes:
    d.text((s(12),bottom+s(10)),"NOTES",font=small,fill=0)
    for i in range(a.notes):
        rule(bottom+s(45+32*i))
im = im.point(lambda v: 255 if v>=128 else 0, mode="1")
if a.output:
    im.save(a.output)
else:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"calendar.png"
        im.save(path)
        cmd = ["lp","-d",os.getenv("PRINTER","devterm_printer"),"-o","orientation-requested=3"]
        if not a.legacy:
            # Use supported 48mm media and leave room for the complete bitmap.
            paper_height = im.height / im.width * 48 + 12
            media = next((n for n in (105, 210, 297, 3276) if n >= paper_height), None)
            if media is None:
                p.error("Calendar exceeds supported paper length")
            cmd += ["-o", f"PageSize=X48MMY{media}MM", "-o", "BlankSpace=True"]
        subprocess.run(cmd + [str(path)],check=True)
