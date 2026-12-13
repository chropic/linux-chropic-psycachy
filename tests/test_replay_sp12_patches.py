#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOL = Path(__file__).resolve().parents[1] / "tools/replay_sp12_patches.py"
PATCH = b"""diff --git a/sample b/sample
--- a/sample
+++ b/sample
@@ -1 +1 @@
-old
+new
"""


class ReplayTest(unittest.TestCase):
    def test_replay_checks_hash_and_distinguishes_applied_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "source"
            source.mkdir()
            subprocess.run(["git", "init", "-q", str(source)], check=True, capture_output=True)
            target = source / "sample"
            target.write_text("old\n")
            patch = directory / "test.patch"
            patch.write_bytes(PATCH)
            manifest = directory / "manifest.json"
            manifest.write_text(json.dumps({
                "schema": 1,
                "series": [{"path": patch.name, "id": "test", "sha256": hashlib.sha256(PATCH).hexdigest()}],
            }))
            command = [sys.executable, str(TOOL), str(manifest), str(source)]
            applied = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertIn("test: applied", applied.stdout)
            self.assertEqual(target.read_text(), "new\n")
            already = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertIn("already present", already.stdout)
            target.write_text("different\n")
            conflict = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(conflict.returncode, 0)
            self.assertIn("needs manual rebase", conflict.stderr)
            patch.write_bytes(PATCH + b"\n")
            mismatch = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(mismatch.returncode, 0)
            self.assertIn("Patch hash mismatch", mismatch.stderr)


if __name__ == "__main__":
    unittest.main()
