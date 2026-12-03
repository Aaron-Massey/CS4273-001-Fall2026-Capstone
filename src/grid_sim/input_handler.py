# input_handler.py
# This class translates user input into simulation actions such as path planning,
# resets, pauses, and leaving the active screen.
import pygame

from .config import CELL_SIZE, WINDOW_HEIGHT, WINDOW_WIDTH
from .phases import PHASE_FINISHED, PHASE_PLANNING


class InputHandler:
    def __init__(self, simulation):
        self.simulation = simulation

    def handle_events(self, events):
        # Process every queued window/input event from the main Pygame loop.
        for event in events:
            if event.type == pygame.QUIT:
                # User closed the window; stop the current simulation loop.
                self.simulation.stop()
                continue

            if event.type == pygame.KEYDOWN:
                self._handle_keydown(event.key)
                continue

            if event.type == pygame.MOUSEWHEEL:
                if pygame.mouse.get_pos()[0] >= WINDOW_WIDTH:
                    self.simulation.hud_scroll = max(
                        0, getattr(self.simulation, "hud_scroll", 0) - event.y * 48
                    )
                continue

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # Left click is used for selecting entities and HUD interactions.
                self._handle_left_click(event.pos)

    def handle_camera_movement(self):
        # Check which keys are currently being held down
        keys = pygame.key.get_pressed()
        # Number of pixels the camera moves per frame
        speed = 3

        dx = 0
        dy = 0

        # Determine direction of camera movement (allows diagonal scrolling)
        if keys[pygame.K_w]:
            dy -= speed
        if keys[pygame.K_s]:
            dy += speed
        if keys[pygame.K_a]:
            dx -= speed
        if keys[pygame.K_d]:
            dx += speed

        # Move the camera if a scrolling key is being held down
        if dx != 0 or dy != 0:
            self.simulation.camera.move(dx, dy)

    def _handle_keydown(self, key):
        # ESC or B returns to the previous screen or launcher.
        if key in (pygame.K_ESCAPE, pygame.K_b):
            target = getattr(self.simulation, "back_target", "launcher")
            if hasattr(self.simulation, "request_back_to"):
                self.simulation.request_back_to(target)
            else:
                self.simulation.requested_action = target
                self.simulation.stop()
            return

        # Space toggles pause state.
        if key == pygame.K_SPACE:
            self.simulation.toggle_pause()
            return

        # R resets the simulation to its original state.
        if key == pygame.K_r:
            self.simulation.reset()
            return

        if (
            key == pygame.K_j
            and self.simulation.phase == PHASE_PLANNING
            and not self.simulation.setup_exported
        ):
            self.simulation.export_initial_setup()
        # WASD controls camera scrolling
        camera_movement = {
            pygame.K_w: (0, -CELL_SIZE),
            pygame.K_s: (0, CELL_SIZE),
            pygame.K_a: (-CELL_SIZE, 0),
            pygame.K_d: (CELL_SIZE, 0),
        }.get(key)

        # Move the camera in the selected direction and stop processing this key
        if camera_movement is not None:
            dx, dy = camera_movement
            self.simulation.camera.move(dx, dy)
            return

        # Enter begins the simulation when planning or finished state is active.
        if key == pygame.K_RETURN:
            if (
                self.simulation.phase == PHASE_PLANNING
                and self.simulation.setup_exported
            ):
                self.simulation.start()
            elif self.simulation.phase == PHASE_FINISHED:
                self.simulation.rerun()
            return

        # Ignore movement keys while the simulation is not in planning mode or is paused.
        if (
            self.simulation.phase != PHASE_PLANNING
            or self.simulation.paused
            or not self.simulation.setup_exported
        ):
            return

        # Backspace removes the last planned step.
        if key == pygame.K_BACKSPACE:
            self.simulation.undo_selected_plan_step()
            return

        # C clears the current selected path plan.
        if key == pygame.K_c:
            self.simulation.clear_selected_plan()
            return

        # Arrow keys are mapped to one-tile planning moves on the selected entity.
        movement = {
            pygame.K_UP: (0, -1),
            pygame.K_DOWN: (0, 1),
            pygame.K_LEFT: (-1, 0),
            pygame.K_RIGHT: (1, 0),
        }.get(key)

        if movement is not None:
            dx, dy = movement
            self.simulation.plan_selected_step(dx, dy)

    def _handle_left_click(self, mouse_pos):
        # First let the simulation handle HUD button clicks, if any.
        if hasattr(self.simulation, "handle_panel_click"):
            panel_result = self.simulation.handle_panel_click(mouse_pos)
            if panel_result:
                return

        # Only allow vehicle selection inside the visible map
        if not (0 <= mouse_pos[0] < WINDOW_WIDTH and 0 <= mouse_pos[1] < WINDOW_HEIGHT):
            return

        # Convert screen coordinates into world coordinates
        camera = self.simulation.camera

        world_pos = (
            mouse_pos[0] + camera.x,
            mouse_pos[1] + camera.y,
        )
        # In planning mode, a left click selects or interacts with an entity.
        if (
            self.simulation.phase == PHASE_PLANNING
            and not self.simulation.paused
            and self.simulation.setup_exported
        ):
            self.simulation.handle_click(world_pos)
