import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["CREDITS_TRAY_HOME"] = tempfile.mkdtemp(prefix="credits-tray-test-")

from credits_tray import keystore, readers  # noqa: E402
from credits_tray.spec import KINDS, find_in_catalog, get_path, load_catalog, normalize, placeholders  # noqa: E402


class PathTests(unittest.TestCase):
    def test_paths(self):
        data = {"a": {"b": [{"c": 5}]}, "rows": [{"name": "x", "v": 1}, {"name": "Plan A", "v": 2}]}
        self.assertEqual(get_path(data, "a.b[0].c"), 5)
        self.assertEqual(get_path(data, "rows[name=Plan A].v"), 2)
        self.assertIsNone(get_path(data, "a.zz"))
        self.assertIsNone(get_path(data, ""))


class ExtractTests(unittest.TestCase):
    def test_used_total(self):
        spec = normalize({"name": "T", "kind": "local_file", "read": {"used": "u", "total": "t", "unit": "characters"}})
        r = readers.extract(spec, {"u": 30, "t": 100})
        self.assertEqual(r["remaining"], 70)
        row = readers.row_for(spec, {**r, "good_at": 1, "peak": 70})
        self.assertEqual(row["value"], "70")
        self.assertEqual(row["unit"], "characters left")
        self.assertAlmostEqual(row["ratio"], 0.7)

    def test_money_string(self):
        spec = normalize({"name": "T", "kind": "local_file", "read": {"remaining": "balance", "money": True, "currency": "currency"}})
        r = readers.extract(spec, {"balance": "3.20", "currency": "USD"})
        row = readers.row_for(spec, {**r, "good_at": 1, "peak": 10.0})
        self.assertEqual(row["value"], "$3.20")
        self.assertIn("since the last top-up", row["sub"])

    def test_percent(self):
        spec = normalize({"name": "T", "kind": "local_file", "read": {"used": "p", "total_fixed": 100, "unit": "%"}})
        r = readers.extract(spec, {"p": 23})
        row = readers.row_for(spec, {**r, "good_at": 1})
        self.assertEqual((row["value"], row["unit"]), ("77%", "left"))

    def test_missing_balance_raises(self):
        spec = normalize({"name": "T", "kind": "local_file", "read": {"remaining": "x"}})
        with self.assertRaises(RuntimeError):
            readers.extract(spec, {})


class CatalogTests(unittest.TestCase):
    def test_catalog_is_valid(self):
        cat = load_catalog()
        self.assertGreaterEqual(len(cat), 5)
        for sid, s in cat.items():
            self.assertIn(s["kind"], KINDS, sid)
            keys = {f["key"] for f in s["fields"]}
            self.assertTrue(placeholders(s) <= keys, f"{sid}: placeholder without a field")
            if s["kind"] in ("api", "browser"):
                self.assertTrue(s["request"]["url"].startswith("https://"), sid)
            self.assertTrue(s["read"]["remaining"] or s["read"]["used"] or s["kind"] == "link", sid)

    def test_find(self):
        self.assertEqual(find_in_catalog("eleven labs")["id"], "elevenlabs")
        self.assertEqual(find_in_catalog("Claude Code")["id"], "claude")
        self.assertIsNone(find_in_catalog("no such service"))


class KeystoreTests(unittest.TestCase):
    def test_roundtrip(self):
        keystore.set_secret("unit-test", "api_key", "abc-123")
        try:
            self.assertEqual(keystore.get_secret("unit-test", "api_key"), "abc-123")
        finally:
            keystore.delete_secret("unit-test", "api_key")
        self.assertEqual(keystore.get_secret("unit-test", "api_key"), "")


class NoPersonalDataTests(unittest.TestCase):
    """The repository must never hold keys, tokens, personal paths or e-mail addresses."""

    PATTERNS = [
        r"sk-[A-Za-z0-9]{20,}", r"AC[0-9a-f]{32}", r"gh[opsu]_[A-Za-z0-9]{20,}", r"xi-api-key\"\s*:\s*\"[a-z0-9]{20,}",
        r"[A-Za-z0-9._%+-]+@(gmail|outlook|hotmail|yahoo)\.com", r"C:\\\\Users\\\\[A-Za-z]+", r"C:/Users/[A-Za-z]+",
    ]
    # Words that must never appear (your name, company, folder and client names) go in local/forbidden.txt,
    # one per line. That folder is git-ignored, so the list itself is never published.
    LOCAL = ROOT / "local" / "forbidden.txt"

    def _forbidden(self):
        if not self.LOCAL.exists():
            return []
        return [w.strip() for w in self.LOCAL.read_text(encoding="utf-8").splitlines() if w.strip() and not w.startswith("#")]

    def test_tracked_files_are_clean(self):
        try:
            files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        except Exception:
            self.skipTest("not a git checkout")
        for name in files:
            p = ROOT / name
            if p.suffix in (".ttf", ".png", ".ico") or not p.exists():
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            low = text.lower()
            for word in self._forbidden():
                self.assertNotIn(word.lower(), low, f"{name} contains a word from local/forbidden.txt")
            for pat in self.PATTERNS:
                if name.endswith("test_core.py"):
                    continue
                self.assertIsNone(re.search(pat, text), f"{name} matches {pat}")


if __name__ == "__main__":
    unittest.main()
