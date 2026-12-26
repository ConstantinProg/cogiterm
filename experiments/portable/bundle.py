"""Build the experimental embedded ZIP from previously prepared inputs."""

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

from experiments.sdl.prepare import ARCHIVES, TARGET

from .prepare import EMBED, HERE, ROOT, WORK, verify


def copy(source: Path, destination: Path) -> None:
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".lock", "bin", "Scripts", "*.log"),
    )


def bundle(sets: Path, output: Path) -> None:
    dest = output / "Cogiterm"
    dest.mkdir(parents=True)
    verify(WORK / "embed.zip", EMBED)
    with zipfile.ZipFile(WORK / "embed.zip") as archive:
        archive.extractall(dest)
    (dest / "python315._pth").write_text("python315.zip\n.\nsite\n", encoding="ascii")
    for group in ("accessibility", "loop", "sdl", "telnet", "portable"):
        folder = dest / "experiments" / group
        folder.mkdir(parents=True)
        for file in (ROOT / "experiments" / group).glob("*.py"):
            if group != "portable" or file.stem in {"script", "launch", "lifecycle", "host"}:
                shutil.copyfile(file, folder / file.name)
    shutil.copyfile(HERE / "external.py", dest / "external.py")
    copy(ROOT / "artifacts/telnet", dest / "site")
    copy(sets, dest / "sets")
    copy(ROOT / ".tools/m013/nvda", dest / ".tools/m013/nvda")
    for directory in ("2", "3", "dll3"):
        copy(TARGET / directory, dest / ".tools/m012" / directory)
    for project, (version, digest) in ARCHIVES.items():
        name = f"{project.replace('SDL', 'SDL3')}-{version}-win32-x64.zip"
        verify(TARGET / name, digest)
        with zipfile.ZipFile(TARGET / name) as package:
            for entry in package.namelist():
                if Path(entry).name.startswith("LICENSE"):
                    package.extract(entry, dest / "licenses" / project)
    manifest = {
        file.relative_to(dest).as_posix(): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in sorted(dest.rglob("*"))
        if file.is_file()
    }
    (dest / "sha256.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(shutil.make_archive(str(output / "Cogiterm-M01"), "zip", output, dest.name))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sets", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    bundle(args.sets, args.output)
