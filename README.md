# PsyCachy

PsyCachy provides experimental Ubuntu 26.10 installer and recovery tooling
for the Surface Pro 12 (ARM64). The target layout is a dedicated Linux disk
with Btrfs inside LUKS2, separate unencrypted EFI and `/boot` partitions,
and a passphrase for boot and recovery. FIDO2 `hmac-secret` unlock is planned
as an optional post-install step and is not qualified.

**Release status: on hold.** Source checks pass; the encrypted installer,
recovery path, and hardware functions still need qualification together on
an exact candidate. On-device testing is paused. There is no public SP12
kernel package or installer ISO in this repository.

- [Build an SP12 test image](docs/INSTALLER.md)
- [Qualify SP12 and prepare a public release](docs/TESTING.md)
- [Contribute and verify a change](CONTRIBUTING.md)
- [Legacy AMD64 build and evidence](docs/LEGACY-AMD64.md)

`master` is the source of truth for public tooling. `iso/` contains the
image builders, [`targets/sp121-arm64/`](targets/sp121-arm64/) the boot and
recovery helpers, and `tools/` and `tests/` the package audits and checks.
The ARM64 builders require matching kernel packages and locally supplied
artifact pins. The root `build.sh` is the legacy AMD64 kernel builder.
