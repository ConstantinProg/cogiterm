"""Same external wheel and dynamic stdlib test under both runtimes."""

import importlib
import sys
from importlib.metadata import distributions
from pathlib import Path


def main() -> None:
    base = Path(sys.executable).parent / "sets"
    folder = base / (base / "active.txt").read_text(encoding="ascii").strip()
    sys.path.append(str(folder))
    (point,) = (
        entry
        for dist in distributions(path=[str(folder)])
        for entry in dist.entry_points
        if entry.group == "cogiterm.probe"
    )
    if not callable(point.load()):
        raise RuntimeError("Not callable")
    plugin = importlib.import_module(point.module)
    if not Path(plugin.__file__ or "").resolve().is_relative_to(folder):
        raise RuntimeError("Not an external wheel")
    print("entry", point.name, flush=True)
    print("stdlib", plugin.dynamic(), flush=True)


if __name__ == "__main__":
    main()
