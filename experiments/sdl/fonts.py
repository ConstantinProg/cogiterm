"""Check one missing Arial glyph with a real secondary font, without a display."""

import argparse
import ctypes as c
import hashlib
import os
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from .native import Native


def pixels(n: Native, font: Any) -> str:
    color = n.s.SDL_Color(255, 255, 255, 255)
    text = "💻".encode()
    if n.three:
        surface = n.require(n.ttf.TTF_RenderText_Blended(font, text, 0, color))
    else:
        surface = n.require(n.ttf.TTF_RenderUTF8_Blended(font, text, color))
    try:
        info = surface.contents
        data = c.string_at(info.pixels, info.pitch * info.h)
        return hashlib.sha256(data).hexdigest()
    finally:
        if n.three:
            n.s.SDL_DestroySurface(surface)
        else:
            n.s.SDL_FreeSurface(surface)


def check(number: int) -> None:
    with ExitStack() as stack:
        n = Native(number, "dummy", "dummy", stack)
        t = n.ttf
        path = Path(os.environ["WINDIR"]) / "Fonts" / "seguiemj.ttf"
        fallback = n.require(t.TTF_OpenFont(str(path).encode(), 18))
        stack.callback(t.TTF_CloseFont, fallback)
        base = n.font(18)
        glyph = t.TTF_FontHasGlyph if n.three else t.TTF_GlyphIsProvided32
        if glyph(base, 0x1F4BB) or not glyph(fallback, 0x1F4BB):
            raise RuntimeError("Unexpected font coverage for U+1F4BB")
        before = pixels(n, base)
        reference = pixels(n, fallback)
        if n.three:
            n.check(t.TTF_AddFallbackFont(base, fallback))
            stack.callback(t.TTF_ClearFallbackFonts, base)
            print(f"SDL3: late registration changed surface={pixels(n, base) != before}")
            # Compare a fresh instance configured before the first layout.
            arial = path.with_name("arial.ttf")
            fresh = n.require(t.TTF_OpenFont(str(arial).encode(), 18))
            stack.callback(t.TTF_CloseFont, fresh)
            n.check(t.TTF_AddFallbackFont(fresh, fallback))
            stack.callback(t.TTF_ClearFallbackFonts, fresh)
            if not t.TTF_FontHasGlyph(fresh, 0x1F4BB):
                raise RuntimeError("Fallback glyph unavailable")
            after = pixels(n, fresh)
        else:
            after = pixels(n, fallback)
        if after == before:
            raise RuntimeError("Fallback produced the same surface as the missing glyph")
        print(f"SDL{number}: changed=True, matches secondary font={after == reference}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", choices=(2, 3), type=int)
    check(parser.parse_args().number)
