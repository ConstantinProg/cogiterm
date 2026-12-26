"""Interactive SDL fixture. No user text leaves the process or enters reports."""

import argparse
import json
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from experiments.sdl.editor import rows
from experiments.sdl.events import Input
from experiments.sdl.native import Native
from experiments.sdl.view import draw

from .nvda import NvdaController
from .service import ScreenReaderService

HELP = (
    "F3 сессия. F4 повтор. F5 речь. F6 Брайль. "
    "F8 переподключение. Page Up и Page Down история. Escape выход."
)


class Controls(Input):
    def __init__(self, output: ScreenReaderService, allow_cancel: bool):
        super().__init__()
        self.output = output
        self.allow_cancel = allow_cancel
        self.cancel_requested = False
        self.reconnect = False

    def key(self, n: Native, event: Any) -> None:
        s = n.s
        key = event.key if n.three else event.keysym.sym
        if self.draft.preedit:
            super().key(n, event)
            return
        if key in (s.SDLK_PAGEUP, s.SDLK_PAGEDOWN):
            super().key(n, event)
            self.output.announce(rows(self.first)[0], manual=True)
        elif not s.SDLK_F1 <= key <= s.SDLK_F8 or key == s.SDLK_F2:
            super().key(n, event)
        elif not event.repeat:
            if key == s.SDLK_F1:
                self.output.announce(HELP, manual=True)
            elif key == s.SDLK_F3:
                self.output.announce("Сессия А. Поле ввода.", manual=True)
            elif key == s.SDLK_F4:
                self.output.announce(rows(self.first)[0], manual=True)
            elif key in (s.SDLK_F5, s.SDLK_F6):
                speech = key == s.SDLK_F5
                self.output.toggle("speech" if speech else "braille")
                enabled = self.output.speech if speech else self.output.braille
                self.output.announce(
                    ("Речь" if speech else "Брайль") + (". Включено" if enabled else ". Выключено"),
                    manual=True,
                )
            elif key == s.SDLK_F7 and self.allow_cancel:
                self.cancel_requested = True
            elif key == s.SDLK_F8:
                self.reconnect = True


def run(number: int, output: ScreenReaderService, silent_check: bool, allow_cancel: bool) -> int:
    controls = Controls(output, allow_cancel)
    report: dict[str, object] = {"sdl": number}
    with ExitStack() as stack:
        n = Native(number, "desktop", "dummy", stack, hidden=silent_check)
        report["video"] = n.s.SDL_GetCurrentVideoDriver().decode()
        report["versions"] = n.versions()
        while controls.running:
            controls.reconnect = False
            controls.cancel_requested = False
            errors: set[str] = set()
            try:
                output.reconnect()
                status = output.status()
                report.update(status)
                report["same_thread"] = n.owner == output.thread
                ready = bool(status["ready"])
            except (OSError, ValueError, RuntimeError, AttributeError) as exc:
                report["error"] = type(exc).__name__
                ready = False
            if ready and not silent_check:
                controls.output.announce("Когитерм. Сессия А. F1 помощь.")
            dirty = True
            while controls.running and not controls.reconnect:
                if not silent_check:
                    dirty = controls.poll(n) or dirty
                if controls.reconnect or not controls.running:
                    break
                if ready and not silent_check:
                    previous_errors = errors.copy()
                    if controls.cancel_requested:
                        if output.cancel():
                            errors.add("cancel")
                    for channel, code in output.flush().items():
                        if code:
                            errors.add(channel)
                        else:
                            errors.discard(channel)
                    if errors != previous_errors:
                        if errors:
                            ready = bool(output.status()["ready"])
                        dirty = True
                controls.cancel_requested = False
                if dirty:
                    label = str(report["reader"]) if ready else "Reader unavailable  /  F8"
                    if errors:
                        label += "  error: " + ", ".join(sorted(errors))
                    label += f"   S:{int(controls.output.speech)} B:{int(controls.output.braille)}"
                    draw(n, controls.draft, controls.first, (1.0, 1.5, 2.0)[controls.zoom], label)
                    dirty = False
                if silent_check:
                    folder = Path("artifacts/accessibility")
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / f"sdl{number}-service.json").write_text(
                        json.dumps(report, indent=2) + "\n", encoding="utf-8"
                    )
                    return 0 if ready and report["same_thread"] else 2
                time.sleep(0.008)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", choices=(2, 3), type=int)
    parser.add_argument("--silent-check", action="store_true")
    parser.add_argument(
        "--allow-cancel", action="store_true", help="F7 may silence other NVDA speech"
    )
    args = parser.parse_args()
    sys.exit(
        run(args.number, ScreenReaderService(NvdaController), args.silent_check, args.allow_cancel)
    )
