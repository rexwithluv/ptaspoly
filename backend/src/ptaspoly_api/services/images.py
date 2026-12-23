"""Images pasted in the game chat (#253): what the server accepts and how it cleans them.

The browser shrinks the picture (longest side about 1600 px) and encodes it again as WebP or JPEG,
which already drops the camera's metadata (EXIF: place, date, device). The server does not trust
that: it reads the file's own signature (never the type the client claims), its size in pixels,
and removes the metadata blocks again (EXIF, XMP, text and the like) without decoding the picture.
Only JPEG, PNG and WebP pass; anything else, or a file that does not parse, is refused.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

MAX_BYTES = 2 * 1024 * 1024  # after the browser shrinks it, a photo is usually 150-400 KB
MAX_SIDE = 4096  # the browser sends 1600 px; anything far bigger was not made by the app
TYPES = ("image/jpeg", "image/png", "image/webp")


class BadImage(ValueError):
    """Not an image the chat accepts (the message says why, for the logs and tests)."""


@dataclass(frozen=True)
class Image:
    content_type: str
    width: int
    height: int
    data: bytes


def sniff(data: bytes) -> str | None:
    """The image type from the first bytes of the file, or None."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def clean(data: bytes) -> Image:
    """Check the file and return it without metadata, with its size in pixels."""
    if not data:
        raise BadImage("empty")
    if len(data) > MAX_BYTES:
        raise BadImage("too_big")
    kind = sniff(data)
    try:
        if kind == "image/jpeg":
            out, (w, h) = _jpeg(data)
        elif kind == "image/png":
            out, (w, h) = _png(data)
        elif kind == "image/webp":
            out, (w, h) = _webp(data)
        else:
            raise BadImage("not_an_image")
    except (struct.error, IndexError) as e:
        raise BadImage("truncated") from e
    if not (0 < w <= MAX_SIDE and 0 < h <= MAX_SIDE):
        raise BadImage("bad_size")
    return Image(kind, w, h, out)


# ------------------------------------------------------------------ JPEG


# APPn segments other than APP0 (JFIF), APP2 (ICC colour profile) and APP14 (Adobe colour transform)
# carry metadata: APP1 is EXIF and XMP, APP13 is Photoshop/IPTC... COM is a free-text comment.
_JPEG_KEEP_APP = {0xE0, 0xE2, 0xEE}
_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def _jpeg(data: bytes) -> tuple[bytes, tuple[int, int]]:
    out = bytearray(b"\xff\xd8")
    i, size = 2, None
    while True:
        if data[i] != 0xFF:
            raise BadImage("jpeg_marker")
        while data[i] == 0xFF:  # fill bytes
            i += 1
        marker = data[i]
        i += 1
        if marker == 0xD9:  # end of image before any picture data
            raise BadImage("jpeg_no_scan")
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:  # markers without a length
            out += bytes((0xFF, marker))
            continue
        (length,) = struct.unpack(">H", data[i:i + 2])
        if length < 2 or i + length > len(data):
            raise BadImage("jpeg_segment")
        segment = data[i:i + length]
        if marker in _SOF:
            h, w = struct.unpack(">HH", segment[3:7])
            size = (w, h)
        drop = marker == 0xFE or (0xE0 <= marker <= 0xEF and marker not in _JPEG_KEEP_APP)
        if not drop:
            out += bytes((0xFF, marker)) + segment
        i += length
        if marker == 0xDA:  # start of scan: the rest is the picture itself
            if size is None:
                raise BadImage("jpeg_no_frame")
            out += data[i:]
            return bytes(out), size


# ------------------------------------------------------------------ PNG


# ancillary chunks with text or metadata (tEXt, zTXt, iTXt: free text; eXIf: EXIF; tIME: date)
_PNG_DROP = {b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"}


def _png(data: bytes) -> tuple[bytes, tuple[int, int]]:
    out = bytearray(data[:8])
    i, size = 8, None
    while i < len(data):
        (length,) = struct.unpack(">I", data[i:i + 4])
        kind = data[i + 4:i + 8]
        end = i + 12 + length
        if end > len(data):
            raise BadImage("png_chunk")
        if kind == b"IHDR":
            size = struct.unpack(">II", data[i + 8:i + 16])
        if kind not in _PNG_DROP:
            out += data[i:end]
        i = end
        if kind == b"IEND":
            break
    else:
        raise BadImage("png_no_end")
    if size is None:
        raise BadImage("png_no_header")
    return bytes(out), (size[0], size[1])


# ------------------------------------------------------------------ WebP


def _webp(data: bytes) -> tuple[bytes, tuple[int, int]]:
    (riff_size,) = struct.unpack("<I", data[4:8])
    if riff_size + 8 > len(data) or riff_size < 4:
        raise BadImage("webp_size")
    body = data[12:8 + riff_size]
    chunks: list[tuple[bytes, bytes]] = []
    i = 0
    while i + 8 <= len(body):
        kind = body[i:i + 4]
        (length,) = struct.unpack("<I", body[i + 4:i + 8])
        payload = body[i + 8:i + 8 + length]
        if len(payload) != length:
            raise BadImage("webp_chunk")
        chunks.append((kind, payload))
        i += 8 + length + (length & 1)
    size = None
    for kind, payload in chunks:
        if kind == b"VP8X":
            w = int.from_bytes(payload[4:7], "little") + 1
            h = int.from_bytes(payload[7:10], "little") + 1
            size = (w, h)
            break
        if kind == b"VP8 ":
            if payload[3:6] != b"\x9d\x01\x2a":
                raise BadImage("webp_lossy")
            w, h = struct.unpack("<HH", payload[6:10])
            size = (w & 0x3FFF, h & 0x3FFF)
            break
        if kind == b"VP8L":
            if payload[0] != 0x2F:
                raise BadImage("webp_lossless")
            bits = int.from_bytes(payload[1:5], "little")
            size = ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
            break
    if size is None:
        raise BadImage("webp_no_picture")
    out = bytearray()
    for kind, payload in chunks:
        if kind in (b"EXIF", b"XMP "):
            continue
        if kind == b"VP8X":  # say there is no EXIF (bit 3) nor XMP (bit 2) any more
            payload = bytes((payload[0] & ~0x0C,)) + payload[1:]
        out += kind + struct.pack("<I", len(payload)) + payload + (b"\x00" if len(payload) & 1 else b"")
    return b"RIFF" + struct.pack("<I", len(out) + 4) + b"WEBP" + bytes(out), size
