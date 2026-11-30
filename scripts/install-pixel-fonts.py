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
        for region in ("zh_hans", "ja"):
            pattern = re.compile(rf"fusion-pixel-{size}px-monospaced-{region}(?:[-.])", re.I)
            candidates = [a for a in release["assets"] if pattern.search(a["name"]) and a["name"].lower().endswith((".zip", ".ttf")) and (a["name"].lower().endswith(".ttf") or "ttf" in a["name"].lower())]
            if len(candidates) != 1:
                sys.exit(f"Cannot uniquely identify TTF asset for {size}px {region}; inspect official release {release['html_url']}")
            asset = candidates[0]
            print("Downloading", asset["name"], flush=True)
            data = fetch(asset["browser_download_url"])
            if asset["name"].lower().endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    fonts = [n for n in archive.namelist() if n.lower().endswith(".ttf")]
                    if len(fonts) != 1:
                        sys.exit("Expected exactly one TTF in " + asset["name"])
                    data = archive.read(fonts[0])
            if data[:4] not in (b"\x00\x01\x00\x00", b"true"):
                sys.exit("Invalid TTF data")
            (staging / f"fusion-pixel-{size}px-{region}.ttf").write_bytes(data)
    for path in staging.iterdir():
        shutil.copyfile(path, dest / path.name)
        print("Installed", dest / path.name)
print("Done:", release["tag_name"])
