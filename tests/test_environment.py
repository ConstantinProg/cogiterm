"""Headless checks for the M01 research environment."""

import asyncio
import platform
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st


def test_interpreter() -> None:
    assert sys.implementation.name == "cpython"
    pin = Path(__file__).resolve().parents[1] / ".python-version"
    assert platform.python_version() == pin.read_text(encoding="utf-8").strip()
    if sys.platform == "win32":
        assert platform.machine().lower() in {"amd64", "x86_64"}
        assert sys.maxsize == 2**63 - 1


@pytest.mark.asyncio
async def test_loop_runs_scheduled_callback() -> None:
    loop = asyncio.get_running_loop()
    ready = asyncio.Event()
    loop.call_soon(ready.set)
    await asyncio.wait_for(ready.wait(), timeout=5)


@given(st.text())
def test_unicode_round_trip(text: str) -> None:
    assert text.encode("utf-8").decode("utf-8") == text
