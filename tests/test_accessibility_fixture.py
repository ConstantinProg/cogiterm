"""Exercise the same service as the SDL and console probes without a live reader."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from experiments.accessibility.nvda import NvdaController
from experiments.accessibility.probe import sample
from experiments.accessibility.service import ScreenReaderService


class RecordingReader:
    name = "Test reader"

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
        self.calls.append(("cancel", ""))
        return 0


@pytest.fixture
def connected() -> tuple[ScreenReaderService, RecordingReader]:
    reader = RecordingReader()
    service = ScreenReaderService(lambda: reader)
    service.reconnect()
    return service, reader


def test_manual_priority_and_latest_braille(connected: tuple[ScreenReaderService, RecordingReader]):
    service, reader = connected
    for i in range(10):
        service.announce(str(i))
    service.flush()
    assert reader.calls == [("speech", "2"), ("braille", "9")]
    service.announce("Север", manual=True)
    assert service.flush() == {"speech": 0, "braille": 0}
    assert reader.calls[-2:] == [("speech", "Север"), ("braille", "Север")]
    assert service.flush() == {}


def test_cancel_keeps_braille_pending(connected: tuple[ScreenReaderService, RecordingReader]):
    service, reader = connected
    service.announce("Зал")
    assert service.cancel() == 0
    assert service.flush() == {"braille": 0}
    assert reader.calls == [("cancel", ""), ("braille", "Зал")]


def test_hidden_input_and_background_are_suppressed(
    connected: tuple[ScreenReaderService, RecordingReader],
):
    service, reader = connected
    service.announce("secret", private=True, manual=True)
    service.announce("background", background=True)
    assert service.flush() == {}
    assert not reader.calls


def test_channels_toggle_independently(connected: tuple[ScreenReaderService, RecordingReader]):
    service, reader = connected
    service.announce("old")
    service.toggle("speech")
    service.announce("new")
    service.flush()
    service.toggle("speech")
    service.toggle("braille")
    service.announce("next")
    service.flush()
    assert reader.calls == [("braille", "new"), ("speech", "next")]


def test_reconnection_discards_stale_messages():
    first, second = RecordingReader(), RecordingReader()
    readers = iter([first, second])
    service = ScreenReaderService(lambda: next(readers))
    service.reconnect()
    service.toggle("speech")
    service.announce("stale")
    service.reconnect()
    assert service.flush() == {}
    service.announce("new")
    service.flush()
    assert not first.calls
    assert second.calls == [("braille", "new")]


def test_nvda_failure_does_not_skip_other_channel():
    dll = Mock()
    dll.nvdaController_speakText.return_value = 1722
    dll.nvdaController_brailleMessage.return_value = 0
    with patch("experiments.accessibility.nvda.load_client", return_value=dll):
        service = ScreenReaderService(NvdaController)
        service.reconnect()
        service.announce("Б")
        assert service.flush() == {"speech": 1722, "braille": 0}
        dll.nvdaController_brailleMessage.assert_called_once_with("Б")
        dll.nvdaController_cancelSpeech.assert_not_called()


def test_cross_thread_send_is_rejected(connected: tuple[ScreenReaderService, RecordingReader]):
    service, reader = connected
    with (
        ThreadPoolExecutor(max_workers=1) as pool,
        pytest.raises(RuntimeError, match="Cross-thread"),
    ):
        pool.submit(service.send, "speech", "test").result()
    assert not reader.calls


def test_missing_dll_is_reported():
    with pytest.raises(FileNotFoundError):
        NvdaController(Path(__file__).parent / "absent-sdk" / "nvda.dll")


def test_probe_uses_injected_reader():
    reader = RecordingReader()
    service = ScreenReaderService(lambda: reader)
    output = Mock(spec=Path)
    assert sample(service, "both", output, 1) == 0
    report = json.loads(output.write_text.call_args.args[0])
    assert report["samples"][0]["reader"] == reader.name
    assert reader.calls == [("speech", "Когитерм один. Север."), ("braille", "Маяк 21")]
