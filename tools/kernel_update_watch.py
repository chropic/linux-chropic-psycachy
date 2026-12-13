#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Read-only discovery of public kernel and Surface update signals."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


BASELINE = "7.3.8"
KERNEL_RELEASES = "https://www.kernel.org/releases.json"
CACHYOS_RELEASES = "https://api.github.com/repos/CachyOS/linux/releases?per_page=20"
SURFACE_KERNEL_API = "https://api.github.com/repos/linux-surface/kernel/branches/"
SURFACE_PATCHES_API = "https://api.github.com/repos/linux-surface/linux-surface/commits/master"


def kernel_version_key(version: str) -> tuple[int, int, int, int, int]:
    match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?(?:-rc(\d+))?", version)
    if not match:
        raise ValueError(f"unsupported kernel version: {version!r}")
    major, minor, patch, rc = match.groups()
    return (int(major), int(minor), int(patch or 0), int(rc is None), int(rc or 0))


def version_status(version: str | None) -> str:
    if not version:
        return "base version not identified"
    candidate_key = kernel_version_key(version)
    baseline_key = kernel_version_key(BASELINE)
    comparison = (candidate_key > baseline_key) - (candidate_key < baseline_key)
    if comparison > 0:
        return "newer than base — review signal only"
    if comparison < 0:
        return "older than base"
    return "same upstream base"


def cachyos_base_version(release: dict) -> str | None:
    body = release.get("body") or ""
    match = re.search(
        r"\bBased on Linux\s+(v?\d+\.\d+(?:\.\d+)?(?:-rc\d+)?)",
        body,
        re.IGNORECASE,
    )
    return match.group(1).removeprefix("v") if match else None


def surface_branch(version: str, lane: str) -> str:
    match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.\d+)?(?:-rc\d+)?", version)
    if not match:
        raise ValueError(f"unsupported kernel version: {version!r}")
    suffix = "-surface" if lane == "stable" else "-surface-devel"
    return f"v{match.group(1)}.{match.group(2)}{suffix}"


def markdown_cell(value: object) -> str:
    return (
        str(value)
        .replace("\\", r"\\")
        .replace("&", "&amp;")
        .replace("|", r"\|")
        .replace("`", r"\`")
        .replace("[", r"\[")
        .replace("]", r"\]")
        .replace("(", r"\(")
        .replace(")", r"\)")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def github_url(repository: str, path: str) -> str:
    return f"https://github.com/{repository}/{path}"


def fetch_json(url: str, *, missing_ok: bool = False) -> dict | list | None:
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "PsyCachy-kernel-update-watch",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        if missing_ok and error.code == 404:
            return None
        raise RuntimeError(f"request failed: {url} returned HTTP {error.code}") from error
    except (URLError, TimeoutError, json.JSONDecodeError) as error:
        raise RuntimeError(f"request failed: {url}: {error}") from error


def required_dict(payload: object, source: str) -> dict:
    if not isinstance(payload, dict):
        raise RuntimeError(f"invalid response from {source}: expected JSON object")
    return payload


def kernel_release(payload: object, moniker: str) -> dict:
    data = required_dict(payload, KERNEL_RELEASES)
    releases = data.get("releases")
    if not isinstance(releases, list):
        raise RuntimeError(f"invalid response from {KERNEL_RELEASES}: missing releases")
    for item in releases:
        if isinstance(item, dict) and item.get("moniker") == moniker:
            released = item.get("released") or {}
            version = str(item.get("version", ""))
            kernel_version_key(version)
            version_path = quote(version.removeprefix("v"), safe=".-")
            if moniker == "stable":
                major = version_path.split(".", 1)[0]
                url = f"https://cdn.kernel.org/pub/linux/kernel/v{major}.x/ChangeLog-{version_path}"
            else:
                url = (
                    "https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/"
                    f"tag/?h=v{version_path}"
                )
            return {
                "version": version,
                "date": str(released.get("isodate", "unknown")),
                "url": url,
            }
    raise RuntimeError(f"kernel.org did not report a {moniker} release")


def latest_cachyos_release(payload: object) -> dict:
    if not isinstance(payload, list):
        raise RuntimeError(f"invalid response from {CACHYOS_RELEASES}: expected JSON array")
    releases = [
        release
        for release in payload
        if isinstance(release, dict) and not release.get("draft", False)
    ]
    if not releases:
        raise RuntimeError("CachyOS published no releases")
    release = max(releases, key=lambda item: item.get("published_at") or "")
    tag = str(release.get("tag_name", ""))
    if not re.fullmatch(r"[A-Za-z0-9._+-]+", tag):
        raise RuntimeError("CachyOS release has an invalid tag name")

    assets = release.get("assets") or []
    archive = next(
        (
            asset
            for asset in assets
            if isinstance(asset, dict) and str(asset.get("name", "")).endswith(".tar.gz")
        ),
        None,
    )
    signature = next(
        (
            asset
            for asset in assets
            if isinstance(asset, dict) and str(asset.get("name", "")).endswith(".tar.gz.asc")
        ),
        None,
    )
    return {
        "tag": tag,
        "base": cachyos_base_version(release),
        "published": str(release.get("published_at") or "unknown"),
        "url": github_url("CachyOS/linux", f"releases/tag/{quote(tag, safe='._+-')}"),
        "archive": archive.get("name") if archive else None,
        "archive_digest": archive.get("digest") if archive else None,
        "signature": signature.get("name") if signature else None,
    }


def surface_commit(fetch, version: str, lane: str) -> dict:
    branch = surface_branch(version, lane)
    payload = fetch(SURFACE_KERNEL_API + quote(branch, safe="-"), missing_ok=True)
    if payload is None:
        return {"lane": lane, "branch": branch, "commit": None}
    branch_data = required_dict(payload, f"linux-surface/kernel {branch}")
    commit = required_dict(branch_data.get("commit"), f"linux-surface/kernel {branch} commit")
    sha = str(commit.get("sha", ""))
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise RuntimeError(f"invalid commit hash for linux-surface/kernel {branch}")
    details = commit.get("commit") or {}
    committer = details.get("committer") or {}
    return {
        "lane": lane,
        "branch": branch,
        "sha": sha,
        "date": str(committer.get("date") or "unknown"),
        "title": str(details.get("message") or "no commit message").splitlines()[0],
        "url": github_url("linux-surface/kernel", f"commit/{sha}"),
    }


def surface_patch_head(fetch) -> dict:
    payload = required_dict(fetch(SURFACE_PATCHES_API), SURFACE_PATCHES_API)
    sha = str(payload.get("sha", ""))
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise RuntimeError("invalid commit hash for linux-surface/linux-surface")
    details = payload.get("commit") or {}
    committer = details.get("committer") or {}
    return {
        "sha": sha,
        "date": str(committer.get("date") or "unknown"),
        "title": str(details.get("message") or "no commit message").splitlines()[0],
        "url": github_url("linux-surface/linux-surface", f"commit/{sha}"),
    }


def collect_snapshot(fetch=fetch_json) -> dict:
    releases = fetch(KERNEL_RELEASES)
    stable = kernel_release(releases, "stable")
    mainline = kernel_release(releases, "mainline")
    cachyos = latest_cachyos_release(fetch(CACHYOS_RELEASES))
    return {
        "generated": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "stable": stable,
        "mainline": mainline,
        "cachyos": cachyos,
        "surface": [
            surface_commit(fetch, stable["version"], "stable"),
            surface_commit(fetch, stable["version"], "stable-devel"),
            surface_commit(fetch, mainline["version"], "mainline-devel"),
        ],
        "surface_patch_head": surface_patch_head(fetch),
    }


def render_report(snapshot: dict) -> str:
    stable = snapshot["stable"]
    mainline = snapshot["mainline"]
    cachyos = snapshot["cachyos"]
    lines = [
        "# Kernel update discovery (read-only)",
        "",
        f"Checked: `{markdown_cell(snapshot['generated'])}`",
        "",
        "## Running candidate baseline",
        "",
        f"- **Purwa PDC**, upstream-stable base **Linux {BASELINE}** plus platform patches.",
        "- A newer version or Surface branch is a review signal, not a promotion or replacement.",
        "",
        "## Kernel source signals",
        "",
        "| Source | Latest public signal | Compared with running base |",
        "|---|---|---|",
        (
            f"| [kernel.org stable]({markdown_cell(stable['url'])}) "
            f"| `{markdown_cell(stable['version'])}` ({markdown_cell(stable['date'])}) "
            f"| {markdown_cell(version_status(stable['version']))} |"
        ),
        (
            f"| [kernel.org mainline]({markdown_cell(mainline['url'])}) "
            f"| `{markdown_cell(mainline['version'])}` ({markdown_cell(mainline['date'])}) "
            f"| {markdown_cell(version_status(mainline['version']))} |"
        ),
        (
            f"| [CachyOS Linux]({markdown_cell(cachyos['url'])}) "
            f"| `{markdown_cell(cachyos['tag'])}`; base "
            f"`{markdown_cell(cachyos['base'] or 'not identified')}` "
            f"({markdown_cell(cachyos['published'])}) "
            f"| {markdown_cell(version_status(cachyos['base']))} |"
        ),
        "",
        "CachyOS source metadata: "
        f"archive `{markdown_cell(cachyos['archive'] or 'not listed')}`; "
        f"detached signature `{markdown_cell(cachyos['signature'] or 'not listed')}`; "
        f"API-advertised digest `{markdown_cell(cachyos['archive_digest'] or 'not listed')}`. "
        "None of these assets or signatures is downloaded or verified here.",
        "",
        "## Linux Surface branch signals",
        "",
        "| Lane | Branch | Latest branch tip |",
        "|---|---|---|",
    ]
    for item in snapshot["surface"]:
        if not item.get("sha"):
            tip = "branch not found"
        else:
            tip = (
                f"[`{item['sha'][:12]}`]({item['url']}) "
                f"({markdown_cell(item['date'])}; "
                f"{markdown_cell(item['title'])})"
            )
        lines.append(
            f"| {markdown_cell(item['lane'])} | `{markdown_cell(item['branch'])}` | {tip} |"
        )
    patch_head = snapshot["surface_patch_head"]
    lines.extend(
        [
            "",
            "Linux Surface patch-list repository `master`: "
            f"[`{patch_head['sha'][:12]}`]({patch_head['url']}) "
            f"({markdown_cell(patch_head['date'])}; "
            f"{markdown_cell(patch_head['title'])}).",
            "",
            "## Review limits",
            "",
            "- This polls public release/branch metadata only. It does not download source, "
            "verify signatures, diff or apply patches, resolve Kconfig, build packages, or test hardware.",
            "- Linux Surface changes may target other Surface models and architectures; no SP12 "
            "or ARM64 compatibility is inferred.",
            f"- The comparison base is fixed at Linux {BASELINE}; update it after an owner-approved "
            "change to the running candidate.",
            "- The workflow reads no private manifests, packages, firmware, keys, or secrets. "
            "It creates no PRs/issues/releases, writes no branches, and promotes nothing.",
            "- No source artifacts are redistributed; public publishing rights are not established.",
            "- Successful scheduled runs do not send a release notification by themselves. "
            "Review this workflow's Actions run summary; no previous-run state is stored.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="write the Markdown report to this path (default: stdout)")
    args = parser.parse_args()
    try:
        report = render_report(collect_snapshot())
    except (RuntimeError, ValueError) as error:
        print(f"kernel update watch failed: {error}", file=sys.stderr)
        return 1
    if args.output:
        with open(args.output, "w", encoding="utf-8") as output:
            output.write(report)
    else:
        print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
