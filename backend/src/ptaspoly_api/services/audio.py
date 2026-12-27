"""What counts as a track (v3.1): MP3 or M4A, told by the file itself and never by its name.

Nothing is decoded: an MP3 is walked frame by frame and an M4A box by box, which also gives how long
it lasts. ``f`` is any open file that can seek, so the whole of it is never in memory.
"""

from __future__ import annotations

import struct
from typing import BinaryIO


class BadAudio(ValueError):
    """Not a track the game accepts (the message says why, for the tests)."""


# kbit/s of MPEG-1 and MPEG-2/2.5, layer III, by the four bits of the header
_RATES = {True: (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
          False: (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}
_HZ = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}
_JUNK = 4096  # some files have a little rubbish between the tag and the first frame
_MIN_FRAMES = 20  # about half a second: a few bytes that look like a frame are not a track


def inspect(f: BinaryIO, size: int) -> tuple[str, int]:
    """The content type and the length in whole seconds (at least one)."""
    f.seek(0)
    head = f.read(12)
    kind, seconds = ("audio/mp4", _m4a(f, size)) if head[4:8] == b"ftyp" else ("audio/mpeg", _mp3(f, size))
    return kind, max(1, round(seconds))


def _frame(h: bytes) -> tuple[int, float] | None:
    """Bytes and seconds of the MP3 frame that starts here, or None if none does."""
    if len(h) < 4 or h[0] != 0xFF or h[1] & 0xE0 != 0xE0 or h[1] >> 1 & 3 != 1:  # layer III only
        return None
    version, rate, hz = h[1] >> 3 & 3, h[2] >> 4, h[2] >> 2 & 3
    if version == 1 or rate in (0, 15) or hz == 3:
        return None
    mpeg1, freq = version == 3, _HZ[version][hz]
    samples = 1152 if mpeg1 else 576
    return samples // 8 * _RATES[mpeg1][rate] * 1000 // freq + (h[2] >> 1 & 1), samples / freq


def _mp3(f: BinaryIO, size: int) -> float:
    f.seek(0)
    head = f.read(10)
    start = 0
    if head[:3] == b"ID3" and len(head) == 10:
        n = head[6:10]
        start = 10 + (n[0] << 21 | n[1] << 14 | n[2] << 7 | n[3]) + (10 if head[5] & 0x10 else 0)
    f.seek(start)
    around = f.read(_JUNK)
    for skip in range(max(0, len(around) - 3)):
        if _frame(around[skip:skip + 4]):
            frames, seconds = _walk(f, start + skip, size)
            if frames >= _MIN_FRAMES:
                return seconds
    raise BadAudio("not_audio")


def _walk(f: BinaryIO, at: int, size: int) -> tuple[int, float]:
    frames, seconds = 0, 0.0
    while at + 4 <= size:
        f.seek(at)
        found = _frame(f.read(4))
        if not found:
            break  # the tags at the end, or it never was an MP3
        at, seconds, frames = at + found[0], seconds + found[1], frames + 1
    return frames, seconds


def _boxes(f: BinaryIO, at: int, end: int):
    while at + 8 <= end:
        f.seek(at)
        length, name = struct.unpack(">I4s", f.read(8))
        head = 8
        if length == 1:
            wide = f.read(8)
            if len(wide) < 8:
                break
            length, head = struct.unpack(">Q", wide)[0], 16
        elif length == 0:
            length = end - at
        if length < head or at + length > end:
            raise BadAudio("truncated")
        yield name, at + head, at + length
        at += length


def _m4a(f: BinaryIO, size: int) -> float:
    seconds, handlers, sound = 0.0, set(), False
    for name, at, end in _boxes(f, 0, size):
        if name == b"mdat":
            sound = True
        if name != b"moov":
            continue
        for part, a, e in _boxes(f, at, end):
            if part == b"mvhd":
                f.seek(a)
                d = f.read(32)
                if len(d) < 32:
                    raise BadAudio("truncated")
                scale, length = struct.unpack(">IQ", d[20:32]) if d[0] == 1 else struct.unpack(">II", d[12:20])
                seconds = length / scale if scale else 0.0
            elif part == b"trak":
                for media, b, g in _boxes(f, a, e):
                    if media != b"mdia":
                        continue
                    for inner, c, _ in _boxes(f, b, g):
                        if inner == b"hdlr":
                            f.seek(c + 8)
                            handlers.add(f.read(4))
    if not sound or b"soun" not in handlers or b"vide" in handlers or seconds <= 0:
        raise BadAudio("not_audio")
    return seconds
