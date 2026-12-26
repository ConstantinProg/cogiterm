"""Alternate process order and summarize comparable runs on the same host."""

import argparse
import json
import statistics
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from .prepare import TARGET


def archive_size(number: int, directory: Path) -> int:
    roots = [TARGET / str(number)]
    if number == 3:
        roots.append(TARGET / "dll3")
    archive = directory / f"dependencies-{number}.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for root in roots:
            for path in sorted(root.rglob("*")):
                if path.is_file() and path.suffix != ".pyc" and path.name != ".lock":
                    z.write(path, path.relative_to(TARGET))
    size = archive.stat().st_size
    archive.unlink()
    return size


def compare(mode: str, count: int, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=False)
    for i in range(count + 1):
        for number in (2, 3) if i % 2 == 0 else (3, 2):
            output = folder / f"sdl{number}-{i:02}.json"
            cmd = [
                sys.executable,
                "-B",
                "-m",
                "experiments.sdl.probe",
                str(number),
                mode,
                "--output",
                str(output),
            ]
            if i == count:
                cmd.append("--no-device")
            subprocess.run([*cmd, "--started", str(time.perf_counter_ns())], check=True, timeout=45)
    for number in (2, 3):
        data = [json.loads((folder / f"sdl{number}-{i:02}.json").read_text()) for i in range(count)]
        print(f"SDL{number}: dependency ZIP {archive_size(number, folder)} bytes")
        for field in ("ready_ms", "cpu_pct", "peak_bytes", "frame_ms", "queue_ms"):
            values: list[float] = []
            for row in data:
                item = row[field]
                if field in {"frame_ms", "queue_ms"}:
                    values.extend(float(x) for x in item)
                else:
                    values.append(float(item))
            print(
                field, "median", round(statistics.median(values), 4), "max", round(max(values), 4)
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("dummy", "desktop", "hidden"))
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be positive")
    compare(
        args.mode, args.count, args.output or Path("artifacts/sdl") / time.strftime("%Y%m%d-%H%M%S")
    )
