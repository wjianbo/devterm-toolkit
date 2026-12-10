"""Local BujoLite command adapter; never write journal files directly."""
import datetime
import json
import subprocess


class JournalError(RuntimeError):
    pass


class Journal:
    def __init__(self, executable="bujo"):
        self.executable = executable

    def run(self, *args):
        try:
            result = subprocess.run(
                [self.executable, *args], capture_output=True,
                text=True, encoding="utf-8", errors="replace", check=False,
            )
        except OSError as exc:
            raise JournalError(f"Cannot start BujoLite: {exc}") from exc
        if result.returncode:
            raise JournalError(f"BujoLite failed (exit {result.returncode}); check journal/lock before retrying.")
        return result.stdout

    def check(self):
        root = self.run("path").strip()
        if not root:
            raise JournalError("BujoLite did not report a journal directory.")
        try:
            entries = json.loads(self.run("list", "--json"))
            if not isinstance(entries, list) or not all(isinstance(x, str) for x in entries):
                raise ValueError("Expected array of strings")
        except ValueError as exc:
            raise JournalError("Incompatible BujoLite list interface.") from exc
        return root

    def add(self, line):
        self.run("add", "--date", datetime.date.today().isoformat(), "--", line)


def submit(journal, line, output):
    """Persist first. Output failure must never cause another append."""
    journal.add(line)
    output()
