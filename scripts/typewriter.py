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

def draw_bujo_marker(draw, marker, x, baseline, size, ascent):
    """Draw font-independent, monochrome BuJo symbols in a fixed cell."""
    import math
    radius = max(2, round(size * 0.23))
    cx = x + round(size * 0.35)
    cy = baseline - max(radius, min(round(size * 0.40), ascent - radius))
    stroke = max(1, round(size * 0.08))
    box = (cx - radius, cy - radius, cx + radius, cy + radius)
    if marker == "•":
        dot = max(1, round(radius * 0.55))
        draw.ellipse((cx-dot, cy-dot, cx+dot, cy+dot), fill=0)
    elif marker == "○":
        draw.ellipse(box, outline=0, width=stroke)
    elif marker == "×":
        draw.line((cx-radius, cy-radius, cx+radius, cy+radius), fill=0, width=stroke)
        draw.line((cx-radius, cy+radius, cx+radius, cy-radius), fill=0, width=stroke)
    elif marker == "–":
        draw.line((cx-radius, cy, cx+radius, cy), fill=0, width=stroke)
    elif marker == "★":
        points = []
        for i in range(10):
            angle = -math.pi / 2 + i * math.pi / 5
            r = radius if i % 2 == 0 else radius * 0.44
            points.append((round(cx + r * math.cos(angle)), round(cy + r * math.sin(angle))))
        draw.polygon(points, fill=0)
    elif marker in (">", "<"):
        direction = 1 if marker == ">" else -1
        draw.line((cx-direction*radius, cy-radius, cx+direction*radius, cy,
                   cx-direction*radius, cy+radius), fill=0, width=stroke)


def render(line, style, size, width, spacing, bujo=False):
    marker = None
    if bujo and len(line) >= 2 and line[1] == " " and line[0] in BUJO_MARKERS:
        marker = BUJO_MARKERS[line[0]]
        line = line[2:]
    indent = round(size * 0.9) if marker else 0
    language = cjk_language(line)
    font = selected_font(size, language, "serif" if style == "retro" and language else style)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    lines = [""]
    import re
    limit = width - 24 - indent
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
        draw.text((12 + indent, i * step + ascent), part, font=font, fill=0, anchor="ls")
    if marker:
        draw_bujo_marker(draw, marker, 12, ascent, size, ascent)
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


def enable_soft_sound(volume):
    """Play a synthesized soft key sound using ALSA and GNU Readline."""
    import ctypes
    import math
    import struct
    import threading
    import queue

    if readline is None or not sys.stdin.isatty():
        raise RuntimeError("Sound requires GNU Readline and a terminal")
    lib = ctypes.CDLL(readline.__file__)
    slot = ctypes.c_void_p.in_dll(lib, "rl_getc_function")
    getc_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p)
    original_address = slot.value
    original = getc_type(original_address) if original_address else lib.rl_getc
    original.argtypes = [ctypes.c_void_p]
    original.restype = ctypes.c_int
    rate = 44100
    phase = 0.0
    samples = []
    for i in range(rate // 10):
        t = i / rate
        fraction = min(t / .08, 1)
        frequency = 200 * (.25 ** fraction)
        gain = .6 * ((.01 / .6) ** fraction)
        phase += 2 * math.pi * frequency / rate
        samples.append(int(32767 * volume / 100 * gain * math.sin(phase)))
    pending = queue.Queue(maxsize=4)
    stopped = threading.Event()

    alsa = ctypes.CDLL("libasound.so.2")
    pcm = ctypes.c_void_p()
    alsa.snd_pcm_open.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
    alsa.snd_pcm_set_params.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_int, ctypes.c_uint]
    alsa.snd_pcm_writei.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    alsa.snd_pcm_writei.restype = ctypes.c_long
    alsa.snd_pcm_recover.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    alsa.snd_pcm_close.argtypes = [ctypes.c_void_p]
    alsa.snd_pcm_drop.argtypes = [ctypes.c_void_p]
    alsa.snd_strerror.argtypes = [ctypes.c_int]
    alsa.snd_strerror.restype = ctypes.c_char_p

    def check(code):
        if code < 0:
            raise RuntimeError(alsa.snd_strerror(code).decode(errors="replace"))

    check(alsa.snd_pcm_open(ctypes.byref(pcm), os.getenv("TYPEWRITER_PCM", "default").encode(), 0, 0))
    try:
        # S16_LE, interleaved, mono; request a 10 ms total buffer.
        check(alsa.snd_pcm_set_params(pcm, 2, 3, 1, rate, 1, 10000))
    except RuntimeError:
        try:
            check(alsa.snd_pcm_set_params(pcm, 2, 3, 1, rate, 1, 20000))
        except RuntimeError:
            alsa.snd_pcm_close(pcm)
            raise

    def play():
        block = rate // 200
        voices = []
        try:
            while not stopped.is_set():
                while True:
                    try:
                        pending.get_nowait()
                        voices.append(0)
                    except queue.Empty:
                        break
                mixed = [0] * block
                for offset in voices:
                    for j in range(min(block, len(samples) - offset)):
                        mixed[j] += samples[offset + j]
                voices = [offset + block for offset in voices if offset + block < len(samples)]
                data = ctypes.create_string_buffer(struct.pack("<" + "h" * block, *(max(-32768, min(32767, v)) for v in mixed)))
                written = 0
                while written < block and not stopped.is_set():
                    n = alsa.snd_pcm_writei(pcm, ctypes.byref(data, written * 2), block - written)
                    if n < 0:
                        check(alsa.snd_pcm_recover(pcm, n, 1))
                    elif n:
                        written += n
        except (RuntimeError, OSError, ValueError) as exc:
            print(f"Sound stopped: {exc}", file=sys.stderr)
        finally:
            stopped.set()
            alsa.snd_pcm_drop(pcm)
            alsa.snd_pcm_close(pcm)

    worker = threading.Thread(target=play, daemon=True)
    worker.start()

    @getc_type
    def get_key(stream):
        key = original(stream)
        if (32 <= key <= 126 or 192 <= key <= 255 or key in (8, 10, 13, 127)) and not stopped.is_set():
            try:
                pending.put_nowait(True)
            except queue.Full:
                pass
        return key

    slot.value = ctypes.cast(get_key, ctypes.c_void_p).value

    def cleanup():
        slot.value = original_address
        stopped.set()
        worker.join(timeout=.3)
        # Keep the C callback alive until the hook is restored.
        _ = get_key

    atexit.register(cleanup)


BUJO_MARKERS = {".": "•", "o": "○", "-": "–", "x": "×", ">": ">", "<": "<", "*": "★"}

def bujo_render(line):
    if len(line) >= 2 and line[1] == " " and line[0] in BUJO_MARKERS:
        return BUJO_MARKERS[line[0]] + line[1:]
    return line

def bujo_next(line):
    if len(line) >= 2 and line[1] == " " and line[0] in BUJO_MARKERS and line[2:].strip():
        return ("." if line[0] in "x><" else line[0]) + " "
    return ""

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--font", choices=["special-elite", "fusion-pixel", "pixel10", "pixel12", "dotgothic16", "serif", "sans"], default="special-elite")
    p.add_argument("--size", type=int, default=24)
    p.add_argument("--spacing", type=int, default=6)
    p.add_argument("--device", default="/tmp/DEVTERM_PRINTER_IN")
    p.add_argument("--save", type=Path, default=Path.home() / "typewriter" / (datetime.date.today().isoformat() + ".txt"))
    p.add_argument("--preview", type=Path, help="Save each line as a PNG instead of printing")
    p.add_argument("--classic", action="store_true", help="Use the original terminal prompt")
    p.add_argument("--sound", choices=["off", "soft"], default="off")
    p.add_argument("--volume", type=int, default=30, help="Key sound volume (0-100)")
    p.add_argument("--ime", choices=["off", "pinyin"], default="off")
    p.add_argument("--bujo", action="store_true", help="Start in Bullet Journal mode")
    p.add_argument("--bujolite", action="store_true", help="Connect BuJo mode to local BujoLite")
    p.add_argument("--bujo-command", default="bujo", help="BujoLite executable")
    args = p.parse_args()
    from typewriter_bujolite import Journal, JournalError, submit
    journal = None
    if args.bujolite:
        try:
            journal = Journal(args.bujo_command)
            journal.check()
        except JournalError as exc:
            p.error(str(exc))
        args.bujo = True
    if not 0 <= args.volume <= 100:
        p.error("Volume must be between 0 and 100")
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
    if not journal:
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
            header = ("BULLET JOURNAL + BUJOLITE" if journal else "BULLET JOURNAL") if args.bujo else "TYPEWRITER"
            date = datetime.date.today().isoformat()
            print("\x1b[2m" + header + " " * max(1, cols-len(header)-len(date)-1) + date + "\x1b[0m", end="")
            footer = f"{args.font} / {args.size}px   |   F2: BuJo   Ctrl+L: clear   Ctrl+D: exit"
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
        destination = "Saving via BujoLite" if journal else f"Saving to {args.save}"
        print(f"Typewriter | {args.font} | Ctrl+D to exit | {destination}")
    if args.ime == "pinyin":
        try:
            if not immersive:
                raise RuntimeError("Pinyin currently requires immersive terminal mode")
            from typewriter_ime import install
            install(rows, cols, footer)
        except (RuntimeError, OSError, AttributeError) as exc:
            restore()
            immersive = False
            print(f"IME unavailable: {exc}", file=sys.stderr)
            return 1
    if args.sound == "soft" and args.volume:
        try:
            enable_soft_sound(args.volume)
        except (RuntimeError, OSError, ValueError, AttributeError) as exc:
            print(f"Sound unavailable: {exc}", file=sys.stderr)
    bujo = args.bujo
    prefix = ""
    start_line = None
    if readline is not None and sys.stdin.isatty():
        import ctypes
        bind_bujo_key = None
        try:
            bind_bujo_key = ctypes.CDLL(readline.__file__).rl_bind_keyseq
        except (OSError, AttributeError):
            print("F2 unavailable with this terminal readline; select the starting mode with command-line options.", file=sys.stderr)
        callback_bujo = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_int)
        @callback_bujo
        def toggle_bujo(count, key):
            nonlocal bujo, prefix
            bujo = not bujo
            prefix = ""
            if immersive:
                sys.stdout.write("\x1b7\x1b[1;1H" + (("BULLET JOURNAL + BUJOLITE" if journal else "BULLET JOURNAL") if bujo else "TYPEWRITER").ljust(25) + "\x1b8")
                sys.stdout.flush()
            return 0
        if bind_bujo_key is not None:
            bind_bujo_key.argtypes = [ctypes.c_char_p, callback_bujo]
        # Keep the IME pre-input hook intact: use the startup hook for prefixes.
        def start_line():
            if bind_bujo_key is not None:
                for seq in (b"\x1bOQ", b"\x1b[12~"):
                    bind_bujo_key(seq, toggle_bujo)
            if bujo and prefix:
                readline.insert_text(prefix)
            return 0
        readline.set_startup_hook(start_line)
    count = 0
    pending = None
    while True:
        try:
            if pending is not None:
                if readline is not None and sys.stdin.isatty():
                    # Keep the regular F2 binding and avoid injecting a second marker.
                    prefix = ""
                    def restore_pending():
                        start_line()
                        readline.insert_text(pending)
                    readline.set_startup_hook(restore_pending)
                    try:
                        line = input("" if immersive else "> ")
                    finally:
                        readline.set_startup_hook(start_line)
                else:
                    print("Unsaved input; copy or re-enter:", pending, file=sys.stderr)
                    line = input("> ")
                pending = None
            else:
                line = input("" if immersive else "> ")
        except (EOFError, KeyboardInterrupt):
            if pending is not None:
                print("Unsaved input; copy before exiting:", pending, file=sys.stderr)
                return 1
            print()
            break
        try:
            if bujo and journal and not line.strip():
                prefix = ""
                continue
            if bujo and len(line) >= 2 and line[1] == " " and line[0] in BUJO_MARKERS and not line[2:].strip():
                prefix = ""
                continue
            output_line = bujo_render(line) if bujo else line
            if immersive and output_line != line and line.isascii() and len(line) < cols - 1:
                sys.stdout.write("\x1b[1A\r\x1b[2K" + output_line + "\n")
                sys.stdout.flush()
            prefix = bujo_next(line) if bujo else ""
            def output():
                img = render(line, style, args.size, 384, args.spacing, bujo=bujo)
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
            if bujo and journal:
                if not line.strip():
                    continue
                try:
                    submit(journal, line, output)
                except JournalError as exc:
                    print(str(exc), file=sys.stderr)
                    if not sys.stdin.isatty():
                        print("BujoLite submission stopped; re-submit the failed line and remaining input only.", file=sys.stderr)
                        return 1
                    pending = line
                    continue
                except (OSError, RuntimeError, ValueError) as exc:
                    print(f"Saved to BujoLite; output failed: {exc}", file=sys.stderr)
                    if not sys.stdin.isatty():
                        print("BujoLite submission stopped; do not re-submit the saved line.", file=sys.stderr)
                        return 1
                    # Retry the output only, never append the entry again.
                    while True:
                        try:
                            if start_line is not None:
                                readline.set_startup_hook(None)
                            retry = input("Retry output only? [y/N] ").strip().lower()
                        except (EOFError, KeyboardInterrupt):
                            return 1
                        finally:
                            if start_line is not None:
                                readline.set_startup_hook(start_line)
                        if retry != "y":
                            break
                        try:
                            output()
                            break
                        except (OSError, RuntimeError, ValueError) as retry_error:
                            print(f"Already saved; output failed: {retry_error}", file=sys.stderr)
                    count += 1
                    continue
            else:
                if journal:
                    args.save.parent.mkdir(parents=True, exist_ok=True)
                with args.save.open("a", encoding="utf-8") as log:
                    log.write(line + "\n")
                output()
            count += 1
        except (OSError, RuntimeError, ValueError) as exc:
            restore()
            immersive = False
            print(f"Output failed: {exc}. Check the saved text before retrying.", file=sys.stderr)
            return 1
    restore()
    immersive = False
    print(f"{count} lines submitted." + (" BuJo entries saved via BujoLite." if journal else f" Saved to {args.save}"))
    return 0

if __name__ == "__main__":
    sys.exit(main())
