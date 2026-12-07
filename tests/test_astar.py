# tests/test_astar.py

"""
These are our unit tests for the A* algorithm.

They're made to test correct path gen for simple grids, obstacle avoidance,
correct type of failure when no path exists, and re planning behavior when environments change
"""

import copy

from grid_sim.astar import astar, astar_for_grid
from grid_sim.entities import Helicopter, Movable, Wall
from grid_sim.grid import Grid
from grid_sim.terrain import Forest, Water

Point = tuple[int, int]


def is_adjacent(a: Point, b: Point) -> bool:
    # Returns true if the two points are directly adjacent
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1


def assert_valid_path(
    grid: list[list[int]], start: Point, goal: Point, path: list[Point]
):
    # Helper function to validate a returned path. Makes sure path starts at start and ends at goal,
    # all points are in bounds, no blocked cells are used, and all moves are adjacent
    assert path[0] == start
    assert path[-1] == goal

    h = len(grid)
    w = len(grid[0])

    for i, p in enumerate(path):
        x, y = p
        assert 0 <= x < w and 0 <= y < h
        assert grid[y][x] == 0
        if i > 0:
            assert is_adjacent(path[i - 1], p)


def test_astar_straight_line_no_obstacles():
    # Makes sure that A* returns the shortest path on an empty grid with no actual obstacles
    grid = [[0] * 5 for _ in range(5)]
    start, goal = (0, 0), (4, 0)

    path = astar(grid, start, goal)
    assert path is not None
    assert_valid_path(grid, start, goal, path)

    # 4 moves → 5 points total
    assert len(path) == 5


def test_astar_around_wall_expected_length():
    # Makes sure A* correctly routes around obstacles and still finds the shortest detour
    grid = [[0] * 5 for _ in range(5)]
    grid[0][1] = 1
    grid[0][2] = 1
    grid[0][3] = 1

    start, goal = (0, 0), (4, 0)
    path = astar(grid, start, goal)

    assert path is not None
    assert_valid_path(grid, start, goal, path)

    # One shortest detour path has 7 total points
    assert len(path) == 7


def test_astar_no_path_returns_none():
    # Makes sure A* returns None when the goal is completely unreachable
    grid = [[0] * 3 for _ in range(3)]
    grid[2][1] = 1
    grid[1][2] = 1

    start, goal = (0, 0), (2, 2)
    path = astar(grid, start, goal)

    assert path is None


def test_astar_dynamic_change_replan_avoids_new_obstacle():
    """
    Tests dynamic re-planning:
    After an initial path is computed, a new obstacle
    is introduced and A* must find a new valid path.
    """
    # Tests dynamic replanning where after an initial path is computed, a new obstacle
    # is introduced and A* has to find a new valid path
    grid = [[0] * 5 for _ in range(5)]
    start, goal = (0, 2), (4, 2)

    # Initial plan
    path1 = astar(grid, start, goal)
    assert path1 is not None
    assert_valid_path(grid, start, goal, path1)

    # Introduce a new obstacle mid path
    grid2 = copy.deepcopy(grid)
    grid2[2][2] = 1

    # Replan
    path2 = astar(grid2, start, goal)
    assert path2 is not None
    assert_valid_path(grid2, start, goal, path2)

    # New path must avoid the blocked cell
    assert (2, 2) not in path2

    # Detour should increase path length
    assert len(path2) > len(path1)


def test_astar_for_grid_avoids_fire_and_fire_proximity():
    grid = Grid()
    grid.add_fire(2, 0)

    path = astar_for_grid(grid, (0, 0), (4, 0))
    assert path is not None
    assert (2, 0) not in path
    assert (2, 1) not in path
    assert path[0] == (0, 0)
    assert path[-1] == (4, 0)


def test_astar_for_grid_avoids_water():
    grid = Grid()
    for x in (1, 2, 3):
        grid.add_entity(Water(x, 0))

    path = astar_for_grid(grid, (0, 0), (4, 0))
    assert path is not None
    assert all(not grid.is_water(x, y) for x, y in path)


def test_astar_for_grid_avoids_forest():
    grid = Grid()
    for x in (1, 2, 3, 4):
        grid.add_entity(Forest(x, 0))

    path = astar_for_grid(grid, (0, 0), (5, 0))
    assert path is not None
    assert all(not grid.is_forest(x, y) for x, y in path)


def test_astar_for_grid_helicopter_flies_over_hazards_and_ground_vehicles():
    grid = Grid()
    grid.add_entity(Wall(1, 0))
    grid.add_fire(2, 0)
    grid.add_entity(Water(3, 0))
    helicopter = Helicopter((0, 170, 100), 0, 0)
    grid.add_entity(helicopter)

    path = astar_for_grid(grid, (0, 0), (4, 0), vehicle=helicopter)
    assert path == [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0)]

    # The helicopter should still follow the same path over a ground vehicle.
    grid.add_entity(Movable((0, 0, 255), 2, 0))
    path = astar_for_grid(grid, (0, 0), (4, 0), vehicle=helicopter)
    assert path == [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0)]


def test_astar_for_grid_helicopter_avoids_other_helicopters():
    grid = Grid()
    helicopter = Helicopter((0, 170, 100), 0, 0)
    other_helicopter = Helicopter((0, 200, 100), 2, 0)

    grid.add_entity(helicopter)
    grid.add_entity(other_helicopter)

    path = astar_for_grid(grid, (0, 0), (4, 0), vehicle=helicopter)

    assert path is not None
    assert (2, 0) not in path
