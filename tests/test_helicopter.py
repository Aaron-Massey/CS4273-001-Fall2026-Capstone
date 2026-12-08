import pygame

from grid_sim.config import CELL_SIZE
from grid_sim.entities import Helicopter, Movable, Wall
from grid_sim.grid import Grid
from grid_sim.map_data import MapData, MovableSpawnData, ZoneData
from grid_sim.map_editor import TOOL_HELICOPTER, MapEditor
from grid_sim.map_runtime import build_runtime_world
from grid_sim.metrics import EntityMetrics, Zone
from grid_sim.sim_export import _overall_outcome, _stop_reason
from grid_sim.simulation import SimulationManager
from grid_sim.stats import SimStats
from grid_sim.terrain import Forest, Water


def test_randomized_spawn_includes_one_helicopter():
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.grid = Grid()
    simulation.start_zone = Zone("Start", 0, 0, 4, 4)
    simulation.movables = []

    simulation._spawn_movables()

    helicopters = [m for m in simulation.movables if isinstance(m, Helicopter)]
    assert len(helicopters) == 1
    assert len(simulation.movables) == 3
    assert len({(m.x_pos, m.y_pos) for m in simulation.movables}) == 3


def test_randomized_vehicle_objectives_are_scattered_around_the_map():
    simulation = SimulationManager()
    objective_cells = simulation.objective_cells

    assert len(objective_cells) == 2
    assert simulation.start_zone.type == "start"
    assert (simulation.start_zone.x, simulation.start_zone.y) == (1, 1)
    assert len(simulation.zones) == len(objective_cells) + 1
    assert all(zone.type == "destination" for zone in simulation.zones[1:])
    assert all((zone.width, zone.height) == (3, 3) for zone in simulation.zones[1:])
    assert {
        id(movable.metrics.destination_zone)
        for movable in simulation.movables
        if movable.requires_destination
    } == {id(zone) for zone in simulation.zones[1:]}
    assert all(
        movable.metrics.destination_zone.center() == movable.metrics.objective_cell
        for movable in simulation.movables
        if movable.requires_destination
    )
    destination_movables = [
        movable for movable in simulation.movables if movable.requires_destination
    ]
    for movable, objective_cell in zip(destination_movables, objective_cells):
        assert movable.vehicle_number > 0
        assert movable.metrics.objective_cell == objective_cell
        assert (
            movable.metrics.destination_zone.name
            == f"Objective {movable.vehicle_number}"
        )
    assert len(set(objective_cells)) == 2
    start_zone = simulation.start_zone
    assert all(
        max(start_zone.x - x, 0, x - (start_zone.x + start_zone.width - 1))
        + max(start_zone.y - y, 0, y - (start_zone.y + start_zone.height - 1))
        >= 15
        for x, y in objective_cells
    )
    assert (
        abs(objective_cells[0][0] - objective_cells[1][0])
        + abs(objective_cells[0][1] - objective_cells[1][1])
        >= 30 // 3
    )
    assert all(
        not simulation.grid.is_blocked(x, y) and not simulation.grid.is_fire(x, y)
        for x, y in objective_cells
    )
    assert {
        movable.metrics.objective_cell
        for movable in simulation.movables
        if movable.requires_destination
    } == set(objective_cells)
    assert all(
        movable.metrics.objective_cell is None
        for movable in simulation.movables
        if not movable.requires_destination
    )

    simulation.load_map(simulation.source_map_data)
    assert set(objective_cells).issubset(simulation.grid.objective_cells)
    assert all(not simulation.grid.is_fire(x, y) for x, y in objective_cells)
    assert {
        movable.metrics.objective_cell
        for movable in simulation.movables
        if movable.requires_destination
    } == set(objective_cells)


def test_helicopter_has_fixed_name_fastest_speed_and_maximum_fuel():
    helicopter = Helicopter((0, 170, 100), 1, 1)
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.movables = [helicopter]
    simulation.dest_zone = Zone("Objective", 8, 8, 2, 2)
    simulation.objective_cells = []

    simulation._assign_objectives_and_metrics(randomize_metrics=False)

    assert helicopter.vehicle_type == "Helicopter"
    assert helicopter.metrics.speed_tier == "fast"
    assert helicopter.metrics.max_fuel == 400.0
    assert helicopter.metrics.fuel == 400.0


def _map_with_helicopter():
    return MapData(
        movables=[MovableSpawnData(1, 1, (0, 170, 100), "helicopter")],
        start_zone=ZoneData("Start", 0, 0, 3, 3),
        dest_zone=ZoneData("Objective", 8, 8, 2, 2),
    )


def test_helicopter_can_fly_over_blocking_terrain_and_preserves_it():
    grid = Grid()
    helicopter = Helicopter((0, 170, 100), 1, 1)
    wall = Wall(2, 1)
    grid.add_entity(helicopter)
    grid.add_entity(wall)

    assert helicopter.plan_step(1, 0, grid)
    assert helicopter.plan_step(1, 0, grid)
    helicopter.start_movement()

    assert helicopter.advance_one_step(grid)
    assert grid.entities[(2, 1)] is helicopter
    assert helicopter.advance_one_step(grid)
    assert grid.entities[(2, 1)] is wall
    assert (3, 1) in grid.entities and grid.entities[(3, 1)] is helicopter


def test_regular_movable_draws_its_planned_path():
    surface = pygame.Surface((100, 100))
    surface.fill((0, 0, 0))
    movable = Movable((0, 0, 255), 0, 0)
    movable.planned_cells.append((1, 0))

    movable.draw(surface)

    assert surface.get_at((15, 15))[:3] == movable.color


def test_helicopter_can_fly_over_ground_vehicle():
    grid = Grid()
    helicopter = Helicopter((0, 170, 100), 1, 1)
    movable = Movable((0, 0, 255), 2, 1)
    grid.add_entity(helicopter)
    grid.add_entity(movable)

    assert helicopter.plan_step(1, 0, grid)
    assert helicopter.plan_step(1, 0, grid)
    helicopter.start_movement()

    # Helicopter occupies the same cell as the ground vehicle
    assert helicopter.advance_one_step(grid)
    assert grid.entities[(2, 1)] is helicopter
    assert grid.get_ground_entity(2, 1) is movable

    # Ground vehicle remains after the helicopter leaves
    assert helicopter.advance_one_step(grid)
    assert grid.entities[(2, 1)] is movable
    assert grid.entities[(3, 1)] is helicopter


def test_ground_vehicle_can_drive_under_helicopter():
    grid = Grid()
    helicopter = Helicopter((0, 170, 100), 2, 1)
    movable = Movable((0, 0, 255), 1, 1)
    grid.add_entity(helicopter)
    grid.add_entity(movable)

    assert movable.plan_step(1, 0, grid)
    assert movable.plan_step(1, 0, grid)
    movable.start_movement()

    assert movable.advance_one_step(grid)
    assert grid.entities[(2, 1)] is helicopter
    assert grid.get_ground_entity(2, 1) is movable

    assert movable.advance_one_step(grid)
    assert grid.entities[(2, 1)] is helicopter
    assert grid.get_ground_entity(2, 1) is None
    assert grid.entities[(3, 1)] is movable


def test_helicopter_cannot_fly_through_another_helicopter():
    grid = Grid()
    helicopter1 = Helicopter((0, 170, 100), 1, 1)
    helicopter2 = Helicopter((0, 0, 255), 2, 1)
    grid.add_entity(helicopter1)
    grid.add_entity(helicopter2)

    assert not helicopter1.plan_step(1, 0, grid)


def test_helicopter_pauses_to_pick_up_water_and_tracks_it():
    grid = Grid()
    helicopter = Helicopter((0, 170, 100), 1, 1)
    water = Water(2, 1)
    grid.add_entity(helicopter)
    grid.add_entity(water)

    assert helicopter.plan_step(1, 0, grid)
    assert helicopter.plan_step(1, 0, grid)
    helicopter.start_movement()

    assert helicopter.advance_one_step(grid)
    assert (helicopter.x_pos, helicopter.y_pos) == (2, 1)
    assert not helicopter.has_water
    assert helicopter.is_waiting_for_water

    assert not helicopter.advance_one_step(grid)
    assert (helicopter.x_pos, helicopter.y_pos) == (2, 1)
    assert helicopter.has_water
    assert not helicopter.is_waiting_for_water

    assert helicopter.advance_one_step(grid)
    assert grid.entities[(2, 1)] is water

    helicopter.reset_to_start(grid)
    assert not helicopter.has_water
    assert not helicopter.is_waiting_for_water


def test_helicopter_waits_for_water_pickup_before_finishing_path():
    grid = Grid()
    helicopter = Helicopter((0, 170, 100), 1, 1)
    grid.add_entity(helicopter)
    grid.add_entity(Water(2, 1))

    assert helicopter.plan_step(1, 0, grid)
    helicopter.start_movement()

    assert helicopter.advance_one_step(grid)
    assert not helicopter.is_done()

    assert not helicopter.advance_one_step(grid)
    assert helicopter.has_water
    assert helicopter.is_done()


def test_clicking_helicopter_path_tile_toggles_drop_point():
    helicopter = Helicopter((0, 170, 100), 1, 1)
    helicopter.planned_cells.append((3, 1))
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.movables = [helicopter]

    path_tile = (3 * CELL_SIZE + CELL_SIZE // 2, CELL_SIZE + CELL_SIZE // 2)
    simulation.handle_click(path_tile)
    assert helicopter.drop_points == {(3, 1)}

    simulation.handle_click(path_tile)
    assert helicopter.drop_points == set()

    simulation.handle_click((4 * CELL_SIZE + 1, CELL_SIZE + 1))
    assert helicopter.drop_points == set()

    helicopter.drop_points.add((3, 1))
    assert helicopter.undo_last_step()
    assert helicopter.drop_points == set()


def test_helicopter_drop_clears_and_protects_3_by_3_area(monkeypatch):
    grid = Grid()
    helicopter = Helicopter((0, 170, 100), 1, 1)
    grid.add_entity(helicopter)
    grid.add_entity(Water(2, 1))
    for x in range(2, 5):
        for y in range(3):
            grid.add_fire(x, y)
    grid.add_fire(1, 1)
    grid.add_fire(5, 1)

    assert helicopter.plan_step(1, 0, grid)
    assert helicopter.plan_step(1, 0, grid)
    helicopter.drop_points.add((3, 1))
    helicopter.start_movement()

    assert helicopter.advance_one_step(grid)
    assert helicopter.is_waiting_for_water
    assert not helicopter.advance_one_step(grid)
    assert helicopter.has_water

    assert helicopter.advance_one_step(grid)
    assert not helicopter.has_water
    for x in range(2, 5):
        for y in range(3):
            assert not grid.is_fire(x, y)
            assert (x, y) in grid.fireproof_tiles
    assert grid.is_fire(1, 1)
    assert grid.is_fire(5, 1)

    grid.add_fire(3, 1)
    assert not grid.is_fire(3, 1)

    monkeypatch.setattr("grid_sim.grid.random.random", lambda: 0)
    monkeypatch.setattr("grid_sim.grid.random.choice", lambda _: (1, 0))
    grid.spread_fire()
    assert not grid.is_fire(2, 1)


def test_fireproof_tiles_reset_with_initial_fire():
    grid = Grid()
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.grid = grid
    simulation.initial_fire_positions = [(1, 1)]
    grid.extinguish_fire_area(3, 3)

    simulation.restore_initial_fire()

    assert grid.fireproof_tiles == set()
    assert grid.is_fire(1, 1)


def test_helicopter_is_immune_to_fire_damage():
    grid = Grid()
    helicopter = Helicopter((0, 170, 100), 1, 1)
    grid.add_entity(helicopter)
    grid.add_fire(1, 1)
    grid.add_fire(2, 1)

    helicopter.apply_fire_damage(grid)

    assert helicopter.health == helicopter.max_health
    assert helicopter.fire_damage_taken == 0
    assert helicopter.time_in_fire == 0
    assert helicopter.time_near_fire == 0
    assert not helicopter.destroyed


def test_ground_vehicle_takes_20_percent_more_direct_fire_damage():
    grid = Grid()
    vehicle = Movable((0, 0, 255), 1, 1)
    grid.add_entity(vehicle)
    grid.add_fire(1, 1)

    vehicle.apply_fire_damage(grid)

    assert vehicle.health == 88.0
    assert vehicle.fire_damage_taken == 12.0


def test_ground_vehicle_takes_20_percent_more_adjacent_fire_damage():
    grid = Grid()
    vehicle = Movable((0, 0, 255), 1, 1)
    grid.add_entity(vehicle)
    grid.add_fire(2, 1)

    vehicle.apply_fire_damage(grid)

    assert abs(vehicle.health - 96.4) < 1e-9
    assert abs(vehicle.fire_damage_taken - 3.6) < 1e-9


def test_map_editor_can_place_a_helicopter_spawn():
    editor = MapEditor(_map_with_helicopter())
    editor.current_tool = TOOL_HELICOPTER

    editor._apply_tool((3, 4))

    spawn = next(m for m in editor.map_data.movables if (m.x, m.y) == (3, 4))
    assert spawn.entity_type == "helicopter"


def test_helicopter_map_data_round_trips_without_a_destination_objective():
    map_data = _map_with_helicopter()
    restored = MapData.from_dict(map_data.to_dict())
    world = build_runtime_world(restored)
    helicopter = world.movables[0]

    assert isinstance(helicopter, Helicopter)
    assert helicopter.entity_type == "helicopter"

    simulation = SimulationManager.__new__(SimulationManager)
    simulation.movables = world.movables
    simulation.dest_zone = Zone("Objective", 8, 8, 2, 2)
    simulation.objective_cells = [(8, 8)]
    simulation._assign_objectives_and_metrics(randomize_metrics=False)

    assert helicopter.metrics.destination_zone is None
    assert helicopter.metrics.objective_cell is None
    assert not helicopter.metrics.reached_destination

    reason = _stop_reason(
        helicopter,
        {"steps_planned": 2, "steps_taken": 2, "collisions": 0},
    )
    assert reason["code"] == "completed_path_no_destination"
    assert _overall_outcome([{"stop_reason": reason}])["outcome"] == "success"


def test_rerun_preserves_underlying_terrain_and_resets_helicopter_water(
    headless_pygame,
):
    grid = Grid()
    forest = Forest(1, 1)
    grid.add_entity(forest)
    heli = Helicopter((0, 170, 100), 1, 1)
    heli.metrics = EntityMetrics(max_fuel=400.0, fuel=400.0, speed_tier="fast")
    heli.drop_points.add((2, 1))
    heli.has_water = True
    heli._water_pickup_pending = True
    grid.move_entity(heli, 1, 1, ignore_blocking=True, preserve_occupied=True)
    # Place heli at (1, 1) over Forest by moving from (2, 1) -> (1, 1).
    grid.remove_entity(heli)
    heli.x_pos, heli.y_pos = 2, 1
    grid.add_entity(heli)
    grid.move_entity(heli, 1, 1, ignore_blocking=True, preserve_occupied=True)
    grid.move_entity(heli, 3, 1, ignore_blocking=True, preserve_occupied=True)

    sim = SimulationManager.__new__(SimulationManager)
    sim.grid = grid
    sim.movables = [heli]
    sim.stats = SimStats()
    sim.setup_exported = True
    sim.initial_fire_positions = []
    sim.paused = False
    sim._simulation_accumulator_ms = 0.0
    sim._last_frame_time_ms = 0
    sim._last_fire_spread_time_ms = 0

    sim.rerun()

    assert sim.grid.is_forest(1, 1) is True
    assert sim.grid.entities.get((1, 1)) is heli
    assert heli.has_water is False
    assert heli.is_waiting_for_water is False
    assert heli.drop_points == {(2, 1)}


def test_ground_vehicle_can_enter_cell_under_hovering_helicopter():
    grid = Grid()
    heli = Helicopter((0, 170, 100), 3, 3)
    ground = Movable((0, 0, 255), 2, 3)
    grid.add_entity(heli)
    grid.add_entity(ground)

    assert ground.plan_step(1, 0, grid) is True
    assert ground.advance_one_step(grid) is True
    assert grid.get_ground_entity(3, 3) is ground
    assert grid.entities.get((3, 3)) is heli

    # Still blocked when a Wall is underneath the Helicopter.
    grid.add_entity(Wall(4, 3))
    heli_over_wall = Helicopter((0, 170, 100), 5, 3)
    grid.add_entity(heli_over_wall)
    grid.move_entity(heli_over_wall, 4, 3, ignore_blocking=True, preserve_occupied=True)
    assert ground.plan_step(1, 0, grid) is False
