#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Focused offline checks for the read-only kernel update watcher."""

import importlib.util
from pathlib import Path
import unittest


MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "kernel_update_watch.py"
SPEC = importlib.util.spec_from_file_location("kernel_update_watch", MODULE_PATH)
watch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(watch)


class KernelUpdateWatchTests(unittest.TestCase):
    def test_kernel_release_order_includes_rcs(self):
        self.assertGreater(
            watch.kernel_version_key("7.4-rc6"),
            watch.kernel_version_key("7.3.8"),
        )
        self.assertLess(
            watch.kernel_version_key("7.4-rc6"),
            watch.kernel_version_key("7.4"),
        )
        self.assertEqual(
            watch.version_status("7.3.8"),
            "same upstream base",
        )
        self.assertEqual(
            watch.version_status("7.4-rc6"),
            "newer than base — review signal only",
        )

    def test_cachyos_release_base_is_read_from_release_notes(self):
        release = {"body": "CachyOS update\n\nBased on Linux 7.4-rc6\n"}
        self.assertEqual(watch.cachyos_base_version(release), "7.4-rc6")
        self.assertIsNone(watch.cachyos_base_version({"body": "No base listed"}))

    def test_surface_branch_tracks_kernel_series(self):
        self.assertEqual(
            watch.surface_branch("7.3.8", "stable"),
            "v7.3-surface",
        )
        self.assertEqual(
            watch.surface_branch("7.3.8", "stable-devel"),
            "v7.3-surface-devel",
        )
        self.assertEqual(
            watch.surface_branch("7.4-rc6", "mainline"),
            "v7.4-surface-devel",
        )

    def test_markdown_cell_neutralizes_remote_text(self):
        self.assertEqual(
            watch.markdown_cell("title | `x` [link](url) <script>\nnext"),
            "title \\| \\`x\\` \\[link\\]\\(url\\) &lt;script&gt; next",
        )

    def test_report_marks_new_sources_for_review_without_promoting(self):
        snapshot = {
            "generated": "2026-12-13T08:17:00+00:00",
            "stable": {
                "version": "7.3.8",
                "date": "2026-12-06",
                "url": "https://kernel.org/stable",
            },
            "mainline": {
                "version": "7.4-rc6",
                "date": "2026-12-06",
                "url": "https://kernel.org/mainline",
            },
            "cachyos": {
                "tag": "cachyos-7.4-rc6-2",
                "base": "7.4-rc6",
                "published": "2026-12-07T13:25:18Z",
                "url": "https://github.com/CachyOS/linux/releases/tag/cachyos-7.4-rc6-2",
                "archive": "cachyos-7.4-rc6-2.tar.gz",
                "archive_digest": "sha256:abc",
                "signature": "cachyos-7.4-rc6-2.tar.gz.asc",
            },
            "surface": [
                {"lane": "stable", "branch": "v7.3-surface", "commit": None},
                {"lane": "stable-devel", "branch": "v7.3-surface-devel", "commit": None},
                {"lane": "mainline-devel", "branch": "v7.4-surface-devel", "commit": None},
            ],
            "surface_patch_head": {
                "sha": "a" * 40,
                "date": "2026-12-03T09:18:13Z",
                "title": "patch update",
                "url": "https://github.com/linux-surface/linux-surface/commit/" + "a" * 40,
            },
        }
        report = watch.render_report(snapshot)
        self.assertIn("newer than base — review signal only", report)
        self.assertIn("review signal, not a promotion", report)
        self.assertIn("promotes nothing", report)


if __name__ == "__main__":
    unittest.main()
