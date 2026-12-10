# DevTerm Toolkit

Turn your ClockworkPi DevTerm into a portable writing and journaling machine.

[中文使用指南](README.zh-CN.md)

A collection of command-line tools for the built-in thermal printer, developed on a DevTerm A06. No graphical desktop is required for the printing workflow.

## Features

- Plain text printing through CUPS
- Retro typewriter-style printing with Special Elite
- Print selected text directly from Vim
- Basic Markdown rendering, including task lists (experimental)
- Monthly calendars and habit trackers, with Sunday-first weeks
- PNG previews for calendar layouts

## Quick start

```sh
git clone https://github.com/wjianbo/devterm-toolkit.git
cd devterm-toolkit
sh setup.sh
```

Review each installation prompt. Do not run the entire setup script as root. The setup may install packages, append Vim configuration and offer console font configuration.

Check the printer:

```sh
lpstat -p
lpoptions -p devterm_printer -l
echo 'Hello DevTerm' | sh scripts/print-text.sh
```

## Printing

```sh
echo 'One day at a time.' | python3 scripts/print-pillow.py
sh scripts/print-markdown.sh note.md
python3 scripts/print-calendar.py
python3 scripts/print-calendar.py 2026 12 --habit "Tidy up desk"
python3 scripts/print-calendar.py 2026 12 --output /tmp/calendar.png
```

Use `--theme terminal` for the terminal-style calendar. The default is Special Elite. Habit trackers put the habit name above the month; circle each date by hand when completed.

### Vim

Source `~/devterm-toolkit/vim/print.vim` in your vimrc (adjust the path if needed). Select text in Visual mode.

| Shortcut | Action |
| --- | --- |
| Leader+p | Plain text |
| Leader+r | Retro text |
| Leader+rs | Smaller retro text |
| Leader+rl | Larger retro text |
| Leader+m | Markdown |

Check for conflicts with existing mappings.

## Compatibility and limitations

Developed on ClockworkPi DevTerm A06 with the `devterm_printer` CUPS queue. Plain text, retro bitmap printing and earlier calendar layouts have been printed on physical hardware. The latest layout changes and Markdown support need further hardware testing. Other models are untested.

The printer driver may fail on multi-page jobs or unsupported paper sizes. A successful CUPS submission does not guarantee physical output. Check `lpstat -t` and the CUPS error log if printing stops. See the Chinese guide for troubleshooting and detailed configuration.

Special Elite covers Latin text; CJK support depends on the rendering path and installed fallback fonts. Thermal paper fades over time; keep digital originals.

## Project status

Early development; contributions and reproducible printer compatibility reports are welcome. This is an independent community project, not an official ClockworkPi product.

Third-party fonts and dependencies retain their own licenses. See [third-party notes](THIRD_PARTY.md).


### Optional typewriter input methods (Debian / Ubuntu)

From the repository root:

```sh
bash scripts/setup-ime.sh
python3 scripts/typewriter.py --ime pinyin --sound soft
```

The setup script installs Rime and the Pinyin, Double Pinyin and Wubi schemas, then builds the native bridge. Run it again after native bridge updates. Ctrl+Space cycles installed input methods; Ctrl+G cancels composition. Japanese input is planned but not yet implemented. The multilingual frontend is experimental.


### Typewriter with BujoLite (experimental)

Install the ARM64 BujoLite CLI from [bujolite-cli](https://github.com/wjianbo/bujolite-cli). Use the same BUJOLITE_DIR as your CLI. First test with a disposable journal:

```bash
export BUJOLITE_DIR="$(mktemp -d)"
python3 scripts/typewriter.py --bujolite --preview "$(mktemp -d)"
bujo list --json
```

For real printing omit --preview. Use --bujo-command /path/to/bujo if the binary is not on PATH. --bujolite starts in connected Bullet Journal mode; F2 switches to ordinary Typewriter and back. Existing --bujo alone stays independent. Connected entries use the CLI's ASCII markers and are saved before rendering/printing; they are not appended to the independent --save log. Ordinary Typewriter still uses --save. Close any running CLI TUI before submitting entries (the CLI owns the journal lock). Save errors restore input in interactive terminals; copy any unsaved entry before exiting. After output failure, retry output only; partial physical printing may duplicate paper, not the digital entry. Sync remains a separate manual CLI operation. No automatic import or sync.

Run adapter tests with:

```bash
python3 -m unittest discover -s tests -p test_typewriter_bujolite.py
```

For the disposable integration tests on a development machine, point at a known
BujoLite binary. No printer or remote repository is needed:

```bash
BUJOLITE_TEST_CLI=/absolute/path/to/bujo python3 -m unittest discover -s tests -p 'test_typewriter_bujolite*.py'
```

With piped input, a save or output failure stops submission with a non-zero exit.
The diagnostic distinguishes a failed save from a saved line whose output failed.
Resume from the first unsaved line, not from the beginning of the batch.

Before daily use on DevTerm, use a fresh disposable root and preview directory
as above. In a physical terminal, enter a task, a circle or star, and a Chinese
or Japanese line (use `--ime pinyin` if Rime is configured). Toggle F2 for an
ordinary line and back; use a disposable `--save` path and check the ordinary
line appears there only. Inspect the PNGs and confirm `bujo list --json` shows
each connected line once. Repeat with the printer only when ready. For a printer
failure, retry output when prompted and check that the journal count is unchanged.
Verify the physical keyboard, IME and paper output; a PNG does not verify those.
