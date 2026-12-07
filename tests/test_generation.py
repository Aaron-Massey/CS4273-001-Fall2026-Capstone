import pytest

from grid_sim.dev_mode import is_dev_mode, set_dev_mode
from grid_sim.entities import Helicopter, Movable, Wall
from grid_sim.generation import (
    _carve_zone,
    _flood_fill,
    has_valid_paths_for_vehicles,
    validate_map,
)
from grid_sim.grid import Grid
from grid_sim.metrics import EntityMetrics, Zone
from grid_sim.simulation import SimulationManager
from grid_sim.terrain import Barrier, Forest


def test_flood_fill_finds_connected_cells():
    open_cells = {(0, 0), (1, 0), (1, 1), (2, 1)}

    assert _flood_fill(open_cells, (0, 0)) == open_cells


def test_flood_fill_stops_at_walls_and_out_of_bounds():
    open_cells = {(0, 0), (1, 0), (3, 3)}

    assert _flood_fill(open_cells, (0, 0)) == {(0, 0), (1, 0)}
    assert _flood_fill(open_cells, (-1, 0)) == set()


def test_flood_fill_handles_disconnected_regions():
    open_cells = {(0, 0), (1, 0), (4, 4)}

    assert _flood_fill(open_cells, (0, 0)) == {(0, 0), (1, 0)}


def test_carve_zone_removes_all_zone_cells_from_walls():
    walls = {(0, 0), (1, 0), (1, 1), (5, 5)}
    zone = Zone("clear", 0, 0, 2, 2)

    _carve_zone(walls, zone)

    assert walls == {(5, 5)}


def _make_vehicle(x: int, y: int, goal: tuple[int, int] | None) -> Movable:
    vehicle = Movable((0, 0, 255), x, y)
    vehicle.metrics = EntityMetrics(objective_cell=goal)
    return vehicle


def test_has_valid_paths_for_vehicles_supports_distinct_destinations():
    grid = Grid()
    v1 = _make_vehicle(1, 1, (5, 1))
    v2 = _make_vehicle(1, 3, (8, 8))
    grid.add_entity(v1)
    grid.add_entity(v2)

    assert has_valid_paths_for_vehicles(grid, [v1, v2]) is True


def test_has_valid_paths_for_vehicles_detects_blocked_destination():
    grid = Grid()
    v1 = _make_vehicle(1, 1, (4, 1))
    v2 = _make_vehicle(1, 5, (3, 5))
    grid.add_entity(v1)
    grid.add_entity(v2)
    # Box in v2's destination with walls and barriers while v1 stays open.
    grid.add_entity(Wall(2, 5))
    grid.add_entity(Barrier(3, 4))
    grid.add_entity(Wall(4, 5))
    grid.add_entity(Wall(3, 6))

    assert has_valid_paths_for_vehicles(grid, [v1, v2]) is False


def test_has_valid_paths_for_vehicles_skips_helicopter():
    grid = Grid()
    heli = Helicopter((0, 170, 100), 1, 1)
    heli.metrics = EntityMetrics(objective_cell=None)
    grid.add_entity(heli)
    for x, y in ((0, 1), (2, 1), (1, 0), (1, 2)):
        grid.add_entity(Wall(x, y))

    assert has_valid_paths_for_vehicles(grid, [heli]) is True


def test_has_valid_paths_for_vehicles_fails_when_fuel_exceeded():
    grid = Grid()
    # 5 steps at medium speed (2.0 fuel/step) requires at least 10.0 fuel,
    # and forest (1.6x) or detouring around it raises the cost above 10.0.
    grid.add_entity(Forest(2, 1))
    vehicle = _make_vehicle(1, 1, (6, 1))
    vehicle.metrics.fuel = 10.0
    grid.add_entity(vehicle)

    assert has_valid_paths_for_vehicles(grid, [vehicle]) is False

    vehicle.metrics.fuel = 20.0
    assert has_valid_paths_for_vehicles(grid, [vehicle]) is True


def test_has_valid_paths_for_vehicles_checks_fire_damage_against_health():
    grid = Grid()
    # Build a closed 1-cell-high corridor so the vehicle must cross fire at (3, 1) to reach (5, 1).
    for x in range(7):
        grid.add_entity(Wall(x, 0))
        grid.add_entity(Wall(x, 2))
    grid.add_entity(Wall(0, 1))
    grid.add_entity(Wall(6, 1))
    grid.add_fire(3, 1)

    vehicle = _make_vehicle(1, 1, (5, 1))
    vehicle.metrics.fuel = 50.0
    grid.add_entity(vehicle)

    # Default health (100) survives crossing one fire tile and its adjacent tiles.
    assert has_valid_paths_for_vehicles(grid, [vehicle]) is True

    # If the forced fire path deals more damage than remaining health, validation fails.
    vehicle.health = 10.0
    assert has_valid_paths_for_vehicles(grid, [vehicle]) is False


def test_validate_map_runs_strategy_validators():
    grid = Grid()
    vehicle = _make_vehicle(1, 1, (4, 1))
    vehicle.metrics.fuel = 50.0
    grid.add_entity(vehicle)

    assert validate_map(grid, [vehicle], validators=(lambda _g, _m: True,)) is True
    assert (
        validate_map(
            grid,
            [vehicle],
            validators=(has_valid_paths_for_vehicles, lambda _g, _m: False),
        )
        is False
    )


def test_build_random_world_retries_until_astar_validation_passes(
    headless_pygame, monkeypatch
):
    results = iter([False, True])
    monkeypatch.setattr(
        "grid_sim.simulation.validate_map",
        lambda _grid, _movables: next(results),
    )

    sim = SimulationManager()

    assert sim.movables
    assert len(sim.objective_cells) == sum(m.requires_destination for m in sim.movables)


def test_build_random_world_raises_when_astar_validation_always_fails(
    headless_pygame, monkeypatch
):
    monkeypatch.setattr(
        "grid_sim.simulation.validate_map",
        lambda _grid, _movables: False,
    )

    with pytest.raises(RuntimeError, match="reachable destinations"):
        SimulationManager()


def test_build_random_world_logs_rejection_only_in_dev_mode(
    headless_pygame, monkeypatch, capsys
):
    results = iter([False, True])
    monkeypatch.setattr(
        "grid_sim.simulation.validate_map",
        lambda _grid, _movables: next(results),
    )

    prev = is_dev_mode()
    try:
        set_dev_mode(True)
        SimulationManager()
        out = capsys.readouterr().out
        assert "[MAPGEN] Rejected generated map on attempt 1/" in out
        assert "[MAPGEN] grid: Grid(" in out

        results = iter([False, True])
        set_dev_mode(False)
        SimulationManager()
        assert capsys.readouterr().out == ""
    finally:
        set_dev_mode(prev)
