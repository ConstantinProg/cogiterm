"""Event decoding, real manual input and a reproducible SDL queue round trip."""

import ctypes as c
from dataclasses import dataclass, field
from time import perf_counter_ns
from typing import Any

from .editor import Draft
from .native import Native


def clipboard(n: Native) -> str:
    # Preserve the pointer returned by SDL, otherwise c_char_p loses ownership.
    dll = c.CDLL(str(n.dll / ("SDL3.dll" if n.three else "SDL2.dll")))
    dll.SDL_GetClipboardText.restype = c.c_void_p
    ptr = dll.SDL_GetClipboardText()
    if not ptr:
        return ""
    try:
        return c.string_at(ptr).decode()
    finally:
        dll.SDL_free.restype = None
        dll.SDL_free(c.c_void_p(ptr))


@dataclass
class Input:
    draft: Draft = field(default_factory=Draft)
    first: int = 0
    zoom: int = 0
    running: bool = True

    def key(self, n: Native, event: Any) -> None:
        s = n.s
        key = event.key if n.three else event.keysym.sym
        mods = event.mod if n.three else event.keysym.mod
        ctrl = s.SDL_KMOD_CTRL if n.three else s.KMOD_CTRL
        alt = s.SDL_KMOD_ALT if n.three else s.KMOD_ALT
        if key == s.SDLK_ESCAPE:
            if self.draft.preedit:
                self.draft.preedit = ""
            else:
                self.running = False
        elif self.draft.preedit:
            return
        elif key == s.SDLK_F2:
            self.zoom = (self.zoom + 1) % 3
        elif key in (s.SDLK_PAGEUP, s.SDLK_PAGEDOWN):
            self.first = max(0, self.first + (-1 if key == s.SDLK_PAGEUP else 1))
        elif key == s.SDLK_LEFT:
            self.draft.move(-1)
        elif key == s.SDLK_RIGHT:
            self.draft.move(1)
        elif key == s.SDLK_BACKSPACE:
            self.draft.backspace()
        elif key == ord("v") and mods & ctrl and not mods & alt:
            self.draft.paste(clipboard(n))

    def poll(self, n: Native) -> bool:
        s = n.s
        e = s.SDL_Event()
        dirty = False
        for _ in range(64):
            if not s.SDL_PollEvent(c.byref(e)):
                break
            dirty = True
            if e.type == (s.SDL_EVENT_QUIT if n.three else s.SDL_QUIT):
                self.running = False
            elif e.type == (s.SDL_EVENT_KEY_DOWN if n.three else s.SDL_KEYDOWN):
                self.key(n, e.key)
            elif e.type == (s.SDL_EVENT_TEXT_INPUT if n.three else s.SDL_TEXTINPUT):
                self.draft.commit((e.text.text or b"").decode())
            elif e.type == (s.SDL_EVENT_TEXT_EDITING if n.three else s.SDL_TEXTEDITING):
                self.draft.preedit = (e.edit.text or b"").decode()
            elif not n.three and e.type == s.SDL_TEXTEDITING_EXT:
                ptr = c.c_void_p.from_address(
                    c.addressof(e.editExt) + s.SDL_TextEditingExtEvent.text.offset
                )
                try:
                    self.draft.preedit = (e.editExt.text or b"").decode()
                finally:
                    s.SDL_free(ptr)
        return dirty


def check_keys(n: Native) -> None:
    """Exercise native key layouts without sending OS input."""
    s = n.s
    state = Input()
    state.draft.commit("е\u0308👩‍💻!")
    for key in (s.SDLK_LEFT, s.SDLK_BACKSPACE, s.SDLK_F2, s.SDLK_PAGEDOWN):
        event = s.SDL_Event()
        if n.three:
            event.type = s.SDL_EVENT_KEY_DOWN
            event.key.key = key
        else:
            event.type = s.SDL_KEYDOWN
            event.key.keysym.sym = key
        if s.SDL_PushEvent(c.byref(event)) != 1:
            raise RuntimeError(s.SDL_GetError())
    state.poll(n)
    if (state.draft.text, state.draft.cursor, state.zoom, state.first) != ("е\u0308!", 2, 1, 1):
        raise RuntimeError("Unexpected navigation or grapheme deletion")


def queue_test(n: Native) -> float:
    s = n.s
    state = Input()
    chunks = ["Осмо", "треться е", "\u0308 👩", "\u200d💻"]
    events: list[Any] = []
    for i, chunk in enumerate(["日本", *chunks]):
        e = s.SDL_Event()
        if i == 0:
            e.type = s.SDL_EVENT_TEXT_EDITING if n.three else s.SDL_TEXTEDITING
            e.edit.text = chunk.encode()
        else:
            e.type = s.SDL_EVENT_TEXT_INPUT if n.three else s.SDL_TEXTINPUT
            e.text.text = chunk.encode()
        events.append(e)
    # Keep ctypes buffers alive until SDL has delivered all events.
    start = perf_counter_ns()
    for e in events:
        if s.SDL_PushEvent(c.byref(e)) != 1:
            raise RuntimeError(s.SDL_GetError())
    while state.draft.text != "".join(chunks):
        state.poll(n)
        if perf_counter_ns() - start > 1_000_000_000:
            raise RuntimeError("Text events lost, reordered or duplicated")
    elapsed = (perf_counter_ns() - start) / 1e6
    if state.draft.preedit:
        raise RuntimeError("Stale composition")
    return elapsed
