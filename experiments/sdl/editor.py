"""Common text-input fixture for both bindings. No native imports."""

import unicodedata
from dataclasses import dataclass


@dataclass
class Draft:
    text: str = ""
    cursor: int = 0
    preedit: str = ""

    def boundaries(self) -> list[int]:
        # Pyright 1.1.414 types these as str. CPython 3.15.3 yields Segment objects.
        ends = [0]
        for part in unicodedata.iter_graphemes(self.text):
            ends.append(part.end)  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType, reportUnknownArgumentType]
        return ends

    def commit(self, value: str) -> None:
        self.preedit = ""
        pos = self.cursor + len(value)
        self.text = self.text[: self.cursor] + value + self.text[self.cursor :]
        # A new character may join the next grapheme (e.g. a ZWJ).
        self.cursor = next(end for end in self.boundaries() if end >= pos)

    def paste(self, value: str) -> None:
        self.commit(" ".join(value.splitlines()))

    def move(self, delta: int) -> None:
        ends = self.boundaries()
        index = ends.index(self.cursor) + delta
        self.cursor = ends[max(0, min(index, len(ends) - 1))]

    def backspace(self) -> None:
        end = self.cursor
        self.move(-1)
        self.text = self.text[: self.cursor] + self.text[end:]
        self.commit("")


def rows(first: int) -> list[str]:
    return [
        f"{n:04}   Северный зал   /   North Hall     HP  100     MP  75     Выходы   С   В"
        for n in range(first, first + 10)
    ]
