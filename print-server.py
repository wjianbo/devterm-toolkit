#!/usr/bin/env python3
"""Authenticated LAN print server for DevTerm Toolkit."""
import argparse, os, sys, secrets, subprocess, tempfile, threading, datetime, io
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
        if mode == "label":
            env["FONT_SIZE"] = "40"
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
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DevTerm Print Server</title>
<style>body{font:16px system-ui;max-width:480px;margin:24px auto;padding:0 16px;background:#f5f4ef;color:#222}input,select,textarea,button{box-sizing:border-box;width:100%;font:inherit;padding:12px;margin:8px 0}button{background:#222;color:white;border:0;border-radius:6px}img{display:block;max-width:100%;margin:16px auto;border:1px solid #ccc}textarea{min-height:140px}</style>
<h1>DevTerm Print Server</h1><form id="form"><label>Mode<select name="mode" id="mode"><option>text</option><option>todo</option><option>calendar</option><option>habit</option><option>label</option><option>image</option></select></label><label>Language<select name="language"><option value="auto">Auto</option><option value="zh">简体中文</option><option value="ja">日本語</option></select></label><label>Font<select name="font"><option value="auto">Auto</option><option value="retro">Special Elite</option><option value="serif">Noto Serif CJK</option><option value="sans">Noto Sans CJK</option><option value="dotgothic16">DotGothic16</option><option value="pixel12">Fusion Pixel 12px</option><option value="pixel10">Fusion Pixel 10px</option></select></label><textarea name="text" placeholder="Enter text or one task per line"></textarea><input type="month" name="month" id="month"><input type="file" name="image" accept="image/*"><button type="button" id="preview">Preview</button><button type="button" id="print">Print</button></form><p id="status" role="status"></p><img id="paper" hidden alt="Print preview">
<script>
const f=document.querySelector('#form'), s=document.querySelector('#status'), p=document.querySelector('#paper');
const d=new Date(); document.querySelector('#month').value=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0');
function fields(){const m=f.elements.mode.value; for(const [name,show] of [['text',!['calendar','image'].includes(m)],['month',['calendar','habit'].includes(m)],['image',m==='image']]){f.elements[name].hidden=!show;f.elements[name].disabled=!show;}}
f.elements.mode.onchange=fields;fields();
f.onsubmit=e=>e.preventDefault();
async function run(action){const buttons=f.querySelectorAll('button');buttons.forEach(b=>b.disabled=true);s.textContent='Working…';try{const r=await fetch('/api/'+action,{method:'POST',headers:{'X-Print-Request':'1'},body:new FormData(f)});if(!r.ok){const j=await r.json();throw Error(j.error||'Request failed');}if(action==='preview'){if(p.src.startsWith('blob:'))URL.revokeObjectURL(p.src);p.src=URL.createObjectURL(await r.blob());p.hidden=false;s.textContent='Preview ready';}else{s.textContent=(await r.json()).message;}}catch(e){s.textContent=e.message;}finally{buttons.forEach(b=>b.disabled=false);}}
document.querySelector('#preview').onclick=()=>run('preview');document.querySelector('#print').onclick=()=>{if(confirm('Send to printer?'))run('print');};
</script></html>"""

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
    serve(app, host="0.0.0.0" if args.lan else "127.0.0.1", port=int(os.getenv("PRINT_PORT","8080")), threads=2)
