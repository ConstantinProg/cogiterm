"""Repeat the four configurations and combine synthetic samples."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
from typing import Any

from .probe import summary
from .traffic import schedule


def run(folder: Path, sdl: int, mode: str) -> None:
    for index in range(1, 4):
        path = folder / f"full-{sdl}-{mode}-{index}.json"
        subprocess.run(
            [sys.executable, "-m", "experiments.loop.probe", str(sdl), mode, "--output", str(path)],
            timeout=240,
            check=True,
        )


def combine(folder: Path) -> None:
    samples: list[str] = []
    for sdl, mode in product((2, 3), ("single", "split")):
        series: list[dict[str, Any]] = []
        for index in range(1, 4):
            path = folder / f"full-{sdl}-{mode}-{index}.json"
            result = json.loads(path.read_text(encoding="utf-8"))
            if (result["sdl"], result["mode"], result["quick"], result["manual"]) != (
                sdl,
                mode,
                False,
                False,
            ):
                raise ValueError(path)
            if result["lines"] != 14500:
                raise ValueError(path)
            for phase, duration, _ in schedule(False):
                row = result["phases"][phase]
                if len(row["heartbeat"]) != duration * 10:
                    raise ValueError((path, phase))
                for key in ("heartbeat", "model", "reader", "frame"):
                    row[key] = [round(ms, 3) for ms in row[key]]
            series.append(result["phases"])
            result["run"] = index
            samples.append(json.dumps(result, separators=(",", ":")))
        print(sdl, mode)
        for phase in ("idle", "load", "burst", "recovery", "hold", "cooldown"):
            rows = [run[phase] for run in series]
            print(
                phase,
                "cpu",
                round(max(r["cpu"] for r in rows), 2),
                "MiB",
                round(max(r["memory"] for r in rows) / 2**20, 2),
                "input",
                max(r["depth"] for r in rows),
                "frames",
                max(r["snapshot_depth"] for r in rows),
            )
            for key in ("heartbeat", "model", "reader", "frame"):
                values = [summary(r[key]) for r in rows if r[key]]
                if values:
                    print(key, [max(col) for col in zip(*values, strict=True)])
    (folder / "samples.jsonl").write_text("\n".join(samples) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--collect-only", action="store_true")
    args = parser.parse_args()
    if not args.collect_only:
        args.folder.mkdir(parents=True, exist_ok=False)
        with ThreadPoolExecutor(4) as pool:
            jobs = [
                pool.submit(run, args.folder, number, mode)
                for number, mode in product((2, 3), ("single", "split"))
            ]
            for job in jobs:
                job.result()
    combine(args.folder)
