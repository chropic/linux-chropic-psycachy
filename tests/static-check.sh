#!/usr/bin/env bash
set -Eeuo pipefail
IFS=$'\n\t'

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"

for script in tools/ubuntu-26.10.sh tests/static-check.sh \
  iso/arm64-check-offline-packages.sh iso/arm64-download-packages.sh \
  iso/arm64-install-target.sh iso/build-arm64.sh iso/build-sp12-live \
  targets/sp121-arm64/installer/inspect-install-target.sh \
  targets/sp121-arm64/installer/install-boot-sync.sh \
  targets/sp121-arm64/installer/install-fallback-target.sh \
  targets/sp121-arm64/installer/install-grub-fallback-guard.sh \
  targets/sp121-arm64/system/etc/initramfs/post-update.d/zzzz-sp12-sync \
  targets/sp121-arm64/system/etc/kernel/postinst.d/zzzz-sp12-sync \
  targets/sp121-arm64/system/etc/kernel/prerm.d/zzzz-sp12-fallback \
  targets/sp121-arm64/system/usr-local-sbin/sp12-esp-space \
  targets/sp121-arm64/system/usr-local-sbin/sp12-grub-multi-install-guard \
  targets/sp121-arm64/system/usr-local-sbin/sp12-restore-recovery \
  targets/sp121-arm64/system/usr-local-sbin/sp12-save-recovery \
  targets/sp121-arm64/system/usr-local-sbin/sp12-select-fallback \
  targets/sp121-arm64/system/usr-local-sbin/sp12-sync-boot; do
  bash -n "$script"
done
python3 -m compileall -q iso targets tools tests
python3 tests/test_iso_select_disk.py
python3 tests/test_arm64_install_target.py
python3 tests/test_deb_dependencies.py
python3 tests/test_arm64_header_gdb_normalization.py
python3 tests/test_sp121_boot_sync_installer.py
python3 tests/test_sp121_fallback_installer.py
python3 tests/test_sp121_grub_guard_installer.py
python3 tests/test_sp121_target_inspection.py
python3 tests/test_kernel_update_watch.py
python3 tests/test_replay_sp12_patches.py
echo 'Static checks passed.'
