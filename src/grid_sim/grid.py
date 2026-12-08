import random

import pygame

from .config import *
from .entities import Wall
from .terrain import Barrier, Forest, Water


class Grid:
    """Represents the world map and the fire/terrain state for the simulation."""

    FIRE_SPREAD_CHANCE = 0.35
    FOREST_IGNITION_CHANCE = 0.8

    def __init__(self):
        # Maps grid coordinate tuples to entities occupying that tile.
        self.entities = {}  # {(x, y): entity}
        self._overlaid_entities = {}

        # Fire is tracked separately from entities because many cells can be on fire
        # without being an actual entity object in the map.
        self.fire_tiles = set()
        self.fireproof_tiles = set()

        # Objective cells are tiles reserved for mission goals and should not be burned.
        self.objective_cells = set()

    def add_entity(self, entity):
        # Store an entity at its grid position so collision checks are fast.
        self.entities[(entity.x_pos, entity.y_pos)] = entity

    def get_ground_entity(self, x, y):
        # Return the entity beneath a helicopter, if present.
        cell = (x, y)
        entity = self.entities.get(cell)

        if getattr(entity, "can_pass_through_obstacles", False):
            return self._overlaid_entities.get(cell)

        return entity

    def is_blocked(self, x, y):
        # A tile is blocked if an entity on it has blocking enabled.
        entity = self.get_ground_entity(x, y)
        return entity is not None and entity.blocking

    def get_terrain_modifier(self, x, y):
        """
        Returns the movement cost modifier for a cell.
        Forest = 2.0, everything else = 1.0.

        Hook this into metrics.cell_movement_cost for fuel-aware pathing.
        """
        entity = self._overlaid_entities.get((x, y), self.entities.get((x, y)))
        if isinstance(entity, Forest):
            return Forest.COST_MULTIPLIER
        return 1.0

    def is_forest(self, x, y):
        """Check if a cell contains a forest tile."""
        entity = self._overlaid_entities.get((x, y), self.entities.get((x, y)))
        return isinstance(entity, Forest)

    def is_water(self, x, y):
        """Check if a cell contains a water tile."""
        entity = self._overlaid_entities.get((x, y), self.entities.get((x, y)))
        return isinstance(entity, Water)

    def add_fire(self, x, y):
        # Fire is stored separately from entities so it behaves like a hazard layer.
        if (
            0 <= x < GRID_WIDTH
            and 0 <= y < GRID_HEIGHT
            and (x, y) not in self.fireproof_tiles
        ):
            self.fire_tiles.add((x, y))

    def is_fire(self, x, y):
        # Returns True if this grid cell currently contains fire.
        return (x, y) in self.fire_tiles

    def extinguish_fire(self, x, y):
        """Remove fire from a cell, returning whether any fire was extinguished."""
        if (x, y) not in self.fire_tiles:
            return False
        self.fire_tiles.remove((x, y))
        return True

    def extinguish_fire_area(self, center_x, center_y, radius=1):
        """Extinguish and protect a square area centered on a cell."""
        extinguished = 0
        for x in range(center_x - radius, center_x + radius + 1):
            for y in range(center_y - radius, center_y + radius + 1):
                if 0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT:
                    self.fireproof_tiles.add((x, y))
                extinguished += self.extinguish_fire(x, y)
        return extinguished

    def is_adjacent_to_fire(self, x, y):
        # Check the four neighboring cells to see if the entity is near flames.
        directions = [(1, 0), (-1, 0), (0, 1), (0, -1)]

        for dx, dy in directions:
            nx = x + dx
            ny = y + dy

            if 0 <= nx < GRID_WIDTH and 0 <= ny < GRID_HEIGHT and self.is_fire(nx, ny):
                return True

        return False

    def remove_entity(self, entity):
        # Remove an entity while preserving any underlying object
        key = (entity.x_pos, entity.y_pos)
        # Check if the entity is the initial occupant
        if self.entities.get(key) is entity:
            del self.entities[key]
            # Is there an object underneath, if so restore it
            underlying = self._overlaid_entities.pop(key, None)
            if underlying is not None:
                self.entities[key] = underlying
        # If the entity is underneath another entity, delete it
        elif self._overlaid_entities.get(key) is entity:
            del self._overlaid_entities[key]

    def move_entity(
        self,
        entity,
        new_x,
        new_y,
        ignore_blocking=False,
        preserve_occupied=False,
    ):
        # Prevent movement outside the grid bounds.
        if not (0 <= new_x < GRID_WIDTH and 0 <= new_y < GRID_HEIGHT):
            return False

        # Allow moving into your current cell, but otherwise block when a destination is occupied.
        if (
            not ignore_blocking
            and self.is_blocked(new_x, new_y)
            and (new_x, new_y) != (entity.x_pos, entity.y_pos)
        ):
            return False
        # Prevents two helicopters from overwriting each other
        occupant = self.entities.get((new_x, new_y))
        if (
            getattr(entity, "can_pass_through_obstacles", False)
            and getattr(occupant, "can_pass_through_obstacles", False)
            and occupant is not entity
        ):
            return False

        old_key = (entity.x_pos, entity.y_pos)
        new_key = (new_x, new_y)
        # Handle movement into the same cell
        if old_key == new_key:
            return True

        self.remove_entity(entity)

        if preserve_occupied and new_key in self.entities:
            self._overlaid_entities[new_key] = self.entities[new_key]
            self.entities[new_key] = entity
        # Preserve the helicopter when a ground vehicle moves underneath it
        elif getattr(self.entities.get(new_key), "can_pass_through_obstacles", False):
            self._overlaid_entities[new_key] = entity
        else:
            self.entities[new_key] = entity
        entity.x_pos = new_x
        entity.y_pos = new_y
        return True

    def rand_gen_walls(self, count):
        # Randomly place wall obstacles across the map without overlapping other objects.
        placed = 0

        while placed < count:
            x = random.randint(0, GRID_WIDTH - 1)
            y = random.randint(0, GRID_HEIGHT - 1)

            if (x, y) not in self.entities:
                self.add_entity(Wall(x, y))
                placed += 1

    def rand_gen_water(self, body_count=None, min_body_size=4, max_body_size=40):
        """
        Generate natural-looking water bodies using a flood-fill approach.
        Each body starts at a random seed and grows outward, producing
        organic pond/river shapes rather than uniform rectangles.

        Args:
            body_count: number of distinct water bodies to generate (3-7 by default)
            min_body_size: minimum tiles per body
            max_body_size: maximum tiles per body
        """
        if body_count is None:
            body_count = random.randint(3, 7)

        for _ in range(body_count):
            # Pick a seed cell that is not already occupied.
            attempts = 0
            while attempts < 100:
                sx = random.randint(2, GRID_WIDTH - 3)
                sy = random.randint(2, GRID_HEIGHT - 3)
                if (sx, sy) not in self.entities and (
                    sx,
                    sy,
                ) not in self.objective_cells:
                    break
                attempts += 1
            else:
                continue

            size = random.randint(min_body_size, max_body_size)
            frontier = [(sx, sy)]
            placed = set()

            while frontier and len(placed) < size:
                random.shuffle(frontier)
                cx, cy = frontier.pop()

                if (
                    (cx, cy) in placed
                    or (cx, cy) in self.entities
                    or (cx, cy) in self.objective_cells
                ):
                    continue
                if not (0 <= cx < GRID_WIDTH and 0 <= cy < GRID_HEIGHT):
                    continue

                self.add_entity(Water(cx, cy))
                placed.add((cx, cy))

                # Expand to nearby cells with some randomness to create organic shapes.
                for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                    nx, ny = cx + dx, cy + dy
                    if (nx, ny) not in placed and random.random() < 0.7:
                        frontier.append((nx, ny))

    def rand_gen_barriers(self, count=None):
        """
        Generate 5-10 barrier clusters by default (rubble, collapsed structures).
        Barriers form small tight groups of 2-4 tiles. Explicit counts retain
        their previous scaling behavior.
        """
        clusters = random.randint(5, 10) if count is None else max(1, count // 3)

        for _ in range(clusters):
            attempts = 0
            while attempts < 100:
                cx = random.randint(1, GRID_WIDTH - 2)
                cy = random.randint(1, GRID_HEIGHT - 2)
                if (cx, cy) not in self.entities and (
                    cx,
                    cy,
                ) not in self.objective_cells:
                    break
                attempts += 1
            else:
                continue

            cluster_size = random.randint(2, 4)
            self.add_entity(Barrier(cx, cy))

            for _ in range(cluster_size - 1):
                dx = random.randint(-1, 1)
                dy = random.randint(-1, 1)
                bx, by = cx + dx, cy + dy
                if (
                    0 <= bx < GRID_WIDTH
                    and 0 <= by < GRID_HEIGHT
                    and (bx, by) not in self.entities
                    and (bx, by) not in self.objective_cells
                ):
                    self.add_entity(Barrier(bx, by))

    def rand_gen_forest(self, patch_count=None, min_patch_size=6, max_patch_size=50):
        """
        Generate forest patches using organic growth similar to water bodies.
        Forest is passable but costs extra fuel, so patches should be large
        enough that routing through vs around is a meaningful decision.
        """
        if patch_count is None:
            patch_count = random.randint(4, 8)

        for _ in range(patch_count):
            attempts = 0
            while attempts < 100:
                sx = random.randint(2, GRID_WIDTH - 3)
                sy = random.randint(2, GRID_HEIGHT - 3)
                if (sx, sy) not in self.entities and (
                    sx,
                    sy,
                ) not in self.objective_cells:
                    break
                attempts += 1
            else:
                continue

            size = random.randint(min_patch_size, max_patch_size)
            frontier = [(sx, sy)]
            placed = set()

            while frontier and len(placed) < size:
                random.shuffle(frontier)
                cx, cy = frontier.pop()

                if (
                    (cx, cy) in placed
                    or (cx, cy) in self.entities
                    or (cx, cy) in self.objective_cells
                ):
                    continue
                if not (0 <= cx < GRID_WIDTH and 0 <= cy < GRID_HEIGHT):
                    continue

                self.add_entity(Forest(cx, cy))
                placed.add((cx, cy))

                for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                    nx, ny = cx + dx, cy + dy
                    if (nx, ny) not in placed and random.random() < 0.65:
                        frontier.append((nx, ny))

    def rand_gen_fire(
        self,
        movables,
        cluster_count=None,
        min_cluster_distance=6,
        min_entity_distance=6,
    ):
        # Create clustered fire hazards away from starting entity positions.
        if cluster_count is None:
            cluster_count = random.randint(2, 7)

        centers = []

        for _ in range(cluster_count):
            while True:
                cx = random.randint(0, GRID_WIDTH - 1)
                cy = random.randint(0, GRID_HEIGHT - 1)
                valid = True

                # Keep clusters separated from one another.
                for ox, oy in centers:
                    dist = abs(cx - ox) + abs(cy - oy)
                    if dist < min_cluster_distance:
                        valid = False
                        break
                if not valid:
                    continue

                # Keep flames away from the starting positions of movable units.
                for m in movables:
                    dist = abs(cx - m.x_pos) + abs(cy - m.y_pos)
                    if dist < min_entity_distance:
                        valid = False
                        break
                if valid:
                    centers.append((cx, cy))
                    break

            # Generate a small cluster around the selected center.
            cluster_size = random.randint(2, 4)
            for _ in range(cluster_size):
                dx = random.randint(-1, 1)
                dy = random.randint(-1, 1)

                x = cx + dx
                y = cy + dy

                if not (0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT):
                    continue
                if (x, y) not in self.entities and (x, y) not in self.objective_cells:
                    self.add_fire(x, y)

    def spread_fire(self):
        """
        Fire spreads from existing fire tiles into neighboring cells.
        Forest tiles increase spread chance (fire catches on trees).
        Water and barrier tiles block fire spread.
        """
        new_fire_tiles = set(self.fire_tiles)
        directions = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        for fx, fy in list(self.fire_tiles):
            if random.random() > self.FIRE_SPREAD_CHANCE:
                continue

            dx, dy = random.choice(directions)
            nx, ny = fx + dx, fy + dy

            # Prevent fire from spreading outside the map.
            if not (0 <= nx < GRID_WIDTH and 0 <= ny < GRID_HEIGHT):
                continue

            # Fire should not spread into blocked terrain or objective cells.
            if (
                self.is_blocked(nx, ny)
                or (nx, ny) in self.objective_cells
                or (nx, ny) in self.fireproof_tiles
            ):
                continue

            # Forest catches fire more easily than open ground.
            if self.is_forest(nx, ny):
                if random.random() < self.FOREST_IGNITION_CHANCE:
                    new_fire_tiles.add((nx, ny))
            else:
                new_fire_tiles.add((nx, ny))

        self.fire_tiles = new_fire_tiles

    def draw(self, window):
        # Draw the grid lines for each row and column.
        for x in range(0, MAP_WIDTH, CELL_SIZE):
            pygame.draw.line(window, GRID_COLOR, (x, 0), (x, MAP_HEIGHT))
        for y in range(0, MAP_HEIGHT, CELL_SIZE):
            pygame.draw.line(window, GRID_COLOR, (0, y), (MAP_WIDTH, y))

        render_queue = [
            (
                RENDER_Z_LEVELS.get(type(entity).__name__, 0),
                entity.y_pos,
                entity.x_pos,
                entity.draw,
            )
            for entity in (*self._overlaid_entities.values(), *self.entities.values())
        ]
        fire_z = RENDER_Z_LEVELS.get("fire_tile", 0)
        for fx, fy in self.fire_tiles:
            render_queue.append(
                (
                    fire_z,
                    fy,
                    fx,
                    lambda win, x=fx, y=fy: pygame.draw.rect(
                        win,
                        (255, 100, 0),
                        pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE),
                    ),
                )
            )

        # Draw in deterministic (z_index, y, x) order so overlapping tiles never flash.
        render_queue.sort(key=lambda item: (item[0], item[1], item[2]))
        for _, _, _, draw_fn in render_queue:
            draw_fn(window)
