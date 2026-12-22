"""Player colours that stay apart, also for colour-blind players (issue #75).

Distance is CIE76 ΔE in Lab, taken as the smallest of normal vision and simulated protanopia,
deuteranopia and tritanopia (Machado et al. 2009, full severity, in linear RGB).
"""

from __future__ import annotations

from itertools import combinations

# Okabe–Ito (made to be told apart with any colour vision), with graphite instead of pure black,
# then six more that keep the same distance from all of them (v2.11.0): red, navy, purple, sand,
# dark green and mint. Games hand out the first ones first. Same list in frontend/src/lib/colors.ts.
PLAYER_PALETTE = (
    "#0072b2", "#d55e00", "#009e73", "#e69f00", "#cc79a7", "#56b4e9", "#f0e442", "#3d3d3d",
    "#c8102e", "#1f3a6e", "#8a2be2", "#c9b27c", "#2f6b2a", "#b8f0d8",
)
# below this ΔE two pieces are too easy to mix up (every pair in the palette is above it)
MIN_DISTANCE = 15.0

_CVD = {
    "protan": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deutan": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "tritan": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}


def _linear(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out[0], out[1], out[2]


def _lab(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    r, g, b = (min(1.0, max(0.0, c)) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _views(hex_color: str) -> list[tuple[float, float, float]]:
    rgb = _linear(hex_color)
    views = [_lab(rgb)]
    for m in _CVD.values():
        views.append(_lab(tuple(sum(m[i][j] * rgb[j] for j in range(3)) for i in range(3))))  # type: ignore[arg-type]
    return views


def distance(a: str, b: str) -> float:
    """How far apart two colours look for the person who sees them closest together."""
    return min(sum((p - q) ** 2 for p, q in zip(va, vb, strict=True)) ** 0.5 for va, vb in zip(_views(a), _views(b), strict=True))


def palette_min_distance(colors: tuple[str, ...]) -> float:
    return min(distance(a, b) for a, b in combinations(colors, 2))


def too_close(color: str, others: list[str]) -> bool:
    return any(distance(color, o) < MIN_DISTANCE for o in others)


def pick_distinct(used: list[str]) -> str:
    """The first palette colour far enough from the ones taken, else the one farthest from them."""
    for c in PLAYER_PALETTE:
        if not too_close(c, used):
            return c
    return max(PLAYER_PALETTE, key=lambda c: min((distance(c, u) for u in used), default=999))
