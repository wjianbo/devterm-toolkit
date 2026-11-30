#!/bin/sh
set -eu
dir="$HOME/.local/share/fonts"
mkdir -p "$dir"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
base=https://raw.githubusercontent.com/google/fonts/main/ofl/dotgothic16
curl -fL --retry 2 "$base/DotGothic16-Regular.ttf" -o "$tmp/DotGothic16-Regular.ttf"
curl -fL --retry 2 "$base/OFL.txt" -o "$tmp/DotGothic16-OFL.txt"
cp "$tmp/DotGothic16-Regular.ttf" "$tmp/DotGothic16-OFL.txt" "$dir/"
echo "DotGothic16 installed"
