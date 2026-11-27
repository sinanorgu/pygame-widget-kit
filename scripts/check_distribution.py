"""Verify built wheel/sdist boundaries using only the Python standard library."""

import argparse
from email.parser import Parser
from pathlib import Path, PurePosixPath
import re
import tarfile
import zipfile


def check_metadata(text):
    metadata = Parser().parsestr(text)
    requirements = metadata.get_all("Requires-Dist", [])
    if len(requirements) != 1 or not re.match(r"^pygame\s*(?:[<>=!~(]|$)", requirements[0], re.I):
        raise ValueError("Runtime dependencies must contain only pygame: {!r}".format(requirements))
    if metadata.get_all("Provides-Extra", []):
        raise ValueError("Published metadata must not advertise development extras")


def check_members(names):
    forbidden = {"tests", "test", ".github", "scripts", ".venv", "htmlcov", "__pycache__"}
    for name in names:
        path = PurePosixPath(name)
        if forbidden.intersection(path.parts) or path.name == "requirements-test.txt":
            raise ValueError("Development file in distribution: " + name)
        if path.name.startswith("test_") or path.suffix in {".pyc", ".pyo"}:
            raise ValueError("Test or bytecode file in distribution: " + name)


def check_wheel(path, expected_modules):
    with zipfile.ZipFile(path) as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
        check_members(names)
        for name in names:
            top = PurePosixPath(name).parts[0]
            if top != "pygame_widget_kit" and not top.endswith(".dist-info"):
                raise ValueError("Unexpected installed module or file: " + name)
        metadata = [name for name in names if name.endswith(".dist-info/METADATA")]
        if len(metadata) != 1:
            raise ValueError("Expected one wheel METADATA file")
        check_metadata(archive.read(metadata[0]).decode("utf-8"))
        modules = {name for name in names if name.startswith("pygame_widget_kit/") and name.endswith(".py")}
        if modules != expected_modules:
            raise ValueError("Wheel runtime modules differ from source: {!r}".format(modules ^ expected_modules))


def check_sdist(path, expected_modules):
    with tarfile.open(path, "r:gz") as archive:
        names = [entry.name for entry in archive.getmembers() if entry.isfile()]
        check_members(names)
        metadata = [name for name in names if len(PurePosixPath(name).parts) == 2 and name.endswith("/PKG-INFO")]
        if len(metadata) != 1:
            raise ValueError("Expected one top-level sdist PKG-INFO file")
        check_metadata(archive.extractfile(metadata[0]).read().decode("utf-8"))
        modules = {
            PurePosixPath(*PurePosixPath(name).parts[2:]).as_posix()
            for name in names
            if len(PurePosixPath(name).parts) >= 4
            and PurePosixPath(name).parts[1:3] == ("src", "pygame_widget_kit")
            and name.endswith(".py")
        }
        if modules != expected_modules:
            raise ValueError("Sdist runtime modules differ from source: {!r}".format(modules ^ expected_modules))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist_dir", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1] / "src"
    expected_modules = {path.relative_to(source).as_posix() for path in (source / "pygame_widget_kit").rglob("*.py")}
    wheels = sorted(args.dist_dir.glob("*.whl"))
    sdists = sorted(args.dist_dir.glob("*.tar.gz"))
    if not wheels or not sdists:
        parser.error("Both wheel and source distribution are required")
    for path in wheels:
        check_wheel(path, expected_modules)
        print("OK: {} ({} runtime modules; no tests or development dependencies)".format(path.name, len(expected_modules)))
    for path in sdists:
        check_sdist(path, expected_modules)
        print("OK: {} ({} runtime modules; no tests or development dependencies)".format(path.name, len(expected_modules)))


if __name__ == "__main__":
    main()
