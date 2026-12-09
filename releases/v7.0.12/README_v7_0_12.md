# Iconik Storage Locator v7.0.12

This packaging release adds reliable installed-version metadata for Mikey's Sweet Suite Desktop. Lookup behavior is unchanged.

* New Mac arm64 GUI ZIP: real `7.0.12` bundle versions, stable identifier `com.michaelbrandonfalk.iconik-locator`, signed metadata and `app-version.json` beside the executable.
* New Linux x64 portable archive: `7.0.12` marker beside the executable.
* Existing Windows x64 GUI ZIP and Linux x64 DEB remain at `7.0.11`; their native version metadata is already correct. Those release files are not rebuilt or replaced.
* `sweet-suite-release.json` lists verified GUI downloads with individual versions and SHA-256 hashes. CLI-only packages are excluded.
* Future desktop builds derive package fields and portable markers from the canonical source version. The Pages workflow checks the manifest against final public artifacts before deploying it.

Detection identities, legacy Mac aliases, exact layouts, and the repeatable release process are documented in `sweet_suite_integration.md`.

Native verification workflow: https://github.com/MichaelBrandonFalk/iconik-locator/actions/runs/48187203751

The Windows package is portable and has no installer/uninstall-registry identity. Linux's installed DEB package name remains `iconik-locator`. Old Mac packages had changing, filename-derived IDs and version `0.0.0`; the new stable Mac ID is an explicit migration with documented legacy aliases.
