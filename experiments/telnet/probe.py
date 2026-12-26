"""Fixed wire oracles for offline replay and an IPv4 loopback exchange."""

import argparse
import asyncio
import platform
from collections.abc import Iterator
from dataclasses import dataclass
from importlib.metadata import version
from itertools import pairwise
from random import Random

from .adapter import Capture, Session
from .transcript import Record

wire = bytes.fromhex
EXIT = Record("line", "Выход", ((0, 5),))
PROMPT = Record("prompt", "HP 10>")
LINE = "\x1b[31mВыход\x1b[0m\r\n".encode()
OFFERS = wire("ff fb c9 ff fb 56 ff fd c9 ff fd 56")
REFUSAL = wire("ff fe c9 ff fe 56 ff fc c9 ff fc 56")


@dataclass(frozen=True)
class Case:
    name: str
    data: bytes
    reply: bytes = b""
    records: tuple[Record, ...] = ()
    encoding: str = "utf-8"
    errors: tuple[str, ...] = ()
    commands: tuple[tuple[str, str], ...] = ()


CASES = (
    Case(
        "reference",
        OFFERS + LINE + b"HP 10>\xff\xf9\r\n",
        REFUSAL + b"look\r\n",
        (EXIT, PROMPT),
        commands=(("A", "look"),),
    ),
    Case("once", LINE * 2, b"look\r\n", (EXIT, EXIT), commands=(("A", "look"),)),
    Case("echo-sga", wire("fffb01 fffb01 fffc01 fffd03 fffe03"), wire("fffd01 fffb03")),
    Case("unknown", wire("fffbfe fffdfe"), wire("fffefe fffcfe")),
    Case(
        "ttype-naws",
        wire("fffd18 fffa1801fff0 fffd1f"),
        wire("fffb18 fffa1800") + b"COGITERM" + wire("fff0 fffb1f fffa1f00500018fff0"),
    ),
    Case(
        "eor",
        b"HP \xff\xef10>\xff\xfb\x19\xff\xef\n\n",
        wire("fffd19"),
        (PROMPT, Record("line", "")),
    ),
    Case("nvt", b"a\r\x00b\r\n", records=(Record("line", "a\rb"),)),
    Case(
        "binary",
        wire("fffb00 fffd00 df ffff 0d0a"),
        wire("fffd00 fffb00"),
        (Record("line", "Яя\r"),),
        "cp1251",
    ),
    Case("utf8-eof", b"x\xd0", records=(Record("eof", "x�"),)),
    Case("broken-iac", b"old\xff", records=(Record("eof", "old"),), errors=("incomplete-telnet",)),
    Case("reconnect", b"new\n", records=(Record("line", "new"),)),
    Case("broken-sb", wire("fffa18"), errors=("incomplete-telnet",)),
    Case("broken-csi", b"ok\x1b[3", records=(Record("eof", "ok"),), errors=("incomplete-control",)),
    Case("continue", b"HP 10> more\n", records=(Record("line", "HP 10> more"),)),
    Case(
        "burst",
        (b"\x1b]52;ignored\x07" + LINE) * 100,
        b"look\r\n",
        (EXIT,) * 100,
        commands=(("A", "look"),),
    ),
)


def partitions(data: bytes) -> Iterator[list[bytes]]:
    yield [data]
    yield [data[i : i + 1] for i in range(len(data))]
    if len(data) < 256:
        for i in range(1, len(data)):
            yield [data[:i], data[i:]]
    else:
        rng = Random(104)
        for _ in range(200):
            cuts = [0, *sorted(rng.sample(range(1, len(data)), 64)), len(data)]
            yield [data[a:b] for a, b in pairwise(cuts)]


def check(case: Case, session: Session, reply: bytes) -> None:
    text = session.text
    expected = [r.text.replace("\r", " ") for r in case.records if r.text]
    for name, actual, wanted in (
        ("wire", reply, case.reply),
        ("records", tuple(text.records), case.records),
        ("speech", text.speech, expected),
        ("commands", tuple(session.commands), case.commands),
        ("errors", tuple(text.errors), case.errors),
    ):
        if actual != wanted:
            raise AssertionError(f"{case.name} {name}: {actual!r} != {wanted!r}")


def replay() -> None:
    for case in CASES:
        count = 0
        for chunks in partitions(case.data):
            count += 1
            output = Capture()
            session = Session(output, case.encoding)
            for chunk in chunks:
                session.feed(chunk)
            session.finish()
            check(case, session, bytes(output.data))
        print(case.name, count, case.reply.hex() or "-")


async def loopback() -> None:
    peers: asyncio.Queue[tuple[asyncio.StreamReader, asyncio.StreamWriter]] = asyncio.Queue()

    def accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peers.put_nowait((reader, writer))

    async with await asyncio.start_server(accept, "127.0.0.1", 0) as server:
        address = server.sockets[0].getsockname()
        for case in CASES:
            async with asyncio.timeout(5):
                reader, client = await asyncio.open_connection(*address, limit=128)
                incoming, peer = await peers.get()
                try:
                    session = Session(client, case.encoding)
                    prefix = b""
                    payload = case.data
                    if case.name == "reference":
                        payload = payload.removeprefix(OFFERS)
                        peer.write(OFFERS)
                        await peer.drain()
                        session.feed(await reader.readexactly(len(OFFERS)))
                        await client.drain()
                        prefix = await incoming.readexactly(len(REFUSAL))
                        if prefix != REFUSAL:
                            raise AssertionError(f"Unexpected negotiation: {prefix.hex()}")
                    peer.write(payload)
                    await peer.drain()
                    peer.write_eof()
                    if case.name == "burst":
                        await asyncio.sleep(0.05)
                    while chunk := await reader.read(97):
                        session.feed(chunk)
                        await client.drain()
                    session.finish()
                    client.write_eof()
                    reply = prefix + await incoming.read()
                    check(case, session, reply)
                    print(case.name, len(case.data), reply.hex() or "-")
                finally:
                    client.close()
                    peer.close()
                    await asyncio.gather(client.wait_closed(), peer.wait_closed())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("replay", "loopback"))
    mode = parser.parse_args().mode
    print(mode, platform.platform(), platform.python_version(), version("telnetlib3"))
    if mode == "replay":
        replay()
    else:
        asyncio.run(loopback())
