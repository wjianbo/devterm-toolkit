"""Local Markdown drafts and explicit Jant publishing for Typewriter."""
import datetime
import fcntl
import getpass
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from uuid import uuid4


class BlogError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    """Never forward the site-wide API token to a redirected host."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def config_path():
    return Path(os.getenv("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "devterm-typewriter" / "jant.json"


def atomic_json(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(value, out, ensure_ascii=False, indent=2)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def validate_url(url):
    url = url.strip().rstrip("/")
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username or
            parts.password or parts.query or parts.fragment):
        raise BlogError("Enter the HTTPS blog URL, without credentials, query or fragment.")
    return url


def setup():
    url = validate_url(input("Jant site URL: "))
    token = getpass.getpass("Jant API token: ").strip()
    if not token.startswith("jnt_") or any(c.isspace() for c in token):
        raise BlogError("Expected a Jant API token starting with jnt_.")
    atomic_json(config_path(), {"url": url, "token": token})
    print("Saved credentials to", config_path())


class Jant:
    def __init__(self, url, token):
        self.url = validate_url(url)
        self.token = token
        self.opener = build_opener(NoRedirect())
        # Identify the actual API client; Cloudflare may reject Python-urllib.
        self.opener.addheaders = [("User-Agent", "DevTerm-Toolkit-Typewriter/1.0")]

    @classmethod
    def configured(cls):
        try:
            config = json.loads(config_path().read_text(encoding="utf-8"))
            return cls(config["url"], config["token"])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise BlogError("Run typewriter.py --blog-setup first.") from exc

    def request(self, method, path, payload=None):
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(self.url + "/api/" + path, data=data, method=method,
                          headers={"Authorization": "Bearer " + self.token,
                                   "Content-Type": "application/json",
                                   "Accept": "application/json"})
        try:
            with self.opener.open(request, timeout=15) as response:
                result = json.load(response)
                if not isinstance(result, dict):
                    raise ValueError("Expected an object")
                return result
        except HTTPError as exc:
            detail = ""
            if exc.code == 403:
                try:
                    body = json.loads(exc.read(8192))
                    if isinstance(body, dict) and body.get("error_code") in (1010, "1010"):
                        detail = " Cloudflare 1010 (browser signature blocked)."
                except (OSError, ValueError):
                    pass
            error = BlogError(f"Jant returned HTTP {exc.code} ({method}).{detail} Local draft retained.")
            error.status = exc.code
            raise error from None
        except (OSError, URLError, ValueError) as exc:
            raise BlogError("Jant request failed or its result is uncertain. Local draft retained.") from None

    def collections(self):
        return self.request("GET", "collections?view=compose")["collections"]

    def find_slug(self, slug):
        # Authenticated list includes drafts. Never guess a post ID.
        for status in ("draft", "published"):
            query = {"status": status, "limit": 100}
            seen = set()
            while True:
                page = self.request("GET", "posts?" + urlencode(query))
                for post in page["posts"]:
                    if post.get("slug") == slug:
                        return post
                cursor = page.get("nextCursor")
                if not cursor:
                    break
                if cursor in seen:
                    raise BlogError("Invalid pagination from Jant.")
                seen.add(cursor)
                query["cursor"] = cursor
        return None


class Draft:
    def __init__(self, path=None):
        if path is None:
            name = datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
            path = Path.home() / "typewriter" / "blog" / (name + ".md")
        self.path = Path(path).expanduser().resolve()
        self.meta = self.path.with_name(self.path.name + ".json")
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = self.path.with_name(self.path.name + ".lock").open("a")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if self.meta.exists():
                self.state = json.loads(self.meta.read_text(encoding="utf-8"))
                if not self.path.is_file():
                    raise BlogError("Draft body is missing; refusing to overwrite.")
            elif self.path.exists():
                raise BlogError("Existing file has no Blog metadata. Choose a new --save path.")
            else:
                self.state = {"slug": "devterm-" + uuid4().hex, "title": "",
                              "collections": [], "collection_label": "None"}
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
                self.save()
        except BlockingIOError:
            self.lock.close()
            raise BlogError("This draft is already open.") from None
        except Exception:
            self.lock.close()
            raise

    def close(self):
        self.lock.close()

    def save(self):
        atomic_json(self.meta, self.state)

    def append(self, line):
        if self.state.get("published"):
            raise BlogError("This article was published. Start a new Blog draft.")
        if self.state.get("publishing"):
            raise BlogError("Publish result is uncertain. Use /publish to check before adding text.")
        with self.path.open("a", encoding="utf-8") as out:
            out.write(line + "\n")
            out.flush()
            os.fsync(out.fileno())

    def use_site(self, api):
        if self.state.get("site") not in (None, api.url):
            raise BlogError("This draft belongs to a different Jant site.")
        self.state["site"] = api.url
        self.save()

    def send(self, api, publish=False, retry=False):
        self.use_site(api)
        s = self.state
        if s.get("published"):
            return s["published"]
        body = self.path.read_text(encoding="utf-8")
        if not body.strip() and not s["title"].strip():
            raise BlogError("Cannot send an empty article.")
        fields = {"title": s["title"] or None, "bodyMarkdown": body,
                  "collectionIds": s["collections"]}
        if not s.get("id"):
            if s.get("pending"):
                found = api.find_slug(s["slug"])
                if found:
                    s["id"] = found["id"]
                    s["pending"] = False
                    self.save()
                elif not retry:
                    raise BlogError("Previous create is uncertain. Check Jant for " + s["slug"] +
                                    "; use /retry only after verifying it does not exist.")
                else:
                    s["pending"] = False
                    self.save()
            if not s.get("id"):
                # Persist the intent before the network write; never blindly retry POST.
                s["pending"] = True
                self.save()
                try:
                    # title is optional on create; null is only documented on update.
                    create = dict(fields, format="note", slug=s["slug"], status="draft",
                                  visibility="public")
                    if create["title"] is None:
                        del create["title"]
                    post = api.request("POST", "posts", create)
                    if post.get("slug") != s["slug"] or not re.fullmatch(r"pst_[a-zA-Z0-9]+", post.get("id", "")):
                        raise BlogError("Unexpected create response; check Jant before retrying.")
                    s["id"] = post["id"]
                    s["pending"] = False
                    self.save()
                except BlogError as exc:
                    if getattr(exc, "status", None) in (400, 401, 403, 404, 422):
                        s["pending"] = False
                        self.save()
                    raise
        if not re.fullmatch(r"pst_[a-zA-Z0-9]+", s["id"]):
            raise BlogError("Invalid saved post ID.")
        endpoint = "posts/" + s["id"]
        remote = api.request("GET", endpoint)
        if remote.get("status") == "published":
            # A timed-out publish, or an external publish, must not be undone.
            if not s.get("publishing"):
                raise BlogError("This post was published outside Typewriter. Refusing to edit it.")
            return self.mark_published(api, remote)
        if remote.get("status") != "draft":
            raise BlogError("Unexpected remote post status.")
        if s.get("publishing") and not publish:
            raise BlogError("Previous publish was not confirmed. Choose Publish publicly to retry it.")
        if "remote_updated" in s and remote.get("updatedAt") != s["remote_updated"] and not s.get("publishing"):
            raise BlogError("Remote draft changed outside Typewriter; review it before editing.")
        # Send content only to the stored post, then record the remote version.
        s["publishing"] = publish
        self.save()
        post = api.request("PUT", endpoint, dict(fields, status="published" if publish else "draft"))
        if post.get("id") != s["id"] or post.get("status") != ("published" if publish else "draft"):
            raise BlogError("Unexpected update response. Check Jant before continuing.")
        if publish:
            return self.mark_published(api, post)
        s["remote_updated"] = post.get("updatedAt")
        s["publishing"] = False
        self.save()
        return "Remote draft saved: " + s["id"]

    def mark_published(self, api, post):
        slug = post.get("slug")
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9-]+", slug):
            raise BlogError("Published post has an unexpected slug; check Jant.")
        s = self.state
        s["published"] = api.url + "/" + slug
        s["publishing"] = False
        self.save()
        return s["published"]

    def select_collection(self):
        api = Jant.configured()
        self.use_site(api)
        items = api.collections()
        print("0. None")
        for i, col in enumerate(items, 1):
            print(f"{i}. {col['title']}")
        choice = input("Collection number (blank cancels): ").strip()
        if not choice:
            return
        if not choice.isdigit() or not 0 <= int(choice) <= len(items):
            raise BlogError("Invalid collection number.")
        selected = items[int(choice)-1] if int(choice) else None
        self.state["collections"] = [selected["id"]] if selected else []
        self.state["collection_label"] = selected["title"] if selected else "None"
        self.save()

    def command(self, line):
        """Return True when the command is handled; never append or print it."""
        if line == "/help":
            print("/title TEXT | /collection | /publish | /retry | //literal | Ctrl+D: exit")
        elif line == "/title" or line.startswith("/title "):
            if self.state.get("publishing"):
                raise BlogError("Check the uncertain publish before changing the title.")
            title = line[6:].strip()
            if len(title) > 300:
                raise BlogError("Title is too long.")
            self.state["title"] = title
            self.save()
        elif line == "/collection":
            if self.state.get("publishing"):
                raise BlogError("Check the uncertain publish before changing collections.")
            self.select_collection()
        elif line in ("/publish", "/retry"):
            retry = line == "/retry"
            if retry and input("After checking Jant, type RETRY to allow a new draft: ") != "RETRY":
                return True
            if not retry:
                print("Title:", self.state["title"] or "(none)", "| Collection:", self.state["collection_label"])
                choice = input("[d] Save remote draft / [p] Publish publicly / Enter: cancel: ").strip().lower()
                if choice not in ("d", "p"):
                    return True
                publish = choice == "p"
                if publish and input("Type PUBLISH to confirm: ") != "PUBLISH":
                    return True
            else:
                publish = False
            print(self.send(Jant.configured(), publish=publish, retry=retry))
        else:
            return False
        return True
