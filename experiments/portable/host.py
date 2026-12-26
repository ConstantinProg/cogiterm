"""Start the extension probe in a fresh interpreter."""

import asyncio
import importlib
import json
import sys
from pathlib import Path

from .lifecycle import exercise


def run(folder: Path) -> dict[str, object]:
    sys.path.append(str(folder))
    try:
        native = importlib.import_module("orjson")
        binary = Path(importlib.import_module("orjson.orjson").__file__ or "").resolve()
        if not binary.is_relative_to(folder.resolve()) or binary.suffix != ".pyd":
            raise ValueError("unexpected native path")
        if native.loads(native.dumps({"value": 42})) != {"value": 42}:
            raise ValueError("native round trip")
        return {
            "native": native.__version__,
            "binary": binary.name,
            "script": asyncio.run(exercise("script", Path(__file__).parent)),
            "package": asyncio.run(exercise("package", folder)),
        }
    finally:
        sys.path.pop()


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve())))
