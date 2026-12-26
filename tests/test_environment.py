"""Headless checks for the M01 research environment."""

import asyncio
import platform
import sys

import pytest
from hypothesis import given
from hypothesis import strategies as st


def test_interpreter() -> None:
    assert sys.implementation.name == "cpython"
    assert (3, 14) <= sys.version_info[:2] < (3, 16)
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
