#!/bin/sh
set -eu
test -p /tmp/DEVTERM_PRINTER_IN || { echo "Printer FIFO missing" >&2; exit 1; }
{ printf '\033\041\001'; for n in 0 1 2 3 4; do printf "\\035\\041\\00$n Size %s\n" "$n"; done; printf '\n\n\n'; } > /tmp/DEVTERM_PRINTER_IN
