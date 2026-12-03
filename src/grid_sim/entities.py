import random

import pygame

from .config import CELL_SIZE, GRID_HEIGHT, GRID_WIDTH
from .metrics import EntityMetrics

RESCUE_VEHICLE_TYPES = (
    "Ambulance",
    "Fire Engine",
    "Brush Truck",
    "Tanker",
    "Search and Rescue Truck",
)


class Entity:
    """Base class for any object placed on the simulation grid."""

    def __init__(self, color, x_pos, y_pos, blocking=False):
        # Position is stored in grid coordinates, not pixel coordinates.
        self.x_pos = x_pos
        self.y_pos = y_pos

        # Color used when rendering the entity on screen.
        self.color = color

        # blocking=True means another entity cannot occupy the same tile.
        self.blocking = blocking

    def draw(self, window):
        # Convert grid cell coordinates into a pixel rectangle for Pygame.
        rect = pygame.Rect(
            self.x_pos * CELL_SIZE, self.y_pos * CELL_SIZE, CELL_SIZE, CELL_SIZE
        )

        pygame.draw.rect(window, self.color, rect)


# Walls inhibit movement by blocking access to the tile they occupy.
class Wall(Entity):
    def __init__(self, x_pos, y_pos):
        wall_color = (128, 128, 128)  # gray
        super().__init__(wall_color, x_pos, y_pos, blocking=True)


class Fire(Entity):
    """A fire cell that can spread to neighboring empty tiles."""

    SPREAD_CHANCE = 0.35

    def __init__(self, x_pos, y_pos):
        # Each fire tile gets a slightly different orange/red color for visual variety.
        fire_color = (
            random.randint(220, 255),
            random.randint(80, 140),
            random.randint(0, 40),
        )
        super().__init__(fire_color, x_pos, y_pos, blocking=False)

    def spread(self, grid):
        # Fire expands randomly to one adjacent tile at a time.
        directions = [(1, 0), (-1, 0), (0, 1), (0, -1)]

        dx, dy = random.choice(directions)

        # Not every tick creates a new fire cell; this gives a controlled spread rate.
        if random.random() > self.SPREAD_CHANCE:
            return

        x = self.x_pos + dx
        y = self.y_pos + dy

        # Prevent spreading outside the grid bounds.
        if not (0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT):
            return

        # Only spread into an empty tile; walls and other fire cells are not replaced.
        if (x, y) not in grid.entities:
            grid.add_entity(Fire(x, y))


# Movable entities represent agents that can be planned and moved around the grid.
class Movable(Entity):
    # PATH_DOT_COLOR = (255, 255, 0)  # yellow
    PATH_DOT_INSET = 6  # pixels inset for the dot inside each cell
    entity_type = "movable"
    can_pass_through_obstacles = False
    requires_destination = True

    def __init__(self, color, x_pos, y_pos):
        super().__init__(color, x_pos, y_pos, blocking=True)
        self.vehicle_type = random.choice(RESCUE_VEHICLE_TYPES)
        self.selected = False

        # Save the entity's original starting position for simulation resets.
        self.start_x = x_pos
        self.start_y = y_pos

        # Metrics are populated by the SimulationManager
        self.metrics: EntityMetrics | None = None

        # Planning and movement state are initialized together.
        self._reset_planning_state()

        # Thermal damage / metrics used by the fire simulation.
        self.max_health = 100
        self.health = 100
        self.fire_damage_taken = 0
        self.time_in_fire = 0
        self.time_near_fire = 0
        self.exposure_ticks = 0
        self.destroyed = False

    def _reset_planning_state(self):
        # The plan cursor marks the current end of the drafted path before execution.
        self.plan_cursor_x = self.x_pos
        self.plan_cursor_y = self.y_pos

        # List of grid cells to traverse in order during movement execution.
        self.planned_cells = []

        # Playback pointer for the movement phase.
        self._next_step_idx = 0

        self.collided = False

    def reset_to_start(self, grid):
        # Move the entity back to its original cell and clear all UI/planning state.
        grid.move_entity(
            self,
            self.start_x,
            self.start_y,
            ignore_blocking=self.can_pass_through_obstacles,
            preserve_occupied=self.can_pass_through_obstacles,
        )
        self.selected = False
        self._reset_planning_state()

        # Reset fire/health metrics when restarting the simulation.
        self.health = self.max_health
        self.fire_damage_taken = 0
        self.time_in_fire = 0
        self.time_near_fire = 0
        self.exposure_ticks = 0
        self.destroyed = False

    def handle_click(self, mouse_pos):
        # Convert pixel space into grid cell coordinates and mark the entity selected.
        grid_x = mouse_pos[0] // CELL_SIZE
        grid_y = mouse_pos[1] // CELL_SIZE
        self.selected = grid_x == self.x_pos and grid_y == self.y_pos

    # -------- Planning --------
    def is_plan_complete(self):
        # Only check completion for vehicles that require a destination
        if not self.requires_destination:
            return False
        metrics = getattr(self, "metrics", None)
        if metrics is None or metrics.objective_cell is None:
            return False
        # Check whether the planned route ends at the assigned objective
        return (
            self.plan_cursor_x,
            self.plan_cursor_y,
        ) == metrics.objective_cell

    def plan_step(self, dx, dy, grid):
        # Prevent additional steps once the planned route reaches its objective
        if self.is_plan_complete():
            return False
        # Attempt to extend the planned route by one grid cell.
        new_x = self.plan_cursor_x + dx
        new_y = self.plan_cursor_y + dy

        if not self._can_enter_cell(new_x, new_y, grid):
            return False

        self.plan_cursor_x = new_x
        self.plan_cursor_y = new_y
        self.planned_cells.append((new_x, new_y))
        return True

    def _can_enter_cell(self, x, y, grid):
        if not (0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT):
            return False
        return not grid.is_blocked(x, y)

    def undo_last_step(self):
        # Remove the most recent planned move and update the cursor to the previous cell.
        if not self.planned_cells:
            return False

        self.planned_cells.pop()
        if self.planned_cells:
            self.plan_cursor_x, self.plan_cursor_y = self.planned_cells[-1]
        else:
            self.plan_cursor_x, self.plan_cursor_y = self.x_pos, self.y_pos
        return True

    def clear_plan(self):
        # Reset the route to empty before creating a new plan.
        self._reset_planning_state()

    # -------- Movement --------
    def start_movement(self):
        # Begin executing the planned route from the first step.
        self._next_step_idx = 0
        self.collided = False

    def is_done(self):
        # Entity is considered finished if it completed the route or was eliminated by fire.
        return self.destroyed or self._next_step_idx >= len(self.planned_cells)

    def get_next_cell(self):
        # Return the next planned cell if the entity still has steps remaining
        if self.destroyed or self._next_step_idx >= len(self.planned_cells):
            return None
        return self.planned_cells[self._next_step_idx]

    def advance_one_step(self, grid):
        # Move the entity one cell along the planned path if possible.
        if self.destroyed:
            return False
        if self.is_done():
            return False

        target_x, target_y = self.planned_cells[self._next_step_idx]

        # Safety check in case the plan was invalidated between planning and execution.
        if not self._can_enter_cell(target_x, target_y, grid):
            return False

        grid.move_entity(
            self,
            target_x,
            target_y,
            ignore_blocking=self.can_pass_through_obstacles,
            preserve_occupied=self.can_pass_through_obstacles,
        )
        self._next_step_idx += 1
        return True

    def apply_fire_damage(self, grid):
        # Apply thermal damage based on whether the entity is in fire or close to it.
        if self.destroyed:
            return

        on_fire = grid.is_fire(self.x_pos, self.y_pos)
        near_fire = grid.is_adjacent_to_fire(self.x_pos, self.y_pos)

        damage = 0

        if on_fire:
            # Direct contact causes the most severe damage and increases exposure over time.
            self.time_in_fire += 1
            self.exposure_ticks += 1
            multiplier = min(1 + 0.25 * (self.exposure_ticks - 1), 2.0)
            damage = 10 * multiplier

        elif near_fire:
            # Nearby flames still cause damage but less than direct contact.
            self.time_near_fire += 1
            self.exposure_ticks += 1
            multiplier = min(1 + 0.25 * (self.exposure_ticks - 1), 2.0)
            damage = 3 * multiplier

        else:
            # Once the entity reaches a safe tile, the fire exposure counter resets.
            self.exposure_ticks = 0

        if damage > 0:
            self.health -= damage
            self.fire_damage_taken += damage

        # Mark the entity as destroyed when health is depleted.
        if self.health <= 0:
            self.health = 0
            self.destroyed = True
            self.selected = False

    def draw(self, window):
        # Draw planned path dots first so the entity appears on top of them.
        for x, y in self.planned_cells:
            dot = pygame.Rect(
                x * CELL_SIZE + self.PATH_DOT_INSET,
                y * CELL_SIZE + self.PATH_DOT_INSET,
                CELL_SIZE - 2 * self.PATH_DOT_INSET,
                CELL_SIZE - 2 * self.PATH_DOT_INSET,
            )
            pygame.draw.rect(window, self.color, dot)

        super().draw(window)
        if self.selected:
            # Highlight the current tile when the entity is selected.
            rect = pygame.Rect(
                self.x_pos * CELL_SIZE, self.y_pos * CELL_SIZE, CELL_SIZE, CELL_SIZE
            )
            pygame.draw.rect(window, (255, 255, 255), rect, 3)


class Helicopter(Movable):
    """A manually planned movable that can fly over obstacles and fire."""

    entity_type = "helicopter"
    can_pass_through_obstacles = True
    requires_destination = False

    def __init__(self, color, x_pos, y_pos):
        self.drop_points = set()
        super().__init__(color, x_pos, y_pos)
        self.blocking = False
        self.has_water = False
        self._water_pickup_pending = False

    def _reset_planning_state(self):
        super()._reset_planning_state()
        self.drop_points.clear()

    @property
    def is_waiting_for_water(self):
        return self._water_pickup_pending

    def handle_path_click(self, mouse_pos):
        cell = (mouse_pos[0] // CELL_SIZE, mouse_pos[1] // CELL_SIZE)
        if cell not in self.planned_cells:
            return False

        if cell in self.drop_points:
            self.drop_points.remove(cell)
        else:
            self.drop_points.add(cell)
        return True

    def undo_last_step(self):
        if not self.planned_cells:
            return False

        removed_cell = self.planned_cells[-1]
        undone = super().undo_last_step()
        if undone and removed_cell not in self.planned_cells:
            self.drop_points.discard(removed_cell)
        return undone

    def start_movement(self):
        super().start_movement()
        self.has_water = False
        self._water_pickup_pending = False

    def reset_to_start(self, grid):
        super().reset_to_start(grid)
        self.has_water = False
        self._water_pickup_pending = False

    def is_done(self):
        return super().is_done() and not self._water_pickup_pending

    def advance_one_step(self, grid):
        if self._water_pickup_pending:
            self._water_pickup_pending = False
            self.has_water = True
            return False

        moved = super().advance_one_step(grid)
        if moved:
            self.drop_water(grid)
            if not self.has_water and grid.is_water(self.x_pos, self.y_pos):
                self._water_pickup_pending = True
        return moved

    def drop_water(self, grid):
        cell = (self.x_pos, self.y_pos)
        if not self.has_water or cell not in self.drop_points:
            return False

        grid.extinguish_fire_area(*cell)
        self.has_water = False
        return True

    def draw(self, window):
        super().draw(window)
        for x, y in self.drop_points:
            center = (
                x * CELL_SIZE + CELL_SIZE // 2,
                y * CELL_SIZE + CELL_SIZE // 2,
            )
            pygame.draw.circle(window, (255, 230, 70), center, CELL_SIZE // 3, 2)
            pygame.draw.circle(window, (255, 230, 70), center, 3)

        center_x = self.x_pos * CELL_SIZE + CELL_SIZE // 2
        top_y = self.y_pos * CELL_SIZE + max(2, CELL_SIZE // 5)
        bottom_y = self.y_pos * CELL_SIZE + CELL_SIZE - max(2, CELL_SIZE // 5)
        marker_color = (245, 245, 245)
        pygame.draw.line(
            window,
            marker_color,
            (self.x_pos * CELL_SIZE + 3, top_y),
            (self.x_pos * CELL_SIZE + CELL_SIZE - 3, top_y),
            2,
        )
        pygame.draw.line(
            window, marker_color, (center_x, top_y), (center_x, bottom_y), 2
        )
        pygame.draw.circle(window, marker_color, (center_x, top_y), 2)

    def _can_enter_cell(self, x, y, grid):
        if not (0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT):
            return False
        occupant = grid.entities.get((x,y))
        # Helicopters can fly over terrain and ground vehicles,
        # but cannot occupy the same cell as another helicopter.
        return (
            occupant is None
            or occupant is self
            or not isinstance(occupant, Helicopter)
        )

    def apply_fire_damage(self, grid):
        return
