import os, subprocess
from PIL import ImageFont
import re
from functools import lru_cache

def cjk_language(text):
    choice = os.getenv("PRINT_LANGUAGE", "auto")
    if choice in ("zh", "ja"):
        return choice
    if re.search(r"[\u3040-\u30ff\uff66-\uff9f]", text):
        return "ja"
    if re.search(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af]", text):
        return "zh"
    return None

@lru_cache(maxsize=32)
def cjk_font(size, language):
    family = "Noto Serif CJK JP" if language == "ja" else "Noto Serif CJK SC"
    match = subprocess.check_output(["fc-match", "-f", "%{family}\\n%{file}\\n%{index}", family], text=True).splitlines()
    if len(match) != 3 or family not in match[0]:
        raise RuntimeError("Install fonts-noto-cjk to print Chinese/Japanese")
    return ImageFont.truetype(match[1], size, index=int(match[2]))

@lru_cache(maxsize=64)
def selected_font(size, language, style):
    if style in ("serif", "sans"):
        family = "Noto " + ("Serif" if style == "serif" else "Sans") + " CJK " + ("JP" if language == "ja" else "SC")
        match = subprocess.check_output(["fc-match", "-f", "%{family}\\n%{file}\\n%{index}", family], text=True).splitlines()
        if len(match) != 3 or family not in match[0]:
            raise RuntimeError("Install fonts-noto-cjk")
        return ImageFont.truetype(match[1], size, index=int(match[2]))
    if style in ("pixel10", "pixel12"):
        from pathlib import Path
        base = 10 if style == "pixel10" else 12
        region = "ja" if language == "ja" else "zh_hans"
        path = Path.home() / ".local/share/fonts" / f"fusion-pixel-{base}px-{region}.ttf"
        if not path.is_file():
            raise RuntimeError(f"Missing Fusion Pixel font: {path}")
        return ImageFont.truetype(str(path), max(base, size // base * base))
    if style == "dotgothic16":
        from pathlib import Path
        if language == "zh":
            return selected_font(size, language, "sans")
        path = Path.home() / ".local/share/fonts/DotGothic16-Regular.ttf"
        if not path.is_file():
            raise RuntimeError("Install DotGothic16 using scripts/install-dotgothic16.sh")
        return ImageFont.truetype(str(path), size)
    if style == "retro":
        from pathlib import Path
        return ImageFont.truetype(os.getenv("RETRO_FONT") or str(Path.home()/".local/share/fonts/SpecialElite-Regular.ttf"), size)
    raise ValueError("Unknown font style")
