#!/usr/bin/env python3
"""Download official monospaced Fusion Pixel TTF releases."""
import io
import json
import re
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

tag = sys.argv[1] if len(sys.argv) == 2 else "latest"
if len(sys.argv) > 2 or not re.fullmatch(r"latest|[0-9.]+", tag):
    sys.exit("Usage: python3 scripts/install-pixel-fonts.py [release-tag]")
api = "https://api.github.com/repos/TakWolf/fusion-pixel-font/releases/"
url = api + ("latest" if tag == "latest" else "tags/" + tag)

def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "devterm-toolkit"}), timeout=120) as response:
        return response.read()

release = json.loads(fetch(url))
dest = Path.home() / ".local/share/fonts"
dest.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    staging = Path(tmp)
    for size in (10, 12):
        pattern = re.compile(rf"^fusion-pixel-font-{size}px-monospaced-ttf-v[0-9.]+\.zip$", re.I)
        candidates = [a for a in release["assets"] if pattern.fullmatch(a["name"])]
        if len(candidates) != 1:
            sys.exit(f"Cannot identify {size}px TTF archive: {release['html_url']}")
        asset = candidates[0]
        print("Downloading", asset["name"], flush=True)
        with zipfile.ZipFile(io.BytesIO(fetch(asset["browser_download_url"]))) as archive:
            fonts = [n for n in archive.namelist() if n.lower().endswith(".ttf")]
            for region in ("zh_hans", "ja"):
                aliases = ("zh-hans", "zh-cn", "sc") if region == "zh_hans" else ("ja", "jp")
                matches = [n for n in fonts if any(re.search(r"(?:^|-)" + alias + r"(?:-|\.|$)", Path(n).name.lower().replace("_", "-")) for alias in aliases)]
                if len(matches) != 1:
                    sys.exit(f"Cannot identify {region} font in {asset['name']}. Available TTF files: {fonts}")
                data = archive.read(matches[0])
                if data[:4] not in (b"\x00\x01\x00\x00", b"true"):
                    sys.exit("Invalid TTF data")
                (staging / f"fusion-pixel-{size}px-{region}.ttf").write_bytes(data)
    for path in staging.iterdir():
        shutil.copyfile(path, dest / path.name)
        print("Installed", dest / path.name)
print("Done:", release["tag_name"])
