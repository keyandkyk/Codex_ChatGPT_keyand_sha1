"""Build the Ubuntu 22.04+ x86-64 single-file application on Ubuntu 22.04."""

from __future__ import annotations

from pathlib import Path
import platform
import struct
import sys

from build_support import build_options, finish_build
from version import APP_VERSION


def main() -> int:
    if sys.platform != "linux":
        raise SystemExit("Build this Ubuntu executable on Ubuntu 22.04 x86-64.")
    if struct.calcsize("P") != 8 or platform.machine().lower() not in ("amd64", "x86_64"):
        raise SystemExit("Build this Ubuntu executable with x86-64 Python.")
    release = platform.freedesktop_os_release()
    if release.get("ID") != "ubuntu" or release.get("VERSION_ID") != "22.04":
        raise SystemExit("Use Ubuntu 22.04 to retain the Ubuntu 22.04+ runtime baseline.")
    try:
        import PyInstaller.__main__
    except ImportError:
        raise SystemExit("Install build tools: python -m pip install -r requirements-build.txt") from None
    root = Path(__file__).resolve().parent
    target = "ubuntu-x86_64"
    options, notices = build_options(root, target)
    name = f"Tetris-{APP_VERSION}-Ubuntu-x86_64"
    PyInstaller.__main__.run([
        *options,
        "--name", name,
        str(root / "main.py"),
    ])
    executable = root / "dist" / name
    executable.chmod(executable.stat().st_mode | 0o111)
    finish_build(executable, notices, target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
