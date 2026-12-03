"""Color palettes for the SWORD launcher."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    background: tuple[int, int, int]
    panel: tuple[int, int, int]
    card: tuple[int, int, int]
    hover: tuple[int, int, int]
    border: tuple[int, int, int]
    text: tuple[int, int, int]
    muted: tuple[int, int, int]
    accent: tuple[int, int, int]
    danger: tuple[int, int, int]


DARK = Palette(
    (14, 19, 29),
    (21, 28, 40),
    (30, 39, 54),
    (42, 54, 73),
    (53, 65, 83),
    (235, 241, 249),
    (157, 173, 193),
    (105, 180, 255),
    (248, 113, 113),
)
LIGHT = Palette(
    (235, 240, 247),
    (250, 252, 255),
    (241, 245, 250),
    (222, 233, 246),
    (199, 211, 225),
    (25, 40, 60),
    (75, 94, 119),
    (24, 91, 173),
    (177, 44, 55),
)
