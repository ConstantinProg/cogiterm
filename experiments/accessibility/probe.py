"""Synthetic messages only. The default action is silent discovery."""

import argparse
import json
import platform
import sys
import time
from pathlib import Path

from .nvda import NvdaController
from .service import Channel, ScreenReaderService


def sample(service: ScreenReaderService, action: str, output: Path, count: int) -> int:
    samples: list[dict[str, object]] = []
    report: dict[str, object] = {
        "python": platform.python_version(),
        "os": platform.version(),
        "action": action,
        "samples": samples,
        "thread": service.thread,
    }
    try:
        if action != "cycles":
            start = time.perf_counter_ns()
            service.reconnect()
            report["load_ms"] = (time.perf_counter_ns() - start) / 1e6
        for _ in range(count):
            start = time.perf_counter_ns()
            if action == "cycles":
                service.reconnect()
            status = service.status()
            samples.append(
                {"call": "detect", "ms": (time.perf_counter_ns() - start) / 1e6, **status}
            )
            if not status["ready"]:
                return 2
        if action == "cancel":
            start = time.perf_counter_ns()
            code = service.cancel()
            samples.append(
                {"call": "cancel", "ms": (time.perf_counter_ns() - start) / 1e6, "code": code}
            )
            return int(code != 0)
        messages: dict[Channel, str] = {"speech": "Когитерм один. Север.", "braille": "Маяк 21"}
        failed = False
        for channel, text in messages.items():
            if action not in (channel, "both"):
                continue
            start = time.perf_counter_ns()
            code = service.send(channel, text)
            samples.append(
                {"call": channel, "ms": (time.perf_counter_ns() - start) / 1e6, "code": code}
            )
            failed |= code != 0
        return int(failed)
    except (OSError, ValueError, RuntimeError, AttributeError) as exc:
        report["error"] = type(exc).__name__
        report["winerror"] = getattr(exc, "winerror", None)
        return 3
    finally:
        output.parent.mkdir(exist_ok=True, parents=True)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        nargs="?",
        default="detect",
        choices=("detect", "cycles", "speech", "braille", "both", "cancel"),
    )
    parser.add_argument("--count", type=int, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    path = args.output or Path("artifacts/accessibility") / f"nvda-{args.action}.json"
    count = args.count or (10 if args.action == "cycles" else 1)
    sys.exit(sample(ScreenReaderService(NvdaController), args.action, path, count))
