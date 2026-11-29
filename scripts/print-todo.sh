#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
pdf=$(mktemp --suffix=.pdf)
trap 'rm -f "$pdf"' EXIT
weasyprint templates/todo.html "$pdf"
sh scripts/print-rendered.sh "$pdf"
