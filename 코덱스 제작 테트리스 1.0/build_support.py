"""Shared assets, dependency notices, and artifact checks for native builds."""

from __future__ import annotations

from importlib import metadata
import json
import os
from pathlib import Path
import shutil
import sys
import sysconfig


MAX_ARTIFACT_BYTES = 100 * 1024 * 1024
RUNTIME_DISTRIBUTIONS = (
    "PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6",
)
BUILD_DISTRIBUTIONS = ("PyInstaller", "pyinstaller-hooks-contrib")
REQUIRED_AUDIO = (
    "bgm.wav", "soft_drop.wav", "hard_drop.wav", "clear_1.wav",
    "clear_2.wav", "clear_3.wav", "clear_4.wav", "hold.wav", "CREDITS.txt",
)


def _python_license() -> Path:
    candidates = (
        Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
        Path(sys.base_prefix) / "LICENSE.txt",
        Path(sys.base_prefix) / "LICENSE",
    )
    for path in candidates:
        if path.is_file():
            return path
    raise SystemExit("Cannot locate this Python runtime's LICENSE.txt.")


def _copy_dependency_notices(root: Path, target: str) -> Path:
    destination = root / "build" / "third-party" / target
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    license_source = root / "licenses"
    if not license_source.is_dir():
        raise SystemExit("The source distribution must include licenses/.")
    shutil.copytree(license_source, destination / "license-texts")
    shutil.copy2(_python_license(), destination / "Python-LICENSE.txt")
    components = []
    for name in (*RUNTIME_DISTRIBUTIONS, *BUILD_DISTRIBUTIONS):
        try:
            distribution = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            raise SystemExit(f"Missing build dependency: {name}") from None
        package_dir = destination / name
        package_dir.mkdir()
        package_metadata = distribution.read_text("METADATA")
        if package_metadata:
            (package_dir / "METADATA.txt").write_text(package_metadata, encoding="utf-8")
        for entry in distribution.files or ():
            basename = entry.name.lower()
            if basename.startswith(("license", "copying", "notice", "copyright")):
                source = Path(distribution.locate_file(entry))
                if source.is_file():
                    # Preserve package paths so similarly named licenses do not collide.
                    relative = Path(*[part for part in entry.parts if part not in ("..", ".")])
                    output = package_dir / relative
                    output.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, output)
        components.append({
            "name": distribution.metadata.get("Name", name),
            "version": distribution.version,
            "license_expression": distribution.metadata.get("License-Expression"),
            "license": distribution.metadata.get("License"),
            "role": "runtime" if name in RUNTIME_DISTRIBUTIONS else "build-tool",
        })
    (destination / "COMPONENTS.json").write_text(
        json.dumps({"target": target, "python": sys.version, "components": components},
                   indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    return destination


def build_options(root: Path, target: str) -> tuple[list[str], Path]:
    """Validate resources and return PyInstaller flags and generated notices."""
    # Windows redirected output can use cp1252 even with a Korean project path.
    if sys.stdout is not None and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    audio_dir = root / "assets" / "audio"
    for name in REQUIRED_AUDIO:
        if not (audio_dir / name).is_file():
            raise SystemExit(f"Missing audio resource: assets/audio/{name}")
    license_file = root / "LICENSE"
    if not license_file.is_file():
        raise SystemExit("The source distribution must include the GPL-3.0 LICENSE.")
    build_dir = root / "build"
    build_dir.mkdir(exist_ok=True)
    os.environ["PYINSTALLER_CONFIG_DIR"] = str(build_dir / "cache")
    notices = _copy_dependency_notices(root, target)
    return [
        "--noconfirm", "--clean", "--onefile", "--noupx",
        "--distpath", str(root / "dist"),
        "--workpath", str(build_dir / "pyinstaller" / target),
        "--specpath", str(build_dir),
        "--add-data", f"{audio_dir}{os.pathsep}assets/audio",
        "--add-data", f"{license_file}{os.pathsep}.",
        "--add-data", f"{notices}{os.pathsep}THIRD_PARTY_LICENSES/{target}",
    ], notices


def finish_build(executable: Path, notices: Path, target: str) -> None:
    """Check GitHub's file-size limit and publish readable notices alongside."""
    if not executable.is_file():
        raise SystemExit(f"Expected executable was not produced: {executable}")
    size = executable.stat().st_size
    if size >= MAX_ARTIFACT_BYTES:
        raise SystemExit(f"Executable is {size} bytes; it must be below 100 MiB for GitHub.")
    destination = executable.parent / "THIRD_PARTY_LICENSES" / target
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(notices, destination)
    print(f"Built: {executable.name} ({size:,} bytes)")
    print(f"Dependency notices: dist/THIRD_PARTY_LICENSES/{target}")
