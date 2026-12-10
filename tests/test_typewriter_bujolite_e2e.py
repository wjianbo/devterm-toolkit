"""Opt-in real-CLI tests. Use a trusted bujo binary listed in BUJOLITE_TEST_CLI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "typewriter.py"
BINARY = os.environ.get("BUJOLITE_TEST_CLI")


@unittest.skipUnless(BINARY, "set BUJOLITE_TEST_CLI to an absolute bujo path")
class TypewriterEndToEnd(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.journal = self.base / "journal"
        self.journal.mkdir()
        self.env = dict(os.environ, BUJOLITE_DIR=str(self.journal))
        self.cli = str(Path(BINARY).resolve())
        self.log = self.base / "independent" / "line.txt"
        self.args = [sys.executable, "-u", str(SCRIPT), "--bujolite",
                     "--bujo-command", self.cli, "--font", "serif", "--classic",
                     "--save", str(self.log)]

    def entries(self):
        return json.loads(subprocess.check_output(
            [self.cli, "list", "--json"], env=self.env, timeout=10))

    def test_preview_uses_canonical_journal_not_fallback(self):
        preview = self.base / "preview"
        entries = [". Task", "o 中文 日本語", "* Important", "- ampersand & semicolon ;"]
        result = subprocess.run(self.args + ["--preview", str(preview)], env=self.env,
                                input="\n".join(entries + ["", ". ", ""]),
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Saving via BujoLite", result.stdout)
        self.assertEqual(self.entries(), entries)
        self.assertFalse(self.log.parent.exists())
        images = list(preview.glob("*.png"))
        self.assertEqual(len(images), 4)
        self.assertTrue(all(p.read_bytes().startswith(b"\x89PNG\r\n\x1a\n") for p in images))

    @unittest.skipUnless(sys.platform.startswith("linux"), "uses a Linux PTY and FIFO")
    def test_interactive_output_retry_does_not_insert_bullet_prefix_or_save_twice(self):
        import select
        try:
            import pexpect
        except ImportError:
            self.skipTest("pexpect is unavailable for the PTY regression")

        printer = self.base / "printer"
        os.mkfifo(printer)
        child = pexpect.spawn(self.args[0], self.args[1:] + ["--device", str(printer)],
                              env=dict(self.env, TERM="xterm"),
                              encoding="utf-8", timeout=10)
        with child:
            child.expect_exact("> ")
            child.sendline(". retry output only")
            child.expect_exact("Saved to BujoLite; output failed")
            child.expect_exact("Retry output only? [y/N] ")
            reader = os.open(printer, os.O_RDONLY | os.O_NONBLOCK)
            try:
                child.sendline("y")
                child.expect_exact("> ")
                self.assertTrue(select.select([reader], [], [], 10)[0], "retry did not print")
                self.assertTrue(os.read(reader, 65536).startswith(b"\x1dv0"))
                child.sendcontrol("u")  # Clear the next line's automatic task prefix.
                child.sendeof()
                child.expect_exact("1 lines submitted")
                child.expect(pexpect.EOF)
            finally:
                os.close(reader)
        self.assertEqual(self.entries(), [". retry output only"])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires a Unix FIFO")
    def test_piped_output_failure_stops_after_committed_line(self):
        printer = self.base / "printer"
        os.mkfifo(printer)  # With no reader, opening it for output fails.
        result = subprocess.run(self.args + ["--device", str(printer)], env=self.env,
                                input=". saved once\n. must not consume\n",
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Saved to BujoLite; output failed", result.stderr)
        self.assertNotIn("Retry output only?", result.stdout)
        self.assertEqual(self.entries(), [". saved once"])

    @unittest.skipUnless(sys.platform.startswith("linux"), "uses the Linux journal lock")
    def test_piped_input_stops_on_save_failure_after_startup(self):
        import fcntl
        import select

        preview = self.base / "preview"
        with subprocess.Popen(self.args + ["--preview", str(preview)], env=self.env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as process:
            try:
                self.assertTrue(select.select([process.stdout], [], [], 10)[0], "startup timed out")
                self.assertIn("Saving via BujoLite", process.stdout.readline())
                with (self.journal / ".bujolite.lock").open("rb") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    _, stderr = process.communicate(". locked\n. must not consume\n", timeout=10)
                    self.assertEqual(process.returncode, 1, stderr)
                    self.assertIn("BujoLite submission stopped", stderr)
            finally:
                if process.poll() is None:
                    process.kill()
        self.assertEqual(self.entries(), [])
        self.assertEqual(list(preview.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
