import pygame

from grid_sim.config import CELL_SIZE, MAP_HEIGHT, MAP_WIDTH, RENDER_Z_LEVELS
from grid_sim.entities import Helicopter, Wall
from grid_sim.grid import Grid
from grid_sim.terrain import Forest


def test_render_z_levels_ordering():
    assert RENDER_Z_LEVELS["Water"] < RENDER_Z_LEVELS["Wall"]
    assert RENDER_Z_LEVELS["Forest"] < RENDER_Z_LEVELS["fire_tile"]
    assert RENDER_Z_LEVELS["Wall"] < RENDER_Z_LEVELS["Movable"]
    assert RENDER_Z_LEVELS["fire_tile"] < RENDER_Z_LEVELS["Movable"]
    assert RENDER_Z_LEVELS["Movable"] < RENDER_Z_LEVELS["Helicopter"]


def test_grid_draw_renders_fire_above_forest_without_flashing():
    pygame.init()
    try:
        surface = pygame.Surface((MAP_WIDTH, MAP_HEIGHT))
        grid = Grid()
        grid.add_entity(Forest(2, 2))
        grid.add_fire(2, 2)

        grid.draw(surface)

        center = (2 * CELL_SIZE + CELL_SIZE // 2, 2 * CELL_SIZE + CELL_SIZE // 2)
        assert surface.get_at(center)[:3] == (255, 100, 0)
    finally:
        pygame.quit()


def test_grid_draw_renders_overlaid_terrain_below_helicopter():
    grid = Grid()
    wall = Wall(3, 3)
    helicopter = Helicopter((0, 170, 100), 1, 3)
    grid.add_entity(wall)
    grid.add_entity(helicopter)

    order: list[str] = []
    wall.draw = lambda _win: order.append("wall")  # type: ignore[method-assign]
    helicopter.draw = lambda _win: order.append("helicopter")  # type: ignore[method-assign]

    assert grid.move_entity(
        helicopter, 3, 3, ignore_blocking=True, preserve_occupied=True
    )

    surface = pygame.Surface((MAP_WIDTH, MAP_HEIGHT))
    grid.draw(surface)

    assert order == ["wall", "helicopter"]
