"""Equivalent software surface paths for the two SDL generations."""

import ctypes as c
from typing import Any

from .editor import Draft, rows
from .native import Native


def window_dpi(title: str) -> int:
    user = c.windll.user32
    user.FindWindowW.restype = c.c_void_p
    hwnd = user.FindWindowW(None, title)
    return int(user.GetDpiForWindow(c.c_void_p(hwnd))) if hwnd else 0


def draw(
    n: Native,
    draft: Draft,
    first: int,
    scale: float,
    audio: str,
    *,
    history: tuple[str, ...] | None = None,
) -> tuple[int, int]:
    s, t = n.s, n.ttf
    target = n.require(s.SDL_GetWindowSurface(n.window))
    width, height = target.contents.w, target.contents.h
    size = round(18 * scale)
    font = n.font(size)
    free = s.SDL_DestroySurface if n.three else s.SDL_FreeSurface

    def fill(box: Any, color: tuple[int, int, int]) -> None:
        if n.three:
            n.check(s.SDL_FillSurfaceRect(target, box, s.SDL_MapSurfaceRGB(target, *color)))
        else:
            pixel = s.SDL_MapRGB(target.contents.format, *color)
            n.check(s.SDL_FillRect(target, box, pixel))

    def label(text: str, x: int, y: int, rgb: tuple[int, int, int]) -> int:
        if not text:
            return x
        color = s.SDL_Color(*rgb, 255)
        data = text.encode()
        if n.three:
            surf = n.require(t.TTF_RenderText_Blended(font, data, 0, color))
        else:
            surf = n.require(t.TTF_RenderUTF8_Blended(font, data, color))
        try:
            rect = s.SDL_Rect(x, y, 0, 0)
            n.check(s.SDL_BlitSurface(surf, None, target, c.byref(rect)))
            return int(x + surf.contents.w)
        finally:
            free(surf)

    accent = (94, 230, 202)
    normal = (229, 237, 251)
    muted = (159, 182, 214)
    fill(None, (14, 23, 39))
    step = round(28 * scale)
    label(
        f"COGITERM    /    SDL {3 if n.three else 2}    /    {scale:.0%}    /    {audio}",
        20,
        12,
        accent,
    )
    for i, line in enumerate(rows(first) if history is None else history):
        y = 16 + (i + 1) * step
        if y + step < height - 3 * step:
            label(line, 20, y, normal if i % 2 else muted)
    y = height - 2 * step - 12
    fill(c.byref(s.SDL_Rect(10, y - 5, width - 20, step + 6)), (31, 48, 72))
    x = label("> " + draft.text[: draft.cursor], 20, y, normal)
    end = label(draft.preedit, x, y, accent)
    label(draft.text[draft.cursor :], end, y, normal)
    rect = s.SDL_Rect(x, y, 2, size + 3)
    fill(c.byref(rect), accent)
    if n.three:
        n.check(s.SDL_SetTextInputArea(n.window, c.byref(rect), 0))
    else:
        s.SDL_SetTextInputRect(c.byref(rect))
    label(
        "F2   Масштаб     PgUp / PgDn   История     Ctrl+V   Вставить     Esc   Выход"
        if history is None
        else "M01.5    Автоматическая проба    Esc   Выход",
        20,
        height - step,
        muted,
    )
    n.check(s.SDL_UpdateWindowSurface(n.window))
    return width, height
