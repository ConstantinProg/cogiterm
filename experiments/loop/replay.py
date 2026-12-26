"""Virtual events for R08 and R12. No native bindings, wall clock or Telnet."""

import asyncio
import json
import sys
from dataclasses import dataclass
from hashlib import sha256

from experiments.accessibility.service import ScreenReaderService

from .model import Address, Model


@dataclass(frozen=True)
class Event:
    ms: int
    kind: str
    name: str
    value: str = ""


TRACE = (
    Event(0, "focus", "A"),
    Event(1, "line", "A", "Выход"),
    Event(2, "line", "A", "Выход"),
    Event(3, "start", "A", "old"),
    Event(4, "focus", "B"),
    Event(5, "edit", "B", "осмо"),
    Event(6, "start", "B", "ready"),
    Event(7, "replace", "A"),
    Event(8, "finish", "B"),
    Event(9, "finish", "A"),
    Event(10, "edit", "B", "треться"),
    Event(11, "private", "B"),
    Event(12, "line", "A", "Новая сессия"),
    Event(13, "start", "B", "slow"),
    Event(14, "alias", "A", "a"),
    Event(15, "scope", "B", "status"),
    Event(16, "scope", "A", "status"),
    Event(47, "tick", "B"),
    Event(48, "line", "B", "Готово"),
)


class Output:
    name = "replay"

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def check(self) -> int:
        return 0

    def speak(self, text: str) -> int:
        self.calls.append(("speech", text))
        return 0

    def braille(self, text: str) -> int:
        self.calls.append(("braille", text))
        return 0

    def cancel_speech(self) -> int:
        return 0


def expand(value: str, aliases: dict[str, str]) -> str:
    seen: set[str] = set()
    while value in aliases:
        if value in seen or len(seen) == 8:
            raise ValueError("alias-limit")
        seen.add(value)
        value = aliases[value]
    return value


async def subscriber(gate: asyncio.Event, target: Address, command: str) -> tuple[Address, str]:
    await gate.wait()
    return target, command


@dataclass
class Pending:
    gate: asyncio.Event
    task: asyncio.Task[tuple[Address, str]]
    target: Address
    deadline: int


async def replay(secret: str, trace: tuple[Event, ...] = TRACE) -> str:
    model = Model()
    output = Output()
    reader = ScreenReaderService(lambda: output)
    reader.reconnect()
    pending: dict[str, Pending] = {}
    journal: list[object] = []
    tick = 10
    scopes = {"B": {"status": "local"}, "profile": {"status": "shared"}, "app": {"status": "app"}}
    async with asyncio.TaskGroup() as group:
        for event in trace:
            name, value = event.name, event.value
            target = model.address(name)
            for key, job in list(pending.items()):
                if event.ms >= job.deadline:
                    job.task.cancel()
                    del pending[key]
                    model.errors.append((job.target, "subscriber-timeout"))
            match event.kind:
                case "focus":
                    model.focus = name
                case "line":
                    model.line(target, value)
                    reader.announce(value, background=model.focus != name)
                case "edit":
                    model.edit(target, value)
                case "start":
                    gate = asyncio.Event()
                    task = group.create_task(subscriber(gate, target, value))
                    pending[name] = Pending(gate, task, target, event.ms + 20)
                    await asyncio.sleep(0)
                case "replace":
                    model.replace(name)
                case "finish":
                    job = pending.pop(name)
                    job.gate.set()
                    model.command(*(await job.task))
                case "private":
                    model.command(target, secret, private=True)
                    reader.announce(secret, private=True)
                    try:
                        await failing_subscriber(secret)
                    except RuntimeError as error:
                        model.errors.append((target, f"subscriber-{type(error).__name__}"))
                case "alias":
                    try:
                        model.command(target, expand(value, {"a": "b", "b": "a"}))
                    except ValueError:
                        model.errors.append((target, "alias-limit"))
                case "scope":
                    for scope in (name, "profile", "app"):
                        if value in scopes.get(scope, {}):
                            model.command(target, scopes[scope][value])
                            break
                case "tick":
                    if event.ms >= tick:
                        skipped = (event.ms - tick) // 10
                        tick += (skipped + 1) * 10
                        model.command(target, f"tick skipped={skipped}")
                case _:
                    raise ValueError(event.kind)
            reader.flush()
            journal.append(
                (
                    event.ms,
                    event.kind,
                    name,
                    model.focus,
                    [(s.generation, tuple(s.history), s.draft) for s in model.sessions.values()],
                    tuple(model.commands),
                    tuple(model.errors),
                    tuple(output.calls),
                )
            )
        if pending:
            raise ValueError("Incomplete trace")
    return json.dumps(journal, ensure_ascii=False)


async def failing_subscriber(value: str) -> None:
    raise RuntimeError(value)


async def verify() -> None:
    baseline = asyncio.all_tasks()
    marker = "HIDDEN-71e59c83"
    expected = await replay(marker)
    if marker in expected:
        raise ValueError("Private text in replay")
    for _ in range(99):
        if await replay(marker) != expected:
            raise ValueError("Replay diverged")
    if baseline != asyncio.all_tasks():
        raise ValueError("Unfinished tasks")
    print("100 runs", sha256(expected.encode()).hexdigest())


if __name__ == "__main__":

    def offline(event: str, args: tuple[object, ...]) -> None:
        if event == "socket.__new__" or event == "ctypes.dlopen":
            raise RuntimeError(event)

    async def run() -> None:
        # Windows creates its own wakeup socket when constructing the event loop.
        sys.addaudithook(offline)
        await verify()

    asyncio.run(run())
