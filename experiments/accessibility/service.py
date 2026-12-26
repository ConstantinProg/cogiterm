"""Single-threaded screen reader service shared by the SDL and console probes."""

import threading
from collections import deque
from collections.abc import Callable
from typing import Literal, Protocol

type Channel = Literal["speech", "braille"]


class ScreenReader(Protocol):
    """Adapters return zero on success and a diagnostic code otherwise."""

    @property
    def name(self) -> str: ...
    def check(self) -> int: ...
    def speak(self, text: str) -> int: ...
    def braille(self, text: str) -> int: ...
    def cancel_speech(self) -> int: ...


class ScreenReaderService:
    def __init__(self, factory: Callable[[], ScreenReader]):
        self._factory = factory
        self._reader: ScreenReader | None = None
        self.thread = threading.get_native_id()
        self.speech = True
        self.braille = True
        self._speech: deque[str] = deque(maxlen=8)
        self._braille: deque[str] = deque(maxlen=1)

    def _check_thread(self) -> None:
        if threading.get_native_id() != self.thread:
            raise RuntimeError("Cross-thread call")

    def _connected(self) -> ScreenReader:
        self._check_thread()
        if self._reader is None:
            raise RuntimeError("Screen reader not connected")
        return self._reader

    def reconnect(self) -> None:
        self._check_thread()
        self._speech.clear()
        self._braille.clear()
        self._reader = None
        self._reader = self._factory()

    def status(self) -> dict[str, object]:
        reader = self._connected()
        code = reader.check()
        return {"reader": reader.name, "code": code, "ready": code == 0}

    def announce(
        self, text: str, *, manual: bool = False, background: bool = False, private: bool = False
    ) -> None:
        self._check_thread()
        if private or background or not text:
            return
        if self.speech:
            if manual:
                self._speech.clear()
            self._speech.append(text)
        if self.braille:
            self._braille.append(text)

    def toggle(self, channel: Channel) -> None:
        self._check_thread()
        if channel == "speech":
            self.speech = not self.speech
            self._speech.clear()
        elif channel == "braille":
            self.braille = not self.braille
            self._braille.clear()
        else:
            raise ValueError(channel)

    def cancel(self) -> int:
        reader = self._connected()
        self._speech.clear()
        return reader.cancel_speech() if self.speech else 0

    def send(self, channel: Channel, text: str) -> int:
        reader = self._connected()
        if channel == "speech":
            return reader.speak(text) if self.speech else 0
        if channel == "braille":
            return reader.braille(text) if self.braille else 0
        raise ValueError(channel)

    def flush(self) -> dict[str, int]:
        self._connected()
        result: dict[str, int] = {}
        if self._speech:
            result["speech"] = self.send("speech", self._speech.popleft())
        if self._braille:
            result["braille"] = self.send("braille", self._braille.popleft())
        return result
