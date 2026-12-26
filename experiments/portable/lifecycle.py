"""Probe E. Only trusted, single-module fixtures run in this process."""

import asyncio
import importlib
import sys
from collections.abc import Callable
from importlib.metadata import distributions
from pathlib import Path
from runpy import run_path

type Handler = Callable[[str], str]


class Registry:
    def __init__(self) -> None:
        self.active: dict[str, Lease] = {}
        self.commands: dict[str, Handler] = {}
        self.listeners: dict[str, Handler] = {}
        self.effects: list[str] = []
        self.rejected = 0

    async def start(self, name: str, activate: Callable[[Lease], None]) -> Lease:
        if name in self.active:
            raise ValueError("already active")
        owner = Lease(self, name)
        self.active[name] = owner
        try:
            activate(owner)
            if owner.task is None:
                raise ValueError("missing registration")
        except BaseException:
            await owner.close()
            raise
        return owner


class Lease:
    def __init__(self, registry: Registry, name: str) -> None:
        self.registry = registry
        self.name = name
        self.timer: asyncio.TimerHandle | None = None
        self.task: asyncio.Task[None] | None = None
        self.stop: Callable[[], None] | None = None
        self.gate = asyncio.Event()
        self.fired = asyncio.Event()

    def register(self, handler: Handler, stop: Callable[[], None]) -> None:
        if self.registry.active.get(self.name) is not self or self.task is not None:
            raise ValueError("invalid owner")
        self.stop = stop
        self.registry.commands[self.name] = handler
        self.registry.listeners[self.name] = handler
        self.timer = asyncio.get_running_loop().call_later(0, self.tick, handler)
        self.task = asyncio.create_task(self.work(handler))

    def emit(self, value: str) -> None:
        if self.registry.active.get(self.name) is self:
            self.registry.effects.append(value)
        else:
            self.registry.rejected += 1

    def tick(self, handler: Handler) -> None:
        self.emit(handler("timer"))
        self.fired.set()

    async def work(self, handler: Handler) -> None:
        await self.gate.wait()
        self.emit(handler("task"))

    async def close(self, *, completing: bool = False) -> None:
        registry = self.registry
        if registry.active.get(self.name) is not self:
            return
        del registry.active[self.name]
        registry.commands.pop(self.name, None)
        registry.listeners.pop(self.name, None)
        if self.timer:
            self.timer.cancel()
        if self.task:
            if completing:
                self.gate.set()
            else:
                self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            if not self.task.cancelled():
                self.task.result()
        if self.stop:
            self.stop()


def load(name: str, directory: Path) -> Callable[[Lease], None]:
    if name == "script":
        return run_path(str(directory / "script.py"))["activate"]
    points = [
        entry
        for dist in distributions(path=[str(directory)])
        for entry in dist.entry_points
        if entry.group == "cogiterm.probe" and entry.name == "sample"
    ]
    if len(points) != 1 or points[0].value != "cogiprobe:activate":
        raise ValueError("unexpected entry point")
    sys.modules.pop("cogiprobe", None)
    importlib.invalidate_caches()
    sys.path.insert(0, str(directory))
    try:
        return points[0].load()
    finally:
        sys.path.pop(0)


async def exercise(name: str, directory: Path) -> dict[str, int]:
    registry = Registry()
    before = asyncio.all_tasks()
    for i in range(50):
        owner = await registry.start(name, load(name, directory))
        try:
            async with asyncio.timeout(2):
                await owner.fired.wait()
            registry.effects.append(registry.commands[name]("command"))
            for notify in registry.listeners.values():
                registry.effects.append(notify("event"))
            if i % 3 == 0:
                owner.gate.set()
                if owner.task is None:
                    raise RuntimeError("no task")
                await owner.task
        finally:
            await owner.close(completing=i % 3 == 1)
        if registry.commands or registry.listeners or registry.active:
            raise RuntimeError("leaked registration")
    expected = [
        f"{name}/{kind}"
        for i in range(50)
        for kind in (
            ["timer", "command", "event", "task"] if i % 3 == 0 else ["timer", "command", "event"]
        )
    ]
    if registry.effects != expected or registry.rejected != 17 or before != asyncio.all_tasks():
        raise RuntimeError("unexpected effects or unfinished tasks")
    return {"cycles": 50, "effects": len(expected), "rejected": registry.rejected}
