"""Verify the unchanged public Windows GUI package on a native Windows runner."""

import json
import os
from pathlib import Path
import subprocess
import zipfile

from sweet_suite_release import verify_public_artifact


def main():
    root = Path(__file__).resolve().parent.parent
    record = next(r for r in json.loads((root / "dev/sweet-suite-downloads.json").read_text()) if r["os"] == "windows")
    _, evidence = verify_public_artifact(record, root / "downloads", {})
    path = root / "downloads" / ("v" + record["version"]) / evidence["filename"]
    folder = root / "dev/build/verify-windows"
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as archive:
        for item in archive.infolist():
            if not (folder / item.filename).resolve().is_relative_to(folder.resolve()):
                raise ValueError("Unsafe archive path")
        archive.extractall(folder)
    executable = folder / evidence["metadata"]["executable"]
    env = dict(os.environ, ICONIK_VERIFY_EXE=str(executable))
    native = subprocess.check_output([
        "powershell", "-NoProfile", "-Command",
        "(Get-Item -LiteralPath $env:ICONIK_VERIFY_EXE).VersionInfo | Select-Object ProductVersion,FileVersion,ProductName | ConvertTo-Json"
    ], env=env, text=True)
    native = json.loads(native)
    assert native["ProductVersion"] == record["version"], native
    report = root / "dev/build/windows-gui-smoke.json"
    subprocess.run([str(executable), "--smoke-test", str(report)], check=True)
    assert json.loads(report.read_text())["version"] == record["version"]
    evidence["nativeVersionInfo"] = native
    (root / "dev/build/windows-verification.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
