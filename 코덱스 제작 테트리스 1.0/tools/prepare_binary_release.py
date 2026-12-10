"""Assemble native CI artifacts, checksums and their build/smoke provenance."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from version import APP_VERSION
from tools.package_source import package_source


ROOT = Path(__file__).resolve().parents[1]
TARGETS = {
    "windows-x86_64": f"Tetris-{APP_VERSION}.exe",
    "ubuntu-x86_64": f"Tetris-{APP_VERSION}-Ubuntu-x86_64",
}


def assemble(artifacts: Path, source_commit: str, run_url: str) -> None:
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    reports = {}
    for target, name in TARGETS.items():
        report_path = artifacts / "artifacts" / f"smoke-{target}.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if (report.get("success") is not True or report.get("frozen") is not True
                or report.get("app_version") != APP_VERSION):
            raise ValueError(f"Native executable smoke check did not pass: {target}")
        binary = artifacts / "dist" / name
        data = binary.read_bytes()
        if not 0 < len(data) < 100 * 1024 * 1024:
            raise ValueError(f"Invalid executable size for GitHub: {name}")
        if target.startswith("windows"):
            pe = struct.unpack_from("<I", data, 0x3C)[0]
            valid = (data[:2] == b"MZ" and data[pe:pe + 4] == b"PE\0\0"
                     and struct.unpack_from("<H", data, pe + 4)[0] == 0x8664)
        else:
            valid = (data[:6] == b"\x7fELF\x02\x01"
                     and struct.unpack_from("<H", data, 18)[0] == 62)
        if not valid:
            raise ValueError(f"Not the expected native x86-64 executable: {name}")
        licenses = artifacts / "dist" / "THIRD_PARTY_LICENSES" / target
        if not (licenses / "COMPONENTS.json").is_file():
            raise ValueError(f"Missing dependency notices: {target}")
        if any(path.is_symlink() for path in licenses.rglob("*")):
            raise ValueError("Dependency notices must not contain symlinks")
        shutil.copy2(binary, dist / name)
        (dist / name).chmod(0o755 if target.startswith("ubuntu") else 0o644)
        destination = dist / "THIRD_PARTY_LICENSES" / target
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(licenses, destination)
        reports[target] = report

    source_zip = package_source()
    published = [dist / name for name in TARGETS.values()] + [source_zip]
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in published}
    (dist / "SHA256SUMS.txt").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in sorted(hashes.items())),
        encoding="utf-8",
    )
    (dist / "BUILD_INFO.json").write_text(json.dumps({
        "app_version": APP_VERSION,
        "source_commit": source_commit,
        "workflow_run": run_url,
        "targets": {"windows-x86_64": "Windows 10/11 x64",
                    "ubuntu-x86_64": "Ubuntu 22.04+ x86-64 desktop"},
        "sha256": hashes,
        "smoke_reports": reports,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared {len(published)} release files and native smoke reports in {dist}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--run-url", required=True)
    arguments = parser.parse_args()
    assemble(arguments.artifacts, arguments.source_commit, arguments.run_url)
