#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sudo apt-get update
sudo apt-get install -y gcc libc6-dev librime-dev librime-data rime-data-luna-pinyin rime-data-double-pinyin rime-data-wubi
gcc -O2 -shared -fPIC rime_bridge.c -o rime_bridge.so -lrime
echo "Ready: python3 scripts/typewriter.py --ime pinyin"
