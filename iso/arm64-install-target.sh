#!/usr/bin/env bash
# Install the pinned SP12 kernel and guarded boot helpers into /target.
set -Eeuo pipefail
IFS=$'\n\t'
export DEBIAN_FRONTEND=noninteractive
die() { echo "PsyCachy ARM64 installation: $*" >&2; exit 1; }
(( EUID == 0 )) || die 'run as root from the live installer'
target=/target
media=/cdrom/psycachy
pin=$media/config/arm64-iso-kernel.json
[[ -f $pin ]] || die "pinned ARM64 ISO configuration is missing: $pin"
identity_tool=$media/iso/kernel_identity.py
[[ -f $identity_tool ]] || die 'ARM64 artifact identity resolver is missing'
identity_args=()
if [[ -f $media/config/arm64-kernel-identity.json ]]; then
  identity_args=(--identity "$media/config/arm64-kernel-identity.json")
fi
release=$(python3 "$identity_tool" "${identity_args[@]}" --artifact-pin "$pin" --field kernel_release)
version=$(python3 "$identity_tool" "${identity_args[@]}" --artifact-pin "$pin" --field debian_version)
repo=$media/repository
[[ -d $target && -d $repo ]] || die 'installer target or pinned offline repository is missing'
python3 "$media/iso/arm64_iso.py" verify-repository "$repo"

luks_key=/run/psycachy-luks-key
[[ -f $luks_key && ! -L $luks_key && $(stat -c '%u:%a' "$luks_key") == 0:600 ]] || \
  die 'the staged LUKS passphrase is missing or unsafe'
root_fstype=$(findmnt -n -o FSTYPE --mountpoint "$target")
root_source=$(findmnt -n -o SOURCE --mountpoint "$target")
root_device=${root_source%%\[*}
[[ $root_fstype == btrfs && $(readlink -f "$root_device") == "$(readlink -f /dev/mapper/cryptroot)" ]] || \
  die 'target root is not Btrfs on the encrypted cryptroot mapping'
crypt_status=$(LC_ALL=C cryptsetup status cryptroot) || die 'the encrypted root mapping is not open'
grep -Eq '^[[:space:]]*type:[[:space:]]+LUKS2[[:space:]]*$' <<< "$crypt_status" || \
  die 'target root must use LUKS2'
[[ $(findmnt -n -o FSTYPE --mountpoint "$target/boot") == ext4 ]] || \
  die 'target /boot is not the expected unencrypted ext4 filesystem'
[[ $(findmnt -n -o FSTYPE --mountpoint "$target/boot/efi") == vfat ]] || \
  die 'target EFI system partition is not FAT'
crypttab=$target/etc/crypttab
[[ -f $crypttab && ! -L $crypttab ]] || die 'target crypttab is missing or unsafe'
python3 - "$crypttab" <<'PY'
import sys
from pathlib import Path

entries = [line.split() for line in Path(sys.argv[1]).read_text().splitlines()
           if line.strip() and not line.lstrip().startswith("#")]
roots = [entry for entry in entries if entry[0] == "cryptroot"]
if (len(roots) != 1 or len(roots[0]) < 4
        or not roots[0][1].startswith("UUID=") or roots[0][2] != "none"
        or "luks" not in roots[0][3].split(",")):
    raise SystemExit("target crypttab must prompt for the LUKS root passphrase")
PY
rm -f -- "$luks_key"

installer_dir=$media/installer
"$installer_dir/inspect-install-target.sh" --target "$target" --kernel-release "$release"
stage=$target/var/lib/psycachy-installer
[[ ! -e $stage && ! -L $stage ]] || die 'installer staging path already exists in target'
mkdir -p "$target/var/lib"
mkdir -m 0755 "$stage"
cp -a -- "$repo" "$stage/repository"
cp -a -- "$installer_dir" "$stage/installer"
cp -a -- "$installer_dir/../system" "$stage/system"
printf 'deb [trusted=yes arch=arm64] file:/var/lib/psycachy-installer/repository ./\n' \
  > "$stage/arm64-offline.list"

# Refuse a package-name collision that would require replacing an existing
# customized PsyCachy kernel. Base Ubuntu kernel package names remain separate.
for package in "linux-image-$release" "linux-headers-$release"; do
  installed=$(dpkg-query --root="$target" -W -f='${Version}\t${db:Status-Status}\n' "$package" 2>/dev/null || true)
  if [[ -n $installed ]]; then
    version_installed=${installed%%$'\t'*}
    status=${installed#*$'\t'}
    [[ $status != installed || $version_installed == "$version" ]] || \
      die "target already contains a different version of $package; refusing replacement"
  fi
done

dpkg-query --root="$target" -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' \
  > "$stage/packages-before.tsv"

mapfile -t peripheral_specs < <(python3 - "$pin" <<'PY'
import json, sys
pin = json.load(open(sys.argv[1], encoding="utf-8"))
for item in pin.get("peripheral_packages", []):
    if item.get("install"):
        print(f'{item["name"]}={item["version"]}')
PY
)
mapfile -t peripheral_names < <(python3 - "$pin" <<'PY'
import json, sys
pin = json.load(open(sys.argv[1], encoding="utf-8"))
for item in pin.get("peripheral_packages", []):
    if item.get("install"):
        print(item["name"])
PY
)
peripheral_allow_args=()
for name in "${peripheral_names[@]}"; do
  peripheral_allow_args+=(--allow "$name")
done
# Pin every installed package except the exact kernel and peripheral packages
# selected by this candidate. This prevents unrelated upgrades while allowing
# deliberate replacement of stock libcamera packages with the pinned build.
python3 "$media/iso/arm64_iso.py" write-preferences \
  "$stage/packages-before.tsv" "$stage/arm64-offline.pref" \
  --allow "linux-image-$release" --allow "linux-headers-$release" \
  "${peripheral_allow_args[@]}"

# Use only the bundled repository; installed-package preferences prevent
# unrelated changes while these exact candidate package versions are applied.
curtin in-target --target="$target" -- apt-get \
  -o Dir::Etc::sourcelist=/var/lib/psycachy-installer/arm64-offline.list \
  -o Dir::Etc::sourceparts=- \
  -o Dir::Etc::preferences=/var/lib/psycachy-installer/arm64-offline.pref \
  -o Dir::Etc::preferencesparts=- \
  -o APT::Architecture=arm64 -o APT::Architectures=arm64 update
curtin in-target --target="$target" -- env DEBIAN_FRONTEND=noninteractive apt-get \
  -o Dir::Etc::sourcelist=/var/lib/psycachy-installer/arm64-offline.list \
  -o Dir::Etc::sourceparts=- \
  -o Dir::Etc::preferences=/var/lib/psycachy-installer/arm64-offline.pref \
  -o Dir::Etc::preferencesparts=- \
  -o APT::Architecture=arm64 -o APT::Architectures=arm64 \
  -y --no-remove --no-install-recommends install \
  "linux-image-$release=$version" "linux-headers-$release=$version" \
  cryptsetup-initramfs btrfs-progs "${peripheral_specs[@]}"

modules_file=$target/etc/initramfs-tools/modules
if [[ -e $modules_file || -L $modules_file ]]; then
  [[ -f $modules_file && ! -L $modules_file ]] || die 'initramfs modules path is unsafe'
else
  install -d -m 0755 "$target/etc/initramfs-tools"
  install -m 0644 /dev/null "$modules_file"
fi
for module in btrfs dm_crypt; do
  grep -Fxq "$module" "$modules_file" || printf '%s\n' "$module" >> "$modules_file"
done
cryptsetup_status=$(dpkg-query --root="$target" -W \
  -f='${db:Status-Status}' cryptsetup-initramfs 2>/dev/null || true)
[[ $cryptsetup_status == installed ]] || die 'cryptsetup-initramfs is not installed in the target'
curtin in-target --target="$target" -- update-initramfs -u -k all
initrd_files=$(curtin in-target --target="$target" -- lsinitrd "/boot/initrd.img-$release")
grep -Eq '(^|[[:space:]/])etc/crypttab$' <<< "$initrd_files" || \
  die 'candidate initramfs has no cryptroot configuration'
grep -Eq '(^|/)kernel/fs/btrfs/btrfs\.ko([.]|$)' <<< "$initrd_files" || \
  die 'candidate initramfs has no Btrfs kernel module'
grep -Eq '(^|/)kernel/drivers/md/dm-crypt\.ko([.]|$)' <<< "$initrd_files" || \
  die 'candidate initramfs has no dm-crypt kernel module'

dpkg-query --root="$target" -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' \
  > "$stage/packages-after.tsv"
python3 "$media/iso/arm64_iso.py" check-versions \
  "$stage/packages-before.tsv" "$stage/packages-after.tsv"
while IFS=$'\t' read -r package expected_version; do
  [[ -n $package ]] || continue
  installed=$(dpkg-query --root="$target" -W \
    -f='${Version}\t${db:Status-Status}\n' "$package")
  [[ $installed == "$expected_version"$'\tinstalled' ]] || \
    die "pinned peripheral package is not installed at its exact version: $package"
done < <(python3 - "$pin" <<'PY'
import json, sys
pin = json.load(open(sys.argv[1], encoding="utf-8"))
for item in pin.get("peripheral_packages", []):
    if item["install"]:
        print(f'{item["name"]}\t{item["version"]}')
PY
)
while IFS=$'\t' read -r relative expected_hash; do
  [[ -n $relative ]] || continue
  payload=$target/$relative
  [[ -f $payload && ! -L $payload ]] || \
    die "pinned peripheral payload is missing or not a regular file: $relative"
  actual_hash=$(sha256sum -- "$payload")
  actual_hash=${actual_hash%% *}
  [[ $actual_hash == "$expected_hash" ]] || \
    die "pinned peripheral payload hash mismatch: $relative"
done < <(python3 - "$pin" <<'PY'
import json, sys
pin = json.load(open(sys.argv[1], encoding="utf-8"))
for item in pin.get("peripheral_packages", []):
    if item["install"]:
        for payload in item.get("payload_files", []):
            print(f'{payload["path"]}\t{payload["sha256"]}')
PY
)

for required in \
  "$target/boot/vmlinuz-$release" \
  "$target/boot/initrd.img-$release" \
  "$target/usr/lib/linux-image-$release/qcom/x1p42100-microsoft-sp12in.dtb"; do
  [[ -f $required ]] || die "installed kernel payload is missing: ${required#"$target"}"
done

# Ubuntu's kernel package stores the platform DTB under /usr/lib. The SP12
# boot-sync helper and its runtime configuration consume a direct /boot file,
# so stage that exact packaged DTB there before validating the helper plan.
dtb_source=$target/usr/lib/linux-image-$release/qcom/x1p42100-microsoft-sp12in.dtb
dtb_boot=$target/boot/dtb-$release
if [[ -e $dtb_boot || -L $dtb_boot ]]; then
  [[ -f $dtb_boot ]] || die "boot DTB destination is not a regular file: ${dtb_boot#"$target"}"
  cmp -s -- "$dtb_source" "$dtb_boot" || \
    die "existing boot DTB differs from the packaged DTB: ${dtb_boot#"$target"}"
else
  install -m 0644 -- "$dtb_source" "$dtb_boot"
fi

# Validate both helper plans before either one changes boot state.
"$installer_dir/install-boot-sync.sh" --target "$target" --kernel-release "$release"
"$installer_dir/install-fallback-target.sh" --target "$target" --kernel-release "$release"

# Install hooks first, then stage the matching DTB/kernel/initramfs and
# removable UEFI loader while the target ESP is mounted by the installer.
"$installer_dir/install-boot-sync.sh" --target "$target" --kernel-release "$release" --apply
"$installer_dir/install-fallback-target.sh" --target "$target" --kernel-release "$release" --apply

esp=$target/boot/efi
[[ -f $esp/EFI/BOOT/BOOTAA64.EFI && -f $esp/sp12/SP12BOOT ]] || \
  die 'removable ARM64 loader or SP12 payload marker is missing after install'
for pair in \
  "$target/boot/vmlinuz-$release:$esp/sp12/vmlinuz" \
  "$target/boot/initrd.img-$release:$esp/sp12/initrd.img" \
  "$target/boot/dtb-$release:$esp/sp12/dtb"; do
  source=${pair%%:*}; destination=${pair#*:}
  cmp -s "$source" "$destination" || die "ESP payload differs from target: ${destination#"$target"}"
done

# Curtin may install the kernel packages without leaving a GRUB menu that
# lists the new candidate. Regenerate the target menu after all kernel and
# initramfs payloads are present, then require both the SP12 candidate and an
# Ubuntu fallback entry before reporting a successful install.
grub_defaults=$target/etc/default/grub.d
grub_cma=$grub_defaults/99-psycachy-cma.cfg
grub_cma_line='GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT:+$GRUB_CMDLINE_LINUX_DEFAULT }cma=128M"'
[[ -d $grub_defaults && ! -L $grub_defaults ]] || die 'target GRUB defaults directory is missing or unsafe'
if [[ -e $grub_cma || -L $grub_cma ]]; then
  [[ -f $grub_cma && ! -L $grub_cma ]] || die 'target SP12 CMA GRUB drop-in is unsafe'
  cmp -s <(printf '%s\n' "$grub_cma_line") "$grub_cma" || \
    die 'target SP12 CMA GRUB drop-in has unexpected content'
else
  printf '%s\n' "$grub_cma_line" > "$grub_cma"
  chmod 0644 "$grub_cma"
fi
curtin in-target --target="$target" -- update-grub
grub_cfg=$target/boot/grub/grub.cfg
[[ -f $grub_cfg && ! -L $grub_cfg ]] || die 'target GRUB configuration is missing after update-grub'
grep -Fq "vmlinuz-$release" "$grub_cfg" || die 'SP12 candidate GRUB entry is missing after update-grub'
fallback_entry=0
for image in "$target"/boot/vmlinuz-*-generic; do
  [[ -f $image ]] || continue
  if grep -Fq "${image##*/}" "$grub_cfg"; then
    fallback_entry=1
    break
  fi
done
(( fallback_entry == 1 )) || die 'Ubuntu generic fallback GRUB entry is missing after update-grub'

[[ -z $(dpkg --root="$target" --audit) ]] || die 'target dpkg reports unfinished package operations'
# Keep an installer receipt but discard the large package closure from target.
install -d -m 0755 "$target/var/lib/psycachy-installer-receipt"
cp -- "$stage/packages-after.tsv" "$target/var/lib/psycachy-installer-receipt/packages.tsv"
cp -- "$stage/repository/SHA256SUMS" "$target/var/lib/psycachy-installer-receipt/SHA256SUMS"
rm -rf -- "$stage"
echo "Installed pinned ARM64 kernel $release, hooks and removable fallback loader."
