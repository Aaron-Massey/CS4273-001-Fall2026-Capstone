from grid_sim.entities import Helicopter, Movable
from grid_sim.map_data import MapData, MovableSpawnData, ZoneData, blank_map
from grid_sim.map_runtime import build_runtime_world


def test_map_data_dict_round_trip_preserves_nested_data():
    source = MapData(
        name="Round Trip",
        walls=[(1, 2)],
        movables=[MovableSpawnData(3, 4, (10, 20, 30), "helicopter")],
        start_zone=ZoneData("Start", 1, 1, 2, 2),
        dest_zone=ZoneData("Goal", 8, 8, 2, 2),
        objective_cells=[(8, 8)],
        metadata={"title": "Round Trip"},
    )

    restored = MapData.from_dict(source.to_dict())

    assert restored.name == "Round Trip"
    assert restored.walls == [(1, 2)]
    assert restored.movables[0].entity_type == "helicopter"
    assert restored.start_zone.name == "Start"
    assert restored.dest_zone.name == "Goal"
    assert restored.metadata == {"title": "Round Trip"}


def test_blank_map_has_defaults():
    map_data = blank_map("Test Mission")

    assert map_data.name == "Test Mission"
    assert map_data.start_zone is not None
    assert map_data.dest_zone is not None
    assert len(map_data.movables) == 2


def test_runtime_world_builds_entities_and_zones():
    map_data = MapData(
        walls=[(0, 0)],
        movables=[
            MovableSpawnData(1, 1, (1, 2, 3), "movable"),
            MovableSpawnData(2, 2, (4, 5, 6), "helicopter"),
        ],
        start_zone=ZoneData("Start", 0, 0, 3, 3),
        dest_zone=ZoneData("Goal", 8, 8, 3, 3),
        objective_cells=[(8, 8)],
        fire=[(7, 7), (8, 8)],
    )

    world = build_runtime_world(map_data)

    assert isinstance(world.movables[0], Movable)
    assert isinstance(world.movables[1], Helicopter)
    assert world.grid.entities[(0, 0)].__class__.__name__ == "Wall"
    assert (7, 7) in world.initial_fire_positions
    assert (8, 8) not in world.initial_fire_positions
    assert world.grid.objective_cells == set(world.dest_zone.all_cells())


def test_runtime_world_reserves_explicit_objectives_outside_destination_zone():
    map_data = MapData(
        movables=[MovableSpawnData(1, 1)],
        start_zone=ZoneData("Start", 0, 0, 2, 2),
        dest_zone=ZoneData("Goal", 8, 8, 2, 2),
        objective_cells=[(5, 5)],
        fire=[(5, 5)],
    )

    world = build_runtime_world(map_data)

    assert world.grid.objective_cells == set(world.dest_zone.all_cells()) | {(5, 5)}
    assert (5, 5) not in world.initial_fire_positions
    assert not world.grid.is_fire(5, 5)
