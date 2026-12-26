"""Static PE imports and package notices for the experimental ZIP."""

import hashlib
import json
import os
import sys
from importlib import import_module
from importlib.metadata import distributions
from pathlib import Path
from typing import Any


def inspect(root: Path) -> dict[str, Any]:
    pefile = import_module("pefile")
    system = Path(os.environ["SystemRoot"]) / "System32"
    packages: dict[str, str] = {}
    files: dict[str, object] = {}
    missing: set[str] = set()
    sites = sorted({str(p.parent) for p in root.rglob("*.dist-info")})
    for dist in distributions(path=sites):
        meta = dist.metadata
        key = f"{meta['Name']}=={dist.version}"
        license_name = meta.get("License-Expression") or meta.get("License") or ""
        packages[key] = license_name.split("\n")[0][:100]
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in (".dll", ".exe", ".pyd"):
            continue
        with pefile.PE(str(path), fast_load=True) as pe:
            relative = path.relative_to(root).as_posix()
            x86 = relative == "site/ansicon/ANSI32.dll"
            if pe.FILE_HEADER.Machine != (0x14C if x86 else 0x8664):
                raise RuntimeError(f"Not AMD64: {path.name}")
            pe.parse_data_directories(directories=[1, 13])
            deps: set[str] = set()
            for group in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"):
                for entry in getattr(pe, group, ()):
                    dll = entry.dll.decode("ascii").lower()
                    deps.add(dll)
                    if not dll.startswith(("api-ms-", "ext-ms-")) and not any(
                        (folder / dll).is_file() for folder in (path.parent, root, system)
                    ):
                        missing.add(dll)
            files[relative] = {
                "arch": "x86" if x86 else "AMD64",
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "imports": sorted(deps),
            }
    return {"packages": packages, "pe": files, "unresolved": sorted(missing)}


if __name__ == "__main__":
    print(json.dumps(inspect(Path(sys.argv[1])), indent=2))
