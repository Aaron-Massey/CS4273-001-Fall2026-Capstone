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
        self._draw_zones(simulation, play_surface)
        self._draw_objective_cells(simulation, play_surface)
        simulation.grid.draw(play_surface)

        if simulation.phase == PHASE_PLANNING:
            self._draw_planning_cursor(simulation, play_surface)

        # Proximity is only useful while entities are actively moving.
        if simulation.phase == PHASE_MOVING:
            self._draw_proximity_overlays(simulation, play_surface)

        if simulation.phase == PHASE_FINISHED:
            simulation.stats.draw(play_surface, self.font)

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

        if simulation.paused and simulation.phase != PHASE_FINISHED:
            self._render_lines(
                ["PAUSED"], x=WINDOW_WIDTH + 12, y=180, color=(255, 80, 80)
            )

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
        title = self.font.render("SIM INFO", True, PANEL_ACCENT_COLOR)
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
        # Zones draw themselves using grid coordinates; the label identifies the start region.
        for zone in (simulation.start_zone, simulation.dest_zone):
            zone.draw(surface)

        start_label = self.font.render(
            simulation.start_zone.name, True, (200, 200, 220)
        )
        surface.blit(
            start_label,
            (
                simulation.start_zone.x * CELL_SIZE + 2,
                simulation.start_zone.y * CELL_SIZE - 18,
            ),
        )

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
        # Each simulation phase has different controls and status information to display.
        if simulation.phase == PHASE_PLANNING:
            self._draw_planning_hud(simulation)
        elif simulation.phase == PHASE_MOVING:
            self._draw_movement_hud(simulation)
        elif simulation.phase == PHASE_FINISHED:
            self._draw_finished_hud(simulation)

    def _draw_planning_hud(self, simulation):
        # Show planning controls and detailed metrics for whichever entities are selected.
        if not simulation.setup_exported:
            lines = [
                "PHASE: SETUP",
                "Setup JSON export failed.",
                "Press J to retry the export.",
                "Use the Back button below to return.",
            ]
            export_error = getattr(simulation, "_setup_export_error", None)
            if export_error:
                lines.append(f"Save error: {export_error}")
            self._render_lines(lines, x=WINDOW_WIDTH + 12, y=54)
            return

        lines = [
            "PHASE: PLANNING",
            "Click a blue square to select it.",
            "Setup JSON saved to src/sim_results.",
            "Arrow keys: plan path",
            "Click a helicopter path tile to mark a water drop.",
            "Backspace: undo   C: clear",
            "Enter: start   Space: pause",
            "R: reset   G: regenerate map",
            "Use the Back button below to return.",
        ]

        for index, movable in enumerate(simulation.movables, start=1):
            metrics = getattr(movable, "metrics", None)
            if movable.selected:
                lines.append("")
                lines.append(f"Vehicle {index}")
                lines.append(f"Type: {movable.vehicle_type}")
                if metrics is not None:
                    lines.append(f"Speed: {metrics.speed_tier.upper()}")
                    lines.append(f"Fuel: {metrics.fuel:.0f}/{metrics.max_fuel:.0f}")
                    lines.append(f"Proximity: {metrics.proximity_radius} cells")
                    planned_len = len(movable.planned_cells)
                    tier = metrics.get_speed_tier()
                    est_cost = tier.fuel_per_step * planned_len
                    lines.append(f"Planned steps: {planned_len}")
                    lines.append(f"Est. fuel cost: {est_cost:.1f}")
                    if metrics.objective_cell is not None:
                        ox, oy = metrics.objective_cell
                        lines.append(f"Assigned objective: ({ox}, {oy})")

        self._render_lines(lines, x=WINDOW_WIDTH + 12, y=54)

    def _draw_movement_hud(self, simulation):
        # During movement, show live fuel, health, fire, and objective progress for each entity.
        lines = [
            "PHASE: MOVEMENT",
            f"Sim tick: {simulation.timing.simulation_tick_fps} Hz",
            f"Fire tick: {simulation.timing.fire_tick_ms} ms",
            "Space: pause   R: reset",
            "Use the Back button below to return.",
        ]

        for index, movable in enumerate(simulation.movables, start=1):
            metrics = getattr(movable, "metrics", None)
            if metrics is None:
                continue

            if not movable.requires_destination:
                objective_status = "none"
            else:
                objective_status = (
                    "reached" if metrics.reached_destination else "en route"
                )
            lines.append("")
            lines.append(f"Vehicle {index}")
            lines.append(f"Type: {movable.vehicle_type}")
            lines.append(f"Fuel: {metrics.fuel:.0f}/{metrics.max_fuel:.0f}")
            lines.append(f"Move cost: {metrics.total_movement_cost:.1f}")
            lines.append(f"Objective: {objective_status}")
            lines.append(f"Health: {movable.health:.1f}")
            lines.append(f"Fire damage: {movable.fire_damage_taken:.1f}")
            lines.append(f"Time in fire: {movable.time_in_fire}")

        self._render_lines(lines, x=WINDOW_WIDTH + 12, y=54)

    def _draw_finished_hud(self, simulation):
        # The finished HUD points to the summary and available restart/navigation actions.
        lines = [
            "PHASE: FINISHED",
            "Summary is shown on the grid.",
            "R: reset   Enter: run again",
            "Use the Back button below to return.",
        ]
        self._render_lines(lines, x=WINDOW_WIDTH + 12, y=54)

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
