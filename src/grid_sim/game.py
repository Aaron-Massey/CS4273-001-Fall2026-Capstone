# game.py
# This file runs the main simulation window and controls the game loop.
import pygame

from .config import APP_WINDOW_HEIGHT, APP_WINDOW_WIDTH, FPS
from .display import ScaledDisplay
from .input_handler import InputHandler
from .renderer import SimulationRenderer
from .simulation import SimulationManager


def game(simulation=None, return_action="launcher"):
    # Initialize Pygame and open the simulation window.
    pygame.init()

    display = ScaledDisplay((APP_WINDOW_WIDTH, APP_WINDOW_HEIGHT), "Test Sim")

    # Create the clock used to regulate the frame rate.
    clock = pygame.time.Clock()

    # If no simulation object was passed in, create a new one.
    if simulation is None:
        simulation = SimulationManager()

    # Save the setup before the user can edit routes or start the simulation.
    simulation.export_initial_setup()

    # Remember where the simulation should return after it exits.
    simulation.back_target = return_action
    input_handler = InputHandler(simulation)
    renderer = SimulationRenderer(display.canvas)

    # Default result is to return to the launch screen.
    result = {"action": return_action}

    # Main loop: handle input, update simulation state, render, and keep frame rate steady.
    while simulation.running:
        input_handler.handle_events(display.translate_events(pygame.event.get()))
        input_handler.handle_camera_movement()
        simulation.update(pygame.time.get_ticks())
        renderer.render(simulation)
        display.present()
        clock.tick(FPS)

    # If the simulation requested a new workflow, pass that action back.
    requested = getattr(simulation, "requested_action", None)
    if requested is not None:
        if requested == "editor":
            result = {
                "action": "editor",
                "map_data": getattr(simulation, "editor_map_data", None),
            }
        else:
            result = {"action": requested}

    # Clean up the Pygame window before leaving the function.
    pygame.quit()
    return result
