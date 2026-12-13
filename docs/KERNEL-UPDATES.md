<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Kernel updates on the Surface Pro 12

The release target is Ubuntu 26.10 ARM64 on the Snapdragon Surface Pro 12.
The known reference kernel is 7.3.8 Purwa PDC. A newer CachyOS release is a
candidate, not a replacement for the last working kernel.

## GitHub Actions: discovery and patch replay

**Kernel update discovery** runs daily on the default branch and can also be
run manually. It checks kernel.org and CachyOS releases and reports changes in
Linux Surface branches for review. It never imports a new driver solely
because it was advertised.

To enable the authenticated CachyOS replay job, set these repository Actions
variables:

| Variable | Value |
| --- | --- |
| `SP12_REPLAY_MANIFEST` | Repository path to a reviewed, redistributable schema-1 SP12 patch manifest. Each ordered entry gives a path relative to the manifest, patch ID, and SHA-256. |
| `SP12_CACHYOS_SIGNER_FINGERPRINT` | Independently verified, uppercase 40-character CachyOS signing fingerprint. |
| `SP12_TESTED_CACHYOS_TAG` | Last reviewed CachyOS release tag to skip on subsequent runs. Optional. |

On a new CachyOS release, replay verifies the source signature against the
configured fingerprint, records the archive and signature hashes, and applies
the hash-checked patches to disposable source. An exact already-present
patch is skipped; a conflict stops the job with the patch ID. Review conflicts,
new Surface commits, and reports of already-present changes before updating
the manifest. The job does not build or upload binaries or write to the
repository.

The next release gate is to build with a reviewed ARM64 configuration and
toolchain, verify the image/headers pair and DTB, and prepare an exact artifact
pin and candidate-specific build and install commands in a review PR. The
current public branch does not contain a cleared Purwa patch manifest or a
qualified installer. Until those inputs are available, automatic repository
updates, package publication and promotion are disabled.

## Build a replacement UKI without enrolling another key

On an installed SP12, keep the original owner signing key and its enrolled
certificate. Do not upload the key to GitHub. The source/package and UKI
signatures have different roles: the package builder supplies the candidate,
and the device owner signs the bootable image.

After installing a verified candidate kernel **alongside** the working kernel,
ensure `/boot` has its matching kernel, FIDO2-capable initramfs and Surface
DTB. Install Ubuntu's `systemd-ukify`, `systemd-boot-efi`, `sbsigntool`,
`device-tree-compiler` and `mokutil` if needed. From the working SP12:

```sh
sudo bash tools/build-sp12-uki.sh KERNEL_RELEASE /path/to/owner-key-directory /root/sp12-next.efi
```

Replace `KERNEL_RELEASE` with the new versioned kernel release, and use the
directory containing `owner.key`, `owner.pem`, and `owner.der`. The helper
checks that the certificate is already enrolled, reuses the running system's
root arguments, and verifies the signed UKI. It does not write to the EFI
partition or change the boot default.

Place the new UKI beside the working and recovery UKIs under a distinct name.
Test it once with Secure Boot on and your original disk passphrase available.
Keep the working default until you verify the new boot. Ordinary kernel
updates do not need another MokManager enrollment as long as the same
certificate remains trusted; key replacement and revocation are separate
maintenance tasks.
