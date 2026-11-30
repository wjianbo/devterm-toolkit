#!/usr/bin/env python3
"""Interactive typewriter using the DevTerm printer's ESC/POS raster input."""
import argparse
import datetime
import os
from pathlib import Path
import stat
import sys
import atexit
import shutil
try:
    import readline
except ImportError:
    readline = None


from PIL import Image, ImageDraw
from print_fonts import cjk_language, selected_font

def render(line, style, size, width, spacing):
    language = cjk_language(line)
    font = selected_font(size, language, "serif" if style == "retro" and language else style)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    lines = [""]
    import re
    limit = width - 24
    pending = ""
    for token in re.findall(r"[^\S\n]+|[!-~]+|[^\x00-\x7f]|.", line.expandtabs(4)):
        if token.isspace():
            pending += token
            continue
        candidate = lines[-1] + pending + token
        if probe.textlength(candidate, font=font) <= limit:
            lines[-1] = candidate
            pending = ""
            continue
        if lines[-1]:
            lines.append("")
        pending = ""
        for char in token:
            if lines[-1] and probe.textlength(lines[-1] + char, font=font) > limit:
                lines.append("")
            lines[-1] += char
    ascent, descent = font.getmetrics()
    step = ascent + descent + spacing
    img = Image.new("L", (width, step * len(lines)), 255)
    draw = ImageDraw.Draw(img)
    for i, part in enumerate(lines):
        draw.text((12, i * step + ascent), part, font=font, fill=0, anchor="ls")
    return img

def raster(img):
    # GS v 0, normal density; ESC/POS uses 1 for black.
    w, h = img.size
    stride = (w + 7) // 8
    data = bytearray(stride * h)
    pixels = img.load()
    for y in range(h):
        for x in range(w):
            if pixels[x, y] < 128:
                data[y * stride + x // 8] |= 128 >> (x % 8)
    return b"\x1dv0\x00" + stride.to_bytes(2, "little") + h.to_bytes(2, "little") + data

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--font", choices=["special-elite", "fusion-pixel", "pixel10", "pixel12", "dotgothic16", "serif", "sans"], default="special-elite")
    p.add_argument("--size", type=int, default=24)
    p.add_argument("--spacing", type=int, default=6)
    p.add_argument("--device", default="/tmp/DEVTERM_PRINTER_IN")
    p.add_argument("--save", type=Path, default=Path.home() / "typewriter" / (datetime.date.today().isoformat() + ".txt"))
    p.add_argument("--preview", type=Path, help="Save each line as a PNG instead of printing")
    p.add_argument("--classic", action="store_true", help="Use the original terminal prompt")
    args = p.parse_args()
    if not 8 <= args.size <= 96 or not 0 <= args.spacing <= 96:
        p.error("Invalid size or spacing")
    style = {"special-elite": "retro", "fusion-pixel": "pixel12"}.get(args.font, args.font)
    if not args.preview:
        try:
            mode = os.stat(args.device).st_mode
            if not (stat.S_ISFIFO(mode) or stat.S_ISCHR(mode)):
                p.error("Printer input must be an existing FIFO or character device")
        except OSError as exc:
            p.error(str(exc))
    else:
        args.preview.mkdir(parents=True, exist_ok=True)
    args.save.parent.mkdir(parents=True, exist_ok=True)
    immersive = sys.stdin.isatty() and sys.stdout.isatty() and os.getenv("TERM", "dumb") != "dumb" and not args.classic and readline is not None
    def restore():
        if immersive:
            print("\x1b[r\x1b[?1049l", end="", flush=True)
    if immersive:
        cols, rows = shutil.get_terminal_size((80, 24))
        if rows < 6:
            immersive = False
        else:
            atexit.register(restore)
            print("\x1b[?1049h\x1b[2J\x1b[H", end="")
            header = "TYPEWRITER"
            date = datetime.date.today().isoformat()
            print("\x1b[2m" + header + " " * max(1, cols-len(header)-len(date)-1) + date + "\x1b[0m", end="")
            footer = f"{args.font} / {args.size}px   |   Ctrl+L: clear   Ctrl+D: exit"
            print(f"\x1b[{rows};1H\x1b[2m{footer[:cols-1]}\x1b[0m", end="")
            print(f"\x1b[3;{rows-1}r\x1b[3;1H", end="", flush=True)
    if immersive:
        # Readline's clear-screen clears the header/footer too. Its redraw
        # preserves the edit buffer and cursor; repaint chrome before input
        # resumes using a custom terminal clear capability via a key macro.
        # Use a Python callback registered through GNU Readline's C API.
        import ctypes
        try:
            lib = ctypes.CDLL(readline.__file__)
            callback_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_int)
            @callback_type
            def clear_body(count, key):
                sys.stdout.write("\x1b[3;1H")
                for row in range(3, rows):
                    sys.stdout.write(f"\x1b[{row};1H\x1b[2K")
                sys.stdout.write("\x1b[3;1H")
                sys.stdout.flush()
                lib.rl_on_new_line()
                lib.rl_forced_update_display()
                return 0
            lib.rl_bind_key.argtypes = [ctypes.c_int, callback_type]
            lib.rl_bind_key(12, clear_body)
        except (OSError, AttributeError):
            # Avoid destroying the fixed status bars on unsupported builds.
            readline.parse_and_bind('"\\C-l": ""')
    if not immersive:
        print(f"Typewriter | {args.font} | Ctrl+D to exit | Saving to {args.save}")
    count = 0
    while True:
        try:
            line = input("" if immersive else "> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        try:
            img = render(line, style, args.size, 384, args.spacing)
            with args.save.open("a", encoding="utf-8") as log:
                log.write(line + "\n")
            if args.preview:
                import tempfile
                with tempfile.NamedTemporaryFile(dir=args.preview, suffix=".png", delete=False) as out:
                    img.save(out, format="PNG")
                    print(out.name)
            else:
                fd = os.open(args.device, os.O_WRONLY | os.O_NONBLOCK | os.O_NOCTTY)
                try:
                    os.set_blocking(fd, True)
                    with os.fdopen(fd, "wb", closefd=False) as out:
                        out.write(raster(img))
                finally:
                    os.close(fd)
            count += 1
        except (OSError, RuntimeError, ValueError) as exc:
            restore()
            immersive = False
            print(f"Output failed: {exc}. Check the saved text before retrying.", file=sys.stderr)
            return 1
    restore()
    immersive = False
    print(f"{count} lines submitted. Saved to {args.save}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
