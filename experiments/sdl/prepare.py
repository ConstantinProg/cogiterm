"""Prepare pinned Windows x64 probe dependencies. Only this step needs network access."""

import hashlib
import io
import os
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / ".tools"
TARGET = TOOLS / "m012"
ARCHIVES = {
    "SDL": ("3.4.22", "274a51d063f1e66dc4a529af80e52e5f9de382be3f045b84f0560d76b277f417"),
    "SDL_ttf": ("3.2.2", "13455007029cf487c5aacaa6ff84406be78ffdbed08f933aba3668680ff245f8"),
    "SDL_mixer": ("3.2.6", "7248d1c57d62655b798d05f81bd39a8a8b6ff99ab5df272c16b3e34a42f43d89"),
}


def extract_dlls() -> None:
    dest = TARGET / "dll3"
    dest.mkdir(parents=True, exist_ok=True)
    for project, (version, digest) in ARCHIVES.items():
        name = f"{project.replace('SDL', 'SDL3')}-{version}-win32-x64.zip"
        archive = TARGET / name
        if archive.exists():
            data = archive.read_bytes()
        else:
            url = f"https://github.com/libsdl-org/{project}/releases/download/release-{version}/{name}"
            with urllib.request.urlopen(url, timeout=60) as response:
                data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch: {name}")
        archive.write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            for entry in package.namelist():
                if entry.lower().endswith(".dll"):
                    (dest / Path(entry).name).write_bytes(package.read(entry))


if __name__ == "__main__":
    uv = TOOLS / "uv.exe"
    os.environ.setdefault("UV_CACHE_DIR", str(TOOLS / "cache"))
    for number in ("2", "3"):
        subprocess.run(
            [
                str(uv) if uv.exists() else "uv",
                "pip",
                "sync",
                "--python",
                sys.executable,
                "--target",
                str(TARGET / number),
                "--require-hashes",
                "--only-binary",
                ":all:",
                str(HERE / f"sdl{number}.txt"),
            ],
            check=True,
        )
    extract_dlls()
