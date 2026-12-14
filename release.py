"""Create a distributable Windows archive from an explicit set of project files."""

import hashlib
import sys
import tomllib
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

base = Path(__file__).resolve().parent
version = tomllib.loads((base / "pyproject.toml").read_text(encoding="utf8"))[
    "project"
]["version"]
folder = base / "dist" / version
archive = folder / f"CSMod-{version}-win64.zip"
with ZipFile(archive, "w", ZIP_DEFLATED) as z:
    z.write(folder / "CSMod.exe", "CSMod.exe")
    for name in (base / "distribution.txt").read_text(encoding="utf8").splitlines():
        path = base / name
        if (
            path.resolve() != path
            or not path.is_relative_to(base)
            or not path.is_file()
        ):
            raise ValueError(f"Unexpected distribution path: {name}")
        z.write(path, name)
    for package in ("psutil", "pywin32", "PyInstaller"):
        dist = distribution(package)
        for path in dist.files or []:
            if path.name.lower() in ("license", "license.txt", "copying.txt") and (
                ".dist-info/" in str(path) or package == "PyInstaller"
            ):
                z.write(dist.locate_file(path), f"docs/licenses/{package}/{path}")
    z.write(Path(sys.base_prefix) / "LICENSE.txt", "docs/licenses/Python.txt")
with ZipFile(archive) as z:
    assert z.testzip() is None
    assert not any(
        s.endswith((".json", ".log", ".pyc", ".csv", ".bak")) for s in z.namelist()
    )
    assert z.read("CSMod.exe") == (folder / "CSMod.exe").read_bytes()
    print(archive, len(z.namelist()))
with (folder / "SHA256SUMS.txt").open("w", encoding="ascii") as out:
    for f in [archive, folder / "CSMod.exe"]:
        print(hashlib.sha256(f.read_bytes()).hexdigest(), f.name, sep="  ", file=out)
