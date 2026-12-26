"""The only native screen reader adapter used by the MVP experiments."""

import ctypes as c
import hashlib
from pathlib import Path
from typing import Any

from .prepare import CLIENT, CLIENT_HASH


def load_client(path: Path) -> c.CDLL:
    if hashlib.sha256(path.read_bytes()).hexdigest() != CLIENT_HASH:
        raise ValueError("Unexpected NVDA client SHA-256")
    return c.WinDLL(str(path.resolve()))


class NvdaController:
    name = "NVDA"

    def __init__(self, path: Path = CLIENT):
        self._dll = load_client(path)
        self._test = self._bind("testIfRunning")
        self._speak = self._bind("speakText", c.c_wchar_p)
        self._braille = self._bind("brailleMessage", c.c_wchar_p)
        self._cancel = self._bind("cancelSpeech")

    def _bind(self, name: str, *args: Any) -> Any:
        func = getattr(self._dll, f"nvdaController_{name}")
        func.argtypes = list(args)
        func.restype = c.c_uint32
        return func

    def check(self) -> int:
        return int(self._test())

    def speak(self, text: str) -> int:
        return int(self._speak(text))

    def braille(self, text: str) -> int:
        return int(self._braille(text))

    def cancel_speech(self) -> int:
        return int(self._cancel())
