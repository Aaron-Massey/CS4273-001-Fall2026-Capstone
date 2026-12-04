"""
Samples a 2D fractal noise field over the grid using perlin-numpy.
Cells whose noise value falls above a threshold become walls;
everything else is open. A flood-fill check guarantees connectivity
between each entity spawn and the objective. If disconnected, a
minimal path is carved to restore it.

Link: https://github.com/pvigier/perlin-numpy
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from perlin_numpy import generate_fractal_noise_2d

from .astar import (
    astar_for_grid,
    has_enough_fuel_for_path,
    has_enough_health_for_path,
)
from .config import GRID_HEIGHT, GRID_WIDTH
from .dev_mode import dev_inspect, dev_log
from .entities import Wall

if TYPE_CHECKING:
    from .entities import Movable
    from .grid import Grid

MapValidator = Callable[["Grid", Sequence["Movable"]], bool]

# Base resolution — lower = larger blobs, higher = finer detail.
NOISE_RES = (4, 4)

# Layers of detail — more octaves create rougher, more natural edges.
OCTAVES = 3

# Amplitude falloff per octave, controlling how strongly each layer affects the result.
PERSISTENCE = 0.5

# Noise above this threshold becomes a wall; lower threshold means more obstacles.
WALL_THRESHOLD = 0.1


# Parameters:
# open_set - set of non-wall cells
# start - starting coordinate of an entity
#
# Returns:
# The set of every cell reachable from the start
def _flood_fill(open_set, start):
    """Return all cells in open_set reachable from start."""
    if start not in open_set:
        return set()

    visited = set()
    stack = [start]

    while stack:
        cell = stack.pop()
        if cell in visited or cell not in open_set:
            continue
        visited.add(cell)
        x, y = cell
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            stack.append((x + dx, y + dy))

    return visited


# Parameters:
# walls - set of wall coordinates to modify
# zone - a Zone object whose area should be cleared
#
# Returns:
# Nothing — modifies walls in place
def _carve_zone(walls, zone):
    """Ensure every cell inside a zone is open."""
    for zx, zy in zone.all_cells():
        walls.discard((zx, zy))


# Parameters:
# start_zone - the spawn zone to keep clear
# dest_zone - the objective zone to keep clear
# entity_positions - list of (x, y) spawn coordinates
#
# Returns:
# A set of wall coordinates, or None if any entity is cut off from the objective
def _generate_noise_walls(start_zone, dest_zone, entity_positions):
    # Scale the generated noise field so it can cover the full grid while preserving
    # the pattern size defined by NOISE_RES and OCTAVES.
    factor = NOISE_RES[0] * (2 ** (OCTAVES - 1))
    gen_h = ((GRID_HEIGHT + factor - 1) // factor) * factor
    gen_w = ((GRID_WIDTH + factor - 1) // factor) * factor

    # generate_fractal_noise_2d() creates a 2D array of floats in the range [-1, 1].
    # This acts like a procedural terrain mask for where walls should appear.
    noise = generate_fractal_noise_2d(
        shape=(gen_h, gen_w),
        res=NOISE_RES,
        octaves=OCTAVES,
        persistence=PERSISTENCE,
    )
    # Note: Two or more arrays/patterns can be layered over each other, if desired.

    # Crop the generated noise map to the actual grid size to match the simulation field.
    noise = noise[:GRID_HEIGHT, :GRID_WIDTH]

    # Convert the noise field into wall cells. Values above the cutoff become barriers.
    walls = set()
    for y in range(GRID_HEIGHT):
        for x in range(GRID_WIDTH):
            if noise[y, x] > WALL_THRESHOLD:
                walls.add((x, y))

            # Additional terrain rules could be added here later for different tile types.

    # Keep spawn and objective areas open so entities can always start and finish there.
    _carve_zone(walls, start_zone)
    _carve_zone(walls, dest_zone)
    for ex, ey in entity_positions:
        walls.discard((ex, ey))

    # Build the set of traversable cells for connectivity validation.
    open_cells = set()
    for x in range(GRID_WIDTH):
        for y in range(GRID_HEIGHT):
            if (x, y) not in walls:
                open_cells.add((x, y))

    # The objective is evaluated from the center tile of the destination zone.
    dest_cx = dest_zone.x + dest_zone.width // 2
    dest_cy = dest_zone.y + dest_zone.height // 2

    # Every entity must be able to reach the objective through open cells.
    # If not, the generated wall set is rejected and regenerated.
    for ex, ey in entity_positions:
        reachable = _flood_fill(open_cells, (ex, ey))
        if (dest_cx, dest_cy) not in reachable:
            dev_log(
                "Rejected noise walls: (%d, %d) cannot reach (%d, %d)",
                ex,
                ey,
                dest_cx,
                dest_cy,
                tag="MAPGEN",
            )
            return None

    return walls


# Parameters:
# grid - the simulation grid to populate with Wall entities
# start_zone - the spawn zone to keep clear
# dest_zone - the objective zone to keep clear
# entity_positions - list of (x, y) spawn coordinates
#
# Returns:
# Nothing — places Wall entities directly on the grid
def generate_walls(grid, start_zone, dest_zone, entity_positions):
    # Retry until the wall pattern leaves every entity connected to the objective.
    walls = None
    while walls is None:
        walls = _generate_noise_walls(start_zone, dest_zone, entity_positions)

    for wx, wy in walls:
        if (wx, wy) not in grid.entities:
            grid.add_entity(Wall(wx, wy))


def has_valid_paths_for_vehicles(grid, movables, fallback_goal=None) -> bool:
    """Return True if every vehicle requiring a destination has a reachable, fuel-feasible A* path."""
    for movable in movables:
        if not getattr(movable, "requires_destination", True):
            continue
        metrics = getattr(movable, "metrics", None)
        goal = getattr(metrics, "objective_cell", None) or fallback_goal
        if goal is None:
            dev_log("Rejected map: vehicle has no destination", tag="MAPGEN")
            dev_inspect("vehicle", movable, tag="MAPGEN")
            return False
        start = (movable.x_pos, movable.y_pos)
        path = astar_for_grid(grid, start, goal, vehicle=movable)
        if path is None:
            path = astar_for_grid(grid, start, goal, vehicle=movable, allow_fire=True)
        if path is None:
            dev_log("Rejected map: no A* path from %s to %s", start, goal, tag="MAPGEN")
            dev_inspect("vehicle", movable, tag="MAPGEN")
            return False
        if not has_enough_fuel_for_path(grid, path, movable):
            dev_log("Rejected map: fuel required exceeds vehicle fuel", tag="MAPGEN")
            dev_inspect("vehicle", movable, tag="MAPGEN")
            return False
        if not has_enough_health_for_path(grid, path, movable):
            dev_log("Rejected map: fire damage exceeds vehicle health", tag="MAPGEN")
            dev_inspect("vehicle", movable, tag="MAPGEN")
            return False
    return True


DEFAULT_MAP_VALIDATORS: tuple[MapValidator, ...] = (has_valid_paths_for_vehicles,)


def validate_map(
    grid: Grid,
    movables: Sequence[Movable],
    validators: Sequence[MapValidator] = DEFAULT_MAP_VALIDATORS,
) -> bool:
    """Run all configured map validator strategies against the generated world."""
    return all(validator(grid, movables) for validator in validators)
