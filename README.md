# PsyCachy

PsyCachy provides experimental Ubuntu 26.10 installer and recovery tooling
for the Surface Pro 12 (ARM64). The target layout is a dedicated Linux disk
with Btrfs inside LUKS2, separate unencrypted EFI and `/boot` partitions,
and a passphrase for boot and recovery. FIDO2 `hmac-secret` unlock is planned
as an optional post-install step and is not qualified.

**Release status: on hold.** The Ubuntu 26.10 ARM64 target is the Snapdragon
Surface Pro 12 with the 7.3.8 Purwa PDC kernel. An owner trial has booted
with encrypted root, FIDO2 and Secure Boot. The exact installer still needs
qualification, and there is no public SP12 kernel package or ISO.

- [Read the Surface Pro 12 user guide](docs/USER-GUIDE.md)
- [Follow kernel updates and rebuild a signed UKI](docs/KERNEL-UPDATES.md)
- [Build an SP12 test image](docs/INSTALLER.md)
- [Qualify SP12 and prepare a public release](docs/TESTING.md)
- [Contribute and verify a change](CONTRIBUTING.md)
- [Legacy AMD64 build and evidence](docs/LEGACY-AMD64.md)

`master` is the source of truth for public tooling. `iso/` contains the
image builders, [`targets/sp121-arm64/`](targets/sp121-arm64/) the boot and
recovery helpers, and `tools/` and `tests/` the package audits and checks.
The ARM64 builders require matching kernel packages and locally supplied
artifact pins. The root `build.sh` is the legacy AMD64 kernel builder.

New project-authored tooling and documentation are licensed under
[GPL-2.0-only](COPYING). Existing third-party files keep their own terms;
this license does not cover vendor firmware or establish redistribution rights
for imported patches.
