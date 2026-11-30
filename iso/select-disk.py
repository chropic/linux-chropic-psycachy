#!/usr/bin/env python3
"""Require an explicit, confirmed disk before Subiquity configures storage."""
import argparse
from collections import Counter
import json
import importlib.util
import os
from pathlib import Path
import pwd
import re
import shutil
import stat
import subprocess
import tempfile
import time

import yaml

SERIAL = re.compile(r"[A-Za-z0-9_.:+-]{1,128}\Z")
INTERACTIVE = ["locale", "keyboard", "identity", "timezone"]
MODE_FILE = Path("/run/psycachy/activation-mode.json")
LUKS_KEY_FILE = Path("/run/psycachy-luks-key")
ARM64_KERNEL_PIN = Path("/cdrom/psycachy/config/arm64-iso-kernel.json")
ARM64_HELPER_DIR = Path("/cdrom/psycachy/helpers")
AMD64_KERNEL_PIN = ARM64_HELPER_DIR / "amd64-kernel-pin.json"


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def mounted(device):
    return any(device.get("mountpoints") or []) or any(
        mounted(child) for child in device.get("children", [])
    )


def eligible_disks(disks, media_disks):
    counts = Counter(disk.get("serial", "") for disk in disks)
    return [disk for disk in disks if not disk.get("ro") and not disk.get("mounted")
            and disk["path"] not in media_disks and SERIAL.fullmatch(disk.get("serial", ""))
            and counts[disk["serial"]] == 1]


def discover():
    source = command("findmnt", "-n", "-o", "SOURCE", "--target", "/cdrom").split("[")[0]
    parents = command("lsblk", "-s", "-n", "-r", "-p", "-o", "TYPE,NAME", source)
    media = {line.split()[1] for line in parents.splitlines() if line.startswith("disk ")}
    if not media and command("lsblk", "-n", "-d", "-o", "TYPE", source) != "rom":
        raise ValueError("cannot identify the installer media disk")
    devices = json.loads(command("lsblk", "-b", "-J", "--tree", "-o", "PATH,TYPE,SIZE,MODEL,RO,MOUNTPOINTS"))
    disks = []
    for device in devices["blockdevices"]:
        if device.get("type") != "disk" or not device.get("path"):
            continue
        properties = command("udevadm", "info", "-q", "property", "-n", device["path"])
        serial = next((line[10:] for line in properties.splitlines() if line.startswith("ID_SERIAL=")), "")
        disks.append({"path": device["path"], "serial": serial, "size": device.get("size") or 0,
                      "model": device.get("model") or "Disk", "ro": device.get("ro"),
                      "mounted": mounted(device)})
    return eligible_disks(disks, media)


def desktop_command():
    account = pwd.getpwnam("ubuntu")
    runtime = Path(f"/run/user/{account.pw_uid}")
    for _ in range(30):
        sockets = sorted(p for p in runtime.glob("wayland-*") if stat.S_ISSOCK(p.stat().st_mode))
        if sockets:
            return ["runuser", "-u", "ubuntu", "--", "env", f"XDG_RUNTIME_DIR={runtime}",
                    f"WAYLAND_DISPLAY={sockets[0].name}",
                    f"DBUS_SESSION_BUS_ADDRESS=unix:path={runtime}/bus"]
        authority = runtime / "gdm/Xauthority"
        if authority.is_file() and Path("/tmp/.X11-unix/X0").exists():
            return ["runuser", "-u", "ubuntu", "--", "env", f"XDG_RUNTIME_DIR={runtime}",
                    "DISPLAY=:0", f"XAUTHORITY={authority}",
                    f"DBUS_SESSION_BUS_ADDRESS=unix:path={runtime}/bus"]
        time.sleep(1)
    raise ValueError("the live graphical session is unavailable")


def dialog(base, args, strip=True):
    process = subprocess.Popen(base + ["zenity"] + args, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        stdout, _ = process.communicate(timeout=15)
    except subprocess.TimeoutExpired:
        try:
            subprocess.run(base + ["notify-send", "--urgency=critical", "Disk selection required",
                                   "If the selection dialog is hidden, press Alt+Tab."],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
        stdout, _ = process.communicate()
    return process.returncode, stdout.strip() if strip else stdout


def write_luks_key(base, path=LUKS_KEY_FILE):
    prompt = ["--password", "--modal", "--title=Encrypt Ubuntu",
              "--text=Use at least 12 characters. This unlocks Ubuntu now and remains your recovery passphrase; if lost, the encrypted data may be unrecoverable."]
    result, password = dialog(base, prompt, strip=False)
    if result != 0:
        raise ValueError("LUKS passphrase entry was cancelled")
    confirm = ["--password", "--modal", "--title=Confirm LUKS passphrase",
               "--text=Enter the same LUKS passphrase again."]
    result, confirmation = dialog(base, confirm, strip=False)
    if result != 0:
        raise ValueError("LUKS passphrase confirmation was cancelled")
    password = password.removesuffix("\n")
    confirmation = confirmation.removesuffix("\n")
    if len(password) < 12 or "\0" in password or "\n" in password or "\r" in password:
        raise ValueError("LUKS passphrase must contain at least 12 characters and cannot contain a newline")
    if password != confirmation:
        raise ValueError("LUKS passphrases do not match")
    if os.geteuid() != 0:
        raise ValueError("root is required to stage the LUKS passphrase")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    created = False
    try:
        fd = os.open(path, flags, 0o600)
        created = True
        with os.fdopen(fd, "wb") as output:
            output.write(password.encode("utf-8"))
            output.flush()
            os.fsync(output.fileno())
    except BaseException:
        if created:
            path.unlink(missing_ok=True)
        raise
    return path


def configure(config, serial, keyfile=None):
    if not SERIAL.fullmatch(serial) or not config.is_file() or config.is_symlink():
        raise ValueError("unsafe disk serial or autoinstall configuration")
    document = yaml.safe_load(config.read_text())
    if not isinstance(document, dict):
        raise ValueError("invalid autoinstall configuration")
    section = document.get("autoinstall", document)
    if not isinstance(section, dict) or section.get("version") != 1:
        raise ValueError("unexpected autoinstall version")
    section["interactive-sections"] = INTERACTIVE
    if keyfile is None:
        section["storage"] = {"layout": {"name": "direct", "match": {"serial": serial}}}
    else:
        section["storage"] = {"version": 1, "config": [
            {"id": "root-disk", "type": "disk", "ptable": "gpt", "serial": serial,
             "wipe": "superblock-recursive", "grub_device": True},
            {"id": "efi-partition", "type": "partition", "device": "root-disk",
             "number": 1, "size": "1G", "flag": "boot"},
            {"id": "boot-partition", "type": "partition", "device": "root-disk",
             "number": 2, "size": "2G"},
            {"id": "root-partition", "type": "partition", "device": "root-disk",
             "number": 3, "size": -1},
            {"id": "efi-format", "type": "format", "fstype": "fat32",
             "volume": "efi-partition"},
            {"id": "boot-format", "type": "format", "fstype": "ext4",
             "volume": "boot-partition"},
            {"id": "encrypted-root", "type": "dm_crypt", "dm_name": "cryptroot",
             "volume": "root-partition", "keyfile": str(keyfile)},
            {"id": "root-format", "type": "format", "fstype": "btrfs",
             "volume": "encrypted-root"},
            {"id": "root-mount", "type": "mount", "path": "/", "device": "root-format"},
            {"id": "boot-mount", "type": "mount", "path": "/boot", "device": "boot-format"},
            {"id": "efi-mount", "type": "mount", "path": "/boot/efi", "device": "efi-format"},
        ]}
    with tempfile.NamedTemporaryFile("w", dir=config.parent, delete=False) as output:
        try:
            yaml.safe_dump(document, output, sort_keys=False)
            output.flush()
            os.fsync(output.fileno())
            os.chmod(output.name, stat.S_IMODE(config.stat().st_mode))
            os.replace(output.name, config)
        finally:
            if os.path.exists(output.name):
                os.unlink(output.name)


def select_activation_mode(base, disk, pin_path, backup_root):
    result, mode = dialog(base, ["--list", "--radiolist", "--modal", "--width=850", "--height=320",
        "--title=Choose installation mode",
        "--text=First-install means no prior PsyCachy candidate payload is displaced. Replacement requires a verified independent backup.",
        "--column=Select", "--column=Mode", "--column=Requirement", "--print-column=2",
        "TRUE", "first-install", "No prior PsyCachy candidate payload is displaced",
        "FALSE", "replacement", "Verified archive, manifest, hash, and backup volume"])
    if result != 0 or mode not in {"first-install", "replacement"}:
        raise ValueError("an explicit installation mode is required")
    if mode == "first-install":
        result, answer = dialog(base, ["--entry", "--modal", "--width=800", "--title=Confirm first install",
            "--text=Use only when no prior PsyCachy candidate payload is displaced. This does not preserve other disk contents. Type FIRST-INSTALL."])
        if result != 0 or answer != "FIRST-INSTALL":
            raise ValueError("first-install mode was not explicitly confirmed")
        return {"schema_version": 1, "mode": mode, "disk_serial": disk["serial"],
                "operator_confirmed_no_displaced_candidate_payload": True}

    result, manifest = dialog(base, ["--file-selection", "--modal", "--title=Select verified displaced-payload manifest"])
    if result != 0 or not manifest:
        raise ValueError("replacement requires the actual displaced-payload manifest")
    result, digest = dialog(base, ["--entry", "--modal", "--title=Reviewed manifest SHA-256",
                                   "--text=Enter the independently reviewed manifest SHA-256."])
    if result != 0 or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("replacement requires a valid reviewed manifest hash")
    result, volume = dialog(base, ["--entry", "--modal", "--title=Independent backup volume UUID",
                                   "--text=Enter the reviewed UUID of the independent backup volume."])
    if result != 0 or not volume.strip():
        raise ValueError("replacement requires the independent backup-volume UUID")
    verifier_path = backup_root / "phase2-kernel-trial.py"
    if verifier_path.is_symlink() or not verifier_path.is_file():
        raise ValueError("the pinned backup verifier is unavailable")
    spec = importlib.util.spec_from_file_location("phase2_kernel_trial", verifier_path)
    if spec is None or spec.loader is None:
        raise ValueError("the pinned backup verifier is unavailable")
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    pin = verifier.read_pin(pin_path)
    try:
        verified = verifier.verify_displaced_backup(Path(manifest), pin,
            expected_manifest_sha256=digest, approved_volume_id=volume.strip(),
            target_disk_serial=disk["serial"])
    except verifier.TrialError as error:
        raise ValueError(f"replacement backup verification failed: {error}") from error
    return {"schema_version": 1, "mode": mode, "disk_serial": disk["serial"],
            "backup": {"manifest_path": str(Path(manifest).resolve()),
                       "manifest_sha256": digest, "volume_id": volume.strip(),
                       "verified_archive_sha256": verified["archive_sha256"],
                       "backup_disk_serial": verified["backup_disk_serial"]}}


def write_activation_mode(path, record):
    if (os.geteuid() != 0 or path.is_symlink() or path.exists()
            or path.parent.is_symlink()):
        raise ValueError("activation mode path is unsafe or already exists")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    if path.parent.is_symlink():
        raise ValueError("activation mode directory is unsafe")
    fd, temporary = tempfile.mkstemp(prefix=".activation-mode.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(record, output, sort_keys=True)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def choose_disk(base, disks, pin_path=None, mode_path=MODE_FILE, backup_root=None, *,
                encrypted=False, legacy_amd64=False):
    items = []
    for disk in disks:
        items.extend(["FALSE", disk["path"], disk["model"], disk["serial"],
                      f"{disk['size'] / 1_000_000_000:.1f} GB"])
    result, choice = dialog(base, ["--list", "--radiolist", "--modal", "--width=850", "--height=430",
        "--title=Select the dedicated Linux disk", "--text=Select one disk. Its contents will be erased.",
        "--column=Select", "--column=Device", "--column=Model", "--column=Serial", "--column=Size",
        "--print-column=2"] + items)
    selected = next((disk for disk in disks if disk["path"] == choice), None)
    if result != 0 or selected is None:
        raise ValueError("disk selection was cancelled or empty")
    mode_record = None
    if pin_path is not None:
        verifier_root = backup_root if backup_root is not None else pin_path.parent
        mode_record = select_activation_mode(base, selected, pin_path, verifier_root)
    layout = (" It will use unencrypted 1 GiB EFI and 2 GiB /boot partitions,"
              " and passphrase-encrypted Btrfs for Ubuntu.") if encrypted else ""
    result, answer = dialog(base, ["--entry", "--modal", "--width=650", "--title=Confirm disk erasure",
        f"--text=All data on {selected['path']} ({selected['serial']}) will be erased.{layout} Type ERASE to continue."])
    if result != 0 or answer != "ERASE":
        raise ValueError("disk erasure was not confirmed")
    if legacy_amd64:
        return selected
    if mode_record is None:
        raise ValueError("an explicit first-install/replacement decision is required before erasure")
    write_activation_mode(mode_path, mode_record)
    return selected


def main(*, arm64=False, legacy_amd64=False):
    if os.geteuid() != 0 or not Path("/sys/firmware/efi").is_dir():
        raise ValueError("root and UEFI boot are required")
    if arm64 and not all(shutil.which(tool) for tool in ("cryptsetup", "mkfs.btrfs")):
        raise ValueError("the ARM64 live environment lacks cryptsetup or mkfs.btrfs")
    subprocess.run(["udevadm", "settle", "--timeout=15"], check=True)
    disks = discover()
    if not disks:
        raise ValueError("no unmounted disk with a unique stable serial was found")
    base = desktop_command()
    # The installer opens its loading window during early commands.
    time.sleep(5)
    if legacy_amd64:
        selected = choose_disk(base, disks, legacy_amd64=True)
    else:
        pin = ARM64_KERNEL_PIN if arm64 else AMD64_KERNEL_PIN
        selected = choose_disk(base, disks, pin, backup_root=ARM64_HELPER_DIR, encrypted=arm64)
    if not any(disk["path"] == selected["path"] and disk["serial"] == selected["serial"] for disk in discover()):
        raise ValueError("the selected disk changed or became unavailable")
    keyfile = write_luks_key(base) if arm64 else None
    try:
        configure(Path("/autoinstall.yaml"), selected["serial"], keyfile)
    except BaseException:
        if keyfile is not None:
            keyfile.unlink(missing_ok=True)
        raise
    print("PsyCachy disk selection confirmed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--arm64", action="store_true", help="use the SP12 encrypted layout")
    modes.add_argument("--legacy-amd64", action="store_true", help="use the legacy AMD64 installer")
    args = parser.parse_args()
    try:
        main(arm64=args.arm64, legacy_amd64=args.legacy_amd64)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, yaml.YAMLError) as error:
        raise SystemExit(f"PsyCachy disk selection: {error}") from error
