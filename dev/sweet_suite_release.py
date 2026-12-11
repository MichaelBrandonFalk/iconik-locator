"""Verify public GUI artifacts, then generate the Sweet Suite release manifest.

Requires pefile for Windows resource inspection and ar/tar for DEB inspection.
Cached artifacts are reused only when their hash matches GitHub's published digest.
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import urllib.parse
import urllib.request
import zipfile

from release_metadata import APP_ID, DEB_PACKAGE, MAC_BUNDLE_ID, NAME

REPOSITORY = "MichaelBrandonFalk/iconik-locator"
SEMVER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)\Z")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_manifest(manifest):
    require(manifest.get("schemaVersion") == 1, "Unsupported schema")
    require(manifest.get("appId") == APP_ID and manifest.get("name") == NAME, "Wrong app identity")
    require(bool(manifest.get("downloads")), "No verified GUI downloads")
    seen = set()
    for record in manifest["downloads"]:
        require(bool(SEMVER.fullmatch(record["version"])) and record["version"] != "0.0.0", "Invalid version")
        require(record["os"] in ("macos", "windows", "linux"), "Invalid OS")
        require(record["arch"] in ("arm64", "x64", "universal"), "Invalid architecture")
        require(record["format"] in ("zip", "dmg", "exe", "deb", "appimage", "tar.gz"), "Invalid format")
        require(bool(re.fullmatch("[0-9a-f]{64}", record["sha256"])), "Invalid SHA-256")
        url = urllib.parse.urlsplit(record["url"])
        require(url.scheme == "https" and url.netloc == "github.com" and not url.query and not url.fragment,
                "Expected a direct public HTTPS GitHub release asset")
        require(url.path.startswith(f"/{REPOSITORY}/releases/download/"), "Wrong download repository")
        require(url.path.endswith("." + record["format"]), "Format does not match URL")
        key = (record["os"], record["arch"], record["format"], record.get("variant"))
        require(key not in seen, "Duplicate OS/architecture/format/edition")
        seen.add(key)


def marker(data, version):
    require(json.loads(data) == {"appId": APP_ID, "version": version}, "Portable version marker mismatch")


def binary_arch(data, kind):
    if kind == "mach":
        require(data[:4] == b"\xcf\xfa\xed\xfe", "Expected a thin 64-bit Mach-O GUI executable")
        return {0x100000C: "arm64", 0x1000007: "x64"}.get(struct.unpack_from("<I", data, 4)[0])
    require(data[:6] == b"\x7fELF\x02\x01", "Expected a 64-bit little-endian ELF GUI executable")
    return {62: "x64", 183: "arm64"}.get(struct.unpack_from("<H", data, 18)[0])


def deb_member(path, archive, member):
    # Read only named files; never extract an untrusted archive onto the filesystem.
    args = ["tar", "-xOf", "-", member]
    if sys.platform == "linux":
        # GNU tar cannot auto-detect compressed archives received through stdin.
        flags = {".zst": "--zstd", ".xz": "--xz", ".gz": "--gzip", ".bz2": "--bzip2"}
        for suffix, flag in flags.items():
            if archive.endswith(suffix):
                args.insert(1, flag)
                break
    with subprocess.Popen(["ar", "-p", str(path), archive], stdout=subprocess.PIPE) as source:
        result = subprocess.run(args, stdin=source.stdout, capture_output=True)
        source.stdout.close()
        require(result.returncode == 0, result.stderr.decode(errors="replace"))
        require(source.wait() == 0, "DEB archive read failed")
    return result.stdout


def inspect_artifact(path, record):
    version, os_name, arch, fmt = (record[k] for k in ("version", "os", "arch", "format"))
    if os_name == "macos" and fmt == "zip":
        with zipfile.ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.endswith(".app/Contents/Info.plist")]
            require(len(names) == 1, "Expected one full GUI .app (CLI-only ZIPs are excluded)")
            info = plistlib.loads(archive.read(names[0]))
            require(info.get("CFBundleIdentifier") == MAC_BUNDLE_ID, "Unstable or legacy Mac bundle identity")
            require(info.get("CFBundleShortVersionString") == version and info.get("CFBundleVersion") == version,
                    "Mac installed version does not match release version")
            base = names[0].removesuffix("Info.plist")
            executable = base + "MacOS/" + info["CFBundleExecutable"]
            require(binary_arch(archive.read(executable), "mach") == arch, "Mac architecture mismatch")
            marker(archive.read(base + "Resources/app-version.json"), version)
        return {"bundleId": MAC_BUNDLE_ID, "displayName": info["CFBundleDisplayName"], "installedVersion": version,
                "versionSource": "CFBundleShortVersionString", "executable": executable,
                "portableMarker": base + "Resources/app-version.json"}
    if os_name == "windows" and fmt == "zip":
        import pefile
        with zipfile.ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.endswith(".exe") and "/_internal/" not in n]
            require(len(names) == 1 and PurePosixPath(names[0]).name.startswith("Iconik Locator "),
                    "Expected the full Windows GUI package, not a CLI ZIP")
            exe = names[0]
            pe = pefile.PE(data=archive.read(exe))
            require({0x8664: "x64", 0xAA64: "arm64"}.get(pe.FILE_HEADER.Machine) == arch, "Windows architecture mismatch")
            strings = {}
            for group in pe.FileInfo:
                for item in group:
                    for table in getattr(item, "StringTable", []):
                        strings.update({k.decode(): v.decode() for k, v in table.entries.items()})
            require(strings.get("ProductVersion") == version and strings.get("FileVersion") == version,
                    "Windows executable version mismatch")
            require(strings.get("ProductName") == "Iconik Storage Locator", "Windows product identity changed")
            marker_path = str(PurePosixPath(exe).parent / "app-version.json")
            has_marker = marker_path in archive.namelist()
            if has_marker:
                marker(archive.read(marker_path), version)
            else:
                require(version == "7.0.11", "New Windows portable packages must include app-version.json")
        return {"displayName": strings["ProductName"], "installedVersion": version, "versionSource": "PE ProductVersion",
                "executable": exe, "portableMarker": marker_path if has_marker else None,
                "uninstallRegistry": None, "packageKind": "portable GUI; no installer identity exists"}
    if os_name == "linux" and fmt == "tar.gz":
        with tarfile.open(path) as archive:
            base = f"iconik-locator-{version}"
            executable = base + "/" + base
            require(binary_arch(archive.extractfile(executable).read(), "elf") == arch, "Linux architecture mismatch")
            marker_path = base + "/app-version.json"
            marker(archive.extractfile(marker_path).read(), version)
        return {"displayName": NAME, "installedVersion": version, "versionSource": "app-version.json",
                "executable": executable, "portableMarker": marker_path}
    if os_name == "linux" and fmt == "deb":
        members = subprocess.check_output(["ar", "-t", str(path)], text=True).splitlines()
        control = next(n for n in members if n.startswith("control.tar"))
        data = next(n for n in members if n.startswith("data.tar"))
        fields = dict(line.split(": ", 1) for line in deb_member(path, control, "./control").decode().splitlines() if ": " in line)
        require(fields["Package"] == DEB_PACKAGE, "DEB package identity changed")
        require(fields["Version"].split("-", 1)[0] == version, "DEB installed version mismatch")
        require({"amd64": "x64", "arm64": "arm64"}.get(fields["Architecture"]) == arch, "DEB architecture mismatch")
        desktop = deb_member(path, data, "./usr/share/applications/iconik-locator.desktop").decode()
        require("Name=Iconik Locator\n" in desktop, "DEB desktop identity changed")
        executable = f"/opt/iconik-locator/iconik-locator-{version}"
        require(f"Exec={executable}\n" in desktop, "DEB launcher executable mismatch")
        require(binary_arch(deb_member(path, data, "." + executable), "elf") == arch, "DEB executable architecture mismatch")
        return {"packageId": fields["Package"], "displayName": NAME, "installedVersion": fields["Version"],
                "versionSource": "dpkg package database", "executable": executable}
    raise ValueError("Unsupported GUI artifact type")


def verify_public_artifact(record, cache, releases):
    url = record["url"]
    parts = urllib.parse.urlsplit(url).path.split("/")
    tag, filename = parts[-2:]
    require(tag == "v" + record["version"], "Release tag/version mismatch")
    if tag not in releases:
        request = urllib.request.Request(f"https://api.github.com/repos/{REPOSITORY}/releases/tags/{tag}",
                                         headers={"User-Agent": "IconikLocator-release-verifier"})
        with urllib.request.urlopen(request, timeout=60) as response:
            releases[tag] = json.load(response)
    release = releases[tag]
    require(not release["draft"] and not release["prerelease"], "Manifest requires final public releases")
    asset = next(a for a in release["assets"] if a["name"] == filename)
    require(asset["browser_download_url"] == url and asset["state"] == "uploaded", "Not a final direct release URL")
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as response:
        require(response.status == 200, "Download is not public/live")
    path = cache / tag / filename
    published_digest = (asset.get("digest") or "").removeprefix("sha256:")
    digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
    if digest != published_digest or not published_digest:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".partial")
        with urllib.request.urlopen(url, timeout=120) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output)
        digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
        require(not published_digest or digest == published_digest, "Published asset digest mismatch")
        temporary.replace(path)
    require(path.stat().st_size == asset["size"], "Published asset size mismatch")
    metadata = inspect_artifact(path, record)
    return dict(record, sha256=digest), {"filename": filename, "url": url, "sha256": digest, "metadata": metadata}


def generate(plan, cache):
    # Validate all routing fields before making any network requests.
    validate_manifest({"schemaVersion": 1, "appId": APP_ID, "name": NAME,
                       "downloads": [dict(r, sha256="a" * 64) for r in plan]})
    records, evidence, releases = [], [], {}
    for record in plan:
        verified, report = verify_public_artifact(record, cache, releases)
        records.append(verified)
        evidence.append(report)
    manifest = {"schemaVersion": 1, "appId": APP_ID, "name": NAME, "downloads": records}
    validate_manifest(manifest)
    return manifest, evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=Path("downloads"))
    parser.add_argument("--output", type=Path, default=Path("sweet-suite-release.json"))
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    manifest, evidence = generate(json.loads(args.plan.read_text()), args.cache)
    args.evidence.parent.mkdir(parents=True, exist_ok=True)
    args.evidence.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    # Do not replace a working manifest until every selected artifact passed verification.
    temporary = args.output.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(args.output)
    print(f"Verified {len(manifest['downloads'])} public GUI downloads: {args.output}")


if __name__ == "__main__":
    main()
