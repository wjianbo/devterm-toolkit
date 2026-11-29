#!/bin/sh
set -eu
printf 'One day at a time.\n' | lp -d "${PRINTER:-devterm_printer}"
printf 'One day at a time.\n' | lp -d "${PRINTER:-devterm_printer}" -o font=SpecialElite
printf 'One day at a time.\n' | lp -d "${PRINTER:-devterm_printer}" -o font=SpecialElite -o cpi=8 -o lpi=4
