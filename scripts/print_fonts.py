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
