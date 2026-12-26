"""Portable probe dispatcher. No network except the loopback fixtures."""

import runpy
import sys
from pathlib import Path

ROOT = Path(sys.executable).resolve().parent


def local_only(event: str, args: tuple[object, ...]) -> None:
    if event == "socket.getaddrinfo" and args[0] != "127.0.0.1":
        raise RuntimeError("external resolution")
    if event in ("socket.connect", "socket.bind", "socket.sendto"):
        address = args[1]
        if not isinstance(address, tuple) or address[0] != "127.0.0.1":
            raise RuntimeError("external socket")


def main() -> None:
    sys.addaudithook(local_only)
    if sys.version_info[:3] != (3, 15, 3) or sys.maxsize < 2**32 or not sys.flags.isolated:
        raise SystemExit("Expected isolated CPython 3.15.3 x64")
    if any(not Path(path).resolve().is_relative_to(ROOT) for path in sys.path):
        raise SystemExit("External sys.path")
    modules = {
        "A": "sdl.probe",
        "B": "accessibility.probe",
        "C": "telnet.probe",
        "D": "loop.probe",
        "E": "portable.host",
    }
    if len(sys.argv) < 2 or sys.argv[1] not in modules:
        raise SystemExit("Choose A, B, C, D or E")
    step = sys.argv.pop(1)
    if step in ("A", "D"):
        number = sys.argv[1]
        if number not in ("2", "3"):
            raise SystemExit("Choose SDL 2 or 3")
        directory = ROOT / ".tools/m012" / ("dll3" if number == "3" else "2/sdl2dll/dll")
        for suffix in ("", "_ttf", "_mixer"):
            path = directory / f"SDL{number}{suffix}.dll"
            if not path.is_file():
                raise SystemExit(f"Отсутствует библиотека {path.name}")
    if step == "E":
        base = ROOT / "sets"
        selected = (base / "active.txt").read_text(encoding="ascii").strip()
        if selected not in ("3.12.0", "3.13.0"):
            raise SystemExit("Unknown set")
        sys.argv[1:] = [str(base / selected)]
    runpy.run_module("experiments." + modules[step], run_name="__main__")


if __name__ == "__main__":
    main()
