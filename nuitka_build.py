"""Nuitka build entry point for PatronHubDevs Excel Image Optimizer.

Run:
    py nuitka_build.py --mode standalone
    py nuitka_build.py --mode onefile --clean
"""
from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

from app.constants import APP_NAME, APP_VERSION, PUBLISHER

ROOT = Path(__file__).resolve().parent
ENTRY = ROOT / "main.py"
OUTPUT_DIR = ROOT / "dist"


REQUIRED_MODULES = {
    "nuitka": "Nuitka (the compiler)",
    "zstandard": "zstandard (compression for one-file builds)",
    "PySide6": "PySide6 (the user interface)",
    "PIL": "Pillow",
    "lxml": "lxml",
    "openpyxl": "openpyxl",
}


def missing_build_requirements(find_spec=importlib.util.find_spec) -> list[str]:
    """Names of packages the build needs but the current interpreter cannot import."""
    return [label for module, label in REQUIRED_MODULES.items() if find_spec(module) is None]


def build_command(mode: str, clean: bool = False) -> list[str]:
    if not ENTRY.is_file():
        raise FileNotFoundError(f"Application entry point not found: {ENTRY}")

    command = [
        sys.executable, "-m", "nuitka",
        f"--mode={mode}",
        "--enable-plugin=pyside6",
        "--windows-console-mode=disable",
        f"--output-dir={OUTPUT_DIR}",
        f"--output-filename={APP_NAME.replace(' ', '_')}.exe",
        f"--product-name={APP_NAME}",
        f"--file-description={APP_NAME}",
        f"--company-name={PUBLISHER}",
        f"--product-version={APP_VERSION}",
        f"--file-version={APP_VERSION}.0",
        "--include-package=app",
        "--include-package=core",
        "--include-package=ui",
        "--include-package=utils",
        "--include-package-data=ui",
        "--include-package-data=app",
        str(ENTRY),
    ]

    # Nuitka 4.4.x uses --clean-cache=<choice>; bare --clean is parsed as an
    # ambiguous abbreviation for --clean-cache and fails because it has no value.
    # Clear all Nuitka caches explicitly without deleting project data.
    if clean:
        command.insert(-1, "--clean-cache=all")

    # Bundle the text resources shown on the About page.
    for data_name in ("CHANGELOG.md", "LICENSE"):
        if (ROOT / data_name).is_file():
            command.insert(-1, f"--include-data-files={ROOT / data_name}={data_name}")

    # Add a Windows icon only if the project actually contains one.
    icon_candidates = [ROOT / "assets" / "app.ico", ROOT / "app.ico"]
    icon = next((candidate for candidate in icon_candidates if candidate.is_file()), None)
    if icon:
        command.insert(-1, f"--windows-icon-from-ico={icon}")

    # Include optional asset directories only when present.
    for folder in ("assets", "resources"):
        asset_dir = ROOT / folder
        if asset_dir.is_dir():
            command.insert(-1, f"--include-data-dir={asset_dir}={folder}")

    return command


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Windows desktop application with Nuitka.")
    parser.add_argument("--mode", choices=("standalone", "onefile"), default="standalone")
    parser.add_argument("--clean", action="store_true", help="Ask Nuitka to clean its build/cache state before compiling.")
    parser.add_argument("--dry-run", action="store_true", help="Print the command without executing it.")
    args = parser.parse_args()

    missing = missing_build_requirements()
    if missing and not args.dry_run:
        print("The build cannot start: these packages are not installed in the Python you are running:", file=sys.stderr)
        for label in missing:
            print(f"  - {label}", file=sys.stderr)
        print("\nInstall everything the build needs, then run the build again:", file=sys.stderr)
        print("    py -m pip install -r requirements-build.txt", file=sys.stderr)
        print("(Nuitka also needs a C compiler on Windows. With internet access it downloads MinGW64 itself "
              "when you answer yes; alternatively install 'Visual Studio Build Tools' with the C++ workload.)", file=sys.stderr)
        return 2

    try:
        command = build_command(args.mode, args.clean)
    except (FileNotFoundError, OSError) as exc:
        print(f"Build configuration error: {exc}", file=sys.stderr)
        return 2

    print("Nuitka build command:")
    print(subprocess.list2cmdline(command))
    if args.dry_run:
        return 0

    try:
        result = subprocess.run(command, cwd=ROOT, check=False)
    except FileNotFoundError:
        print("Nuitka is not installed. Install it with: py -m pip install -r requirements-build.txt", file=sys.stderr)
        return 2
    if result.returncode:
        print(f"Nuitka build failed with exit code {result.returncode}.", file=sys.stderr)
        return result.returncode
    print(f"Build completed. Output directory: {OUTPUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())