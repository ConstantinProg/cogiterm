"""Synchronous mutations owned by the asyncio thread in probe D."""

from collections import deque
from dataclasses import dataclass, field

type Address = tuple[str, int]


@dataclass
class Session:
    generation: int = 1
    draft: str = ""
    history: deque[str] = field(default_factory=lambda: deque(maxlen=256))
    triggered: bool = False


class Model:
    def __init__(self) -> None:
        self.sessions = {"A": Session(), "B": Session()}
        self.focus = "B"
        self.commands: list[tuple[Address, str]] = []
        self.errors: list[tuple[Address, str]] = []

    def address(self, name: str) -> Address:
        return name, self.sessions[name].generation

    def replace(self, name: str) -> None:
        self.sessions[name] = Session(self.sessions[name].generation + 1)

    def valid(self, target: Address) -> bool:
        if target != self.address(target[0]):
            self.errors.append((target, "stale"))
            return False
        return True

    def line(self, target: Address, text: str) -> None:
        if not self.valid(target):
            return
        session = self.sessions[target[0]]
        session.history.append(text)
        if text == "Выход" and not session.triggered:
            session.triggered = True
            self.command(target, "look")

    def command(self, target: Address, value: str, *, private: bool = False) -> None:
        if self.valid(target) and not private:
            self.commands.append((target, value))

    def edit(self, target: Address, text: str) -> None:
        if self.valid(target):
            session = self.sessions[target[0]]
            session.draft = (session.draft + text)[-32:]
