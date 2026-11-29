#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
pdf=$(mktemp --suffix=.pdf)
trap 'rm -f "$pdf"' EXIT
weasyprint templates/todo.html "$pdf"
lp -d "${PRINTER:-devterm_printer}" -o media=Custom.58x100mm "$pdf"
