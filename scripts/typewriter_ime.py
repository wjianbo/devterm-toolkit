"""Optional GNU Readline frontend for the native Rime bridge."""
import atexit
import ctypes as C
import os
from pathlib import Path
import sys
import unicodedata
import readline


def install(rows, cols, footer):
    bridge = C.CDLL(str(Path(__file__).with_name("rime_bridge.so")))
    bridge.ime_open.argtypes = [C.c_char_p, C.c_char_p]
    bridge.ime_open.restype = C.c_int
    bridge.ime_key.argtypes = [C.c_int]
    bridge.ime_key.restype = C.c_int
    bridge.ime_commit.restype = C.c_char_p
    bridge.ime_display.restype = C.c_char_p
    lib = C.CDLL(readline.__file__)
    callback = C.CFUNCTYPE(C.c_int, C.c_int, C.c_int)
    lib.rl_bind_key.argtypes = [C.c_int, callback]
    lib.rl_insert_text.argtypes = [C.c_char_p]
    for name in ("rl_insert", "rl_newline", "rl_rubout"):
        getattr(lib, name).argtypes = [C.c_int, C.c_int]
    user = Path.home() / ".local/share/devterm-typewriter/rime"
    user.mkdir(parents=True, exist_ok=True)
    if not bridge.ime_open(b"/usr/share/rime-data", os.fsencode(user)):
        raise RuntimeError("Rime could not load luna_pinyin_simp")
    atexit.register(bridge.ime_close)
    enabled = True

    def paint():
        preedit = bridge.ime_display().decode("utf-8")
        status = ("中文 | " + preedit if enabled and preedit else
                  ("中文" if enabled else "EN") + " | Ctrl+Space: IME | Ctrl+G: cancel | Ctrl+L: clear")
        width = 0
        clipped = []
        for char in status:
            w = 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
            if width + w >= cols:
                break
            clipped.append(char)
            width += w
        sys.stdout.write(f"\x1b7\x1b[{rows};1H\x1b[2K\x1b[2m" + "".join(clipped) + "\x1b[0m\x1b8")
        sys.stdout.flush()

    @callback
    def handle(count, key):
        nonlocal enabled
        if key == 0:
            bridge.ime_clear()
            enabled = not enabled
            paint()
            return 0
        if key == 7:
            bridge.ime_clear()
            paint()
            return 0
        if enabled:
            keysym = {8: 0xff08, 127: 0xff08, 10: 0xff0d, 13: 0xff0d}.get(key, key)
            consumed = bridge.ime_key(keysym)
            commit = bridge.ime_commit()
            if commit:
                lib.rl_insert_text(commit)
            paint()
            if consumed:
                return 0
        if key in (10, 13):
            return lib.rl_newline(count, key)
        if key in (8, 127):
            return lib.rl_rubout(count, key)
        return lib.rl_insert(count, key)

    for key in [0, 7, 8, 10, 13, 127, *range(32, 127)]:
        lib.rl_bind_key(key, handle)
    # Keep the callback alive for the lifetime of the interactive program.
    atexit.register(lambda: handle)
    paint()
