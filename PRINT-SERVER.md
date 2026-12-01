# DevTerm Print Server

A mobile-friendly web interface for the built-in thermal printer. Run the toolkit setup first, including fonts and CUPS.

## Start

```sh
sudo apt install python3-flask python3-waitress python3-pil fonts-noto-cjk fontconfig
python3 print-server.py --lan
```

Find the DevTerm IP with `hostname -I`. Open http://DEVTERM-IP:8080 on a phone connected to the same trusted Wi-Fi. No password is required by default. Preview before printing. Anyone on the same network can submit jobs.

Without --lan the server binds to localhost. To enable authentication:

```sh
export PRINT_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
echo "$PRINT_TOKEN"
python3 print-server.py --lan --auth
```

Enter any username and the generated password. Setting PRINT_TOKEN also enables authentication automatically; unset it with `unset PRINT_TOKEN` to return to password-free mode.

 LAN HTTP does not encrypt credentials or print content. Never expose this port to the internet; use an SSH tunnel or HTTPS reverse proxy on untrusted networks. Stop with Ctrl+C. No print history is stored by the application; CUPS may retain job metadata.

## API

```sh
curl -H 'X-Print-Request: 1' \
  -F mode=text -F 'text=Hello DevTerm' http://127.0.0.1:8080/api/print
```

For authenticated mode add `-u "print:$PRINT_TOKEN"` to curl. Use /api/preview for a PNG. Modes: text, todo (one task per line), label, calendar (month=YYYY-MM), habit (month and text), image (multipart image file). Text rendering uses Special Elite for Latin-only input and Noto Serif CJK SC/JP for Chinese/Japanese. Set language=auto (default), zh, or ja in the form or API. Auto selects Japanese when kana is present, Chinese for Han-only text. Mixed-language text uses one CJK font for the whole text; emoji and rare glyphs are not guaranteed. The CUPS response confirms submission, not physical printing.


## iOS share sheet (Internet Clipper)

No additional server code is needed. On an iPhone connected to the same trusted Wi-Fi:

1. Create a shortcut named **Print to DevTerm** and enable Show in Share Sheet. Accept Text and URLs.
2. Add Get Text from Input, using Shortcut Input.
3. Add Get Contents of URL, using `http://DEVTERM-IP:8080/api/print` (replace the host and port).
4. Set Method to POST, add header `X-Print-Request: 1`, and select **Form** (not JSON) as Request Body. Add text fields `mode=text`, `font=auto`, and `text` set to the output of Get Text from Input.
5. Add Show Result to inspect the server response. For authenticated servers, also set the Authorization header to Basic followed by the Base64 encoding of `print:YOUR_TOKEN`. Do not publish or share a shortcut containing your token.

Test with selected text from Safari or Notes. Some social apps share only a URL; this version prints that URL as text and does not fetch the post. Text is limited to 2,000 characters and the existing rendered-height limit. Use /api/preview instead of /api/print and Quick Look instead of Show Result if you want a preview-only shortcut. A successful print response means CUPS accepted the job, not that paper output was verified. Keep the server on trusted Wi-Fi; do not forward its port to the internet.

## Status

Experimental. Hardware testing and automatic startup configuration remain pending.

## Font choices

Select Auto, Special Elite, Noto Serif CJK, Noto Sans CJK, Fusion Pixel 12px or Fusion Pixel 10px in the web interface. API field: font=auto|retro|serif|sans|pixel12|pixel10. CLI scripts accept the same values via PRINT_FONT. Retro falls back to Noto Serif for CJK input.

Install Fusion Pixel directly from the official GitHub release using:

```sh
python3 scripts/install-pixel-fonts.py
```

The installer downloads the monospaced TTF variants for Chinese and Japanese at 10px and 12px. To select a specific release, pass its tag as an argument. No sudo is required. If upstream asset names change, the installer stops with an error. Alternatively, download the appropriate TTF variants manually from https://github.com/TakWolf/fusion-pixel-font/releases and rename them to these local paths:

- ~/.local/share/fonts/fusion-pixel-12px-zh_hans.ttf
- ~/.local/share/fonts/fusion-pixel-12px-ja.ttf
- ~/.local/share/fonts/fusion-pixel-10px-zh_hans.ttf
- ~/.local/share/fonts/fusion-pixel-10px-ja.ttf

Use the corresponding native pixel size and language variant. The renderer uses integer multiples of the native size. Missing files cause a rendering error. Fonts are not bundled. Preview before printing; pixel calendar layout has not yet been verified on hardware.
