# DevTerm Print Server

A mobile-friendly web interface for the built-in thermal printer. Run the toolkit setup first, including fonts and CUPS.

## Start

```sh
sudo apt install python3-flask python3-waitress python3-pil
export PRINT_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
echo "$PRINT_TOKEN"
PRINT_HOST=0.0.0.0 python3 print-server.py
```

Find the DevTerm IP with `hostname -I`. Open http://DEVTERM-IP:8080 on a phone connected to the same trusted Wi-Fi. Enter any username and the generated password. Preview before printing.

By default the server binds to localhost. LAN HTTP does not encrypt credentials or print content. Never expose this port to the internet; use an SSH tunnel or HTTPS reverse proxy on untrusted networks. Stop with Ctrl+C. No print history is stored by the application; CUPS may retain job metadata.

## API

```sh
curl -u "print:$PRINT_TOKEN" -H 'X-Print-Request: 1' \
  -F mode=text -F 'text=Hello DevTerm' http://127.0.0.1:8080/api/print
```

Use /api/preview for a PNG. Modes: text, todo (one task per line), label, calendar (month=YYYY-MM), habit (month and text), image (multipart image file). Text rendering uses the existing Special Elite script; CJK glyphs may be missing. The CUPS response confirms submission, not physical printing.

## Status

Experimental. Hardware testing and automatic startup configuration remain pending.
