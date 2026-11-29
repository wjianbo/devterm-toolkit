#!/bin/sh
set -eu
lp -d "${PRINTER:-devterm_printer}" -o "cpi=${CPI:-12}" -o "lpi=${LPI:-6}" "$@"
