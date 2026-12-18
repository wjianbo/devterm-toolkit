import json
import io
from urllib.error import HTTPError
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from typewriter_blog import BlogError, Draft, Jant, validate_url


class FakeJant:
    url = "https://example.test"

    def __init__(self):
        self.calls = []
        self.post = None
        self.fail_create = False
        self.fail_publish = False

    def request(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        if method == "POST":
            self.post = dict(payload, id="pst_test", updatedAt=1)
            if self.fail_create:
                raise BlogError("timeout")
        elif method == "PUT":
            self.post.update(payload)
            self.post["updatedAt"] += 1
            if self.fail_publish:
                raise BlogError("timeout")
        return dict(self.post)

    def find_slug(self, slug):
        return self.post if self.post and self.post["slug"] == slug else None

    def collections(self):
        return [{"id": "col_test", "title": "Life"}]


class BlogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "draft.md"
        self.draft = Draft(self.path)
        self.api = FakeJant()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(lambda: self.draft.close())

    def reopen(self):
        self.draft.close()
        self.draft = Draft(self.path)

    def test_draft_resume_and_unicode(self):
        self.draft.command("/title 中文标题")
        self.draft.append("こんにちは")
        self.draft.append("")
        self.draft.append("中文")
        self.reopen()
        self.assertEqual(self.path.read_text(), "こんにちは\n\n中文\n")
        self.assertEqual(self.draft.state["title"], "中文标题")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.draft.meta.stat().st_mode & 0o777, 0o600)

    def test_draft_then_publish_same_post(self):
        self.draft.append("Hello")
        self.draft.send(self.api)
        self.reopen()
        self.draft.append("World")
        url = self.draft.send(self.api, publish=True)
        self.assertEqual(url, self.api.url + "/" + self.draft.state["slug"])
        self.assertEqual(sum(method == "POST" for method, _, _ in self.api.calls), 1)
        self.assertEqual(self.api.post["bodyMarkdown"], "Hello\nWorld\n")
        self.assertEqual(self.api.post["status"], "published")
        self.assertEqual(self.draft.send(self.api), url)

    def test_timeout_create_recovered_after_restart(self):
        self.draft.append("Hello")
        self.api.fail_create = True
        with self.assertRaises(BlogError):
            self.draft.send(self.api)
        self.reopen()
        self.draft.send(self.api)
        self.assertEqual(sum(method == "POST" for method, _, _ in self.api.calls), 1)

    def test_uncertain_create_does_not_blindly_retry(self):
        self.draft.append("Hello")
        self.draft.state["pending"] = True
        self.draft.save()
        with self.assertRaises(BlogError):
            self.draft.send(self.api)
        self.assertFalse(self.api.calls)

    def test_timeout_publish_no_second_write(self):
        self.draft.append("Hello")
        self.api.fail_publish = True
        with self.assertRaises(BlogError):
            self.draft.send(self.api, publish=True)
        self.reopen()
        with self.assertRaises(BlogError):
            self.draft.append("not published")
        before = len(self.api.calls)
        url = self.draft.send(self.api, publish=True)
        self.assertTrue(url.startswith(self.api.url))
        self.assertEqual(self.api.calls[before:][0][0], "GET")
        self.assertEqual(len(self.api.calls), before + 1)

    def test_external_change_refused(self):
        self.draft.append("Hello")
        self.draft.send(self.api)
        self.api.post["updatedAt"] += 1
        with self.assertRaises(BlogError):
            self.draft.send(self.api, publish=True)

    def test_explicit_confirmation(self):
        self.draft.append("Hello")
        with patch("builtins.input", side_effect=["p", "no"]), patch("typewriter_blog.Jant.configured") as config:
            self.draft.command("/publish")
            config.assert_not_called()

    def test_collection(self):
        with patch("typewriter_blog.Jant.configured", return_value=self.api), patch("builtins.input", return_value="1"):
            self.draft.command("/collection")
        self.assertEqual(self.draft.state["collections"], ["col_test"])

    def test_lock_and_site_guard(self):
        with self.assertRaises(BlogError):
            Draft(self.path)
        self.draft.use_site(self.api)
        with self.assertRaises(BlogError):
            self.draft.use_site(Jant("https://different.test", "jnt_test"))

    def test_empty_draft_not_sent(self):
        with self.assertRaises(BlogError):
            self.draft.send(self.api)
        self.assertFalse(self.api.calls)

    def test_descriptive_user_agent(self):
        api = Jant("https://example.test", "jnt_test")
        self.assertIn(("User-Agent", "DevTerm-Toolkit-Typewriter/1.0"), api.opener.addheaders)

    def test_cloudflare_diagnostic_excludes_secret(self):
        api = Jant("https://example.test", "jnt_test")
        error = HTTPError(api.url, 403, "Forbidden", {}, io.BytesIO(
            b'{"error_code":1010,"detail":"jnt_test"}'))
        with patch.object(api.opener, "open", side_effect=error):
            with self.assertRaises(BlogError) as result:
                api.collections()
        self.assertIn("Cloudflare 1010", str(result.exception))
        self.assertNotIn("jnt_test", str(result.exception))
        self.assertEqual(result.exception.status, 403)

    def test_secure_url(self):
        for url in ("http://example.test", "https://user:password@example.test", "https://example.test/?x=y"):
            with self.assertRaises(BlogError):
                validate_url(url)

    def test_cli_offline(self):
        path = Path(self.temp.name) / "cli.md"
        result = subprocess.run([sys.executable, str(ROOT / "scripts/typewriter.py"),
                                 "--blog", "--classic", "--save", str(path)],
                                input="/title Test\nHello\n\n中文\n//publish\n",
                                text=True, capture_output=True, check=True)
        self.assertEqual(path.read_text(), "Hello\n\n中文\n/publish\n")
        self.assertEqual(json.loads(Path(str(path) + ".json").read_text())["title"], "Test")
        self.assertIn("4 lines saved", result.stdout)


if __name__ == "__main__":
    unittest.main()
