# Sweet Suite Integration

App ID: `iconik-locator`

Manifest: https://michaelbrandonfalk.github.io/iconik-locator/sweet-suite-release.json

Catalog: https://michaelbrandonfalk.github.io/iconik-locator/

There is one GUI edition. Do not infer a global version from the latest GitHub tag: each manifest record carries the version of that exact OS, architecture, and format. No Sweet Suite installer, reader, or updater is included here.

## Package Identities

| Package | Installed identity and display name | Version detection |
| --- | --- | --- |
| Mac arm64 ZIP, 7.0.12 onward | `CFBundleIdentifier=com.michaelbrandonfalk.iconik-locator`; `CFBundleName` and `CFBundleDisplayName` are `Iconik Locator` | Both `CFBundleShortVersionString` and `CFBundleVersion` equal the canonical release version. |
| Windows x64 GUI ZIP, 7.0.11 | Portable executable `Iconik Locator 7.0.11/Iconik Locator 7.0.11.exe`; PE `ProductName=Iconik Storage Locator` | PE `ProductVersion=7.0.11` and `FileVersion=7.0.11`. There is no installer, ProductCode, UpgradeCode, uninstall key, registry DisplayName, or registry DisplayVersion to retain. Do not require an uninstall entry to detect this portable build. |
| Linux x64 DEB, 7.0.11 | DEB `Package=iconik-locator`; desktop ID `iconik-locator.desktop`; menu name `Iconik Locator` | The dpkg database records `Version=7.0.11`. Executable `/opt/iconik-locator/iconik-locator-7.0.11`. |
| Linux x64 portable TAR.GZ, 7.0.12 | Folder and executable `iconik-locator-7.0.12/iconik-locator-7.0.12` | Adjacent `app-version.json`; no dpkg registration for the portable archive. |

Windows 7.0.11 and the DEB 7.0.11 already have correct native version metadata. Their public URLs and bytes are preserved. A new Mac and Linux portable build uses 7.0.12 because their old installed metadata was missing or incorrect. The archive filename and real executable architecture are verified, rather than guessed from the release tag.

## Legacy Recognition

The old Mac builder used its versioned filename as the bundle identifier, including spaces and underscores. No valid stable bundle ID existed to retain. The new valid ID above is an explicit migration; Sweet Suite should also recognize these observed legacy names and identifiers:

* `Iconik Locator_arm64` (`Iconik Locator_arm64.app`), versions 7.0.0 through 7.0.4. The local 7.0.3 archive was inspected; that version has no public GitHub release.
* `Iconik Locator 7.0.5_arm64`, `Iconik Locator 7.0.6_arm64`, `Iconik Locator 7.0.7_arm64`, `Iconik Locator 7.0.8_arm64`, `Iconik Locator 7.0.9_arm64`, `Iconik Locator 7.0.10_arm64`, and `Iconik Locator 7.0.11_arm64` (with `.app` on disk).

For all those inspected Mac packages, `CFBundleShortVersionString` is `0.0.0` and `CFBundleVersion` is absent. For the versioned legacy filenames, recognize the real version from the filename; do not treat `0.0.0` as a real release. The unversioned 7.0.0-7.0.4 names cannot identify their exact installed patch version by filename or native plist alone. Preserve their files and report the installed version as unknown unless additional evidence is available.

Additional display aliases: `Iconik Storage Locator` (window title and Windows PE ProductName), `Iconik Locator` (catalog/menu/bundle name). Windows 7.0.11 has no `app-version.json`, but its executable version resources identify it accurately. The old Linux portable 7.0.11 folder/executable is `iconik-locator-7.0.11`; it has no marker or installed OS package metadata.

Mac `.app` filenames remain versioned as requested. The new bundle ID is stable across future releases. Replacing or relocating an existing versioned `.app` is the launcher's installation behavior, not functionality added to this app.

## Portable Markers

New portable builds use this exact marker:

```json
{"appId": "iconik-locator", "version": "7.0.12"}
```

* Mac: `Iconik Locator 7.0.12_arm64.app/Contents/Resources/app-version.json`, beside the bundle executable.
* Linux archive: `iconik-locator-7.0.12/app-version.json`, beside `iconik-locator-7.0.12`.
* Future Windows builds: `Iconik Locator <version>/app-version.json`, beside `Iconik Locator <version>.exe` and `_internal/`. The unchanged 7.0.11 archive is the documented legacy exception.
* Future DEB builds also carry the marker inside `/opt/iconik-locator`; dpkg remains their authoritative installed metadata. `Package=iconik-locator` is retained.

## Release Process

`dev/iconik_locator.py:VERSION` is the canonical `MAJOR.MINOR.PATCH` source for each new build. `dev/release_metadata.py` validates it and stamps Mac plist fields and portable markers. Windows version resources and DEB Version derive from the same value. Never write `0.0.0` as a placeholder.

1. Bump the canonical version only for packages that need a new build; retain already-correct public packages.
2. Build Mac with `dev/build.sh`; the script stamps metadata, then signs and verifies the finished bundle before creating the ZIP.
3. Dispatch `build-desktop.yml` with `target=all` for new Windows/DEB/portable builds, or `target=linux-portable` when retaining the current Windows and DEB. The latter also verifies the retained Windows PE fields through native Windows VersionInfo and installs/queries/runs the retained DEB on Ubuntu 22.04.
4. Publish final release artifacts under a new immutable version tag. Never replace previously published installer bytes. Keep the GUI filenames distinct from CLI-only `iconik_locator_arm64.zip` or raw CLI executables.
5. Update `dev/sweet-suite-downloads.json` to select the latest actual public GUI build for each OS/architecture/format. Do not list hypothetical architectures or CLI-only packages.
6. Generate the manifest only after the selected assets are public:

```sh
python -m pip install pefile==2024.8.26
python dev/sweet_suite_release.py --plan dev/sweet-suite-downloads.json --cache downloads --output sweet-suite-release.json --evidence releases/v7.0.12/verification.json
```

The verifier checks live unauthenticated URLs and public release state; computes SHA-256 from final bytes; compares it with GitHub's published asset digest; inspects Mach-O/PE/ELF architecture, package identities, installed versions, and required portable markers; excludes CLI-only ZIPs; and validates schema and duplicate records. It replaces the manifest atomically only after all records pass. Run on macOS with `ar`/`tar`, or Linux with `ar`/`tar` and zstd support for DEBs.

7. Commit the generated manifest and evidence. The Pages workflow independently repeats the public-artifact verification and blocks deployment if the manifest differs. The website publishes `sweet-suite-release.json` at its root.

## Verification Evidence

`releases/v7.0.12/verification.json` records the exact selected filenames, hashes, and inspected installed metadata. Native build/startup results are in the linked workflow in the release notes. The new Mac app was checked locally for both plist version fields, stable identity, arm64 architecture, portable marker, code signature, and both GUI tabs at two window sizes. Windows 7.0.11 is inspected and started on a native Windows runner; DEB 7.0.11 is installed, queried with dpkg, and started on Ubuntu 22.04; Linux portable 7.0.12 is built and started on Ubuntu 22.04. This checks Mint's supported base, not a manual Mint desktop installation. No live Iconik credentials are used by these tests.
