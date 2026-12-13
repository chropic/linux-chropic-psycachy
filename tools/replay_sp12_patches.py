#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Replay an ordered, hash-pinned SP12 patch series on a disposable source tree."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    root = args.manifest.resolve().parent
    candidate = json.loads(args.manifest.read_text())
    series = candidate.get("series")
    if candidate.get("schema") != 1 or not isinstance(series, list) or not series:
        raise SystemExit("Expected a nonempty schema-1 SP12 patch series")
    patches = []
    seen = set()
    for entry in series:
        path = (root / entry["path"]).resolve()
        if not path.is_relative_to(root) or path in seen:
            raise SystemExit(f"Unsafe or duplicate patch: {entry['path']}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise SystemExit(f"Patch hash mismatch: {entry['path']}")
        seen.add(path)
        patches.append((entry["id"], path))

    git = ["git", "-C", str(args.source.resolve())]
    prefix = subprocess.run(git + ["rev-parse", "--show-prefix"], capture_output=True, text=True)
    if prefix.returncode == 0 and prefix.stdout.strip():
        raise SystemExit("Use a standalone source tree, not a subdirectory of another Git checkout")
    apply = git + ["apply", "--no-index"]
    for name, patch in patches:
        forward = subprocess.run(apply + ["--check", patch], capture_output=True)
        if forward.returncode == 0:
            subprocess.run(apply + [patch], check=True)
            print(f"{name}: applied", flush=True)
        elif subprocess.run(apply + ["--reverse", "--check", patch], capture_output=True).returncode == 0:
            print(f"{name}: already present", flush=True)
        else:
            raise SystemExit(f"{name}: needs manual rebase\n{forward.stderr.decode(errors='replace')}")


if __name__ == "__main__":
    main()
