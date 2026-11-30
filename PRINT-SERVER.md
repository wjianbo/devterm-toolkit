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

## Status

Experimental. Hardware testing and automatic startup configuration remain pending.
