import random

import pygame
from .config import CELL_SIZE, GRID_WIDTH, GRID_HEIGHT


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

    def __init__(self, color, x_pos, y_pos):
        super().__init__(color, x_pos, y_pos, blocking=True)
        self.vehicle_type = random.choice(RESCUE_VEHICLE_TYPES)
        self.selected = False

        # Save the entity's original starting position for simulation resets.
        self.start_x = x_pos
        self.start_y = y_pos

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

    def reset_to_start(self, grid):
        # Move the entity back to its original cell and clear all UI/planning state.
        grid.move_entity(self, self.start_x, self.start_y, ignore_blocking=True)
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
    def plan_step(self, dx, dy, grid):
        # Attempt to extend the planned route by one grid cell.
        new_x = self.plan_cursor_x + dx
        new_y = self.plan_cursor_y + dy

        if not (0 <= new_x < GRID_WIDTH and 0 <= new_y < GRID_HEIGHT):
            return False
        if grid.is_blocked(new_x, new_y):
            return False

        self.plan_cursor_x = new_x
        self.plan_cursor_y = new_y
        self.planned_cells.append((new_x, new_y))
        return True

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

    def is_done(self):
        # Entity is considered finished if it completed the route or was eliminated by fire.
        return self.destroyed or self._next_step_idx >= len(self.planned_cells)

    def advance_one_step(self, grid):
        # Move the entity one cell along the planned path if possible.
        if self.destroyed:
            return False
        if self.is_done():
            return False

        target_x, target_y = self.planned_cells[self._next_step_idx]

        # Safety check in case the plan was invalidated between planning and execution.
        if grid.is_blocked(target_x, target_y):
            return False

        grid.move_entity(self, target_x, target_y)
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

    # Movement was originally done manually this way through WASD.
    # Keeping this here in case we ever need something like it in the future.
    # def move(self, dx, dy, grid):
    #     new_x = self.x_pos + dx
    #     new_y = self.y_pos + dy
    #
    #     if 0 <= new_x < GRID_WIDTH and 0 <= new_y < GRID_HEIGHT:
    #         if not grid.is_blocked(new_x, new_y):
    #             del grid.entities[(self.x_pos, self.y_pos)]
    #             self.x_pos = new_x
    #             self.y_pos = new_y
    #             grid.entities[(self.x_pos, self.y_pos)] = self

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
