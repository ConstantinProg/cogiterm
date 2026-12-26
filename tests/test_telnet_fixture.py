"""Text checks run in base CI. Wire checks require the probe's separate wheel set."""

from importlib.util import find_spec

import pytest

from experiments.telnet.adapter import Capture, Session
from experiments.telnet.probe import LINE, partitions, replay
from experiments.telnet.transcript import (
    CONTROL_LIMIT,
    LINE_LIMIT,
    LimitExceeded,
    Record,
    Transcript,
)

with_telnet = pytest.mark.skipif(find_spec("telnetlib3") is None, reason="M01.4 wheel set")


@pytest.mark.parametrize(
    ("data", "record"),
    [
        ("\x1b[31mПривет\x1b[0m\r\n".encode(), Record("line", "Привет", ((0, 6),))),
        ("е́ 👩‍💻\n".encode(), Record("line", "е́ 👩‍💻")),
        (b"\x1b[2Jok\x1b]52;hidden\a\x1bPmore\x1b\\\n", Record("line", "ok")),
        (b"\x1b]0;title\x1b\\x\x1b[31my\x1b[39mz\n", Record("line", "xyz", ((1, 2),))),
        (b"ok\x1b[1", Record("eof", "ok")),
        (b"ok\xd0", Record("eof", "ok�")),
    ],
)
def test_text_fragments(data: bytes, record: Record) -> None:
    for chunks in partitions(data):
        text = Transcript()
        for chunk in chunks:
            text.feed(chunk)
        text.feed(b"", final=True)
        assert text.records == [record]
        assert text.speech == [record.text]
        assert text.errors == (["incomplete-control"] if data.endswith(b"[1") else [])


def test_open_tail() -> None:
    text = Transcript()
    text.feed(b"HP 10>")
    text.feed(b"")
    assert text.tail == "HP 10>"
    assert not text.records and not text.speech
    text.feed(b" more\n")
    assert text.records == [Record("line", "HP 10> more")]


def test_prompt_rule_suppresses_duplicate() -> None:
    text = Transcript(infer_prompt=True)
    for _ in range(2):
        text.feed(b"HP 10>")
        text.feed(b"")
        assert text.tail == "HP 10>"
        text.prompt()
        text.feed(b"\r\n")
    assert text.records == [Record("prompt", "HP 10>")] * 2
    assert text.speech == ["HP 10>"] * 2


@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("terminator", [b"\a", b"\x1b\\"])
def test_osc_budget(delta: int, terminator: bytes) -> None:
    data = b"\x1b]" + b"x" * (CONTROL_LIMIT + delta - 2 - len(terminator)) + terminator
    text = Transcript()
    if delta > 0:
        with pytest.raises(LimitExceeded, match="control"):
            text.feed(data)
    else:
        text.feed(data + b"ok\n")
        assert text.speech == ["ok"]


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_line_budget(delta: int) -> None:
    data = ("я" * (LINE_LIMIT // 2)).encode()
    text = Transcript()
    if delta > 0:
        with pytest.raises(LimitExceeded, match="line"):
            text.feed(data + b"x")
    else:
        line = data[: LINE_LIMIT + 2 * delta] + b"x" * -delta
        text.feed(line + b"\n")
        assert text.speech == [line.decode()]


@with_telnet
def test_wire_replay() -> None:
    replay()


@with_telnet
def test_option_state() -> None:
    session = Session(Capture())
    session.feed(bytes.fromhex("fffb01 fffd03"))
    assert session.writer.remote_option.enabled(b"\x01")
    assert session.writer.local_option.enabled(b"\x03")
    session.feed(bytes.fromhex("fffc01 fffe03"))
    assert not session.writer.remote_option.enabled(b"\x01")
    assert not session.writer.local_option.enabled(b"\x03")


@with_telnet
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_sb_budget(delta: int) -> None:
    output = Capture()
    session = Session(output)
    data = b"\xff\xfa\x18\x01" + b"x" * (CONTROL_LIMIT + delta - 4) + b"\xff\xf0"
    if delta > 0:
        with pytest.raises(LimitExceeded, match="subnegotiation"):
            session.feed(data)
        assert not output.data
    else:
        session.feed(data)
        assert output.data == b"\xff\xfa\x18\x00COGITERM\xff\xf0"


@with_telnet
@pytest.mark.parametrize(
    "data",
    [
        b"\xff\xfa" + b"x" * (CONTROL_LIMIT + 1),
        b"\x1b]" + b"x" * CONTROL_LIMIT,
        b"x" * (LINE_LIMIT + 1),
    ],
)
def test_independent_sessions(data: bytes) -> None:
    a = Session(Capture())
    b = Session(Capture(), name="B")
    b.feed(LINE[:6])
    with pytest.raises(LimitExceeded):
        a.feed(data)
    b.feed(LINE[6:])
    b.finish()
    assert b.commands == [("B", "look")]
    assert b.text.speech == ["Выход"]
    assert not a.commands
