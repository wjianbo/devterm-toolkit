#!/usr/bin/env python3
"""Authenticated LAN print server for DevTerm Toolkit."""
import argparse, os, sys, secrets, subprocess, tempfile, threading, datetime, io, ipaddress
from pathlib import Path
from flask import Flask, request, Response, jsonify, send_file
from PIL import Image, ImageOps, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
TOKEN = os.environ.get("PRINT_TOKEN", "")
AUTH = False
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 4000000
lock = threading.Lock()
WIDTH = 384

@app.before_request
def auth():
    a = request.authorization
    if AUTH and (not a or not secrets.compare_digest((a.password or "").encode("utf-8"), TOKEN.encode("utf-8"))):
        return Response("Authentication required", 401, {"WWW-Authenticate": 'Basic realm="DevTerm"'})
    if request.method == "POST" and request.headers.get("X-Print-Request") != "1":
        return Response("Missing request header", 403)

@app.after_request
def headers(r):
    r.headers["Cache-Control"] = "no-store"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    return r

def render(path):
    mode = request.form.get("mode", "text")
    text = request.form.get("text", "")
    if len(text) > 2000:
        raise ValueError("Text too long")
    language = request.form.get("language", "auto")
    if language not in ("auto", "zh", "ja"):
        raise ValueError("Unknown language")
    style = request.form.get("font", "auto")
    if style not in ("auto", "retro", "serif", "sans", "pixel10", "pixel12", "dotgothic16"):
        raise ValueError("Unknown font")
    env = dict(os.environ, PRINT_WIDTH=str(WIDTH), OUTPUT_PNG=str(path), PRINT_LANGUAGE=language, PRINT_FONT=style)
    if mode in ("calendar", "habit"):
        month = datetime.date.fromisoformat(request.form["month"] + "-01")
        cmd = [sys.executable, str(ROOT/"scripts/print-calendar.py"), str(month.year), str(month.month), "--output", str(path)]
        if mode == "habit":
            if not text.strip() or len(text) > 80:
                raise ValueError("Habit name must be 1–80 characters")
            cmd += ["--habit", text]
        subprocess.run(cmd, env=env, check=True, timeout=20, capture_output=True)
    elif mode in ("text", "todo", "label"):
        if not text.strip():
            raise ValueError("Enter text")
        if mode == "todo":
            text = "\n".join("[ ] " + line for line in text.splitlines() if line.strip())
        size = int(request.form.get("size") or (40 if mode == "label" else 24))
        alignment = request.form.get("alignment", "center" if mode == "label" else "left")
        if not 12 <= size <= 96 or alignment not in ("left", "center", "right"):
            raise ValueError("Invalid size or alignment")
        env.update(FONT_SIZE=str(size), PRINT_ALIGN=alignment)
        subprocess.run([sys.executable, str(ROOT/"scripts/print-pillow.py")], input=text, text=True, env=env, check=True, timeout=20, capture_output=True)
    elif mode == "image":
        with Image.open(request.files["image"].stream) as source:
            if source.width * source.height > 4000000:
                raise ValueError("Image too large")
            im = ImageOps.exif_transpose(source).convert("RGBA")
            bg = Image.new("RGBA", im.size, "white")
            bg.alpha_composite(im)
            im = bg.convert("L")
            im.thumbnail((WIDTH, 1600))
            canvas = Image.new("L", (WIDTH, im.height), 255)
            canvas.paste(im, ((WIDTH-im.width)//2, 0))
            canvas.convert("1").save(path)
    else:
        raise ValueError("Unknown mode")
    with Image.open(path) as im:
        if im.height > 2400:
            raise ValueError("Print is too long; split it into smaller jobs")
        return im.height

@app.post("/api/<action>")
def job(action):
    if action not in ("preview", "print"):
        return jsonify(error="Unknown action"), 404
    if not lock.acquire(blocking=False):
        return jsonify(error="Printer busy; try again"), 429
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"print.png"
            height = render(path)
            if action == "preview":
                return send_file(io.BytesIO(path.read_bytes()), mimetype="image/png")
            media = next(n for n in (105,210,297,3276) if n >= height/WIDTH*48+12)
            result = subprocess.run(["lp","-d",os.getenv("PRINTER","devterm_printer"),"-o","orientation-requested=3","-o",f"PageSize=X48MMY{media}MM","-o","BlankSpace=True",str(path)], capture_output=True,text=True,check=True,timeout=20)
            return jsonify(message="Submitted to CUPS", job=result.stdout.strip())
    except (ValueError, KeyError, OSError, subprocess.SubprocessError, Image.DecompressionBombError):
        return jsonify(error="Rendering or printing failed. Check input, fonts and CUPS."), 400
    finally:
        lock.release()

@app.get("/")
def index():
    return send_file(ROOT / "web" / "index.html", mimetype="text/html")

if __name__ == "__main__":
    from waitress import serve
    parser = argparse.ArgumentParser(description="DevTerm Print Server")
    parser.add_argument("--lan", action="store_true", help="Allow access from the local network")
    parser.add_argument("--auth", action="store_true", help="Require PRINT_TOKEN password")
    args = parser.parse_args()
    AUTH = args.auth or bool(TOKEN)
    if AUTH and len(TOKEN) < 16:
        parser.error("Set PRINT_TOKEN to a random password of at least 16 characters")
    if args.lan and not AUTH:
        print("Warning: anyone on the local network can print. Use trusted Wi-Fi only.", flush=True)
    port = int(os.getenv("PRINT_PORT", "8080"))
    print(f"Local: http://127.0.0.1:{port}/", flush=True)
    if args.lan:
        try:
            addresses = subprocess.check_output(["hostname", "-I"], text=True, timeout=3).split()
            ips = sorted({str(ipaddress.IPv4Address(a)) for a in addresses if ":" not in a and not ipaddress.IPv4Address(a).is_loopback})
            for ip in ips:
                print(f"LAN:   http://{ip}:{port}/", flush=True)
            if not ips:
                print("LAN: No IPv4 address detected.", flush=True)
        except (OSError, ValueError, subprocess.SubprocessError):
            print("LAN: Unable to detect addresses; run hostname -I.", flush=True)
    serve(app, host="0.0.0.0" if args.lan else "127.0.0.1", port=port, threads=2)
