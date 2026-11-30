# SP12 qualification and public release

**Status: hold.** The public source suite has passed. A previous image and
kernel build do not qualify the changed encrypted installer. The rear camera
has not demonstrated usable scene detail on the candidate, and the camera/ADC
trial has not been confirmed running. Physical testing is paused.

## 1. Qualify the exact inputs

- Record the source revision and signature trust, patch order, resolved config,
  package versions and SHA-256 digests, firmware and userspace identities, and
  ISO SHA-256. Use a new identity when inputs change and rerun affected checks.
- Run `bash tests/static-check.sh` and the relevant focused tests. Inspect
  the installed kernel, initramfs, and versioned device tree as a set.
  Public CI checks source and tests; it does not build or upload private images.

## 2. Prove install and recovery on disposable media

- Boot the exact installer with networking disabled and only disposable
  storage. Check cancellation, disk selection, and an untouched second disk.
  Complete the install and verify the LUKS2 mapping, Btrfs root, separate
  `/boot` and EFI mounts, and the offline crypto/Btrfs package closure.
- Inspect installed logs, the target and generated initramfs for accidental
  inclusion of the test credential. Boot without installer media. Verify
  passphrase unlock, the candidate and fallback entries, and recovery after
  an initramfs rebuild. Check that the copied EFI System Partition payload
  matches the selected kernel, initramfs, and device tree.

  Record the following from the booted test installation:

  ```bash
  uname -r
  lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS
  findmnt --mountpoint /
  findmnt --mountpoint /boot
  findmnt --mountpoint /boot/efi
  sudo cryptsetup status cryptroot
  ```

- Qualify FIDO2 separately after a successful passphrase boot. The shipped
  passphrase initramfs does not prove early-boot FIDO2. Test a separate
  systemd-based initramfs with USB/HID and FIDO2 support, the enrolled key
  present and absent, and the passphrase recovery path. Evaluate boot-chain
  authentication before relying on a token with unencrypted boot partitions.
- Generic ARM64 QEMU can exercise generic controls, but the Surface-specific
  build has hit a PSCI/SMC startup failure there. Record any emulation gap;
  do not use a VM pass as physical qualification.

## 3. Resume attended SP12 tests after approval

- Keep a verified recovery path and the saved known-good kernel. First run a
  one-time camera/ADC trial: confirm the candidate GRUB entry, its versioned
  device tree, and the actual running release before collecting results.
  When isolating a driver change, keep the baseline boot parameters fixed.
- Verify camera discovery from a fresh desktop session without restarting
  WirePlumber; check front preview and privacy LED, and require useful rear
  scene detail. For a rear failure, compare warmed RAW and processed frames
  with exposure and gain recorded. Camera captures require separate approval
  and stay private. Check ADC and thermal consumers independently.
- Check repeated suspend/resume and Wi-Fi recovery, thermal readings, audio
  and microphone routes, Bluetooth headset reconnect, GPU rendering and
  video decode, charging and USB-C behavior, touch/stylus, and storage I/O.
  Resolve or document the impact and disposition of remaining runtime issues.
- Only after approval and verified backup, test the exact encrypted image on
  the dedicated Linux disk: Try, install, media-free default boot, second boot,
  fallback, and recovery. Verify optional token unlock and passphrase fallback
  separately.

## 4. Public release decision

Keep a release on hold until the exact intended artifact passes the relevant
checks above and an independent review accepts the evidence. A public
source-only update does not authorize a binary release. Review the license,
attribution, and redistribution rights of every included patch, package,
firmware file, and support input before distributing an image. Keep owner
records, credentials, raw evidence, and inputs without confirmed rights out
of commits and public artifacts. Publish only reviewed checksums and
sanitized results for the exact artifact being released.
