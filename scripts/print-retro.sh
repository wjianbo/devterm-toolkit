#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
python3 -c 'import sys, html
s = sys.stdin.read() if len(sys.argv)==1 else open(sys.argv[1], encoding="utf-8").read()
print("""<!doctype html><meta charset="utf-8"><style>@page{size:58mm 100mm;margin:4mm}body{font-family:Special Elite,Noto Serif CJK SC,serif;font-size:12pt;line-height:1.4;white-space:pre-wrap;overflow-wrap:break-word}</style><body>"""+html.escape(s)+"</body>")' "$@" > "$dir/text.html"
weasyprint "$dir/text.html" "$dir/text.pdf"
sh "$root/print-rendered.sh" "$dir/text.pdf"
