#!/bin/sh
set -eu
mkdir -p "$HOME/.local/share/fonts"
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
curl -fL https://raw.githubusercontent.com/google/fonts/main/apache/specialelite/SpecialElite-Regular.ttf -o "$tmp"
fc-scan "$tmp" >/dev/null
cp "$tmp" "$HOME/.local/share/fonts/SpecialElite-Regular.ttf"
fc-cache -f
fc-match 'Special Elite'
