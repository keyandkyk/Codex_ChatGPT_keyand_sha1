"""Build a self-contained, windowed Windows executable with version metadata."""

from __future__ import annotations

import os
from pathlib import Path
import sys

from version import APP_VERSION


def main() -> int:
    if sys.platform != "win32":
        raise SystemExit("Build this Windows EXE on Windows.")

    try:
        import PyInstaller.__main__
        from PyInstaller.utils.win32.versioninfo import (
            FixedFileInfo, StringFileInfo, StringStruct, StringTable,
            VarFileInfo, VarStruct, VSVersionInfo,
        )
    except ImportError:
        raise SystemExit("Install build tools: python -m pip install -r requirements-build.txt")

    root = Path(__file__).resolve().parent
    audio_dir = root / "assets" / "audio"
    license_file = root / "LICENSE"
    if not license_file.is_file():
        license_file = root.parent / "LICENSE"
    if not audio_dir.is_dir() or not license_file.is_file():
        raise SystemExit("The audio assets and GPL-3.0 LICENSE must accompany the source.")
    build_dir = root / "build"
    build_dir.mkdir(exist_ok=True)
    os.environ["PYINSTALLER_CONFIG_DIR"] = str(build_dir / "cache")
    parts = tuple(int(part) for part in APP_VERSION.split("."))
    if len(parts) > 4 or any(not 0 <= part <= 65535 for part in parts):
        raise SystemExit("APP_VERSION must have 1 to 4 integers between 0 and 65535.")
    numeric_version = parts + (0,) * (4 - len(parts))
    exe_name = f"Tetris-{APP_VERSION}"
    version_info = VSVersionInfo(
        ffi=FixedFileInfo(
            filevers=numeric_version,
            prodvers=numeric_version,
            mask=0x3F,
            flags=0x0,
            OS=0x40004,
            fileType=0x1,
            subtype=0x0,
            date=(0, 0),
        ),
        kids=[
            StringFileInfo([
                StringTable("040904B0", [
                    StringStruct("FileDescription", f"Tetris {APP_VERSION}"),
                    StringStruct("FileVersion", APP_VERSION),
                    StringStruct("InternalName", "Tetris"),
                    StringStruct("OriginalFilename", f"{exe_name}.exe"),
                    StringStruct("ProductName", "Tetris"),
                    StringStruct("ProductVersion", APP_VERSION),
                ]),
            ]),
            VarFileInfo([VarStruct("Translation", [1033, 1200])]),
        ],
    )
    version_file = build_dir / "version_info.txt"
    version_file.write_text(str(version_info), encoding="utf-8")
    PyInstaller.__main__.run([
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--noupx",
        "--name", exe_name,
        "--version-file", str(version_file),
        "--distpath", str(root / "dist"),
        "--workpath", str(build_dir / "pyinstaller"),
        "--specpath", str(build_dir),
        "--add-data", f"{audio_dir}{os.pathsep}assets/audio",
        "--add-data", f"{license_file}{os.pathsep}.",
        str(root / "main.py"),
    ])
    print(f"Built: {root / 'dist' / (exe_name + '.exe')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
