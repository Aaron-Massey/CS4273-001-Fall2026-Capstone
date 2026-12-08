from types import SimpleNamespace

import pygame

from grid_sim.camera import Camera
from grid_sim.config import (
    APP_WINDOW_HEIGHT,
    APP_WINDOW_WIDTH,
    CELL_SIZE,
    RENDER_Z_LEVELS,
)
from grid_sim.entities import Wall
from grid_sim.grid import Grid
from grid_sim.metrics import Zone
from grid_sim.phases import PHASE_MOVING
from grid_sim.renderer import SimulationRenderer


def test_staging_area_label_renders_above_grid_obstacles(headless_pygame):
    window = pygame.Surface((APP_WINDOW_WIDTH, APP_WINDOW_HEIGHT))
    renderer = SimulationRenderer(window)
    grid = Grid()
    # Place walls directly above both zones where their labels render.
    grid.add_entity(Wall(2, 1))
    grid.add_entity(Wall(10, 9))

    simulation = SimpleNamespace(
        movables=[],
        grid=grid,
        start_zone=Zone("Fire Crew Staging Area", 2, 2, 3, 3, (40, 80, 120)),
        dest_zone=Zone("Objective", 10, 10, 3, 3, (80, 120, 40)),
        phase=PHASE_MOVING,
        paused=False,
        setup_exported=True,
        timing=SimpleNamespace(simulation_tick_fps=5, fire_tick_ms=400),
        camera=Camera(),
    )
    simulation.zones = [simulation.start_zone, simulation.dest_zone]

    renderer.render(simulation)

    # Verify bright label pixels appear over the gray Wall(2, 1) rather than being hidden by it.
    label_band_pixels = [
        window.get_at((x, y))[:3]
        for x in range(2 * CELL_SIZE + 2, 4 * CELL_SIZE)
        for y in range(2 * CELL_SIZE - 18, 2 * CELL_SIZE)
    ]
    assert any(max(rgb) > 160 for rgb in label_band_pixels)
    dest_label_band_pixels = [
        window.get_at((x, y))[:3]
        for x in range(10 * CELL_SIZE + 2, 12 * CELL_SIZE)
        for y in range(10 * CELL_SIZE - 18, 10 * CELL_SIZE)
    ]
    assert any(max(rgb) > 160 for rgb in dest_label_band_pixels)
    assert RENDER_Z_LEVELS["Forest"] < RENDER_Z_LEVELS["zone"]
    assert RENDER_Z_LEVELS["Wall"] < RENDER_Z_LEVELS["zone"]
    assert RENDER_Z_LEVELS["zone"] < RENDER_Z_LEVELS["Movable"]
    assert RENDER_Z_LEVELS["Helicopter"] < RENDER_Z_LEVELS["zone_label"]
    assert RENDER_Z_LEVELS["zone_label"] < RENDER_Z_LEVELS["stats_overlay"]


def test_zone_drawing_uses_registry_instead_of_legacy_zone_fields(headless_pygame):
    renderer = SimulationRenderer(pygame.Surface((APP_WINDOW_WIDTH, APP_WINDOW_HEIGHT)))
    surface = pygame.Surface((100, 100))
    surface.fill((0, 0, 0))
    registered_zone = Zone("Registered", 1, 1, 2, 2, (210, 30, 40), "destination")
    simulation = SimpleNamespace(
        zones=[registered_zone],
        start_zone=Zone("Legacy start", 3, 3, 2, 2, (0, 80, 120), "start"),
        dest_zone=Zone("Legacy destination", 5, 5, 2, 2, (80, 120, 0)),
    )

    renderer._draw_zones(simulation, surface)

    assert surface.get_at((CELL_SIZE, CELL_SIZE))[:3] == registered_zone.color
    assert surface.get_at((3 * CELL_SIZE, 3 * CELL_SIZE))[:3] == (0, 0, 0)
