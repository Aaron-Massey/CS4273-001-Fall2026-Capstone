import os

import pygame

from grid_sim.display import (
    ScaledDisplay,
    compute_initial_window_size,
    compute_viewport,
)


def test_compute_initial_window_size_scales_up_on_large_display():
    w, h = compute_initial_window_size((1360, 700), desktop_size=(2560, 1440))
    assert w > 1360
    assert h > 700
    assert abs((w / h) - (1360 / 700)) < 0.02


def test_compute_initial_window_size_scales_down_on_small_display():
    w, h = compute_initial_window_size((1360, 700), desktop_size=(1280, 720))
    assert w <= int(1280 * 0.85) + 1
    assert h <= int(720 * 0.85) + 1


def test_compute_viewport_preserves_aspect_ratio_and_centers():
    vx, vy, vw, vh = compute_viewport((2000, 1000), (1000, 1000))
    assert (vx, vy, vw, vh) == (500, 0, 1000, 1000)


def test_scaled_display_maps_mouse_events_and_ignores_letterbox(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    try:
        display = ScaledDisplay((1000, 500), "Test")
        display._viewport = (100, 50, 2000, 1000)

        assert display.to_logical_pos((100, 50)) == (0, 0)
        assert display.to_logical_pos((1100, 550)) == (500, 250)
        assert display.to_logical_pos((50, 50)) == (-1, -1)

        events = display.translate_events(
            [
                pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN, {"pos": (1100, 550), "button": 1}
                ),
                pygame.event.Event(pygame.VIDEORESIZE, {"w": 1600, "h": 900}),
            ]
        )
        assert len(events) == 1
        assert events[0].pos == (500, 250)
    finally:
        if os.environ.get("SDL_VIDEODRIVER") == "dummy":
            pygame.quit()
