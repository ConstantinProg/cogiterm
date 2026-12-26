"""Exercise the byte API of the separately installed telnetlib3 wheel."""

import asyncio
from importlib import import_module

from .transcript import CONTROL_LIMIT, LimitExceeded, Transcript

GA, EOR = b"\xf9", b"\xef"
SB = b"\xfa"
NEGOTIATE = (b"\xfb", b"\xfc", b"\xfd", b"\xfe")
OCTETS = tuple(bytes([i]) for i in range(256))


class Capture:
    def __init__(self) -> None:
        self.data = bytearray()

    def write(self, data: bytes) -> None:
        self.data.extend(data)

    def is_closing(self) -> bool:
        return False

    def close(self) -> None:
        pass


class Session:
    def __init__(
        self, output: Capture | asyncio.StreamWriter, encoding: str = "utf-8", *, name: str = "A"
    ) -> None:
        self.name = name
        self.text = Transcript(encoding)
        self.commands: list[tuple[str, str]] = []
        self.writer = import_module("telnetlib3.stream_writer").TelnetWriter(
            output, None, client=True
        )
        self.writer.compression = False
        self.writer.always_wont.add(b"\xc9")
        self.writer.set_ext_send_callback(b"\x18", lambda: "COGITERM")
        self.writer.set_ext_send_callback(b"\x1f", lambda: (24, 80))
        self.writer.set_iac_callback(GA, self.marker)
        self.writer.set_iac_callback(EOR, self.marker)
        self.sb_size = 0

    def marker(self, cmd: bytes) -> None:
        if cmd == GA or self.writer.remote_option.enabled(b"\x19"):
            self.text.prompt()

    def feed(self, chunk: bytes) -> None:
        for value in chunk:
            byte = OCTETS[value]
            if self.writer.cmd_received == SB:
                self.sb_size += 1
                if self.sb_size > CONTROL_LIMIT:
                    raise LimitExceeded("subnegotiation")
            else:
                self.sb_size = 0
            if self.writer.feed_byte(byte):
                self.text.feed(byte, binary=self.writer.remote_option.enabled(b"\x00"))
                if value == 10 and not self.commands and self.text.records:
                    last = self.text.records[-1]
                    if last.kind == "line" and last.text == "Выход":
                        self.commands.append((self.name, "look"))
                        self.writer.write(b"look\r\n")

    def finish(self) -> None:
        if self.writer.iac_received or self.writer.cmd_received in (*NEGOTIATE, SB):
            self.text.errors.append("incomplete-telnet")
        self.text.feed(b"", final=True)
