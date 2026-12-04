import pygame
import pytest

from grid_sim.__main__ import parse_args
from grid_sim.dev_mode import (
    dev_draw_cell,
    dev_draw_overlay,
    dev_draw_path,
    dev_inspect,
    dev_log,
    dev_only,
    is_dev_mode,
    set_dev_mode,
)
from grid_sim.entities import Movable, Wall
from grid_sim.grid import Grid
from grid_sim.metrics import EntityMetrics, Zone


@pytest.fixture(autouse=True)
def _reset_dev_mode():
    prev = is_dev_mode()
    set_dev_mode(False)
    yield
    set_dev_mode(prev)


def test_parse_args_dev_flag():
    assert parse_args([]).dev is False
    assert parse_args(["--dev"]).dev is True


def test_dev_functions_are_noops_when_disabled(capsys, headless_pygame):
    surface = pygame.Surface((160, 160))
    surface.fill((0, 0, 0))

    @dev_only
    def guarded():
        print("should not print")
        return 42

    assert guarded() is None
    dev_log("hello %s", "world")
    dev_inspect("items", [1, 2, 3])
    dev_draw_cell(surface, (1, 1), label="A")
    dev_draw_path(surface, [(0, 0), (1, 1)])
    dev_draw_overlay(surface, ["debug line"])

    assert capsys.readouterr().out == ""
    assert surface.get_at((20, 20))[:3] == (0, 0, 0)


def test_dev_log_and_inspect_format_datatypes(capsys):
    set_dev_mode(True)

    @dev_only
    def guarded():
        return "ran"

    assert guarded() == "ran"
    dev_log("step %d", 3, tag="ASTAR")

    grid = Grid()
    grid.add_entity(Wall(2, 2))
    grid.add_fire(4, 4)
    vehicle = Movable((0, 0, 255), 1, 1)
    vehicle.metrics = EntityMetrics(fuel=88.5, objective_cell=(9, 9))
    zone = Zone("Start", 1, 1, 3, 3)

    dev_inspect("grid", grid)
    dev_inspect("vehicle", vehicle)
    dev_inspect("zone", zone)
    dev_inspect("mapping", {"a": 1})
    dev_inspect("seq", [1, 2])
    dev_inspect("num", 7)

    out = capsys.readouterr().out
    assert "[ASTAR] step 3" in out
    assert "Grid(entities={'Wall': 1}, fire_tiles=1)" in out
    assert "pos=(1, 1)" in out
    assert "fuel=88.5" in out
    assert "Zone(name='Start', rect=(1, 1, 3, 3))" in out
    assert "dict(len=1)" in out
    assert "list(len=2)" in out
    assert "int(7)" in out


def test_dev_visual_helpers_draw_when_enabled(headless_pygame):
    set_dev_mode(True)
    surface = pygame.Surface((240, 240))
    surface.fill((0, 0, 0))

    dev_draw_cell(surface, (1, 1), label="1,1", color=(255, 220, 0))
    dev_draw_path(surface, [(0, 0), (2, 0)], color=(0, 255, 255))
    dev_draw_overlay(surface, ["FPS: 60"], pos=(4, 180))

    non_black_pixels = sum(
        1
        for x in range(0, 240, 4)
        for y in range(0, 240, 4)
        if surface.get_at((x, y))[:3] != (0, 0, 0)
    )
    assert non_black_pixels > 0
