"""Fetch the pinned NVDA Controller Client SDK for Windows x86-64."""

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

WORK = Path(__file__).resolve().parents[2] / ".tools" / "m013"
NVDA_URL = "https://download.nvaccess.org/releases/2026.3.3/nvda_2026.3.3_controllerClient.zip"
NVDA_HASH = "b15fc9eb7b17a27a52f4b5999d6e116ed7a7299aff5370ee275b2cc99191fd4f"
CLIENT_HASH = "7bb40ece6935f938e8ef29071dc615c43e0d68b149a2b23268bee7a3e9805767"
CLIENT = WORK / "nvda" / "nvdaControllerClient.dll"


def prepare() -> None:
    CLIENT.parent.mkdir(parents=True, exist_ok=True)
    path = WORK / "nvda.zip"
    if path.exists():
        data = path.read_bytes()
    else:
        with urllib.request.urlopen(NVDA_URL, timeout=60) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != NVDA_HASH:
        raise ValueError(f"Unexpected SHA-256 for {path.name}")
    if not path.exists():
        path.write_bytes(data)
    with zipfile.ZipFile(io.BytesIO(data)) as sdk:
        dll = sdk.read("x64/nvdaControllerClient.dll")
        if hashlib.sha256(dll).hexdigest() != CLIENT_HASH:
            raise ValueError("Unexpected NVDA client SHA-256")
        if not CLIENT.exists() or CLIENT.read_bytes() != dll:
            CLIENT.write_bytes(dll)
        CLIENT.with_name("license.txt").write_bytes(sdk.read("license.txt"))


if __name__ == "__main__":
    prepare()
