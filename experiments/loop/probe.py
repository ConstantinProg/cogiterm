"""Compare SDL and asyncio on one thread and on separate threads."""

import argparse
import asyncio
import ctypes as c
import json
import platform
import socket
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass, field
from math import ceil
from pathlib import Path
from queue import Empty, Full, Queue
from time import perf_counter as now
from time import process_time, sleep
from typing import Any

from experiments.accessibility.nvda import NvdaController
from experiments.accessibility.service import ScreenReaderService
from experiments.sdl.editor import Draft
from experiments.sdl.native import Native
from experiments.sdl.probe import peak_bytes
from experiments.sdl.view import draw, window_dpi
from experiments.telnet.adapter import Session

from .model import Model
from .traffic import Schedule, schedule, serve


class Recorder:
    name = "fixture"

    def __init__(self) -> None:
        self.calls = 0

    def check(self) -> int:
        return 0

    def speak(self, text: str) -> int:
        self.calls += 1
        return 0

    def braille(self, text: str) -> int:
        return 0

    def cancel_speech(self) -> int:
        return 0


@dataclass(frozen=True)
class Frame:
    phase: str
    lines: tuple[str, ...]
    draft: str
    inputs: int
    sent: float


@dataclass
class Bridge:
    frames: Queue[Frame] = field(default_factory=lambda: Queue(1))
    inputs: Queue[tuple[float, str]] = field(default_factory=lambda: Queue(64))
    loop: asyncio.AbstractEventLoop | None = None
    wake: asyncio.Event = field(default_factory=asyncio.Event)
    stop: bool = False

    def publish(self, frame: Frame) -> None:
        try:
            self.frames.put_nowait(frame)
        except Full:
            try:
                self.frames.get_nowait()
            except Empty:
                pass
            self.frames.put_nowait(frame)

    def notify(self) -> None:
        if self.loop is not None:
            try:
                self.loop.call_soon_threadsafe(self.wake.set)
            except RuntimeError:
                if not self.loop.is_closed():
                    raise


@dataclass
class Samples:
    heartbeat: list[float] = field(default_factory=list[float])
    model: list[float] = field(default_factory=list[float])
    reader: list[float] = field(default_factory=list[float])
    cpu: float = 0
    seconds: float = 0
    memory: int = 0
    depth: int = 0
    snapshot_depth: int = 0
    history: int = 0


async def core(port: int, link: Bridge, stats: dict[str, Samples]) -> int:
    link.loop = asyncio.get_running_loop()
    model = Model()
    a, b = model.address("A"), model.address("B")
    recorder = Recorder()
    service = ScreenReaderService(lambda: recorder)
    service.reconnect()
    reader, writer = await asyncio.open_connection("127.0.0.1", port, limit=32768)
    session = Session(writer)
    phase = "warmup"
    start, cpu = now(), process_time()
    count = inputs = 0
    sent = 0.0
    release = asyncio.Event()

    async def delayed(target: tuple[str, int]) -> tuple[tuple[str, int], str]:
        await release.wait()
        return target, "late"

    def finish_phase() -> None:
        stats[phase].seconds = now() - start
        stats[phase].cpu = 100 * (process_time() - cpu) / stats[phase].seconds
        stats[phase].memory = peak_bytes()

    async def receive() -> None:
        nonlocal phase, start, cpu, count
        while data := await reader.read(4096):
            session.feed(data)
            changed = False
            for record in session.text.records:
                text = record.text
                if text.startswith("@"):
                    name, stamp = text[1:].split()
                    if name != phase:
                        finish_phase()
                        phase = name
                        model.focus = "A" if phase == "burst" else "B"
                        start, cpu = now(), process_time()
                        changed = True
                    stats[phase].heartbeat.append((now() - float(stamp)) * 1000)
                else:
                    if text != "Выход":
                        if len(text) != 120 or int(text[:6]) != count:
                            raise ValueError(f"Unexpected sequence at {count}")
                        count += 1
                    model.line(a, text)
                    changed = True
            session.text.records.clear()
            session.text.speech.clear()
            if changed:
                publish()
            await writer.drain()
            await asyncio.sleep(0)
        session.finish()
        if session.text.errors or session.text.records:
            raise ValueError("Incomplete TCP stream")

    def publish() -> None:
        lines = tuple(model.sessions["A"].history)[-10:]
        link.publish(Frame(phase, lines, model.sessions["B"].draft, inputs, sent))
        stats[phase].snapshot_depth = max(stats[phase].snapshot_depth, link.frames.qsize())
        stats[phase].history = len(model.sessions["A"].history)

    async def consume() -> None:
        nonlocal inputs, sent
        while True:
            await link.wake.wait()
            link.wake.clear()
            if link.stop:
                network.cancel()
                return
            while not link.inputs.empty():
                sent, char = link.inputs.get_nowait()
                model.edit(b, char)
                inputs += 1
                stats[phase].model.append((now() - sent) * 1000)
                service.announce(char)
                service.flush()
                stats[phase].reader.append((now() - sent) * 1000)
                publish()

    try:
        async with asyncio.TaskGroup() as group:
            handler = group.create_task(delayed(a))
            network = group.create_task(receive())
            keyboard = group.create_task(consume())
            await network
            model.replace("A")
            release.set()
            model.command(*(await handler))
            keyboard.cancel()
        finish_phase()
        if model.errors != [(a, "stale")] or model.sessions["A"].history:
            raise ValueError("Stale callback was not rejected")
        if model.commands != [(a, "look")] or recorder.calls != inputs:
            raise ValueError("Unexpected routing or announcements")
        if model.sessions["B"].draft != "я" * min(32, inputs) or not inputs:
            raise ValueError("Incorrect draft")
        return count
    finally:
        writer.close()
        await writer.wait_closed()


def poll(n: Native, link: Bridge, pending: float) -> tuple[float, int]:
    s = n.s
    event = s.SDL_Event()
    until = now() + 0.002
    depth = 0
    for _ in range(64):
        if now() >= until or not s.SDL_PollEvent(c.byref(event)):
            break
        if event.type == (s.SDL_EVENT_QUIT if n.three else s.SDL_QUIT):
            raise InterruptedError
        if event.type == (s.SDL_EVENT_KEY_DOWN if n.three else s.SDL_KEYDOWN):
            key = event.key.key if n.three else event.key.keysym.sym
            if key == s.SDLK_ESCAPE:
                raise InterruptedError
        if event.type == (s.SDL_EVENT_TEXT_INPUT if n.three else s.SDL_TEXTINPUT):
            if pending and event.text.text == "я".encode():
                link.inputs.put_nowait((pending, "я"))
                depth = max(depth, link.inputs.qsize())
                link.notify()
                pending = 0
    return pending, depth


PHRASES = {
    "warmup": "Прогрев",
    "idle": "Простой",
    "load": "Сто строк в секунду",
    "burst": "Всплеск",
    "recovery": "Через пять секунд переместите окно",
    "hold": "Перемещение",
    "cooldown": "Завершение",
}


def signal(service: ScreenReaderService, phase: str, mode: str) -> dict[str, object]:
    start = now()
    status = service.status()
    codes: dict[str, int] = {}
    if status["ready"] and mode != "detect":
        service.announce(PHRASES[phase])
        codes = service.flush()
    return {
        "phase": phase,
        "status": status,
        "codes": codes,
        "elapsed_ms": (now() - start) * 1000,
        "thread": service.thread,
    }


async def trial(
    n: Native, split: bool, phases: Schedule, manual: bool, nvda: str | None = None
) -> dict[str, Any]:
    link = Bridge()
    signals: list[dict[str, object]] = []
    output = ScreenReaderService(NvdaController)
    if nvda:
        output.reconnect()
        if nvda in ("speech", "braille"):
            output.toggle("speech" if nvda == "braille" else "braille")
    stats = {name: Samples() for name, _, _ in phases}
    frames: dict[str, list[float]] = {name: [] for name in stats}
    phase = "warmup"
    held = False
    pending = next_input = last_frame = 0.0
    pushed = shown = 0
    with socket.socket() as listener, ThreadPoolExecutor(2) as pool:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        loop = asyncio.get_running_loop()
        server = loop.run_in_executor(pool, serve, listener, phases)
        if split:
            owner = loop.run_in_executor(pool, lambda: asyncio.run(core(port, link, stats)))
        else:
            owner = asyncio.create_task(core(port, link, stats))
        try:
            while not owner.done():
                active = phase not in ("idle", "recovery", "cooldown")
                pending, depth = poll(n, link, pending)
                stats[phase].depth = max(stats[phase].depth, depth)
                if active and link.loop and not pending and now() >= next_input:
                    e = n.s.SDL_Event()
                    e.type = n.s.SDL_EVENT_TEXT_INPUT if n.three else n.s.SDL_TEXTINPUT
                    e.text.text = "я".encode()
                    pending = now()
                    if n.s.SDL_PushEvent(c.byref(e)) != 1:
                        raise RuntimeError("SDL_PushEvent")
                    pushed += 1
                    next_input = pending + 0.1
                if now() - last_frame >= 1 / 60 and not link.frames.empty():
                    try:
                        frame = link.frames.get_nowait()
                    except Empty:
                        continue
                    phase = frame.phase
                    if nvda and (not signals or signals[-1]["phase"] != phase):
                        signals.append(signal(output, phase, nvda))
                    draft = Draft(frame.draft, len(frame.draft))
                    last_frame = now()
                    draw(n, draft, 0, 1, f"A / B   {phase}", history=frame.lines)
                    if frame.inputs > shown:
                        frames[phase].append((now() - frame.sent) * 1000)
                        shown = frame.inputs
                    if phase == "hold" and not held:
                        held = True
                        if not manual:
                            block_ui()
                await asyncio.sleep(0.008 if active else 0.025)
            count = await owner
            if (
                not held
                or count != await server
                or pushed != sum(len(s.model) for s in stats.values())
            ):
                raise ValueError("Missing input or lines")
            for name, duration, _ in phases:
                if len(stats[name].heartbeat) != round(duration * 10):
                    raise ValueError(f"Heartbeat count: {name}")
        finally:
            link.stop = True
            link.notify()
            await asyncio.gather(owner, server, return_exceptions=True)
    return {
        "lines": count,
        "inputs": pushed,
        **({"nvda": signals} if nvda else {}),
        "phases": {name: {**vars(s), "frame": frames[name]} for name, s in stats.items()},
    }


def block_ui() -> None:
    # Deliberately simulate a native call that releases the GIL but blocks SDL.
    sleep(5)


def summary(values: list[float]) -> list[float]:
    ordered = sorted(values)
    return (
        [round(ordered[ceil(len(values) * p) - 1], 3) for p in (0.5, 0.95, 0.99, 1)]
        if values
        else []
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sdl", type=int, choices=(2, 3))
    parser.add_argument("mode", choices=("single", "split"))
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--manual", action="store_true")
    parser.add_argument("--nvda", choices=("detect", "speech", "braille", "both"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.nvda not in (None, "detect") and not args.manual:
        parser.error("NVDA output requires --manual")
    with ExitStack() as stack:
        native = Native(args.sdl, "desktop", "desktop", stack, hidden=not args.manual)
        result = asyncio.run(
            trial(native, args.mode == "split", schedule(args.quick), args.manual, args.nvda)
        )
        result.update(
            mode=args.mode,
            sdl=args.sdl,
            quick=args.quick,
            manual=args.manual,
            os=platform.version(),
            python=platform.python_version(),
            cpu=platform.processor(),
            dpi=window_dpi(native.title),
            versions=native.versions(),
            hashes=native.hashes,
        )
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(json.dumps(result) + "\n", encoding="utf-8")
        for name, sample in result["phases"].items():
            print(
                name,
                round(sample["cpu"], 2),
                summary(sample["heartbeat"]),
                summary(sample["model"]),
            )
