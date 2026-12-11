import copy
import io
import json
from pathlib import Path
import plistlib
import sys
import shutil
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dev"))
import release_metadata as metadata
import sweet_suite_release as suite


class ReleaseTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ar") and shutil.which("tar"), "Requires native archive tools")
    def test_compressed_deb_member_is_read_from_pipe(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = b"Package: iconik-locator\nVersion: 7.0.11\n"
            control = root / "control.tar.xz"
            with tarfile.open(control, "w:xz") as archive:
                info = tarfile.TarInfo("./control")
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
            package = root / "test.deb"
            subprocess.run(["ar", "rcS", package.name, control.name], cwd=root, check=True, capture_output=True)
            self.assertEqual(suite.deb_member(package, control.name, "./control"), payload)

    def manifest(self):
        return {"schemaVersion": 1, "appId": "iconik-locator", "name": "Iconik Locator", "downloads": [
            {"version": "7.0.11", "os": "windows", "arch": "x64", "format": "zip", "sha256": "a" * 64,
             "url": "https://github.com/MichaelBrandonFalk/iconik-locator/releases/download/v7.0.11/gui.zip"}]}

    def test_schema_allows_independent_versions(self):
        manifest = self.manifest()
        second = dict(manifest["downloads"][0], os="macos", arch="arm64", version="7.0.12")
        manifest["downloads"].append(second)
        suite.validate_manifest(manifest)

    def test_invalid_and_duplicate_manifest_records_fail(self):
        for key, value in (("version", "0.0.0"), ("version", "v7.0.12"), ("sha256", "placeholder"),
                           ("os", "mint"), ("arch", "amd64"), ("url", "http://example.com/app.zip")):
            manifest = self.manifest()
            manifest["downloads"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                suite.validate_manifest(manifest)
        manifest = self.manifest()
        manifest["downloads"].append(copy.deepcopy(manifest["downloads"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            suite.validate_manifest(manifest)

    def test_mac_stamping_keeps_executable_and_sets_installed_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / "Iconik Locator 7.0.12_arm64.app"
            (bundle / "Contents/MacOS").mkdir(parents=True)
            path = bundle / "Contents/Info.plist"
            path.write_bytes(plistlib.dumps({"CFBundleExecutable": "legacy-versioned-name", "CFBundleShortVersionString": "0.0.0"}))
            metadata.stamp_mac(bundle)
            info = plistlib.loads(path.read_bytes())
            self.assertEqual(info["CFBundleExecutable"], "legacy-versioned-name")
            self.assertEqual(info["CFBundleIdentifier"], "com.michaelbrandonfalk.iconik-locator")
            self.assertEqual(info["CFBundleShortVersionString"], metadata.VERSION)
            self.assertEqual(info["CFBundleVersion"], metadata.VERSION)
            self.assertEqual(json.loads((bundle / "Contents/Resources/app-version.json").read_text()),
                             {"appId": "iconik-locator", "version": metadata.VERSION})

    def test_cli_archive_cannot_be_listed_as_mac_gui(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cli.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("iconik_locator_arm64", "CLI only")
            with self.assertRaisesRegex(ValueError, "full GUI"):
                suite.inspect_artifact(path, {"version": "7.0.12", "os": "macos", "arch": "arm64", "format": "zip"})

    def test_placeholder_source_version_rejected(self):
        with patch.object(metadata, "VERSION", "0.0.0"), self.assertRaises(ValueError):
            metadata.release_version()

    def test_marker_must_match_both_app_and_version(self):
        with self.assertRaises(ValueError):
            suite.marker(json.dumps({"appId": "another-app", "version": "7.0.12"}), "7.0.12")
