import unittest
from pathlib import Path

from agents.codefix_scope import validate_changed_files, validate_edit_scope


ROOT = str(Path(__file__).resolve().parents[1])


class CodefixScopeTests(unittest.TestCase):
    def test_single_and_multiple_existing_files(self):
        self.assertEqual(validate_edit_scope(ROOT, ["agents/code_fix.py"]), ["agents/code_fix.py"])
        self.assertEqual(validate_edit_scope(ROOT, ["agents/code_fix.py", "tools\\file_tool.py"]),
                         ["agents/code_fix.py", "tools/file_tool.py"])

    def test_invalid_or_unbounded_scope_is_rejected(self):
        for paths in ([], ["../outside.py"], ["C:\\outside.py"], [".git/config"],
                      ["agents/code_fix.py"] * 6, ["agents"]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                validate_edit_scope(ROOT, paths)

    def test_missing_file_fails_closed(self):
        with self.assertRaises(OSError):
            validate_edit_scope(ROOT, ["no-such-file.py"])

    def test_actual_and_reported_diff_must_match_approved_scope(self):
        allowed = ["a.py", "b.py"]
        self.assertTrue(validate_changed_files("a.py", allowed, ["a.py"], ["a.py"])[0])
        self.assertTrue(validate_changed_files("a.py", allowed, allowed, allowed)[0])
        self.assertFalse(validate_changed_files("a.py", allowed, ["a.py", "other.py"], ["a.py", "other.py"])[0])
        self.assertFalse(validate_changed_files("a.py", allowed, ["b.py"], ["b.py"])[0])
        self.assertFalse(validate_changed_files("a.py", allowed, allowed, ["a.py"])[0])


if __name__ == "__main__":
    unittest.main()
