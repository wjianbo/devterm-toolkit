#!/bin/sh
set -eu
cd "$(dirname "$0")"
ROOT=$(pwd -P)
if [ "$(id -u)" -eq 0 ]; then
  echo 'Run as your normal user: sh setup.sh' >&2
  exit 1
fi
ask() {
  printf '%s [y/N] ' "$1"
  read -r answer || return 1
  case "$answer" in y|Y|yes|YES) return 0;; *) return 1;; esac
}
if ask 'Install dependencies (sudo apt)?'; then
  sudo apt update
  sudo apt install curl fontconfig fonts-noto-cjk weasyprint cups-client poppler-utils python3 python3-pil python3-markdown
fi
if ask 'Install Special Elite font?'; then
  sh scripts/install-font.sh
fi
echo 'Checking printer:'
lpstat -p || true
lpoptions -p devterm_printer -l || true
if ask 'Configure TTY font interactively?'; then
  sudo dpkg-reconfigure console-setup
  sudo setupcon
fi
if ask 'Enable Vim print shortcut (append to ~/.vimrc)?'; then
  line="execute 'source ' . fnameescape('$ROOT/vim/print.vim')"
  if [ -f "$HOME/.vimrc" ] && grep -Fxq "$line" "$HOME/.vimrc"; then
    echo 'Already configured.'
  else
    if [ -f "$HOME/.vimrc" ]; then
      cp -p "$HOME/.vimrc" "$HOME/.vimrc.devterm-backup.$(date +%Y%m%d%H%M%S)"
    fi
    printf '\n%s\n' "$line" >> "$HOME/.vimrc"
  fi
fi
if ask 'Print a CUPS text test?'; then
  printf 'Hello DevTerm\n' | sh scripts/print-text.sh
fi
if ask 'Print Chinese/Japanese text test?'; then
  printf '翻译喜欢的文字。日本語。\n' | sh scripts/print-text.sh
fi
if ask 'Print five raw font sizes (printer powered on)?'; then
  timeout 15s sh scripts/test-size.sh || echo 'Raw test failed or timed out.'
fi
if ask 'Print sample Typewriter TODO (experimental paper size)?'; then
  sh scripts/print-todo.sh
fi
echo 'Finished. See README.md for individual commands.'
