import tempfile
import unittest
from pathlib import Path

from bench import check_entries, run


class EntryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_missing_or_empty_folder(self):
        self.assertEqual(check_entries.entries(self.folder / "missing"), [])
        self.assertEqual(check_entries.entries(self.folder), [])
        check_entries.smoke()

    def test_valid_entry_and_full_offline_smoke(self):
        path = self.folder / "trial.md"
        path.write_bytes(b"Answer carefully and identify consequential uncertainty.\n")
        self.assertEqual(check_entries.entries(self.folder), [path])
        check_entries.smoke(path)

    def test_invalid_text(self):
        path = self.folder / "trial.md"
        for data in [b"", b" \n", b"\xef\xbb\xbftext", b"a\r\nb", b"a\x00b", b"a\x7fb", b"\xff"]:
            with self.subTest(data=data):
                path.write_bytes(data)
                with self.assertRaises((ValueError, UnicodeError)):
                    check_entries.entries(self.folder)

    def test_reserved_or_invalid_names(self):
        for name in ["current", "none", "Bad", "two words"]:
            with self.subTest(name=name):
                path = self.folder / (name + ".md")
                path.write_text("Distinct fixture text", encoding="utf-8")
                with self.assertRaises(ValueError):
                    check_entries.entries(self.folder)
                path.unlink()

    def test_duplicate_content_against_library_and_entries(self):
        first = self.folder / "trial.md"
        first.write_text(" \n" + run.library()["current"] + "\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            check_entries.entries(self.folder)
        first.write_text("Distinct fixture", encoding="utf-8")
        (self.folder / "other.md").write_text(" Distinct fixture\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            check_entries.entries(self.folder)

    def test_symlink_rejected(self):
        target = self.folder / "target.txt"
        target.write_text("Distinct fixture", encoding="utf-8")
        link = self.folder / "trial.md"
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("Symlinks unavailable on this platform")
        with self.assertRaises(ValueError):
            check_entries.entries(self.folder)


if __name__ == "__main__":
    unittest.main()
