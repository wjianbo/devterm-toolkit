import datetime
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from typewriter_bujolite import Journal, JournalError, submit


class IntegrationTests(unittest.TestCase):
    @patch("typewriter_bujolite.subprocess.run")
    def test_unicode_argv(self, run):
        run.return_value = Mock(returncode=0, stdout="")
        Journal("/tmp/my bujo").add("- 中文 日本語 & ;")
        self.assertEqual(run.call_args.args[0], [
            "/tmp/my bujo", "add", "--date",
            datetime.date.today().isoformat(), "--", "- 中文 日本語 & ;"
        ])
        self.assertNotIn("shell", run.call_args.kwargs)

    @patch("typewriter_bujolite.subprocess.run")
    def test_probe(self, run):
        run.side_effect = [Mock(returncode=0, stdout="/tmp/journal\n"),
                           Mock(returncode=0, stdout=json.dumps([". test"]))]
        self.assertEqual(Journal().check(), "/tmp/journal")

    @patch("typewriter_bujolite.subprocess.run")
    def test_missing_cli(self, run):
        run.side_effect = FileNotFoundError("bujo")
        with self.assertRaises(JournalError):
            Journal().check()

    @patch("typewriter_bujolite.subprocess.run")
    def test_lock_failure_no_print(self, run):
        run.return_value = Mock(returncode=1, stdout="")
        output = Mock()
        with self.assertRaises(JournalError):
            submit(Journal(), ". test", output)
        output.assert_not_called()

    def test_save_before_print(self):
        order = []
        journal = Mock()
        journal.add.side_effect = lambda line: order.append(("save", line))
        submit(journal, ". test", lambda: order.append(("print", None)))
        self.assertEqual(order, [("save", ". test"), ("print", None)])

    def test_print_failure_retry_only_output(self):
        journal = Mock()
        output = Mock(side_effect=[OSError("printer"), None])
        with self.assertRaises(OSError):
            submit(journal, ". test", output)
        output()
        journal.add.assert_called_once_with(". test")

    @patch("typewriter_bujolite.subprocess.run")
    def test_incompatible_list(self, run):
        run.side_effect = [Mock(returncode=0, stdout="/tmp/journal\n"),
                           Mock(returncode=0, stdout="{}")]
        with self.assertRaises(JournalError):
            Journal().check()


if __name__ == "__main__":
    unittest.main()
