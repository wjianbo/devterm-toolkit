#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
python3 - "${1:--}" 3<&0 > "$dir/note.html" <<'PY'
import sys, re, html, markdown
from pathlib import Path
if len(sys.argv) != 2:
    sys.exit("Usage: print-markdown.sh FILE (use - for stdin)")
source = Path(sys.argv[1]).read_text(encoding="utf-8") if sys.argv[1] != "-" else Path("/dev/fd/3").read_text(encoding="utf-8")
body = markdown.markdown(html.escape(source, quote=False), extensions=["extra", "sane_lists"])
body = re.sub(r'<img\b[^>]*>', '', body)
body = re.sub(r'(<li>(?:<p>)?)\[([ xX])\]\s*', lambda m: m[1].replace('<li>', '<li class="task">') + '<span class="check">' + ('&#10003;' if m[2].lower() == 'x' else '') + '</span> ', body)
print("""<!doctype html><meta charset="utf-8"><style>
@page {size:58mm 100mm; margin:4mm}
body {font-family:'Special Elite','Noto Serif CJK SC',serif;font-size:11pt;line-height:1.5;color:black;overflow-wrap:break-word}
h1,h2,h3,h4,h5,h6 {line-height:1.25;margin:0.5em 0;break-after:avoid}
h1 {font-size:19pt} h2 {font-size:15pt} h3 {font-size:13pt}
p {margin:0.4em 0 0.7em}
ul,ol {padding-left:4mm;margin:0.4em 0}
li {margin:0.3em 0}
li.task {list-style:none}
.check {display:inline-block;width:3mm;height:3mm;border:0.3mm solid black;line-height:3mm;text-align:center;font-family:sans-serif;font-size:9pt}
blockquote {border-left:0.5mm solid black;margin:0.5em 0;padding-left:2mm}
hr {border:0;border-top:0.3mm dashed black}
pre {white-space:pre-wrap;overflow-wrap:break-word;font-size:9pt}
code {font-family:monospace}
img {display:none}
table {border-collapse:collapse;font-size:9pt;width:100%}
td,th {border:0.2mm solid black;padding:1mm}
</style><body>"""+body+"</body>")
PY
weasyprint "$dir/note.html" "$dir/note.pdf"
sh "$root/print-rendered.sh" "$dir/note.pdf"
