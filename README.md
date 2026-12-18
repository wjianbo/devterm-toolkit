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

## Blog mode (Jant)

Write and publish Markdown notes without opening a browser. This is a separate
mode; ordinary Typewriter and BuJo keep their existing behavior.

1. In your Jant site, open Settings → API Tokens and issue a dedicated token.
2. Run the setup once, entering your HTTPS blog URL and token at the prompts.
   The token is not echoed and is saved in a user-only configuration file
   (`~/.config/devterm-typewriter/jant.json`, or under `$XDG_CONFIG_HOME`).
   Do not share this file; Jant tokens have broad site access.

```sh
python3 scripts/typewriter.py --blog-setup
python3 scripts/typewriter.py --blog --ime pinyin --sound soft
# Optional thermal printing
python3 scripts/typewriter.py --blog --print --ime pinyin
# Resume the Markdown file shown on exit
python3 scripts/typewriter.py --blog --save ~/typewriter/blog/NAME.md
```

Every submitted line (Enter) is saved locally immediately, even without a
network or an enabled printer. The current unsubmitted input line is not saved.
Use a blank line between Markdown paragraphs. Drafts live in
`~/typewriter/blog/`; keep the neighboring `.md.json` metadata with each file
when moving or backing it up. One process may open a draft at a time.

| Command | Action |
| --- | --- |
| `/title TEXT` | Set an optional title; `/title` clears it |
| `/collection` | Choose one existing Jant Collection (or none) |
| `/publish` | Save a remote draft or explicitly publish publicly |
| `/help` | Show commands |
| Ctrl+D | Exit without publishing |

On GNU Readline, F3/F4 on an empty line insert `/collection`/`/publish`;
press Enter to run the command. When using the Chinese IME, finish composition
and switch to EN with Ctrl+Space for menu input/confirmation. Use `//publish`
to write the literal text `/publish`. F2 remains the Typewriter/BuJo toggle
outside Blog mode.

Publication requires typing `PUBLISH` in the confirmation prompt. The same
remote draft is reused after reopening. A successful publication closes the
writing session and prints the post URL. Editing an already published post
and downloading existing blog posts are not supported yet.

If creation times out, the next attempt looks up the original unique slug
among your Jant posts. If it cannot find the post it refuses an automatic
second creation. Only after checking the Jant dashboard and confirming that
the post was not created, use `/retry` and type `RETRY` to allow another
attempt (remote draft only). If publication is uncertain, use `/publish`
again to check the original post; do not create a new draft. Offline drafts
remain local. Avoid editing a draft simultaneously in the Jant web UI.

API reference: https://jant.me/docs/api

Local tests (no credentials or network needed):
```sh
python3 -m unittest discover -s tests -v
```
