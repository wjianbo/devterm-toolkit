"""Optional GNU Readline frontend for the native Rime bridge."""
import atexit
import ctypes as C
import os
from pathlib import Path
import sys
import unicodedata
import readline


def install(rows, cols, footer, initial="pinyin"):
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
    lib.rl_bind_keyseq.argtypes = [C.c_char_p, callback]
    lib.rl_bind_keyseq.restype = C.c_int
    lib.rl_insert_text.argtypes = [C.c_char_p]
    for name in ("rl_insert", "rl_newline", "rl_rubout"):
        getattr(lib, name).argtypes = [C.c_int, C.c_int]
    user = Path.home() / ".local/share/devterm-typewriter/rime"
    user.mkdir(parents=True, exist_ok=True)
    schemas = {"pinyin": "luna_pinyin_simp", "double": "double_pinyin", "wubi": "wubi86"}
    shared = Path("/usr/share/rime-data")
    available = {k: v for k, v in schemas.items() if (shared / (v + ".schema.yaml")).exists()}
    config = user / "default.custom.yaml"
    config.write_text("patch:\n  schema_list:\n" + "".join("    - schema: " + v + "\n" for v in available.values()), encoding="utf-8")
    bridge.ime_select.argtypes = [C.c_char_p]
    bridge.ime_select.restype = C.c_int
    if not bridge.ime_open(b"/usr/share/rime-data", os.fsencode(user)):
        raise RuntimeError("Rime could not load luna_pinyin_simp")
    atexit.register(bridge.ime_close)
    modes = ["en"] + list(available)
    mode = initial
    if mode not in available or not bridge.ime_select(available[mode].encode()):
        raise RuntimeError("Requested Rime schema unavailable: " + mode)
    labels = {"en": "EN", "pinyin": "拼音", "double": "双拼", "wubi": "五笔"}

    def paint():
        preedit = bridge.ime_display().decode("utf-8")
        status = (labels[mode] + " | " + preedit if mode != "en" and preedit else
                  labels[mode] + " | Ctrl+Space: next IME | Ctrl+G: cancel | Ctrl+L: clear")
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
        nonlocal mode
        if key == 0:
            bridge.ime_clear()
            for offset in range(1, len(modes)+1):
                next_mode = modes[(modes.index(mode)+offset) % len(modes)]
                if next_mode == "en" or bridge.ime_select(available[next_mode].encode()):
                    mode = next_mode
                    break
            paint()
            return 0
        if key == 7:
            bridge.ime_clear()
            paint()
            return 0
        if key in (8, 127):
            if mode != "en" and bridge.ime_display():
                bridge.ime_key(0xff08)
                paint()
                return 0
            return lib.rl_rubout(count, key)
        if mode != "en":
            pending = bool(bridge.ime_display())
            keysym = {8: 0xff08, 127: 0xff08, 10: 0xff0d, 13: 0xff0d}.get(key, key)
            consumed = bridge.ime_key(keysym)
            commit = bridge.ime_commit()
            if commit:
                lib.rl_insert_text(commit)
            paint()
            if consumed or (pending and key in (8, 127, 10, 13)):
                return 0
        if key in (10, 13):
            return lib.rl_newline(count, key)
        if key in (8, 127):
            return lib.rl_rubout(count, key)
        return lib.rl_insert(count, key)

    for key in [0, 7, 8, 10, 13, 127, *range(32, 127)]:
        lib.rl_bind_key(key, handle)
    # Bind after Readline initializes and loads inputrc, including terminal aliases.
    handle_delete = callback(lambda count, key: handle(count, 127))
    def bind_backspace():
        for key in (8, 127):
            lib.rl_bind_key(key, handle)
        for seq in (b"\\x08", b"\\x7f", b"\\x1b[3~"):
            lib.rl_bind_keyseq(seq, handle_delete)
        return 0
    bind_backspace()
    readline.set_pre_input_hook(bind_backspace)
    atexit.register(lambda: handle_delete)
    # Keep the callback alive for the lifetime of the interactive program.
    atexit.register(lambda: handle)
    paint()
