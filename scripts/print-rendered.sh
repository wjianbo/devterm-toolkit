#!/bin/sh
set -eu
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
case "${PRINT_FORMAT:-png}" in
pdf) lp -d "${PRINTER:-devterm_printer}" -o media=Custom.58x100mm "$1";;
png)
  pdftoppm -scale-to-x "${PRINT_WIDTH:-384}" -scale-to-y -1 -png "$1" "$dir/page"
  for page in "$dir"/page-*.png; do
    lp -d "${PRINTER:-devterm_printer}" "$page"
  done;;
*) echo 'PRINT_FORMAT must be png or pdf' >&2; exit 1;;
esac
