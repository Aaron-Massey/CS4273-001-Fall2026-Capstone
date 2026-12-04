from __future__ import annotations

import os
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from functools import wraps
from pprint import pformat
from typing import Any, TypeVar

import pygame

from .config import CELL_SIZE

_F = TypeVar("_F", bound=Callable[..., Any])

_dev_mode = os.environ.get("GRID_SIM_DEV", "").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
    "y",
    "t",
)


def is_dev_mode() -> bool:
    return _dev_mode


def set_dev_mode(enabled: bool) -> None:
    global _dev_mode
    _dev_mode = bool(enabled)


def dev_only(func: _F) -> _F:
    """Skip calling func unless dev mode is active."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if not _dev_mode:
            return None
        return func(*args, **kwargs)

    return wrapper  # type: ignore[return-value]


def dev_log(message: str, *args: object, tag: str = "DEV") -> None:
    if not _dev_mode:
        return
    formatted = message % args if args else message
    print(f"[{tag}] {formatted}")


def _format_value(value: Any) -> str:
    if hasattr(value, "entities") and hasattr(value, "fire_tiles"):
        counts = Counter(e.__class__.__name__ for e in value.entities.values())
        return f"Grid(entities={dict(counts)}, fire_tiles={len(value.fire_tiles)})"
    if hasattr(value, "x_pos") and hasattr(value, "y_pos"):
        vehicle_type = getattr(value, "vehicle_type", value.__class__.__name__)
        health = getattr(value, "health", None)
        metrics = getattr(value, "metrics", None)
        fuel = getattr(metrics, "fuel", None)
        goal = getattr(metrics, "objective_cell", None)
        return (
            f"{vehicle_type}(pos=({value.x_pos}, {value.y_pos}), "
            f"health={health}, fuel={fuel}, goal={goal})"
        )
    if (
        hasattr(value, "name")
        and hasattr(value, "width")
        and hasattr(value, "height")
        and hasattr(value, "x")
        and hasattr(value, "y")
    ):
        return (
            f"Zone(name={value.name!r}, rect=({value.x}, {value.y}, "
            f"{value.width}, {value.height}))"
        )
    if isinstance(value, Mapping):
        return f"{type(value).__name__}(len={len(value)}) {pformat(dict(value), compact=True)}"
    if isinstance(value, (list, tuple, set)):
        return (
            f"{type(value).__name__}(len={len(value)}) {pformat(value, compact=True)}"
        )
    return f"{type(value).__name__}({value!r})"


def dev_inspect(label: str, value: Any, *, tag: str = "DEV") -> None:
    """Print a concise type-aware summary of value when dev mode is active."""
    if not _dev_mode:
        return
    print(f"[{tag}] {label}: {_format_value(value)}")


def dev_draw_cell(
    surface: pygame.Surface,
    cell: tuple[int, int],
    label: str = "",
    color: tuple[int, int, int] = (255, 220, 0),
) -> None:
    """Highlight a grid cell and optional text on surface during dev mode."""
    if not _dev_mode:
        return
    rect = pygame.Rect(cell[0] * CELL_SIZE, cell[1] * CELL_SIZE, CELL_SIZE, CELL_SIZE)
    pygame.draw.rect(surface, color, rect, 2)
    if label:
        font = pygame.font.SysFont("consolas", 12)
        text = font.render(label, True, color)
        surface.blit(text, (rect.x + 2, rect.y + 2))


def dev_draw_path(
    surface: pygame.Surface,
    path: Sequence[tuple[int, int]],
    color: tuple[int, int, int] = (0, 255, 255),
) -> None:
    """Draw a debug polyline and step markers for a grid path during dev mode."""
    if not _dev_mode or not path:
        return
    points = [
        (x * CELL_SIZE + CELL_SIZE // 2, y * CELL_SIZE + CELL_SIZE // 2)
        for x, y in path
    ]
    if len(points) >= 2:
        pygame.draw.lines(surface, color, False, points, 2)
    for point in points:
        pygame.draw.circle(surface, color, point, 3)


def dev_draw_overlay(
    surface: pygame.Surface,
    lines: Sequence[str],
    pos: tuple[int, int] = (8, 8),
    color: tuple[int, int, int] = (255, 240, 140),
) -> None:
    """Render a compact debug text box onto surface during dev mode."""
    if not _dev_mode or not lines:
        return
    font = pygame.font.SysFont("consolas", 14)
    rendered = [font.render(line, True, color) for line in lines]
    width = max(surf.get_width() for surf in rendered) + 12
    line_height = font.get_linesize()
    height = line_height * len(rendered) + 8

    panel = pygame.Surface((width, height), pygame.SRCALPHA)
    panel.fill((10, 12, 18, 190))
    surface.blit(panel, pos)
    for idx, surf in enumerate(rendered):
        surface.blit(surf, (pos[0] + 6, pos[1] + 4 + idx * line_height))
