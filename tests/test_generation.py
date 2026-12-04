from grid_sim.generation import _carve_zone, _flood_fill
from grid_sim.metrics import Zone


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
