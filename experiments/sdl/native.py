"""Native boundaries for the M01.2 experiment. Run one generation per process."""

import ctypes as c
import hashlib
import importlib
import os
import sys
import threading
import wave
from array import array
from contextlib import ExitStack
from math import pi, sin
from pathlib import Path
from typing import Any

from .prepare import TARGET

RATE = 22050


def make_wav(path: Path, hz: int) -> None:
    samples = array(
        "h", (int(900 * sin(2 * pi * hz * i / RATE) * sin(pi * i / RATE) ** 2) for i in range(RATE))
    )
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, RATE, RATE, "NONE", ""))
        stream.writeframes(samples.tobytes())


def loaded_dll(path: Path) -> str:
    kernel = c.windll.kernel32
    kernel.GetModuleHandleW.restype = c.c_void_p
    handle = kernel.GetModuleHandleW(path.name)
    buf = c.create_unicode_buffer(32768)
    if not handle or not kernel.GetModuleFileNameW(c.c_void_p(handle), buf, len(buf)):
        raise RuntimeError(f"Not loaded: {path.name}")
    if not path.samefile(buf.value):
        raise RuntimeError(f"Unexpected DLL location: {buf.value}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Native:
    def __init__(
        self, number: int, video: str, audio: str, stack: ExitStack, *, hidden: bool = False
    ) -> None:
        self.three = number == 3
        self.stack = stack
        self.owner = threading.get_native_id()
        self.fonts: dict[int, Any] = {}
        site = TARGET / str(number)
        self.dll = TARGET / "dll3" if self.three else site / "sdl2dll/dll"
        if not site.is_dir() or not self.dll.is_dir():
            raise RuntimeError("Run python -m experiments.sdl.prepare first")
        sys.path.insert(0, str(site))
        stack.enter_context(os.add_dll_directory(str(self.dll)))
        os.environ.update(
            PYSDL2_DLL_PATH=str(self.dll),
            SDL_BINARY_PATH=str(self.dll),
            SDL_DISABLE_METADATA="1",
            SDL_DOWNLOAD_BINARIES="0",
            SDL_FIND_BINARIES="0",
            SDL_DOC_GENERATOR="0",
            SDL_CHECK_VERSION="0",
            SDL_WINDOWS_DPI_AWARENESS="permonitorv2",
        )
        for kind, driver in (("VIDEO", video), ("AUDIO", audio)):
            name = f"SDL_{kind}_DRIVER" if self.three else f"SDL_{kind}DRIVER"
            if driver == "desktop":
                os.environ.pop(name, None)
            else:
                os.environ[name] = driver
        package = f"sdl{number}"
        self.s: Any = importlib.import_module(package)
        self.ttf: Any = importlib.import_module(package + (".SDL_ttf" if self.three else ".sdlttf"))
        self.mix: Any = importlib.import_module(
            package + (".SDL_mixer" if self.three else ".sdlmixer")
        )
        names = [f"SDL{number}{suffix}.dll" for suffix in ("", "_ttf", "_mixer")]
        self.hashes = {name: loaded_dll(self.dll / name) for name in names}
        s = self.s
        self.check(s.SDL_Init(s.SDL_INIT_VIDEO))
        stack.callback(s.SDL_Quit)
        self.check(self.ttf.TTF_Init())
        stack.callback(self.ttf.TTF_Quit)
        self.title = f"Cogiterm   /   SDL {number}   /   M01.2   /   {os.getpid()}"
        flags = s.SDL_WINDOW_RESIZABLE
        if hidden:
            flags |= s.SDL_WINDOW_HIDDEN
        if self.three:
            window = s.SDL_CreateWindow(self.title.encode(), 920, 540, flags)
        else:
            pos = s.SDL_WINDOWPOS_CENTERED
            window = s.SDL_CreateWindow(self.title.encode(), pos, pos, 920, 540, flags)
        self.window: Any = self.require(window)
        stack.callback(s.SDL_DestroyWindow, window)
        if self.three:
            self.check(s.SDL_StartTextInput(window))
            stack.callback(s.SDL_StopTextInput, window)
        else:
            s.SDL_StartTextInput()
            stack.callback(s.SDL_StopTextInput)

    def font(self, size: int) -> Any:
        if size not in self.fonts:
            path = Path(os.environ["WINDIR"]) / "Fonts" / "arial.ttf"
            font = self.require(self.ttf.TTF_OpenFont(str(path).encode(), size))
            self.stack.callback(self.ttf.TTF_CloseFont, font)
            self.fonts[size] = font
        return self.fonts[size]

    def check(self, result: Any) -> None:
        if threading.get_native_id() != self.owner:
            raise RuntimeError("Unexpected thread")
        success = bool(result) if self.three else result == 0
        if not success:
            raise RuntimeError(self.s.SDL_GetError())

    def require(self, value: Any) -> Any:
        if not value:
            raise RuntimeError(self.s.SDL_GetError())
        return value

    def versions(self) -> list[str]:
        if self.three:
            values = [self.s.SDL_GetVersion(), self.ttf.TTF_Version(), self.mix.MIX_Version()]
            return [f"{v // 1000000}.{v // 1000 % 1000}.{v % 1000}" for v in values]
        base = self.s.SDL_version()
        self.s.SDL_GetVersion(c.byref(base))
        return [
            f"{v.major}.{v.minor}.{v.patch}"
            for v in (
                base,
                self.ttf.TTF_Linked_Version().contents,
                self.mix.Mix_Linked_Version().contents,
            )
        ]

    def audio(self, folder: Path, *, silent: bool = False) -> str:
        s, m = self.s, self.mix
        device = s.SDL_InitSubSystem(s.SDL_INIT_AUDIO)
        if not (bool(device) if self.three else device == 0):
            return "unavailable"
        self.stack.callback(s.SDL_QuitSubSystem, s.SDL_INIT_AUDIO)
        paths = [folder / f"{hz}.wav" for hz in (440, 660)]
        for path, hz in zip(paths, (440, 660), strict=True):
            make_wav(path, hz)
        if self.three:
            self.check(m.MIX_Init())
            self.stack.callback(m.MIX_Quit)
            spec = s.SDL_AudioSpec(s.SDL_AUDIO_S16, 1, RATE)
            mixer = m.MIX_CreateMixerDevice(s.SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, c.byref(spec))
            if not mixer:
                return "unavailable"
            self.stack.callback(m.MIX_DestroyMixer, mixer)
            tracks: list[Any] = []
            for path in paths:
                clip = self.require(m.MIX_LoadAudio(mixer, str(path).encode(), True))
                self.stack.callback(m.MIX_DestroyAudio, clip)
                track = self.require(m.MIX_CreateTrack(mixer))
                self.stack.callback(m.MIX_DestroyTrack, track)
                self.check(m.MIX_SetTrackAudio(track, clip))
                tracks.append(track)
            for track in tracks:
                if silent:
                    self.check(m.MIX_SetTrackGain(track, 0.0))
                self.check(m.MIX_PlayTrack(track, 0))
            if not all(m.MIX_TrackPlaying(track) for track in tracks):
                raise RuntimeError("Expected two active tracks")
        else:
            if m.Mix_OpenAudio(RATE, s.AUDIO_S16SYS, 1, 512) != 0:
                return "unavailable"
            self.stack.callback(m.Mix_CloseAudio)
            clips: list[Any] = []
            for path in paths:
                clip = self.require(m.Mix_LoadWAV(str(path).encode()))
                self.stack.callback(m.Mix_FreeChunk, clip)
                clips.append(clip)
            self.stack.callback(m.Mix_HaltChannel, -1)
            for index, clip in enumerate(clips):
                if silent:
                    m.Mix_Volume(index, 0)
                if m.Mix_PlayChannel(index, clip, 0) != index:
                    raise RuntimeError(s.SDL_GetError())
            if m.Mix_Playing(-1) != 2:
                raise RuntimeError("Expected two active channels")
        return str(s.SDL_GetCurrentAudioDriver().decode())
