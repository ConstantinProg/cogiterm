"""Offline set preparation. Entries and hashes come only from the fixed fixture."""

import argparse
import json
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from .prepare import ADDON, NATIVE, ROOT, UV, WHEELS, WORK


def check(directory: Path) -> dict[str, Any]:
    result = subprocess.run(
        [sys.executable, "-B", "-m", "experiments.portable.host", directory],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
        timeout=30,
    )
    return json.loads(result.stdout)


def select(base: Path, version: str) -> dict[str, Any]:
    if version not in NATIVE:
        raise ValueError(version)
    report = check(base / version)
    if report["native"] != version:
        raise ValueError("version mismatch")
    with tempfile.NamedTemporaryFile(dir=base, delete=False, mode="w") as manifest:
        manifest.write(version)
    pending = Path(manifest.name)
    try:
        pending.replace(base / "active.txt")
    finally:
        pending.unlink(missing_ok=True)
    return report


def install(base: Path, version: str, *, fault: str = "") -> dict[str, Any]:
    digest = NATIVE[version][1]
    if fault == "hash":
        digest = "0" * 64
    lines = [f"cogiprobe==1.0.0 --hash=sha256:{ADDON}", f"orjson=={version} --hash=sha256:{digest}"]
    if fault == "conflict":
        lines.append(f"orjson==3.12.0 --hash=sha256:{NATIVE['3.12.0'][1]}")
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        stage = Path(tmp)
        wheels = WHEELS
        if fault == "tag":
            wheels = stage / "wheels"
            wheels.mkdir()
            for source in WHEELS.glob("*.whl"):
                shutil.copyfile(source, wheels / source.name.replace("win_amd64", "win_arm64"))
        lock = stage / "requirements.txt"
        lock.write_text("\n".join(lines) + "\n", encoding="ascii")
        target = stage / "site"
        subprocess.run(
            [
                UV if UV.exists() else "uv",
                "pip",
                "install",
                "--offline",
                "--no-cache",
                "--no-config",
                "--no-python-downloads",
                "--no-index",
                "--only-binary",
                ":all:",
                "--find-links",
                wheels,
                "--require-hashes",
                "--python",
                sys.executable,
                "--python-version",
                "3.15.3",
                "--python-platform",
                "x86_64-pc-windows-msvc",
                "--target",
                target,
                "-r",
                lock,
            ],
            check=True,
            timeout=60,
            capture_output=True,
        )
        for path in target.iterdir():
            if path.name not in {"cogiprobe", "orjson", ".lock"} and not path.name.endswith(
                ".dist-info"
            ):
                raise ValueError(f"unapproved import: {path.name}")
        target.rename(base / version)
    return select(base, version)


def scenario(base: Path) -> dict[str, object]:
    first, second = NATIVE
    base.mkdir(parents=True)
    results: dict[str, object] = {"initial": install(base, first)}
    for fault in ("hash", "conflict", "tag", "directory"):
        try:
            if fault == "directory":
                install(base / "active.txt", second)
            else:
                install(base, second, fault=fault)
        except subprocess.CalledProcessError as error:
            message = error.stderr.decode(errors="replace").lower()
            if "pip" not in error.cmd or not any(
                word in message
                for word in {
                    "hash": ("hash mismatch", "does not match", "hashes"),
                    "conflict": ("incompatible", "conflicting", "unsatisfiable"),
                    "tag": ("platform", "compatible", "no solution"),
                }[fault]
            ):
                raise RuntimeError(message) from error
        except NotADirectoryError, FileNotFoundError, PermissionError:
            if fault != "directory":
                raise
        else:
            raise RuntimeError(f"unexpected success: {fault}")
        current = (base / "active.txt").read_text()
        if current != first or check(base / current) != results["initial"]:
            raise RuntimeError("previous set broken")
        results[fault] = "previous set verified"
    results["updated"] = install(base, second)
    if sys.platform == "win32":
        active = base / "active.txt"
        active.chmod(stat.S_IREAD)
        try:
            select(base, first)
        except PermissionError:
            if active.read_text() != second or check(base / second) != results["updated"]:
                raise RuntimeError("read-only switch damaged active set") from None
            results["read_only"] = "previous set verified"
        else:
            raise RuntimeError("unexpected replacement of read-only manifest")
        finally:
            active.chmod(stat.S_IREAD | stat.S_IWRITE)
    results["rollback"] = select(base, first)
    results["final"] = select(base, second)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True)
        report = scenario(args.output / "sets")
        (args.output / "install.json").write_text(json.dumps(report, indent=2) + "\n")
    else:
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            print(json.dumps(scenario(Path(tmp) / "sets"), indent=2))
