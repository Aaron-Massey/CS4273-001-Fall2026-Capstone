# simulation.py
import random
from dataclasses import dataclass

import pygame

from .camera import Camera
from .config import BACK_BUTTON_RECT, GRID_HEIGHT, GRID_WIDTH
from .dev_mode import dev_inspect, dev_log
from .entities import Helicopter, Movable
from .generation import generate_walls, validate_map
from .grid import Grid
from .map_data import MapData, MovableSpawnData, ZoneData
from .map_runtime import build_runtime_world
from .metrics import Zone, random_entity_metrics
from .phases import PHASE_FINISHED, PHASE_MOVING, PHASE_PLANNING
from .sim_export import export_sim_setup
from .stats import SimStats

MAX_MAP_GEN_ATTEMPTS = 25


@dataclass(frozen=True)
class SimulationTiming:
    simulation_tick_fps: int = 7
    fire_tick_ms: int = 400

    @property
    def simulation_step_ms(self) -> float:
        # Convert the configured simulation rate from ticks per second to milliseconds per step.
        return 1000.0 / self.simulation_tick_fps


class SimulationManager:
    MIN_OBJECTIVE_DISTANCE_FROM_START = 15

    def __init__(self, map_data: MapData | None = None):
        # Initialize shared simulation state before loading either a random or custom world.
        self.grid = Grid()
        self.stats = SimStats()
        self.timing = SimulationTiming()
        self.camera = Camera()

        self.phase = PHASE_PLANNING
        self.paused = False
        self.running = True

        self.zones: list[Zone] = []
        self._objective_zones: dict[tuple[int, int], Zone] = {}

        self.movables: list[Movable] = []
        self.objective_cells: list[tuple[int, int]] = []
        self.initial_fire_positions: list[tuple[int, int]] = []
        self.source_map_data: MapData | None = None

        self._simulation_accumulator_ms = 0.0
        self._last_frame_time_ms = pygame.time.get_ticks()
        self._last_fire_spread_time_ms = 0

        self.requested_action: str | None = None
        self.back_target = "launcher"
        self.editor_map_data: MapData | None = None
        self._setup_export_error: str | None = None
        self.setup_exported = False
        self._last_setup_export_path: str | None = None

        # Custom maps are rebuilt from saved data; otherwise generate a new procedural world.
        if map_data is None:
            self._build_random_world()
        else:
            self.load_map(map_data)

    def export_initial_setup(self):
        # Require a successful setup snapshot before route planning or movement.
        try:
            self._last_setup_export_path = export_sim_setup(self)
            self.setup_exported = True
            self._setup_export_error = None
        except OSError as exc:
            self._last_setup_export_path = None
            self.setup_exported = False
            self._setup_export_error = f"Could not save initial setup: {exc}"

    def _build_random_world(self):
        # Generate terrain, entities, objectives, and initial fire for a new random mission.
        for attempt in range(1, MAX_MAP_GEN_ATTEMPTS + 1):
            self.movables = []
            self.grid = Grid()
            self._randomize_zones()

            self._spawn_movables()
            self.objective_cells = self._build_random_objective_cells()
            self._register_zones()
            self.grid.objective_cells = set(self.objective_cells)

            # Generate walls after destination zones exist so every objective area is protected.
            entity_positions = [(m.x_pos, m.y_pos) for m in self.movables]
            generate_walls(self.grid, self.zones, entity_positions)
            self.grid.rand_gen_water()
            self.grid.rand_gen_barriers()
            self.grid.rand_gen_forest()

            self._assign_objectives_and_metrics(randomize_metrics=False)
            self.grid.rand_gen_fire(
                self.movables,
                min_cluster_distance=8,
                min_entity_distance=7,
            )
            if validate_map(self.grid, self.movables):
                self.initial_fire_positions = list(self.grid.fire_tiles)
                # Preserve the generated layout so it can be exported or referenced by results.
                self.source_map_data = self.export_map_data(name="randomized")
                return

            dev_log(
                "Rejected generated map on attempt %d/%d",
                attempt,
                MAX_MAP_GEN_ATTEMPTS,
                tag="MAPGEN",
            )
            dev_inspect("grid", self.grid, tag="MAPGEN")

        raise RuntimeError(
            "Failed to generate a valid random map with reachable destinations."
        )

    def load_map(self, map_data: MapData):
        # Translate saved map data into the runtime objects used by the simulation.
        world = build_runtime_world(map_data)
        self.grid = world.grid
        self.movables = world.movables
        self.start_zone = world.start_zone
        self.dest_zone = world.dest_zone
        self.objective_cells = world.objective_cells or self._build_objective_cells()
        self.grid.objective_cells.update(self.objective_cells)
        self._register_zones()
        self.initial_fire_positions = list(world.initial_fire_positions)
        self.source_map_data = map_data
        self._assign_objectives_and_metrics(randomize_metrics=False)

    def export_map_data(self, name: str | None = None) -> MapData:
        # Convert runtime terrain entities back into serializable map coordinates.
        walls = []
        water = []
        forest = []
        barriers = []
        for (x, y), entity in self.grid.entities.items():
            cls_name = entity.__class__.__name__
            if cls_name == "Wall":
                walls.append((x, y))
            elif cls_name == "Water":
                water.append((x, y))
            elif cls_name == "Forest":
                forest.append((x, y))
            elif cls_name == "Barrier":
                barriers.append((x, y))

        # Save each movable's original spawn location rather than its final position.
        movables = [
            MovableSpawnData(
                m.start_x, m.start_y, m.color, getattr(m, "entity_type", "movable")
            )
            for m in self.movables
        ]
        start_zone = ZoneData(
            self.start_zone.name,
            self.start_zone.x,
            self.start_zone.y,
            self.start_zone.width,
            self.start_zone.height,
            self.start_zone.color,
            "start",
        )
        dest_zone = ZoneData(
            self.dest_zone.name,
            self.dest_zone.x,
            self.dest_zone.y,
            self.dest_zone.width,
            self.dest_zone.height,
            self.dest_zone.color,
            "destination",
        )
        return MapData(
            name=name or (self.source_map_data.name if self.source_map_data else "map"),
            walls=walls,
            water=water,
            forest=forest,
            barriers=barriers,
            fire=list(self.initial_fire_positions),
            movables=movables,
            start_zone=start_zone,
            dest_zone=dest_zone,
            objective_cells=list(self.objective_cells),
        )

    def _spawn_movables(self, count: int = 2):
        # Place the regular units and one helicopter in distinct start-zone cells.
        occupied = set()

        for index in range(count + 1):
            sx, sy = self.start_zone.random_point()
            while (sx, sy) in occupied or self.grid.is_blocked(sx, sy):
                sx, sy = self.start_zone.random_point()

                if (sx, sy) in occupied:
                    continue
                if self.grid.is_blocked(sx, sy):
                    continue
                if self.grid.is_fire(sx, sy):
                    continue
                if self.grid.is_adjacent_to_fire(sx, sy):
                    continue

                break

            movable: Movable
            if index == count:
                movable = Helicopter((0, 170, 100), sx, sy)
            else:
                movable = Movable((0, 0, 255), sx, sy)
            self.movables.append(movable)
            self.grid.add_entity(movable)
            occupied.add((sx, sy))

    def _build_objective_cells(self) -> list[tuple[int, int]]:
        # Prefer spread-out cells in the destination zone, then fill remaining open cells as needed.
        destination_count = sum(
            movable.requires_destination for movable in self.movables
        )
        preferred_cells = [
            (self.dest_zone.x + 1, self.dest_zone.y + 1),
            (
                self.dest_zone.x + self.dest_zone.width - 2,
                self.dest_zone.y + self.dest_zone.height - 2,
            ),
            (self.dest_zone.x + 1, self.dest_zone.y + self.dest_zone.height - 2),
            (self.dest_zone.x + self.dest_zone.width - 2, self.dest_zone.y + 1),
        ]
        open_cells: list[tuple[int, int]] = []

        for cell in preferred_cells:
            if self.dest_zone.contains(*cell) and not self.grid.is_blocked(*cell):
                open_cells.append(cell)

        if len(open_cells) < destination_count:
            for cell in self.dest_zone.all_cells():
                if cell not in open_cells and not self.grid.is_blocked(*cell):
                    open_cells.append(cell)
                if len(open_cells) >= destination_count:
                    break

        if len(open_cells) < destination_count:
            raise RuntimeError(
                "Not enough open cells inside the objective zone for all entities."
            )

        return open_cells[:destination_count]

    def _build_random_objective_cells(self) -> list[tuple[int, int]]:
        # Pick distinct goals across the map, away from the starting area and vehicles.
        goal_count = sum(movable.requires_destination for movable in self.movables)
        if goal_count == 0:
            return []

        candidates = [
            (x, y)
            for x in range(GRID_WIDTH)
            for y in range(GRID_HEIGHT)
            if self._distance_from_start_zone((x, y))
            >= self.MIN_OBJECTIVE_DISTANCE_FROM_START
            and not self.grid.is_blocked(x, y)
            and all(
                abs(x - movable.x_pos) + abs(y - movable.y_pos) >= GRID_WIDTH // 4
                for movable in self.movables
            )
        ]
        random.shuffle(candidates)

        for min_separation in (GRID_WIDTH // 3, GRID_WIDTH // 6, 0):
            selected: list[tuple[int, int]] = []
            for cell in candidates:
                if all(
                    abs(cell[0] - chosen[0]) + abs(cell[1] - chosen[1])
                    >= min_separation
                    for chosen in selected
                ):
                    selected.append(cell)
                    if len(selected) == goal_count:
                        return selected

        raise RuntimeError("Not enough open cells to assign randomized objectives.")

    def _distance_from_start_zone(self, cell: tuple[int, int]) -> int:
        x, y = cell
        x_gap = max(
            self.start_zone.x - x,
            0,
            x - (self.start_zone.x + self.start_zone.width - 1),
        )
        y_gap = max(
            self.start_zone.y - y,
            0,
            y - (self.start_zone.y + self.start_zone.height - 1),
        )
        return x_gap + y_gap

    def _assign_objectives_and_metrics(self, randomize_metrics: bool):
        # Give each entity a unique objective when possible and reset its mission tracking state.
        for vehicle_number, movable in enumerate(self.movables, start=1):
            movable.vehicle_number = vehicle_number
            if (
                randomize_metrics
                or not hasattr(movable, "metrics")
                or movable.metrics is None
            ):
                if isinstance(movable, Helicopter):
                    movable.metrics = random_entity_metrics(
                        fuel_range=(400.0, 400.0), speed_tier="fast"
                    )
                else:
                    movable.metrics = random_entity_metrics()

            if isinstance(movable, Helicopter):
                movable.vehicle_type = "Helicopter"
                movable.metrics.max_fuel = 400.0
                movable.metrics.fuel = min(movable.metrics.fuel, 400.0)
                movable.metrics.speed_tier = "fast"

            movable.metrics.destination_zone = self.dest_zone
            if movable.requires_destination:
                destination_index = sum(
                    1
                    for prior_movable in self.movables[: vehicle_number - 1]
                    if prior_movable.requires_destination
                )
                objective_cell = (
                    self.objective_cells[destination_index]
                    if destination_index < len(self.objective_cells)
                    else None
                )
                movable.metrics.objective_cell = objective_cell
                if objective_cell is not None:
                    movable.metrics.destination_zone = self._objective_zones.get(
                        objective_cell, self.dest_zone
                    )
            else:
                movable.metrics.destination_zone = None
                movable.metrics.objective_cell = None
            movable.metrics.reached_destination = False
            movable.metrics.detected_entities.clear()
            movable.metrics.ran_out_of_fuel = False

    def restore_initial_fire(self):
        # Reset fire to the snapshot captured when the current world was created.
        self.grid.fire_tiles.clear()
        self.grid.fireproof_tiles.clear()
        for x, y in self.initial_fire_positions:
            self.grid.add_fire(x, y)

    def reset(self):
        # Return the simulation to planning state and rebuild its world data.
        self.phase = PHASE_PLANNING
        self.paused = False
        self.stats.reset()
        self._simulation_accumulator_ms = 0.0
        now = pygame.time.get_ticks()
        self._last_frame_time_ms = now
        self._last_fire_spread_time_ms = now

        if self.source_map_data is not None:
            self.load_map(self.source_map_data)
        else:
            self._build_random_world()

    # Reset runtime state and rerun the existing simulation
    def rerun(self):
        # Remove all vehicles before restoring their starting positions
        for movable in self.movables:
            self.grid.remove_entity(movable)
        for movable in self.movables:
            movable.x_pos = movable.start_x
            movable.y_pos = movable.start_y
            key = (movable.start_x, movable.start_y)
            existing = self.grid.entities.get(key)
            if movable.can_pass_through_obstacles and existing is not None:
                self.grid._overlaid_entities[key] = existing
                self.grid.add_entity(movable)
            elif getattr(existing, "can_pass_through_obstacles", False):
                self.grid._overlaid_entities[key] = movable
            else:
                self.grid.add_entity(movable)

            movable.health = movable.max_health
            movable.fire_damage_taken = 0
            movable.time_in_fire = 0
            movable.time_near_fire = 0
            movable.exposure_ticks = 0
            movable.destroyed = False
            movable.metrics.fuel = movable.metrics.max_fuel
            movable.metrics.total_fuel_burned = 0.0
            movable.metrics.total_steps = 0
            movable.metrics.total_movement_cost = 0.0
            movable.metrics.detected_entities.clear()
            movable.metrics.ran_out_of_fuel = False
            movable.metrics.reached_destination = False
        self.start()

    def regenerate_map(self):
        # Regeneration is allowed only before movement begins.
        if self.phase != PHASE_PLANNING:
            return
        self.phase = PHASE_PLANNING
        self.paused = False
        self.stats.reset()
        self._simulation_accumulator_ms = 0.0
        self._last_fire_spread_time_ms = 0
        self._build_random_world()
        self.setup_exported = False
        self._last_setup_export_path = None
        self.export_initial_setup()

    def start(self):
        if not self.setup_exported:
            return

        # Begin movement with fresh timing, restored fire, and committed entity plans.
        self.phase = PHASE_MOVING
        self.paused = False
        self.stats.reset()
        self._simulation_accumulator_ms = 0.0
        now = pygame.time.get_ticks()
        self._last_frame_time_ms = now
        self._last_fire_spread_time_ms = now

        self.restore_initial_fire()
        for movable in self.movables:
            movable.start_movement()
            self.stats._ensure(movable)

    def stop(self):
        # Signal the outer game loop to leave the simulation screen.
        self.running = False

    def request_back_to(self, target: str = "launcher"):
        # Store the requested destination so the dispatcher can choose the next screen.
        self.requested_action = target
        self.stop()

    def request_back(self, target: str = "launcher"):
        self.request_back_to(target)

    def toggle_pause(self):
        # Pause and resume movement without changing the current simulation phase.
        self.paused = not self.paused

    def update(self, now_ms: int):
        # Accumulate frame time and run fixed-size simulation steps when enough time has elapsed.
        delta_ms = now_ms - self._last_frame_time_ms
        self._last_frame_time_ms = now_ms

        if self.phase != PHASE_MOVING or self.paused:
            return

        self._simulation_accumulator_ms += max(delta_ms, 0)

        while (
            self.phase == PHASE_MOVING
            and self._simulation_accumulator_ms >= self.timing.simulation_step_ms
        ):
            self._step_simulation()
            self._simulation_accumulator_ms -= self.timing.simulation_step_ms

        if self.phase != PHASE_MOVING:
            return

        if now_ms - self._last_fire_spread_time_ms >= self.timing.fire_tick_ms:
            # Fire spreads on its own timer, independently of entity movement ticks.
            self.grid.spread_fire()
            self._last_fire_spread_time_ms = now_ms

    def _has_vehicle_collision(self, movable):
        next_cell = movable.get_next_cell()

        if next_cell is None:
            return False
        if isinstance(movable, Helicopter):
            occupant = self.grid.entities.get(next_cell)
            return isinstance(occupant, Helicopter) and occupant is not movable
        occupant = self.grid.get_ground_entity(*next_cell)
        return isinstance(occupant, Movable) and occupant is not movable

    def _step_simulation(self):
        # Advance every entity once, apply hazards, and update metrics for successful movement.
        for movable in self.movables:
            has_metrics = hasattr(movable, "metrics") and movable.metrics is not None

            if isinstance(movable, Helicopter) and movable.is_waiting_for_water:
                movable.advance_one_step(self.grid)
                movable.apply_fire_damage(self.grid)
                continue

            if has_metrics and not movable.metrics.has_fuel_for_step():
                # An entity without enough fuel cannot move but can still take fire damage.
                if not movable.metrics.ran_out_of_fuel:
                    movable.metrics.ran_out_of_fuel = True
                self.stats.record_step(movable, False)
                movable.apply_fire_damage(self.grid)
                continue

            if self._has_vehicle_collision(movable):
                movable.collided = True
                self.stats.record_step(movable, False)
                self.stats.finalize()
                self.phase = PHASE_FINISHED
                self.paused = True
                return

            moved = movable.advance_one_step(self.grid)
            movable.apply_fire_damage(self.grid)
            self.stats.record_step(movable, moved)

            if moved and has_metrics:
                movable.metrics.burn_fuel_for_step()
                movable.metrics.check_in_zone(movable.x_pos, movable.y_pos)
                self._update_proximity(movable)

        if all(self._entity_finished(m) for m in self.movables):
            self.stats.finalize()
            self.phase = PHASE_FINISHED
            self.paused = True

    def _update_proximity(self, movable: Movable):
        # Record each other entity detected within the moving entity's awareness radius once.
        if movable.metrics is None:
            return

        for other in self.movables:
            if other is movable:
                continue
            if movable.metrics.check_proximity(
                movable.x_pos, movable.y_pos, other.x_pos, other.y_pos
            ) and id(other) not in [
                id(entity) for entity in movable.metrics.detected_entities
            ]:
                movable.metrics.detected_entities.append(other)

    def _entity_finished(self, movable: Movable) -> bool:
        # Completion includes reaching the goal, running out of fuel, or being otherwise done.
        metrics = getattr(movable, "metrics", None)
        return movable.is_done() or (
            metrics is not None and (metrics.is_out_of_fuel or metrics.ran_out_of_fuel)
        )

    def selected_movables(self) -> list[Movable]:
        # Return the entities currently targeted by planning commands.
        return [m for m in self.movables if m.selected]

    def handle_click(self, mouse_pos):
        for movable in self.movables:
            if isinstance(movable, Helicopter) and movable.handle_path_click(mouse_pos):
                return

        # Forward grid clicks to every movable so each can update its selection state.
        for movable in self.movables:
            movable.handle_click(mouse_pos)

    def handle_panel_click(self, mouse_pos) -> bool:
        # Handle the HUD back button separately from grid interactions.
        if pygame.Rect(BACK_BUTTON_RECT).collidepoint(mouse_pos):
            self.request_back_to(getattr(self, "back_target", "launcher"))
            return True
        return False

    def undo_selected_plan_step(self):
        # Remove the most recently planned step from every selected entity.
        for movable in self.selected_movables():
            movable.undo_last_step()

    def clear_selected_plan(self):
        # Discard all planned movement for every selected entity.
        for movable in self.selected_movables():
            movable.clear_plan()

    def plan_selected_step(self, dx: int, dy: int):
        # Add one direction step to the plans of all selected entities.
        for movable in self.selected_movables():
            step_added = movable.plan_step(dx, dy, self.grid)

            # Reset camera when vehicle reaches its objective
            if step_added and movable.is_plan_complete():
                self.camera.reset()

    def _randomize_zones(self, zone_size=4, max_attempts=200):
        # Choose separated start and destination zones so missions have meaningful travel distance.
        min_distance = (GRID_WIDTH + GRID_HEIGHT) // 2

        for _ in range(max_attempts):
            sx = 1
            sy = 1

            dx = random.randint(0, GRID_WIDTH - zone_size)
            dy = random.randint(0, GRID_HEIGHT - zone_size)

            start_center = (sx + zone_size // 2, sy + zone_size // 2)
            dest_center = (dx + zone_size // 2, dy + zone_size // 2)

            dist = abs(start_center[0] - dest_center[0]) + abs(
                start_center[1] - dest_center[1]
            )

            if dist < min_distance:
                continue

            self.start_zone = Zone(
                "Start", sx, sy, zone_size, zone_size, (40, 80, 120), "start"
            )
            self.dest_zone = Zone(
                "Objective",
                dx,
                dy,
                zone_size,
                zone_size,
                (80, 120, 40),
                "destination",
            )
            return

        raise RuntimeError("Failed to generate valid zones")

    def _register_zones(self):
        """Register the start zone and one 3x3 destination zone per objective cell."""
        self._objective_zones = {}
        self.zones = [self.start_zone]
        for vehicle_number, movable in enumerate(self.movables, start=1):
            movable.vehicle_number = vehicle_number
        destination_movables = [
            movable for movable in self.movables if movable.requires_destination
        ]
        for movable, (x, y) in zip(destination_movables, self.objective_cells):
            zone = Zone(
                f"Objective {movable.vehicle_number}",
                x - 1,
                y - 1,
                3,
                3,
                self.dest_zone.color,
                "destination",
            )
            self._objective_zones[(x, y)] = zone
            self.zones.append(zone)
