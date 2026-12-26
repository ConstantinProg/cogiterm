"""Run a freshly unpacked experimental ZIP from a different working directory."""

import argparse
import json
import os
import shutil
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Any

from .prepare import verify


def invoke(cwd: Path, cmd: list[str], *, success: bool = True) -> str:
    env = os.environ.copy()
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(key, None)
    windows = os.environ["SystemRoot"]
    env["PATH"] = os.pathsep.join([str(Path(windows) / "System32"), windows])
    proc = subprocess.run(
        cmd, cwd=cwd, env=env, encoding="utf-8", errors="replace", timeout=90, capture_output=True
    )
    if (proc.returncode == 0) != success:
        raise RuntimeError(proc.stderr or proc.stdout)
    return proc.stdout if success else proc.stderr


def trial(archive: Path, work: Path) -> None:
    work.mkdir(parents=True)
    with zipfile.ZipFile(archive) as source:
        source.extractall(work)
    folder = work / "Cogiterm"
    report: dict[str, Any] = {"zip_bytes": archive.stat().st_size}
    manifest = json.loads((folder / "sha256.json").read_text())
    for name, digest in manifest.items():
        verify(folder / name, digest)
    report["files"] = len(manifest)
    for position in ("before", "after"):
        cmd = [str(folder / "python.exe"), "-B", "-m", "experiments.portable.launch"]
        results: dict[str, Any] = {}
        for number in ("2", "3"):
            for step, options in (("A", ["hidden"]), ("D", ["split", "--quick"])):
                key = step + number
                path = work / f"{position}-{key}.json"
                invoke(work, [*cmd, step, number, *options, "--output", str(path)])
                data = json.loads(path.read_text(encoding="utf-8"))
                results[key] = (
                    {k: data[k] for k in ("versions", "audio", "socket_attempts", "key_events")}
                    if step == "A"
                    else {
                        "lines": data["lines"],
                        "inputs": data["inputs"],
                        "max_heartbeat_ms": max(
                            max(phase["heartbeat"]) for phase in data["phases"].values()
                        ),
                    }
                )
        for mode in ("replay", "loopback"):
            results[mode] = len(invoke(work, [*cmd, "C", mode]).splitlines()) - 1
        results["extensions"] = json.loads(invoke(work, [*cmd, "E"]))
        report[position] = results
        if position == "before":
            folder = folder.rename(work / "Когитерм после переноса")
    dll = folder / ".tools/m012/dll3/SDL3_ttf.dll"
    absent = dll.with_suffix(".missing")
    dll.rename(absent)
    try:
        diagnostic = invoke(work, [*cmd, "A", "3", "hidden"], success=False)
        if dll.name not in diagnostic:
            raise RuntimeError(diagnostic)
        report["missing"] = diagnostic.strip()
    finally:
        absent.rename(dll)
    (work / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def compare(work: Path, frozen: Path) -> None:
    results: dict[str, Any] = {}
    embedded = work / "Когитерм после переноса"
    for folder, executable in (
        (embedded, "python"),
        (frozen / "probe", "probe"),
        (frozen / "fixed", "fixed"),
    ):
        if executable != "python":
            shutil.copytree(embedded / "sets", folder / "sets", dirs_exist_ok=True)
        cmd = [str(folder / f"{executable}.exe")]
        if executable == "python":
            cmd.extend(["-B", str(folder / "external.py")])
        samples: list[float] = []
        failing = executable == "probe"
        for _ in range(10):
            start = time.perf_counter()
            text = invoke(work, cmd, success=not failing)
            samples.append(round(1000 * (time.perf_counter() - start), 2))
            if (
                ("ModuleNotFoundError" not in text or "mailbox" not in text)
                if failing
                else (text.splitlines() != ["entry sample", "stdlib mailbox"])
            ):
                raise ValueError(text)
        results[executable] = {
            "bytes": sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()),
            "process_ms": samples,
            "mailbox": not failing,
        }
    (work / "comparison.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--frozen", type=Path)
    args = parser.parse_args()
    trial(args.archive, args.work.resolve())
    if args.frozen:
        compare(args.work.resolve(), args.frozen.resolve())
