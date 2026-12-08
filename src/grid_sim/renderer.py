# renderer.py
import colorsys

import pygame

from .config import (
    APP_WINDOW_WIDTH,
    BACK_BUTTON_RECT,
    BG_COLOR,
    BUTTON_BG_COLOR,
    BUTTON_HOVER_COLOR,
    BUTTON_TEXT_COLOR,
    CELL_SIZE,
    HUD_PANEL_WIDTH,
    MAP_HEIGHT,
    MAP_WIDTH,
    PANEL_ACCENT_COLOR,
    PANEL_BG_COLOR,
    PANEL_DIVIDER_COLOR,
    PANEL_TEXT_COLOR,
    RENDER_Z_LEVELS,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from .display import get_mouse_pos
from .phases import PHASE_FINISHED, PHASE_MOVING, PHASE_PLANNING


class SimulationRenderer:
    def __init__(self, window):
        # Keep the display surface and reusable fonts for each frame's drawing operations.
        self.window = window
        self.font = pygame.font.Font(None, 26)
        self.small_font = pygame.font.Font(None, 22)
        # Create a surface large enough to draw the entire map, including areas outside the window.
        self.map_surface = pygame.Surface((MAP_WIDTH, MAP_HEIGHT))

    def render(self, simulation):
        # Draw the play area first, then layer simulation objects and the information sidebar.
        self.window.fill(PANEL_BG_COLOR)
        # Draw the complete map onto an off-screen surface
        play_surface = self.map_surface
        play_surface.fill(BG_COLOR)

        self._assign_vehicle_colors(simulation)

        layers: list[tuple[int, int, object]] = [
            (
                RENDER_Z_LEVELS["zone"],
                0,
                lambda: self._draw_zones(simulation, play_surface),
            ),
            (
                RENDER_Z_LEVELS["objective_cell"],
                1,
                lambda: self._draw_objective_cells(simulation, play_surface),
            ),
            (
                RENDER_Z_LEVELS["Water"],
                2,
                lambda: simulation.grid.draw(play_surface),
            ),
            (
                RENDER_Z_LEVELS["zone_label"],
                5,
                lambda: self._draw_zone_labels(simulation, play_surface),
            ),
        ]
        if simulation.phase == PHASE_PLANNING:
            layers.append(
                (
                    RENDER_Z_LEVELS["planning_cursor"],
                    3,
                    lambda: self._draw_planning_cursor(simulation, play_surface),
                )
            )
        if simulation.phase == PHASE_MOVING:
            layers.append(
                (
                    RENDER_Z_LEVELS["proximity_overlay"],
                    4,
                    lambda: self._draw_proximity_overlays(simulation, play_surface),
                )
            )
        if simulation.phase == PHASE_FINISHED:
            layers.append(
                (
                    RENDER_Z_LEVELS["stats_overlay"],
                    6,
                    lambda: simulation.stats.draw(play_surface, self.font),
                )
            )

        layers.sort(key=lambda item: (item[0], item[1]))
        for _, _, draw_fn in layers:
            draw_fn()  # type: ignore[operator]

        # Get the cameras current position on the map
        camera = simulation.camera
        # Determine which portion of the map should be visible in the window.
        visible_area = pygame.Rect(
            camera.x,
            camera.y,
            WINDOW_WIDTH,
            WINDOW_HEIGHT,
        )
        # Display only the visible portion of the full map surface
        self.window.blit(self.map_surface, (0, 0), visible_area)

        self._draw_sidebar_background()
        self._draw_hud(simulation)
        self._draw_back_button(simulation)

    def _assign_vehicle_colors(self, simulation):
        for index, movable in enumerate(simulation.movables):
            hue = (index * 0.61803398875) % 1.0
            red, green, blue = colorsys.hsv_to_rgb(hue, 0.75, 0.95)
            movable.color = (round(red * 255), round(green * 255), round(blue * 255))

    def _draw_planning_cursor(self, simulation, surface):
        for movable in simulation.movables:
            if movable.selected:
                # Highlight selected vehicle
                vehicle_rect = pygame.Rect(
                    movable.x_pos * CELL_SIZE,
                    movable.y_pos * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                )
                pygame.draw.rect(surface, (255, 255, 255), vehicle_rect, 3)
            # Highlight the current planning position until the route is complete
            if not movable.is_plan_complete():
                cursor_rect = pygame.Rect(
                    movable.plan_cursor_x * CELL_SIZE,
                    movable.plan_cursor_y * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                )
                pygame.draw.rect(surface, (255, 255, 255), cursor_rect, 3)

    def _draw_sidebar_background(self):
        # Separate the HUD from the grid with a fixed-width panel and header.
        panel_x = WINDOW_WIDTH
        pygame.draw.rect(
            self.window, PANEL_BG_COLOR, (panel_x, 0, HUD_PANEL_WIDTH, WINDOW_HEIGHT)
        )
        pygame.draw.line(
            self.window, PANEL_DIVIDER_COLOR, (panel_x, 0), (panel_x, WINDOW_HEIGHT), 2
        )
        pygame.draw.rect(self.window, (18, 22, 28), (panel_x, 0, HUD_PANEL_WIDTH, 42))
        title = self.font.render("SIMULATION / CONTROL PANEL", True, PANEL_ACCENT_COLOR)
        self.window.blit(title, (panel_x + 12, 10))

    def _draw_back_button(self, simulation):
        # Highlight the navigation button under the mouse and label its current destination.
        rect = pygame.Rect(BACK_BUTTON_RECT)
        hover = rect.collidepoint(get_mouse_pos())
        pygame.draw.rect(
            self.window,
            BUTTON_HOVER_COLOR if hover else BUTTON_BG_COLOR,
            rect,
            border_radius=8,
        )
        pygame.draw.rect(self.window, PANEL_DIVIDER_COLOR, rect, 1, border_radius=8)
        target = getattr(simulation, "back_target", "launcher")
        label = "Back to editor" if target == "editor" else "Back to launcher"
        text = self.small_font.render(label, True, BUTTON_TEXT_COLOR)
        self.window.blit(text, text.get_rect(center=rect.center))

    def _draw_zones(self, simulation, surface):
        # Registered zones draw beneath terrain and entities.
        zones = getattr(
            simulation, "zones", (simulation.start_zone, simulation.dest_zone)
        )
        for zone in zones:
            zone.draw(surface)

    def _draw_zone_labels(self, simulation, surface):
        # Draw zone labels above grid terrain/entities so obstacles do not cover the text.
        max_x = surface.get_width()
        zones = getattr(
            simulation, "zones", (simulation.start_zone, simulation.dest_zone)
        )
        for zone in zones:
            if not zone.name:
                continue
            label = self.font.render(zone.name, True, (200, 200, 220))
            outline = self.font.render(zone.name, True, (0, 0, 0))
            label_x = max(2, min(zone.x * CELL_SIZE + 2, max_x - label.get_width() - 2))
            label_y = max(2, zone.y * CELL_SIZE - 18)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx != 0 or dy != 0:
                        surface.blit(outline, (label_x + dx, label_y + dy))
            surface.blit(label, (label_x, label_y))

    def _draw_objective_cells(self, simulation, surface):
        # Mark each assigned objective cell with an inset highlight so it remains visible on terrain.
        for movable in simulation.movables:
            metrics = getattr(movable, "metrics", None)
            objective_cell = getattr(metrics, "objective_cell", None)
            if objective_cell is None:
                continue

            ox, oy = objective_cell
            block_rect = pygame.Rect(
                ox * CELL_SIZE, oy * CELL_SIZE, CELL_SIZE, CELL_SIZE
            )
            inset_rect = block_rect.inflate(-6, -6)
            pygame.draw.rect(surface, movable.color, inset_rect, border_radius=3)
            pygame.draw.rect(surface, (240, 240, 240), inset_rect, 2, border_radius=3)

    def _draw_proximity_overlays(self, simulation, surface):
        # Build a translucent circle around each entity to show its detection radius.
        for movable in simulation.movables:
            metrics = getattr(movable, "metrics", None)
            if metrics is None:
                continue

            px = movable.x_pos * CELL_SIZE + CELL_SIZE // 2
            py = movable.y_pos * CELL_SIZE + CELL_SIZE // 2
            radius_px = metrics.proximity_radius * CELL_SIZE
            prox_surface = pygame.Surface(
                (radius_px * 2, radius_px * 2), pygame.SRCALPHA
            )
            pygame.draw.circle(
                prox_surface, (100, 180, 255, 30), (radius_px, radius_px), radius_px
            )
            pygame.draw.circle(
                prox_surface, (100, 180, 255, 80), (radius_px, radius_px), radius_px, 1
            )
            surface.blit(prox_surface, (px - radius_px, py - radius_px))

    def _draw_hud(self, simulation):
        # Keep every simulation shortcut visible, independently of scrolling metrics.
        x = WINDOW_WIDTH + 14
        w = HUD_PANEL_WIDTH - 28
        phase = simulation.phase
        status = (
            "SETUP"
            if not simulation.setup_exported
            else "PAUSED"
            if simulation.paused and phase != PHASE_FINISHED
            else "PLANNING"
            if phase == PHASE_PLANNING
            else "RUNNING"
            if phase == PHASE_MOVING
            else "FINISHED"
        )
        pygame.draw.rect(self.window, (38, 49, 64), (x, 48, w, 32), border_radius=7)
        self.window.blit(
            self.font.render(status, True, PANEL_ACCENT_COLOR), (x + 10, 55)
        )
        self.window.blit(
            self.small_font.render("CONTROLS", True, PANEL_ACCENT_COLOR), (x, 91)
        )
        controls = [
            ("W A S D", "Move camera", True),
            (
                "Left click",
                "Select unit / toggle heli drop",
                phase == PHASE_PLANNING
                and simulation.setup_exported
                and not simulation.paused,
            ),
            (
                "Arrow keys",
                "Plan route step",
                phase == PHASE_PLANNING
                and simulation.setup_exported
                and not simulation.paused,
            ),
            (
                "Backspace",
                "Undo last step",
                phase == PHASE_PLANNING
                and simulation.setup_exported
                and not simulation.paused,
            ),
            (
                "C",
                "Clear selected route",
                phase == PHASE_PLANNING
                and simulation.setup_exported
                and not simulation.paused,
            ),
            (
                "J",
                "Retry setup export",
                phase == PHASE_PLANNING and not simulation.setup_exported,
            ),
            (
                "Enter",
                "Start / rerun simulation",
                (phase == PHASE_PLANNING and simulation.setup_exported)
                or phase == PHASE_FINISHED,
            ),
            ("Space", "Pause / resume", True),
            ("R", "Reset scenario", True),
            ("Esc / B", "Return to previous screen", True),
            ("Scroll wheel", "Scroll vehicle details", True),
        ]
        for i, (key, action, enabled) in enumerate(controls):
            y = 115 + 23 * i
            color = PANEL_TEXT_COLOR if enabled else (135, 145, 158)
            pygame.draw.rect(
                self.window, (42, 51, 64), (x, y, 101, 20), border_radius=4
            )
            self.window.blit(
                self.small_font.render(
                    key, True, PANEL_ACCENT_COLOR if enabled else color
                ),
                (x + 5, y + 2),
            )
            self.window.blit(
                self.small_font.render(action, True, color), (x + 109, y + 2)
            )
        pygame.draw.line(self.window, PANEL_DIVIDER_COLOR, (x, 375), (x + w, 375))
        self.window.blit(
            self.small_font.render(
                "VEHICLE DETAILS  /  SCROLL", True, PANEL_ACCENT_COLOR
            ),
            (x, 386),
        )
        lines = []
        if not simulation.setup_exported:
            lines = [
                "Setup export failed. Press J to retry.",
                str(getattr(simulation, "_setup_export_error", "") or ""),
            ]
        elif phase == PHASE_FINISHED:
            # Check if simulation ended due to a vehicle collision
            collision_occurred = any(
                movable.collided for movable in simulation.movables
            )
            lines = [
                "Run ended due to a vehicle collision."
                if collision_occurred
                else "Run complete.",
                "Results summary is shown on the map.",
                "Enter: rerun the same scenario.",
            ]
        else:
            if phase == PHASE_MOVING:
                lines.extend(
                    [
                        f"Sim tick: {simulation.timing.simulation_tick_fps} Hz   Fire: {simulation.timing.fire_tick_ms} ms",
                        "",
                    ]
                )
            for index, movable in enumerate(simulation.movables, 1):
                if phase == PHASE_PLANNING and not movable.selected:
                    continue
                metrics = getattr(movable, "metrics", None)
                lines.append(f"Vehicle {index}  |  {movable.vehicle_type}")
                if metrics is not None:
                    lines.append(f"Fuel: {metrics.fuel:.0f}/{metrics.max_fuel:.0f}")
                    if phase == PHASE_PLANNING:
                        steps = len(movable.planned_cells)
                        lines.extend(
                            [
                                f"Speed: {metrics.speed_tier.upper()}   Radius: {metrics.proximity_radius} cells",
                                f"Planned steps: {steps}   Est. fuel: {metrics.get_speed_tier().fuel_per_step * steps:.1f}",
                                f"Objective: {metrics.objective_cell}",
                            ]
                        )
                    else:
                        objective = (
                            "none"
                            if not movable.requires_destination
                            else "reached"
                            if metrics.reached_destination
                            else "en route"
                        )
                        lines.extend(
                            [
                                f"Health: {movable.health:.1f}   Objective: {objective}",
                                f"Move cost: {metrics.total_movement_cost:.1f}",
                                f"Fire damage: {movable.fire_damage_taken:.1f}   Time in fire: {movable.time_in_fire}",
                            ]
                        )
                lines.append("")
            if not lines:
                lines = ["Select a vehicle to see its details."]
        viewport = pygame.Rect(x, 410, w, WINDOW_HEIGHT - 470)
        wrapped = [
            part
            for line in lines
            for part in self._wrap_text(line, self.small_font, w - 10)
        ]
        step = self.small_font.get_linesize() + 5
        maximum = max(0, len(wrapped) * step - viewport.height)
        scroll = max(0, min(maximum, getattr(simulation, "hud_scroll", 0)))
        simulation.hud_scroll = scroll
        old = self.window.get_clip()
        self.window.set_clip(viewport)
        for i, line in enumerate(wrapped):
            self.window.blit(
                self.small_font.render(
                    line,
                    True,
                    PANEL_ACCENT_COLOR
                    if line.startswith("Vehicle ")
                    else PANEL_TEXT_COLOR,
                ),
                (x, viewport.y + i * step - scroll),
            )
        self.window.set_clip(old)
        if maximum:
            h = max(20, int(viewport.height**2 / (len(wrapped) * step)))
            y = viewport.y + int((viewport.height - h) * scroll / maximum)
            pygame.draw.rect(
                self.window,
                PANEL_ACCENT_COLOR,
                (viewport.right - 4, y, 4, h),
                border_radius=2,
            )

    def _render_lines(self, lines, x=10, y=10, color=PANEL_TEXT_COLOR, line_gap=4):
        # Render each line with wrapping so longer instructions stay inside the sidebar.
        yy = y
        max_width = APP_WINDOW_WIDTH - x - 14
        for line in lines:
            if line == "":
                yy += self.small_font.get_height()
                continue
            for wrapped in self._wrap_text(line, self.small_font, max_width):
                surf = self.small_font.render(wrapped, True, color)
                self.window.blit(surf, (x, yy))
                yy += surf.get_height() + line_gap

    def _wrap_text(self, text, font, max_width):
        # Add words until the next one would exceed the available pixel width.
        words = text.split()
        if not words:
            return [""]
        lines = []
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if font.size(candidate)[0] <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
        return lines
