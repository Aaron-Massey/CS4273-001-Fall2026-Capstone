# simulation.py
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

import pygame

from .config import BACK_BUTTON_RECT
from .entities import Movable
from .generation import generate_walls
from .grid import Grid
from .map_data import MapData, MovableSpawnData, ZoneData
from .map_runtime import build_runtime_world
from .metrics import Zone, random_entity_metrics
from .phases import PHASE_FINISHED, PHASE_MOVING, PHASE_PLANNING
from .sim_export import export_sim_results
from .stats import SimStats
from .config import GRID_WIDTH, GRID_HEIGHT


@dataclass(frozen=True)
class SimulationTiming:
    simulation_tick_fps: int = 7
    fire_tick_ms: int = 400

    @property
    def simulation_step_ms(self) -> float:
        return 1000.0 / self.simulation_tick_fps


class SimulationManager:
    def __init__(self, map_data: Optional[MapData] = None):
        self.grid = Grid()
        self.stats = SimStats()
        self.timing = SimulationTiming()

        self.phase = PHASE_PLANNING
        self.paused = False
        self.running = True

        self._randomize_zones()

        self.movables: List[Movable] = []
        self.objective_cells: List[Tuple[int, int]] = []
        self.initial_fire_positions: List[Tuple[int, int]] = []
        self.source_map_data: Optional[MapData] = None

        self._simulation_accumulator_ms = 0.0
        self._last_frame_time_ms = pygame.time.get_ticks()
        self._last_fire_spread_time_ms = 0

        self.requested_action: Optional[str] = None
        self.back_target = "launcher"
        self.editor_map_data: Optional[MapData] = None
        self._last_export_path: Optional[str] = None

        if map_data is None:
            self._build_random_world()
        else:
            self.load_map(map_data)

    def _build_random_world(self):
        self.movables = []
        self.grid = Grid()
        self.start_zone = Zone("Start", x=1, y=1, width=4, height=4, color=(40, 80, 120))
        self.dest_zone = Zone("Objective", x=24, y=24, width=4, height=4, color=(80, 120, 40))

        self._spawn_movables()

        entity_positions = [(m.x_pos, m.y_pos) for m in self.movables]
        generate_walls(self.grid, self.start_zone, self.dest_zone, entity_positions)
        self.grid.rand_gen_water()
        self.grid.rand_gen_barriers()
        self.grid.rand_gen_forest()

        self.objective_cells = self._build_objective_cells()
        for cell in self.dest_zone.all_cells():
            self.grid.entities.pop(cell, None)

        self._assign_objectives_and_metrics(randomize_metrics=False)
        self.grid.objective_cells = set(self.dest_zone.all_cells())
        self.grid.rand_gen_fire(
            self.movables,
            cluster_count=2,
            min_cluster_distance=8,
            min_entity_distance=7,
        )
        self.initial_fire_positions = list(self.grid.fire_tiles)
        self.source_map_data = self.export_map_data(name="randomized")

    def load_map(self, map_data: MapData):
        world = build_runtime_world(map_data)
        self.grid = world.grid
        self.movables = world.movables
        self.start_zone = world.start_zone
        self.dest_zone = world.dest_zone
        self.objective_cells = world.objective_cells or self._build_objective_cells()
        self.initial_fire_positions = list(world.initial_fire_positions)
        self.source_map_data = map_data
        self._assign_objectives_and_metrics(randomize_metrics=False)

    def export_map_data(self, name: Optional[str] = None) -> MapData:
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

        movables = [MovableSpawnData(m.start_x, m.start_y, m.color) for m in self.movables]
        start_zone = ZoneData(
            self.start_zone.name,
            self.start_zone.x,
            self.start_zone.y,
            self.start_zone.width,
            self.start_zone.height,
            self.start_zone.color,
        )
        dest_zone = ZoneData(
            self.dest_zone.name,
            self.dest_zone.x,
            self.dest_zone.y,
            self.dest_zone.width,
            self.dest_zone.height,
            self.dest_zone.color,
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
        occupied = set()
        
        for _ in range(count):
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

            movable = Movable((0, 0, 255), sx, sy)
            self.movables.append(movable)
            self.grid.add_entity(movable)
            occupied.add((sx, sy))

    def _build_objective_cells(self) -> List[Tuple[int, int]]:
        preferred_cells = [
            (self.dest_zone.x + 1, self.dest_zone.y + 1),
            (self.dest_zone.x + self.dest_zone.width - 2, self.dest_zone.y + self.dest_zone.height - 2),
            (self.dest_zone.x + 1, self.dest_zone.y + self.dest_zone.height - 2),
            (self.dest_zone.x + self.dest_zone.width - 2, self.dest_zone.y + 1),
        ]
        open_cells: List[Tuple[int, int]] = []

        for cell in preferred_cells:
            if self.dest_zone.contains(*cell) and not self.grid.is_blocked(*cell):
                open_cells.append(cell)

        if len(open_cells) < len(self.movables):
            for cell in self.dest_zone.all_cells():
                if cell not in open_cells and not self.grid.is_blocked(*cell):
                    open_cells.append(cell)
                if len(open_cells) >= len(self.movables):
                    break

        if len(open_cells) < len(self.movables):
            raise RuntimeError("Not enough open cells inside the objective zone for all entities.")

        return open_cells[: len(self.movables)]

    def _assign_objectives_and_metrics(self, randomize_metrics: bool):
        available = list(self.objective_cells)
        random.shuffle(available)

        for movable in self.movables:
            if randomize_metrics or not hasattr(movable, "metrics") or movable.metrics is None:
                movable.metrics = random_entity_metrics()

            movable.metrics.destination_zone = self.dest_zone
            movable.metrics.objective_cell = available.pop() if available else None
            movable.metrics.reached_destination = False
            movable.metrics.detected_entities.clear()
            movable.metrics.ran_out_of_fuel = False

    def restore_initial_fire(self):
        self.grid.fire_tiles.clear()
        for x, y in self.initial_fire_positions:
            self.grid.add_fire(x, y)

    def reset(self):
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

    def regenerate_map(self):
        if self.phase != PHASE_PLANNING:
            return
        self.phase = PHASE_PLANNING
        self.paused = False
        self.stats.reset()
        self._simulation_accumulator_ms = 0.0
        self._last_fire_spread_time_ms = 0
        self._build_random_world()

    def regenerate_map(self):
        if self.phase != PHASE_PLANNING:
            return
        self.phase = PHASE_PLANNING
        self.paused = False
        self.stats.reset()
        self._simulation_accumulator_ms = 0.0
        self._last_fire_spread_time_ms = 0
        self._build_random_world()

    def start(self):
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

    def stop(self):
        self.running = False

    def request_back_to(self, target: str = "launcher"):
        self.requested_action = target
        self.stop()

    def request_back(self, target: str = "launcher"):
        self.request_back_to(target)

    def toggle_pause(self):
        self.paused = not self.paused

    def update(self, now_ms: int):
        delta_ms = now_ms - self._last_frame_time_ms
        self._last_frame_time_ms = now_ms

        if self.phase != PHASE_MOVING or self.paused:
            return

        self._simulation_accumulator_ms += max(delta_ms, 0)

        while self._simulation_accumulator_ms >= self.timing.simulation_step_ms:
            self._step_simulation()
            self._simulation_accumulator_ms -= self.timing.simulation_step_ms

        if now_ms - self._last_fire_spread_time_ms >= self.timing.fire_tick_ms:
            self.grid.spread_fire()
            self._last_fire_spread_time_ms = now_ms

    def _step_simulation(self):
        for movable in self.movables:
            has_metrics = hasattr(movable, "metrics") and movable.metrics is not None

            if has_metrics and not movable.metrics.has_fuel_for_step():
                if not movable.metrics.ran_out_of_fuel:
                    movable.metrics.ran_out_of_fuel = True
                self.stats.record_step(movable, False)
                movable.apply_fire_damage(self.grid)
                continue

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
            self._last_export_path = export_sim_results(self)

    def _update_proximity(self, movable: Movable):
        for other in self.movables:
            if other is movable:
                continue
            if movable.metrics.check_proximity(movable.x_pos, movable.y_pos, other.x_pos, other.y_pos):
                if id(other) not in [id(entity) for entity in movable.metrics.detected_entities]:
                    movable.metrics.detected_entities.append(other)

    def _entity_finished(self, movable: Movable) -> bool:
        metrics = getattr(movable, "metrics", None)
        return movable.is_done() or (metrics is not None and (metrics.is_out_of_fuel or metrics.ran_out_of_fuel))

    def selected_movables(self) -> List[Movable]:
        return [m for m in self.movables if m.selected]

    def handle_click(self, mouse_pos):
        for movable in self.movables:
            movable.handle_click(mouse_pos)

    def handle_panel_click(self, mouse_pos) -> bool:
        if pygame.Rect(BACK_BUTTON_RECT).collidepoint(mouse_pos):
            self.request_back_to(getattr(self, "back_target", "launcher"))
            return True
        return False

    def undo_selected_plan_step(self):
        for movable in self.selected_movables():
            movable.undo_last_step()

    def clear_selected_plan(self):
        for movable in self.selected_movables():
            movable.clear_plan()

    def plan_selected_step(self, dx: int, dy: int):
        for movable in self.selected_movables():
            movable.plan_step(dx, dy, self.grid)

    def _randomize_zones(self, zone_size=4, max_attempts=200):
        min_distance = (GRID_WIDTH + GRID_HEIGHT) // 2

        for _ in range(max_attempts):
            sx = random.randint(0, GRID_WIDTH - zone_size)
            sy = random.randint(0, GRID_HEIGHT - zone_size)

            dx = random.randint(0, GRID_WIDTH - zone_size)
            dy = random.randint(0, GRID_HEIGHT - zone_size)

            start_center = (sx + zone_size // 2, sy + zone_size // 2)
            dest_center = (dx + zone_size // 2, dy + zone_size // 2)

            dist = abs(start_center[0] - dest_center[0]) + abs(start_center[1] - dest_center[1])

            if dist < min_distance:
                continue

            self.start_zone = Zone("Start", sx, sy, zone_size, zone_size, (40, 80, 120))
            self.dest_zone = Zone("Objective", dx, dy, zone_size, zone_size, (80, 120, 40))
            return

        raise RuntimeError("Failed to generate valid zones")
    
    