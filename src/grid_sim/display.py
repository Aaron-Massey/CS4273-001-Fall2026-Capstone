from __future__ import annotations

import pygame

_active_display: ScaledDisplay | None = None


def compute_initial_window_size(
    logical_size: tuple[int, int],
    desktop_size: tuple[int, int] | None = None,
    fill_ratio: float = 0.85,
) -> tuple[int, int]:
    """Scale the logical window to fit comfortably on the current display."""
    lw, lh = logical_size
    if desktop_size is None:
        try:
            sizes = pygame.display.get_desktop_sizes()
            desktop_size = sizes[0] if sizes else None
        except pygame.error:
            desktop_size = None

    if not desktop_size or desktop_size[0] <= 0 or desktop_size[1] <= 0:
        return logical_size

    dw, dh = desktop_size
    scale = min((dw * fill_ratio) / lw, (dh * fill_ratio) / lh)
    scale = max(scale, 0.5)
    return (max(1, round(lw * scale)), max(1, round(lh * scale)))


def compute_viewport(
    window_size: tuple[int, int],
    logical_size: tuple[int, int],
) -> tuple[int, int, int, int]:
    """Compute centered aspect-preserving (x, y, w, h) inside window_size."""
    win_w, win_h = window_size
    lw, lh = logical_size
    if win_w <= 0 or win_h <= 0 or lw <= 0 or lh <= 0:
        return (0, 0, max(1, lw), max(1, lh))

    scale = min(win_w / lw, win_h / lh)
    vw = max(1, round(lw * scale))
    vh = max(1, round(lh * scale))
    vx = (win_w - vw) // 2
    vy = (win_h - vh) // 2
    return (vx, vy, vw, vh)


class ScaledDisplay:
    """Manages a resizable OS window backed by a fixed-resolution logical canvas."""

    def __init__(self, logical_size: tuple[int, int], caption: str):
        global _active_display
        self.logical_w, self.logical_h = logical_size
        initial_size = compute_initial_window_size(logical_size)
        self.window = pygame.display.set_mode(initial_size, pygame.RESIZABLE)
        pygame.display.set_caption(caption)
        self.canvas = pygame.Surface(logical_size)
        self._viewport = compute_viewport(self.window.get_size(), logical_size)
        _active_display = self

    def to_logical_pos(self, pos: tuple[int, int]) -> tuple[int, int]:
        vx, vy, vw, vh = self._viewport
        lx = int((pos[0] - vx) * self.logical_w / vw)
        ly = int((pos[1] - vy) * self.logical_h / vh)
        if 0 <= lx < self.logical_w and 0 <= ly < self.logical_h:
            return (lx, ly)
        return (-1, -1)

    def mouse_pos(self) -> tuple[int, int]:
        return self.to_logical_pos(pygame.mouse.get_pos())

    def translate_events(
        self, events: list[pygame.event.Event]
    ) -> list[pygame.event.Event]:
        """Update viewport on resize events and map mouse event positions to canvas."""
        translated: list[pygame.event.Event] = []
        for event in events:
            if event.type == pygame.VIDEORESIZE:
                target_size = (max(320, event.w), max(240, event.h))
                if target_size != self.window.get_size():
                    self.window = pygame.display.set_mode(target_size, pygame.RESIZABLE)
                self._viewport = compute_viewport(
                    self.window.get_size(), (self.logical_w, self.logical_h)
                )
                continue

            if event.type == pygame.WINDOWSIZECHANGED:
                surface = pygame.display.get_surface()
                if surface is not None:
                    self.window = surface
                self._viewport = compute_viewport(
                    self.window.get_size(), (self.logical_w, self.logical_h)
                )
                continue

            if event.type in (
                pygame.MOUSEBUTTONDOWN,
                pygame.MOUSEBUTTONUP,
                pygame.MOUSEMOTION,
            ):
                attrs = dict(event.dict)
                attrs["pos"] = self.to_logical_pos(event.pos)
                translated.append(pygame.event.Event(event.type, attrs))
                continue

            translated.append(event)
        return translated

    def present(self) -> None:
        """Scale the logical canvas onto the resizable window and flip."""
        surface = pygame.display.get_surface()
        if surface is not None:
            self.window = surface
        self._viewport = compute_viewport(
            self.window.get_size(), (self.logical_w, self.logical_h)
        )
        vx, vy, vw, vh = self._viewport
        self.window.fill((0, 0, 0))
        if (vw, vh) == (self.logical_w, self.logical_h):
            self.window.blit(self.canvas, (vx, vy))
        else:
            scaled = pygame.transform.smoothscale(self.canvas, (vw, vh))
            self.window.blit(scaled, (vx, vy))
        pygame.display.flip()


def get_mouse_pos() -> tuple[int, int]:
    """Return mouse position in logical canvas coordinates when ScaledDisplay is active."""
    if _active_display is not None and pygame.display.get_init():
        return _active_display.mouse_pos()
    return pygame.mouse.get_pos()
