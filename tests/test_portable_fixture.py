"""Probe E failure paths without installing packages or loading native libraries."""

import asyncio
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from experiments.portable.install import select
from experiments.portable.launch import local_only
from experiments.portable.lifecycle import Lease, Registry, exercise, load
from experiments.portable.prepare import HERE


@pytest.fixture(params=["script", "package"])
def plugin(request: pytest.FixtureRequest, tmp_path: Path) -> tuple[str, Path, Path]:
    name = str(request.param)
    if name == "package":
        metadata = tmp_path / "cogiprobe-1.0.0.dist-info"
        metadata.mkdir()
        (metadata / "METADATA").write_text("Name: cogiprobe\nVersion: 1.0.0\n")
        (metadata / "entry_points.txt").write_text(
            "[cogiterm.probe]\nsample = cogiprobe:activate\n"
        )
        file = tmp_path / "cogiprobe/__init__.py"
        file.parent.mkdir()
        source = HERE / "addon/src/cogiprobe/__init__.py"
    else:
        file = tmp_path / "script.py"
        source = HERE / "script.py"
    file.write_bytes(source.read_bytes())
    request.addfinalizer(lambda: sys.modules.pop("cogiprobe", None))
    return name, tmp_path, file


@pytest.mark.asyncio
async def test_reload(plugin: tuple[str, Path, Path]) -> None:
    name, directory, _ = plugin
    assert await exercise(name, directory) == {"cycles": 50, "effects": 167, "rejected": 17}


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["import", "activate", "stop"])
async def test_failure_cleanup_and_recovery(plugin: tuple[str, Path, Path], stage: str) -> None:
    name, directory, file = plugin
    source = file.read_bytes()
    broken = {
        "import": "raise RuntimeError('import')",
        "activate": "def activate(scope):\n    scope.register(str, str)\n"
        "    raise RuntimeError('activate')",
        "stop": "def activate(scope):\n    scope.register(str, stop)\n"
        "def stop():\n    raise RuntimeError('stop')",
    }
    file.write_text(broken[stage])
    registry = Registry()
    baseline = asyncio.all_tasks()
    with pytest.raises(RuntimeError, match=stage):
        owner = await registry.start(name, load(name, directory))
        await owner.close()
    await asyncio.sleep(0)
    assert not registry.active and not registry.commands and not registry.listeners
    assert not registry.effects and asyncio.all_tasks() == baseline
    file.write_bytes(source)
    owner = await registry.start(name, load(name, directory))
    assert registry.commands[name]("go") == name + "/go"
    await owner.close()


@pytest.mark.asyncio
async def test_old_owner_cannot_unregister_replacement() -> None:
    registry = Registry()

    def activate(scope: Lease) -> None:
        scope.register(str, lambda: None)

    old = await registry.start("a", activate)
    with pytest.raises(ValueError, match="already active"):
        await registry.start("a", activate)
    await old.close()
    current = await registry.start("a", activate)
    old.emit("late")
    await old.close()
    assert registry.rejected == 1 and not registry.effects
    assert registry.active["a"] is current
    await current.close()


def test_failed_switch_preserves_manifest(tmp_path: Path) -> None:
    active = tmp_path / "active.txt"
    active.write_text("3.12.0")
    with patch("experiments.portable.install.check", return_value={"native": "3.13.0"}):
        with (
            patch.object(Path, "replace", side_effect=PermissionError),
            pytest.raises(PermissionError),
        ):
            select(tmp_path, "3.13.0")
    assert active.read_text() == "3.12.0"


def test_reject_external_network() -> None:
    local_only("socket.connect", (None, ("127.0.0.1", 42)))
    with pytest.raises(RuntimeError):
        local_only("socket.connect", (None, ("192.0.2.1", 42)))
    with pytest.raises(RuntimeError):
        local_only("socket.getaddrinfo", ("example.invalid",))
