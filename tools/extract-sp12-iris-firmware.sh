#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail
umask 077

if (( $# != 2 )); then
    echo "Usage: $0 MICROSOFT_SURFACE_DRIVER_MSI NEW_FIRMWARE_FILE" >&2
    exit 2
fi

msi=$1
output=$2
[[ -f $msi && ! -e $output && ! -L $output ]] || {
    echo 'Provide an existing driver MSI and a new output filename.' >&2
    exit 1
}
command -v 7z >/dev/null || { echo 'Install 7-Zip (the 7z command) first.' >&2; exit 1; }

expected_msi=15712c33d5be142a555dade9f7a5b6314d891736a9f474921b8000f9649a13f8
expected_firmware=ce17ad2dba51756e757b12ccbc67a471b848eeae0c8f41efb9d1986070d08a7b
actual=$(sha256sum < "$msi")
if [[ ${actual%% *} != "$expected_msi" ]]; then
    echo 'The MSI is not the Microsoft driver package version this extractor supports.' >&2
    exit 1
fi

temporary=$(mktemp -- "${output}.XXXXXX")
trap 'rm -f -- "$temporary"' EXIT
7z e -so -- "$msi" filAA7A9ED99A17C6101E678B8B0FE96C0F > "$temporary"
actual=$(sha256sum < "$temporary")
if [[ ${actual%% *} != "$expected_firmware" ]]; then
    echo 'Extracted firmware does not match the expected Iris payload.' >&2
    exit 1
fi
# An atomic hard link prevents overwriting output created by a concurrent run.
ln -T -- "$temporary" "$output"
printf 'Verified local firmware: %s\n' "$output"
