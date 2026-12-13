<!-- SPDX-License-Identifier: GPL-2.0-only -->
# User guide

PsyCachy contains tools and pinned inputs for building and checking Ubuntu
26.10 ARM64 candidates for the Surface Pro 12. It does not currently publish a
qualified install image. Treat every image or package built from this checkout
as a test artifact, not a supported release.

## Current Purwa PDC trial

As of 2026-12-13, the owner has booted the 7.3.8 Purwa PDC trial on an encrypted
SP12 installation and confirmed touch and pen input. One 15-second sample
recorded zero touchscreen interrupts on the trial, compared with about 465 per
second on the control system. This is a single-device observation, not a
qualification result.

At a fresh login, both cameras were detected after loading the per-user
WirePlumber startup drop-in; this confirms discovery, not camera image quality
or complete camera qualification. The owner reports that audio works. A signed
UKI was manually booted with Secure Boot enforcement enabled using the owner's
RS-Key, and the owner confirmed booting a separate signed control-recovery UKI
with the disk passphrase. These checks do not establish a general recovery or
release guarantee.

The Iris codec file was extracted from an owner-only Microsoft MSI. It is not
redistributable and is not included here. Do not commit or upload it, private
support files, signing keys, packages, or generated images. Source signer trust
is not established; public ISO qualification and release approval are also
still open.

## Safe checks

On a checkout, these commands check the source tree and print the package
builder's selected target and stated prerequisites without building or
installing anything:

```sh
bash tests/static-check.sh
bash build.sh --dry-run
```

For the SP12 kernel-package workflow, use the exact Ubuntu 26.10 ARM64 builder
environment and reviewed source pin, input manifest, kernel identity, and
configuration for the candidate you intend to build. Do not assume the default
builder inputs describe the current Purwa PDC trial. Candidate overrides are
accepted only with their required SHA-256 values; keep the pin files and
manifest together, and verify their digests against a trusted release record.
`--prepare-only` writes preparation output and is not a read-only check.

## Rebuilding an ARM64 installer

The installer builder consumes a Canonical Ubuntu 26.10 ARM64 Desktop ISO and
an image/headers package pair matching one exact kernel artifact pin. Keep
Canonical's `SHA256SUMS` and `SHA256SUMS.gpg` beside the ISO; the builder
verifies the signed base ISO and checks the kernel packages against the pin.
Get the candidate's pin digest from a trusted release record before using it.

With those inputs available, choose a new, empty output directory and run:

```sh
BASE_ISO=/path/to/ubuntu-26.10-desktop-arm64.iso
KERNEL_PACKAGES=/path/to/pinned-kernel-packages
OUTPUT=/path/to/new-output-directory

bash iso/build-arm64.sh "$BASE_ISO" "$KERNEL_PACKAGES" "$OUTPUT"
```

This uses `config/arm64-iso-kernel.json` by default. To use a different reviewed
pin, set `PSYCACHY_ARM64_KERNEL_PIN` to that pin file. The private Purwa trial
uses `config/arm64-iso-kernel-sp12-7.3.8-purwa-pdc-20261212.json` where that
file and its matching packages are available. If the selected pin
declares peripheral packages, also provide the exact verified offline package
repository as the fourth argument. The builder refuses to overwrite expected
output files and requires at least 10 GiB free space. It creates an installer
ISO; it does not install the system.

## Private inputs and release limits

Keep private inputs outside tracked files (the repository's ignored
`.local-work/` is intended for local-only inputs and scratch). Use only files
you have the rights to use, and provide them through the exact reviewed pin or
builder interface that requires them. The live-image builder's private-support
mode validates an exact support checkout and file hashes; it is not a generic
way to add arbitrary files.

If you have permission to extract the Iris firmware for your own Surface,
download the [Surface Pro 12 driver MSI from Microsoft](https://www.microsoft.com/en-us/download/details.aspx?id=108199).
Install 7-Zip (`7z`) and run the extractor with the downloaded MSI and a new
local filename:

```sh
bash tools/extract-sp12-iris-firmware.sh /path/to/Surface-driver.msi "$HOME/qcvss8380_pa.mbn"
```

The command accepts only the verified Microsoft package version and checks
the extracted file before saving it. It does not install or upload anything.
Keep the resulting firmware private; a signed UKI that needs a changed
initramfs must be rebuilt and re-signed locally.

There is no approved public input bundle or release recipe for reproducing the
current Purwa PDC trial from a clean public clone. Do not substitute older
default pins or publish a locally built image as equivalent to that trial.
Repeat cold boots, cover-close and sleep/resume behavior, camera quality, and
recovery qualification remain outstanding. Do not install a test image on a
device containing data you cannot afford to lose.
