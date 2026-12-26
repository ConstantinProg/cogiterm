"""One native probe process, without downloads or logging user input."""

import argparse
import ctypes as c
import json
import platform
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from .events import Input, check_keys, queue_test
from .native import Native
from .view import draw, window_dpi

SCALES = (1.0, 1.5, 2.0)


def peak_bytes() -> int:
    class Counters(c.Structure):
        _fields_ = [
            ("size", c.c_uint32),
            ("faults", c.c_uint32),
            ("peak", c.c_size_t),
            ("rest", c.c_size_t * 7),
        ]

    counters = Counters()
    if not c.windll.psapi.GetProcessMemoryInfo(
        c.c_void_p(-1), c.byref(counters), c.sizeof(counters)
    ):
        raise c.WinError()
    return int(counters.peak)


def run(number: int, mode: str, mute: bool, output: Path, started: int) -> None:
    network: list[str] = []

    def offline(event: str, args: tuple[object, ...]) -> None:
        if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
            network.append(event)
            raise RuntimeError(event)

    sys.addaudithook(offline)
    output.parent.mkdir(exist_ok=True, parents=True)
    driver = "dummy" if mode == "dummy" else "desktop"
    report: dict[str, Any] = {
        "python": platform.python_version(),
        "os": platform.version(),
        "cpu": platform.processor(),
        "sdl": number,
        "mode": mode,
        "audio_disabled": mute,
        "socket_attempts": network,
    }
    with ExitStack() as stack:
        n = Native(
            number, driver, "m012_missing" if mute else driver, stack, hidden=mode == "hidden"
        )
        state = Input()
        audio = n.audio(output.parent, silent=mode == "hidden")
        state.draft.commit("осмотреться" if mode != "manual" else "")
        size = draw(n, state.draft, 0, 1, audio)
        ready = (time.perf_counter_ns() - started) / 1e6
        report.update(
            ready_ms=ready,
            size=size,
            dpi=window_dpi(n.title),
            audio=audio,
            video=n.s.SDL_GetCurrentVideoDriver().decode(),
            versions=n.versions(),
            dll_sha256=n.hashes,
            thread=n.owner,
        )
        if mute and audio != "unavailable":
            raise RuntimeError("Missing device test unexpectedly opened a device")
        if not mute and driver == "dummy" and audio != "dummy":
            raise RuntimeError("Dummy audio failed")
        if mode == "manual":
            while state.running:
                if state.poll(n):
                    draw(n, state.draft, state.first, SCALES[state.zoom], audio)
                time.sleep(0.008)
        else:
            frames: list[float] = []
            events: list[float] = []
            start = time.perf_counter()
            cpu = time.process_time()
            for index in range(60):
                events.append(queue_test(n))
                before = time.perf_counter_ns()
                draw(n, state.draft, index, 1, audio)
                frames.append((time.perf_counter_ns() - before) / 1e6)
                time.sleep(max(0, start + (index + 1) / 60 - time.perf_counter()))
            elapsed = time.perf_counter() - start
            report.update(
                frame_ms=frames,
                queue_ms=events,
                seconds=elapsed,
                cpu_pct=100 * (time.process_time() - cpu) / elapsed,
            )
            for scale in SCALES:
                draw(n, state.draft, 0, scale, audio)
            report["scales"] = SCALES
            check_keys(n)
            report["key_events"] = "passed"
        glyph = n.ttf.TTF_FontHasGlyph if n.three else n.ttf.TTF_GlyphIsProvided32
        report["arial_glyphs"] = {
            f"U+{ord(ch):04X}": bool(glyph(n.font(18), ord(ch))) for ch in "Яё\u0308日👩💻𐐷"
        }
        report["peak_bytes"] = peak_bytes()
    if network:
        raise RuntimeError(f"Network attempts: {network}")
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"SDL{number} {mode} {audio} {ready:.1f} ms  {output.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", choices=(2, 3), type=int)
    parser.add_argument("mode", choices=("dummy", "desktop", "hidden", "manual"))
    parser.add_argument("--no-device", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("artifacts/sdl/manual.json"))
    parser.add_argument("--started", type=int, default=time.perf_counter_ns())
    args = parser.parse_args()
    run(args.number, args.mode, args.no_device, args.output, args.started)
