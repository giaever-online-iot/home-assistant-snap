"""Tests for the auto-update patch preflight."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_patches


class PatchCheckTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        self.source = root / "source"
        self.package = self.source / "homeassistant"
        self.package.mkdir(parents=True)
        (self.package / "__init__.py").write_text("")
        self.patches = root / "patches"
        self.patches.mkdir()

    def write_patch(self, name, old, new):
        (self.patches / name).write_text(
            "--- a/homeassistant/example.py\n"
            "+++ b/homeassistant/example.py\n"
            "@@ -1 +1 @@\n"
            f"-{old}\n+{new}\n"
        )

    def test_patches_are_applied_in_order_without_modifying_source(self):
        source = self.package / "example.py"
        source.write_text("first\n")
        self.write_patch("0001.patch", "first", "second")
        self.write_patch("0002.patch", "second", "third")
        output = self.source.parent / "result"
        self.assertEqual(check_patches.check(self.source, self.patches, output), 0)
        self.assertEqual((output / "homeassistant" / "example.py").read_text(), "third\n")
        self.assertEqual(source.read_text(), "first\n")

    def test_conflict_returns_one_and_does_not_modify_source(self):
        source = self.package / "example.py"
        source.write_text("different\n")
        self.write_patch("0001.patch", "first", "second")
        self.assertEqual(check_patches.check(self.source, self.patches), 1)
        self.assertEqual(source.read_text(), "different\n")

    def test_repaired_patch_applies_to_the_original_source(self):
        source = self.package / "example.py"
        source.write_text("upstream\n")
        self.write_patch("0001.patch", "old", "new")
        self.assertEqual(check_patches.check(self.source, self.patches), 1)
        self.write_patch("0001.patch", "upstream", "new")
        output = self.source.parent / "result"
        self.assertEqual(check_patches.check(self.source, self.patches, output), 0)
        self.assertEqual((output / "homeassistant" / "example.py").read_text(), "new\n")
        self.assertEqual(source.read_text(), "upstream\n")

    def test_invalid_inputs_are_errors(self):
        with self.assertRaisesRegex(ValueError, "No patches"):
            check_patches.check(self.source, self.patches)
        with self.assertRaisesRegex(ValueError, "not a Home Assistant"):
            check_patches.check(self.source / "missing", self.patches)

    def test_malformed_patch_is_not_a_conflict(self):
        (self.patches / "0001.patch").write_text("not a patch\n")
        with self.assertRaisesRegex(RuntimeError, "exit code 2"):
            check_patches.check(self.source, self.patches)

    def test_missing_patch_tool_is_an_error(self):
        self.write_patch("0001.patch", "old", "new")
        with patch("check_patches.subprocess.run", side_effect=FileNotFoundError("patch")):
            with self.assertRaises(FileNotFoundError):
                check_patches.check(self.source, self.patches)


if __name__ == "__main__":
    unittest.main()
