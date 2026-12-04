import random

from grid_sim.entities import Helicopter, Movable, Wall
from grid_sim.grid import Grid
from grid_sim.terrain import Barrier, Forest, Water


def test_grid_entity_movement_and_blocking():
    grid = Grid()
    movable = Movable((255, 0, 0), 1, 1)
    grid.add_entity(movable)

    assert not grid.move_entity(movable, -1, 1)
    assert grid.move_entity(movable, 2, 1)
    assert grid.entities[(2, 1)] is movable
    assert (1, 1) not in grid.entities


def test_grid_blocks_walls_and_preserves_overlaid_terrain():
    grid = Grid()
    wall = Wall(2, 2)
    grid.add_entity(wall)
    helicopter = Helicopter((0, 170, 100), 1, 2)
    grid.add_entity(helicopter)

    assert grid.is_blocked(2, 2)
    assert not grid.move_entity(helicopter, 2, 2)
    assert grid.move_entity(helicopter, 2, 2, ignore_blocking=True)
    assert grid.entities[(2, 2)] is helicopter


def test_grid_fire_protection_and_adjacency():
    grid = Grid()
    grid.add_fire(1, 1)
    grid.add_fire(-1, 1)

    assert grid.is_fire(1, 1)
    assert not grid.is_fire(-1, 1)
    assert grid.is_adjacent_to_fire(2, 1)
    assert grid.extinguish_fire(1, 1)
    assert not grid.extinguish_fire(1, 1)


def test_extinguish_fire_area_protects_three_by_three_area():
    grid = Grid()
    for x in range(2, 5):
        for y in range(2, 5):
            grid.add_fire(x, y)

    assert grid.extinguish_fire_area(3, 3) == 9
    assert grid.fireproof_tiles >= {(2, 2), (3, 3), (4, 4)}
    grid.add_fire(3, 3)
    assert not grid.is_fire(3, 3)


def test_movable_plan_undo_and_fire_damage():
    grid = Grid()
    movable = Movable((0, 0, 255), 1, 1)
    grid.add_entity(movable)

    assert movable.plan_step(1, 0, grid)
    assert movable.undo_last_step()
    assert movable.planned_cells == []
    assert movable.plan_cursor_x == movable.x_pos

    grid.add_fire(1, 1)
    movable.apply_fire_damage(grid)
    assert movable.health == 88


def test_terrain_modifiers_and_barrier_detection():
    grid = Grid()
    grid.add_entity(Water(1, 1))
    grid.add_entity(Forest(2, 1))
    grid.add_entity(Barrier(3, 1))

    assert grid.is_water(1, 1)
    assert grid.is_forest(2, 1)
    assert grid.get_terrain_modifier(2, 1) == Forest.COST_MULTIPLIER
    assert grid.is_blocked(3, 1)


def test_random_water_bodies_can_exceed_the_previous_size_limit(monkeypatch):
    grid = Grid()
    monkeypatch.setattr("grid_sim.grid.random.randint", lambda lower, upper: upper)
    monkeypatch.setattr("grid_sim.grid.random.shuffle", lambda items: None)
    monkeypatch.setattr("grid_sim.grid.random.random", lambda: 0.0)

    grid.rand_gen_water(body_count=1)

    water_cells = [
        cell for cell, entity in grid.entities.items() if isinstance(entity, Water)
    ]
    assert len(water_cells) > 10


def test_random_water_body_count_defaults_to_three_through_seven(monkeypatch):
    grid = Grid()
    randint = random.randint
    requested_ranges = []

    def record_randint(lower, upper):
        requested_ranges.append((lower, upper))
        return randint(lower, upper)

    monkeypatch.setattr("grid_sim.grid.random.randint", record_randint)

    grid.rand_gen_water()

    assert requested_ranges[0] == (3, 7)


def test_random_forest_patch_count_defaults_to_four_through_eight(monkeypatch):
    grid = Grid()
    randint = random.randint
    requested_ranges = []

    def record_randint(lower, upper):
        requested_ranges.append((lower, upper))
        return randint(lower, upper)

    monkeypatch.setattr("grid_sim.grid.random.randint", record_randint)

    grid.rand_gen_forest()

    assert requested_ranges[0] == (4, 8)


def test_random_fire_cluster_count_defaults_to_two_through_seven(monkeypatch):
    grid = Grid()
    randint = random.randint
    requested_ranges = []

    def record_randint(lower, upper):
        requested_ranges.append((lower, upper))
        return randint(lower, upper)

    monkeypatch.setattr("grid_sim.grid.random.randint", record_randint)

    grid.rand_gen_fire([])

    assert requested_ranges[0] == (2, 7)


def test_random_barrier_cluster_count_defaults_to_five_through_ten(monkeypatch):
    grid = Grid()
    randint = random.randint
    requested_ranges = []

    def record_randint(lower, upper):
        requested_ranges.append((lower, upper))
        return randint(lower, upper)

    monkeypatch.setattr("grid_sim.grid.random.randint", record_randint)

    grid.rand_gen_barriers()

    assert requested_ranges[0] == (5, 10)
