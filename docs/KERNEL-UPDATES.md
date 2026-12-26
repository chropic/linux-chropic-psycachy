<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Kernel updates on the Surface Pro 12

The release target is Ubuntu 26.10 ARM64 on the Snapdragon Surface Pro 12.
The known reference kernel is 7.3.8 Purwa PDC. A newer CachyOS release is a
candidate, not a replacement for the last working kernel.

## Review a kernel update

Kernel releases and downstream patches are reviewed manually. There is no
scheduled kernel-update workflow or automatic patch replay in GitHub Actions.
Treat an upstream or CachyOS release as a research input, not an SP12 candidate:
authenticate the source, reconcile the complete ordered Purwa patch stack,
review configuration changes, and qualify the exact package and signed boot
image before any device trial. Do not publish private firmware, packages,
signing keys, or machine-specific evidence.

## Build a replacement UKI without enrolling another key

On an installed SP12, keep the original owner signing key and its enrolled
certificate. Do not upload the key to GitHub. The source/package and UKI
signatures have different roles: the package builder supplies the candidate,
and the device owner signs the bootable image.

After installing a verified candidate kernel **alongside** the working kernel,
ensure `/boot` has its matching kernel, initramfs and Surface DTB. Install
Ubuntu's `systemd-ukify`, `systemd-boot-efi`, `sbsigntool`,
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
