# PsyCachy · Surface Pro 12

[![Ubuntu 26.10 source checks](https://github.com/chropic/linux-chropic-psycachy/actions/workflows/ubuntu-2610.yml/badge.svg)](https://github.com/chropic/linux-chropic-psycachy/actions/workflows/ubuntu-2610.yml)
[![Kernel update watch](https://github.com/chropic/linux-chropic-psycachy/actions/workflows/kernel-update-watch.yml/badge.svg)](https://github.com/chropic/linux-chropic-psycachy/actions/workflows/kernel-update-watch.yml)

**Experimental Ubuntu 26.10 ARM64 kernel, installer, and recovery tooling for
Microsoft Surface Pro 12 (Snapdragon X Plus).**

PsyCachy aims to make an owner-buildable Linux setup for the SP12: a reviewed
ARM64 kernel with its matching device tree, an encrypted Ubuntu installation,
and a recoverable signed boot path. This repository contains the tooling and
checks—not vendor firmware, owner signing keys, or a ready-to-install image.

## Status

**Installer fixes are integrated; exact-image qualification is next.** A
physical install completed and booted after repairing three installer issues:
the UEFI boot-partition marker, initramfs inspection for dracut, and the SP12
`cma=128M` boot argument. Those fixes are now in source. The exact ISO rebuilt
from this revision still needs its own qualification; there is no approved
public kernel package or installer ISO.

The reference trial is the 7.3.8 Purwa PDC kernel. Kernel-source signer trust,
patch redistribution rights, and complete device qualification remain open,
so this is not a release or a recommendation to install on a disk with data
you need.

## What lives here

| Area | Purpose |
| --- | --- |
| `iso/` | Ubuntu 26.10 ARM64 installer builders and target setup |
| `targets/sp121-arm64/` | SP12 boot synchronization, fallback, and recovery helpers |
| `tools/` | Kernel/package identity checks, update discovery, patch replay, and local UKI signing |
| `tests/` | Source, installer, package, and workflow checks |
| `.github/workflows/` | Read-only CI and kernel-update reporting |

The installer targets a dedicated disk: a passphrase-protected LUKS2 Btrfs
root, plus separate EFI and `/boot` partitions. Boot-chain signing is
device-owner work; private signing keys stay on the device. The update-watch
workflow reports upstream changes and can replay only a reviewed,
hash-pinned patch manifest. It does not build or publish packages, write to
the repository, or promote a kernel.

## Start here

- [User guide](docs/USER-GUIDE.md) — safe checks, owner-provided inputs, and local builds
- [Installer details](docs/INSTALLER.md) — inputs, disk layout, and test-image creation
- [Kernel updates and UKI signing](docs/KERNEL-UPDATES.md) — CI behavior and owner-signed updates
- [Qualification checklist](docs/TESTING.md) — what must pass before an image can be released
- [Contributing](CONTRIBUTING.md)

Run the source checks with:

```sh
bash tests/static-check.sh
```

Build instructions require a matching, reviewed ARM64 kernel package pair and
artifact pin. The public checkout does not currently contain the private
Purwa trial inputs needed to reproduce that kernel.

## License

Project-authored tooling and documentation are licensed under
[GPL-2.0-only](COPYING). Third-party files retain their own terms. This
license does not cover vendor firmware or establish redistribution rights for
imported patches.
