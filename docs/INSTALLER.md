# Build a Surface Pro 12 test image

Use an Ubuntu 26.10 build environment with the tools required by the builder.
Keep all inputs and output in local directories. You need the official
Ubuntu 26.10 ARM64 Desktop ISO, Canonical's `SHA256SUMS` and `SHA256SUMS.gpg`
beside it, the matching kernel image and headers, and a reviewed local
ARM64 artifact pin. The builder verifies the base against
[`arm64-iso-base.json`](../config/arm64-iso-base.json) and checks the
kernel package identities and digests against that pin. GitHub provides the
tooling; the SP12 kernel, peripheral packages and private support inputs
must come from a source authorized to supply them.

```bash
PSYCACHY_ARM64_KERNEL_PIN=/path/to/kernel-pin.json \
  bash iso/build-arm64.sh /path/to/ubuntu-26.10-desktop-arm64.iso \
  /path/to/kernel-packages output/sp12-installer
```

For a pin with peripheral packages, prepare the repository first and pass it
as the fourth argument to `iso/build-arm64.sh`:

```bash
bash iso/arm64-download-packages.sh /path/to/kernel-packages \
  output/sp12-offline /path/to/kernel-pin.json /path/to/peripheral-packages
bash iso/arm64-check-offline-packages.sh output/sp12-offline /path/to/kernel-pin.json
```

The standalone builder preserves the Ubuntu live kernel and initramfs;
installing from it is not a test of the SP12 kernel in the live session.
Use [`iso/build-sp12-live`](../iso/build-sp12-live) for the Surface live
kernel. Its `--help` lists the required package report, build metadata,
public module-signing certificate, and `--kernel-pin`. To include the
guarded Install path, pass `--installer-iso` and
`--installer-iso-sha256` for the exact installer output. If the candidate
requires private machine support, supply the approved local support inputs
with `--private-machine-support` and `--support-pin`. Use a fresh output
location and let builds finish under supervision with their logs intact.

## What the installer does

The selector requires UEFI, a unique disk serial, an explicit first-install
or backup-verified replacement choice, and typed `ERASE`. The chosen disk
is repartitioned. Review the identified target and final partition plan
before accepting it. The layout is 1 GiB EFI, 2 GiB `/boot`, and LUKS2 for
the remaining space, with a Btrfs root inside it. The installer confirms the
passphrase twice. The passphrase is needed for the first boot and remains
the recovery credential; no token is enrolled at install time.

Use the [qualification runbook](TESTING.md) before installing on real
hardware. Inventory an existing installation read-only and verify an
independent, restorable backup before choosing between migration and a
clean install.
