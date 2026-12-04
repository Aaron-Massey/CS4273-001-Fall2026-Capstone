from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from .config import GRID_HEIGHT, GRID_WIDTH
from .entities import FIRE_DAMAGE_MULTIPLIER
from .metrics import cell_movement_cost
from .vehicle_profiles import get_vehicle_penalty_profile

if TYPE_CHECKING:
    from .entities import Movable
    from .grid import Grid
    from .metrics import EntityMetrics

Point = tuple[int, int]


def _astar_search(
    width: int,
    height: int,
    start: Point,
    goal: Point,
    step_cost_fn: Callable[[Point], float],
) -> list[Point] | None:
    def in_bounds(cell: Point) -> bool:
        return 0 <= cell[0] < width and 0 <= cell[1] < height

    if not (in_bounds(start) and in_bounds(goal)):
        return None
    if start == goal:
        return [start]
    if math.isinf(step_cost_fn(goal)):
        return None

    def manhattan_distance(cell: Point, target: Point) -> float:
        # Manhattan distance stays admissible as long as every step cost is >= 1.0.
        return float(abs(cell[0] - target[0]) + abs(cell[1] - target[1]))

    frontier: list[tuple[float, float, Point]] = [
        (manhattan_distance(start, goal), 0.0, start)
    ]
    came_from: dict[Point, Point] = {}
    cost_so_far: dict[Point, float] = {start: 0.0}
    visited: set[Point] = set()

    while frontier:
        _, current_cost, current = heapq.heappop(frontier)
        if current in visited:
            continue
        if current == goal:
            path = [current]
            while current in came_from:
                current = came_from[current]
                path.append(current)
            path.reverse()
            return path

        visited.add(current)
        x, y = current
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = (x + dx, y + dy)
            if not in_bounds(neighbor) or neighbor in visited:
                continue

            step_cost = step_cost_fn(neighbor)
            if math.isinf(step_cost):
                continue

            next_cost = current_cost + step_cost
            if next_cost < cost_so_far.get(neighbor, float("inf")):
                came_from[neighbor] = current
                cost_so_far[neighbor] = next_cost
                priority = next_cost + manhattan_distance(neighbor, goal)
                heapq.heappush(frontier, (priority, next_cost, neighbor))

    return None


def astar(
    grid: Sequence[Sequence[int]],
    start: Point,
    goal: Point,
) -> list[Point] | None:
    """Return the shortest 4-directional path from start to goal, or None."""
    if not grid or not grid[0]:
        return None

    height = len(grid)
    width = len(grid[0])
    if not (0 <= start[0] < width and 0 <= start[1] < height):
        return None
    if grid[start[1]][start[0]] != 0:
        return None

    def cell_cost(cell: Point) -> float:
        return 1.0 if grid[cell[1]][cell[0]] == 0 else float("inf")

    return _astar_search(width, height, start, goal, cell_cost)


def astar_for_grid(
    grid: Grid,
    start: Point,
    goal: Point,
    vehicle: Movable | str | None = None,
    allow_fire: bool = False,
) -> list[Point] | None:
    """Return the lowest-cost path on a simulation Grid for a given vehicle."""
    profile = get_vehicle_penalty_profile(vehicle)
    fire_cost = (
        100.0 if allow_fire and math.isinf(profile.fire_cost) else profile.fire_cost
    )

    def cell_cost(cell: Point) -> float:
        x, y = cell
        if profile.ignore_blocking:
            occupant = grid.entities.get(cell)
            if getattr(occupant, "entity_type", None) in ("movable", "helicopter"):
                return float("inf")
        elif grid.is_blocked(x, y):
            return float("inf")

        if grid.is_fire(x, y) and math.isinf(fire_cost):
            return float("inf")

        cost = 1.0
        if grid.is_water(x, y):
            cost = max(cost, profile.water_cost)
        elif grid.is_forest(x, y):
            cost = max(cost, profile.forest_cost)

        if profile.fire_proximity_cost > 0 and grid.is_adjacent_to_fire(x, y):
            cost += profile.fire_proximity_cost

        if grid.is_fire(x, y) and fire_cost > 1.0:
            cost += fire_cost - 1.0

        return cost

    return _astar_search(GRID_WIDTH, GRID_HEIGHT, start, goal, cell_cost)


def path_fuel_cost(
    grid: Grid,
    path: Sequence[Point],
    metrics: EntityMetrics,
) -> float:
    """Return total fuel required to traverse path[1:] on grid."""
    return sum(
        cell_movement_cost(metrics, grid.get_terrain_modifier(x, y))
        for x, y in path[1:]
    )


def has_enough_fuel_for_path(
    grid: Grid,
    path: Sequence[Point],
    vehicle: Movable,
) -> bool:
    """Return True if vehicle has enough fuel to complete path."""
    metrics = getattr(vehicle, "metrics", None)
    if metrics is None:
        return True
    return metrics.fuel >= path_fuel_cost(grid, path, metrics)


def path_fire_damage(
    grid: Grid,
    path: Sequence[Point],
    vehicle: Movable,
) -> float:
    """Estimate cumulative fire and adjacent-fire damage along path[1:]."""
    if getattr(vehicle, "entity_type", None) == "helicopter":
        return 0.0

    exposure_ticks = getattr(vehicle, "exposure_ticks", 0)
    total_damage = 0.0
    for x, y in path[1:]:
        if grid.is_fire(x, y):
            exposure_ticks += 1
            multiplier = min(1 + 0.25 * (exposure_ticks - 1), 2.0)
            total_damage += 10 * FIRE_DAMAGE_MULTIPLIER * multiplier
        elif grid.is_adjacent_to_fire(x, y):
            exposure_ticks += 1
            multiplier = min(1 + 0.25 * (exposure_ticks - 1), 2.0)
            total_damage += 3 * FIRE_DAMAGE_MULTIPLIER * multiplier
        else:
            exposure_ticks = 0
    return total_damage


def has_enough_health_for_path(
    grid: Grid,
    path: Sequence[Point],
    vehicle: Movable,
) -> bool:
    """Return True if fire damage along path does not deplete vehicle health."""
    health = getattr(vehicle, "health", None)
    if health is None:
        return True
    return path_fire_damage(grid, path, vehicle) < health
