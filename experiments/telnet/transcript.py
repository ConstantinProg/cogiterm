"""Text side of probe C. No transport, clock or frontend dependencies."""

import codecs
from dataclasses import dataclass

CONTROL_LIMIT = 16 * 1024
LINE_LIMIT = 64 * 1024
ESC = "\x1b"


class LimitExceeded(ValueError):
    """Stop only the offending connection."""


@dataclass(frozen=True)
class Record:
    kind: str
    text: str
    red: tuple[tuple[int, int], ...] = ()


class Transcript:
    def __init__(self, encoding: str = "utf-8", *, infer_prompt: bool = False) -> None:
        self.decoder = codecs.getincrementaldecoder(encoding)(errors="replace")
        self.records: list[Record] = []
        self.speech: list[str] = []
        self.errors: list[str] = []
        self.chars: list[str] = []
        self.ranges: list[tuple[int, int]] = []
        self.red = False
        self.size = 0
        self.state = "text"
        self.control_size = 0
        self.params = ""
        self.pending_cr = False
        self.after_prompt = False
        self.infer_prompt = infer_prompt
        self.announced = False

    @property
    def tail(self) -> str:
        return "".join(self.chars)

    def prompt(self) -> None:
        if self.pending_cr:
            self.append("\r")
            self.pending_cr = False
        self.commit("prompt")

    def commit(self, kind: str) -> None:
        if not self.chars and (kind != "line" or self.after_prompt):
            if kind == "line":
                self.after_prompt = False
            return
        text = self.tail
        self.records.append(Record(kind, text, tuple(self.ranges)))
        if text and not (self.announced and text == "HP 10>"):
            self.speech.append(text.replace("\r", " "))
        self.after_prompt = kind == "prompt"
        self.announced = False
        self.chars.clear()
        self.ranges.clear()
        self.size = 0

    def append(self, char: str) -> None:
        self.size += len(char.encode())
        if self.size > LINE_LIMIT:
            raise LimitExceeded("line")
        pos = len(self.chars)
        if self.red:
            start = pos
            if self.ranges and self.ranges[-1][1] == pos:
                start = self.ranges.pop()[0]
            self.ranges.append((start, pos + 1))
        self.chars.append(char)
        if self.infer_prompt and pos == 5 and self.tail == "HP 10>":
            self.speech.append(self.tail)
            self.announced = True

    def control(self, char: str) -> None:
        self.control_size += len(char.encode())
        if self.control_size > CONTROL_LIMIT:
            raise LimitExceeded("control")
        if self.state == "esc":
            if char in "]PX^_":
                self.state = "osc" if char == "]" else "string"
            elif char == "[":
                self.state = "csi"
                self.params = ""
            elif not " " <= char <= "/":
                self.state = "text"
        elif self.state == "csi":
            if "@" <= char <= "~":
                if char == "m" and len(self.params) <= 64:
                    for param in self.params.split(";"):
                        if param in ("", "0", "39"):
                            self.red = False
                        elif param == "31":
                            self.red = True
                self.state = "text"
            elif len(self.params) <= 64:
                self.params += char
        elif char == ESC:
            self.state = "osc-esc" if self.state.startswith("osc") else "string-esc"
        elif (self.state.startswith("osc") and char == "\a") or (
            self.state.endswith("-esc") and char == "\\"
        ):
            self.state = "text"
        else:
            self.state = self.state.removesuffix("-esc")

    def feed(self, data: bytes, *, binary: bool = False, final: bool = False) -> None:
        for char in self.decoder.decode(data, final):
            if self.state != "text":
                self.control(char)
                continue
            if self.pending_cr:
                self.pending_cr = False
                if char != "\n":
                    self.append("\r")
            if char == ESC:
                self.state = "esc"
                self.control_size = 1
            elif char == "\n":
                self.commit("line")
            elif char == "\r":
                if binary:
                    self.append(char)
                else:
                    self.pending_cr = True
            elif char == "\t" or (" " <= char and not "\x7f" <= char <= "\x9f"):
                self.append(char)
        if final:
            if self.state != "text":
                self.errors.append("incomplete-control")
            if self.pending_cr:
                self.append("\r")
            self.commit("eof")
