"""Online acquisition and local wheel build. Only run on the build host."""

import hashlib
import subprocess
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT / "artifacts/m016"
WHEELS = WORK / "wheels"
UV = ROOT / ".tools/uv.exe"
EMBED = "7a81e95e5d28752c0a22b3eb6511738ce22749c78d58785bcd41678477b1be50"
ADDON = "c3e7f8d04c64b327684d1e41e0c391b068db50712a9989a62f1e67bb55537f4a"
NATIVE = {
    "3.12.0": (
        "64/f7/2723e264aab7248c1ed6ecaad8e5d0cb866c0cffde75442102ffa7491aba",
        "2b7bcefb9f40fa242fa6b06377232c048e655747790829609168c01162f60578",
    ),
    "3.13.0": (
        "85/f8/d4ece953a519d064cf690adaa68cd389d5b64fd261726334841b32978d6a",
        "7804dd1d6161da0e53b284c2aebf20f23e78eaac617300803e1467d1828d987f",
    ),
}


def verify(path: Path, digest: str) -> None:
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"SHA-256: {path.name}")


def fetch(path: Path, url: str, digest: str) -> None:
    if not path.exists():
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(path.name)
        path.write_bytes(data)
    verify(path, digest)


if __name__ == "__main__":
    WHEELS.mkdir(parents=True, exist_ok=True)
    fetch(
        WORK / "embed.zip",
        "https://www.python.org/ftp/python/3.15.3/python-3.15.3-embed-amd64.zip",
        EMBED,
    )
    for version, (part, digest) in NATIVE.items():
        name = f"orjson-{version}-cp315-cp315-win_amd64.whl"
        fetch(WHEELS / name, f"https://files.pythonhosted.org/packages/{part}/{name}", digest)
    subprocess.run(
        [
            UV if UV.exists() else "uv",
            "build",
            "--offline",
            "--wheel",
            HERE / "addon",
            "--out-dir",
            WHEELS,
        ],
        check=True,
    )
    verify(WHEELS / "cogiprobe-1.0.0-py3-none-any.whl", ADDON)
