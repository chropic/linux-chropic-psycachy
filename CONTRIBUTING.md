# Contributing

Start with the [README](README.md) and the
[SP12 qualification runbook](docs/TESTING.md). Keep public changes based on
`master`. Preserve unrelated work, prior build outputs, and local evidence.
Before carrying a third-party change, identify its exact source and license
and preserve required attribution. A working patch is not proof of
redistribution rights.

Run the focused tests for the changed path, then `bash tests/static-check.sh`
from the repository root. The
[Ubuntu dependency bootstrap](tools/ubuntu-26.10.sh) installs host packages;
use an appropriate build environment. Use a fresh output directory and a
supervised process for long builds. Installer and recovery tests belong on
disposable media until hardware testing is approved.

When changing a pin, record the input identity, what changed and why, and
what evidence must be rerun. Record the exact digest tested and distinguish
source checks, disposable tests, and physical results. Review the staged
diff for private or unlicensed material before pushing.
