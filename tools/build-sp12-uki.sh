#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail
umask 077

if (( $# != 3 || EUID != 0 )); then
    echo "Usage: sudo bash $0 KERNEL_RELEASE OWNER_KEY_DIRECTORY NEW_OUTPUT.efi" >&2
    exit 2
fi

release=$1
keys=$2
output=$3
[[ $release =~ ^[A-Za-z0-9][A-Za-z0-9._+-]*$ && $output == *.efi ]]
[[ ! -e $output && ! -L $output ]]
kernel=/boot/vmlinuz-$release
initrd=/boot/initrd.img-$release
dtb=/boot/dtb-$release
[[ -s $kernel && -s $initrd && -s $dtb ]]
[[ ! -L $keys/owner.key && $(stat -c '%u:%a' "$keys/owner.key") == 0:600 ]]
cmp -- <(openssl x509 -in "$keys/owner.pem" -outform DER) "$keys/owner.der"
mokutil --test-key "$keys/owner.der"

cmdline=$(sed -E 's/^BOOT_IMAGE=[^ ]+ //' /proc/cmdline)
root_uuid=$(findmnt -n -o UUID /)
[[ $root_uuid =~ ^[[:xdigit:]-]+$ && " $cmdline " == *" root=UUID=$root_uuid "* ]]
[[ " $cmdline " == *" cma=128M "* ]]
fdtget -t s "$dtb" / compatible | grep -qw 'microsoft,surface-pro-12in'
lsinitrd -m "$initrd" | grep -Fx fido2

work=$(mktemp -d -- "$(dirname -- "$output")/.sp12-uki.XXXXXX")
trap 'rm -f -- "$work"/{unsigned.efi,signed.efi}; rmdir -- "$work"' EXIT
ukify build --stub=/usr/lib/systemd/boot/efi/linuxaa64.efi.stub \
    --linux="$kernel" --initrd="$initrd" --devicetree="$dtb" \
    --cmdline="$cmdline" --os-release=@/etc/os-release --uname="$release" \
    --output="$work/unsigned.efi"
sbsign --key "$keys/owner.key" --cert "$keys/owner.pem" \
    --output "$work/signed.efi" "$work/unsigned.efi"
sbverify --cert "$keys/owner.pem" "$work/signed.efi"
python3 - "$work/signed.efi" "$kernel" "$initrd" "$dtb" "$cmdline" <<'PY'
from pathlib import Path
import sys

import pefile

image, kernel, initrd, dtb, cmdline = sys.argv[1:]
pe = pefile.PE(image, fast_load=True)
sections = {s.Name.rstrip(b"\0"): s.get_data()[:s.Misc_VirtualSize] for s in pe.sections}
if pe.FILE_HEADER.Machine != 0xAA64:
    raise SystemExit("UKI is not ARM64")
for name, path in [(b".linux", kernel), (b".initrd", initrd), (b".dtb", dtb)]:
    if sections.get(name) != Path(path).read_bytes():
        raise SystemExit(f"UKI section {name!r} differs from {path}")
if sections.get(b".cmdline", b"").rstrip(b"\0") != cmdline.encode():
    raise SystemExit("UKI command line differs from the running system")
PY
ln -T -- "$work/signed.efi" "$output"
sha256sum -- "$output"
