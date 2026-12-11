"""Installed identity and version metadata shared by desktop builders."""

import json
from pathlib import Path
import plistlib
import re
import sys

from iconik_locator import VERSION

APP_ID = "iconik-locator"
NAME = "Iconik Locator"
MAC_BUNDLE_ID = "com.michaelbrandonfalk.iconik-locator"
DEB_PACKAGE = "iconik-locator"


def release_version():
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", VERSION) or VERSION == "0.0.0":
        raise ValueError("A real MAJOR.MINOR.PATCH release version is required")
    return VERSION


def write_portable_version(directory):
    marker = Path(directory) / "app-version.json"
    marker.write_text(json.dumps({"appId": APP_ID, "version": release_version()}, indent=2) + "\n", encoding="utf-8")


def stamp_mac(bundle):
    bundle = Path(bundle)
    path = bundle / "Contents/Info.plist"
    with path.open("rb") as source:
        info = plistlib.load(source)
    info.update(CFBundleIdentifier=MAC_BUNDLE_ID, CFBundleName=NAME, CFBundleDisplayName=NAME,
                CFBundleShortVersionString=release_version(), CFBundleVersion=release_version())
    with path.open("wb") as output:
        plistlib.dump(info, output)
    resources = bundle / "Contents/Resources"
    resources.mkdir(exist_ok=True)
    write_portable_version(resources)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--version":
        print(release_version())
    elif len(sys.argv) == 3 and sys.argv[1] == "--stamp-mac":
        stamp_mac(sys.argv[2])
    else:
        raise SystemExit("Use --version or --stamp-mac BUNDLE")
