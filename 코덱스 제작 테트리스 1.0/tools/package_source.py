"""Create a reproducible source ZIP, including synthesized audio and GPL license."""

from __future__ import annotations

import argparse
from pathlib import Path
import runpy
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def package_source(output: Path | None = None) -> Path:
    version = runpy.run_path(str(ROOT / "version.py"))["APP_VERSION"]
    target = output or ROOT / "dist" / f"qt_tetris-{version}-source.zip"
    license_file = ROOT / "LICENSE"
    if not license_file.is_file():
        license_file = ROOT.parent / "LICENSE"
    filenames = (
        "main.py", "runtime_check.py", "tetris_engine.py", "sound_manager.py", "version.py",
        "requirements.txt", "requirements-build.txt", "run.bat", "build_exe.py",
        "build_linux.py", "build_support.py",
        "README.md", "CHANGELOG.md", ".gitignore",
    )
    files = {name: ROOT / name for name in filenames}
    for pattern in ("tests/*.py", "tools/*.py", "assets/audio/*", "licenses/**/*"):
        for path in ROOT.glob(pattern):
            if path.is_file():
                files[path.relative_to(ROOT).as_posix()] = path
    files["LICENSE"] = license_file
    for name, path in files.items():
        if not path.is_file():
            raise FileNotFoundError(f"Missing release source: {name}")
    if not any(name.endswith(".wav") for name in files):
        raise FileNotFoundError("Generate the audio assets before packaging.")

    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, path in sorted(files.items()):
            info = zipfile.ZipInfo(f"qt_tetris-{version}/{name}", (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes(), compresslevel=9)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Destination ZIP (default: dist/)")
    arguments = parser.parse_args()
    print(package_source(arguments.output))
