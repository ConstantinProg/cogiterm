"""Headless invariants for the SDL/asyncio comparison."""

import asyncio
import json
from queue import Full
from unittest.mock import AsyncMock, Mock, patch

import pytest

from experiments.accessibility.service import ScreenReaderService
from experiments.loop.model import Model
from experiments.loop.probe import Bridge, Frame, core, signal, summary
from experiments.loop.replay import TRACE, Event, Output, expand, replay, verify
from experiments.loop.traffic import schedule


@pytest.mark.asyncio
async def test_replay_is_stable() -> None:
    await verify()


@pytest.mark.asyncio
async def test_events_have_expected_effects(caplog: pytest.LogCaptureFixture) -> None:
    marker = "HIDDEN-43b7b1da"
    log = await replay(marker)
    assert marker not in log + caplog.text
    events = json.loads(log)
    assert [row[0] for row in events] == [event.ms for event in TRACE]
    assert events[2][4][0] == [1, ["Выход", "Выход"], ""]
    _, _, _, focus, snapshots, commands, errors, calls = events[-1]
    assert focus == "B"
    assert snapshots == [[2, ["Новая сессия"], ""], [1, ["Готово"], "осмотреться"]]
    a, b = ["A", 1], ["B", 1]
    assert commands == [
        [a, "look"],
        [b, "ready"],
        [b, "local"],
        [["A", 2], "shared"],
        [b, "tick skipped=3"],
    ]
    assert errors == [
        [a, "stale"],
        [b, "subscriber-RuntimeError"],
        [["A", 2], "alias-limit"],
        [b, "subscriber-timeout"],
    ]
    assert calls == [
        [channel, line]
        for line in ("Выход", "Выход", "Готово")
        for channel in ("speech", "braille")
    ]


@pytest.mark.asyncio
async def test_virtual_completion_order() -> None:
    starts = (Event(0, "start", "A", "first"), Event(1, "start", "B", "second"))
    for left, right in (("A", "B"), ("B", "A")):
        trace = (*starts, Event(2, "finish", left), Event(2, "finish", right))
        commands = json.loads(await replay("", trace))[-1][5]
        assert [address[0] for address, _ in commands] == [left, right]


def test_bounded_history_and_generation() -> None:
    model = Model()
    original = model.address("A")
    for n in range(1000):
        model.line(original, str(n))
    history = model.sessions["A"].history
    assert len(history) == 256 and history[0] == "744" and history[-1] == "999"
    model.replace("A")
    model.line(original, "Выход")
    model.edit(original, "hidden")
    assert not model.sessions["A"].history and not model.sessions["A"].draft
    model.line(model.address("A"), "Выход")
    assert model.commands == [(("A", 2), "look")]


def test_alias_budget() -> None:
    assert expand("a", {"a": "b", "b": "go"}) == "go"
    with pytest.raises(ValueError, match="alias-limit"):
        expand("a", {"a": "b", "b": "a"})
    with pytest.raises(ValueError, match="alias-limit"):
        expand("0", {str(i): str(i + 1) for i in range(9)})


@pytest.mark.asyncio
async def test_full_queues_shutdown() -> None:
    bridge = Bridge()
    bridge.loop = asyncio.get_running_loop()
    for i in range(64):
        bridge.inputs.put_nowait((float(i), str(i)))
        bridge.publish(Frame("load", (), str(i), i, 0))
    with pytest.raises(Full):
        bridge.inputs.put_nowait((64, "overflow"))
    bridge.stop = True
    await asyncio.to_thread(bridge.notify)
    await asyncio.wait_for(bridge.wake.wait(), timeout=2)
    assert bridge.stop
    assert bridge.frames.get_nowait().inputs == 63
    assert [bridge.inputs.get_nowait()[1] for _ in range(64)] == [str(i) for i in range(64)]


def test_measurement_plan() -> None:
    assert summary([float(i) for i in range(100, 0, -1)]) == [50, 95, 99, 100]
    assert summary([]) == []
    assert sum(round(duration * rate) for _, duration, rate in schedule(False)) == 14500


def test_phase_signal_respects_output_settings() -> None:
    output = Output()
    reader = ScreenReaderService(lambda: output)
    reader.reconnect()
    assert signal(reader, "idle", "detect")["codes"] == {}
    assert not output.calls
    reader.toggle("speech")
    assert signal(reader, "hold", "braille")["codes"] == {"braille": 0}
    assert output.calls == [("braille", "Перемещение")]


@pytest.mark.asyncio
async def test_stop_cancels_pending_read_and_handler() -> None:
    baseline = asyncio.all_tasks()
    bridge = Bridge()
    started = asyncio.Event()

    async def read(size: int) -> bytes:
        started.set()
        await asyncio.Event().wait()
        raise AssertionError("Unexpected read completion")

    writer = Mock(wait_closed=AsyncMock())
    async with asyncio.timeout(2):
        with (
            patch("asyncio.open_connection", return_value=(Mock(read=read), writer)),
            patch("experiments.loop.probe.Session"),
        ):
            task = asyncio.create_task(core(0, bridge, {}))
            await started.wait()
            bridge.publish(Frame("load", (), "", 0, 0))
            for i in range(64):
                bridge.inputs.put_nowait((float(i), str(i)))
            bridge.stop = True
            bridge.notify()
            with pytest.raises(asyncio.CancelledError):
                await task
    writer.close.assert_called_once()
    writer.wait_closed.assert_awaited_once()
    assert baseline == asyncio.all_tasks()
