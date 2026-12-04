import pygame
import pytest

from grid_sim.display import ScaledDisplay


@pytest.fixture(autouse=True)
def headless_pygame(monkeypatch):
    """Initialize pygame with the dummy video driver and tear it down cleanly."""
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    yield
    pygame.quit()


@pytest.fixture
def scaled_display(headless_pygame):
    """Provide a standardized ScaledDisplay instance for headless tests."""
    return ScaledDisplay((1000, 500), "Test")
