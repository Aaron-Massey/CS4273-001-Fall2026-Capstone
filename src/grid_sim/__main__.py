# __main__.py
# This is the application's entry point. It routes the user through the launcher,
# the simulation screen, and the map editor, depending on the current action.
import argparse
from collections.abc import Sequence
from typing import Any

from .dev_mode import dev_log, set_dev_mode
from .game import game
from .launcher import launch
from .map_editor import run_map_editor
from .simulation import SimulationManager


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="grid_sim")
    parser.add_argument(
        "--dev",
        action="store_true",
        help="enable dev mode debug prints and visual overlays",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None):
    args = parse_args(argv)
    if args.dev:
        set_dev_mode(True)
        dev_log("Dev mode enabled")

    # Start in the launcher, with no editor map loaded yet.
    next_action: dict[str, Any] = {"action": "launcher"}
    editor_map: Any = None

    while True:
        action = next_action.get("action")

        if action == "launcher":
            # Show the main menu or start screen and decide the next workflow.
            next_action = launch(editor_map)
            continue

        if action == "simulation":
            # Build the simulation manager if one was not passed in.
            simulation = next_action.get("simulation")
            if simulation is None:
                simulation = SimulationManager()

            # If the simulation was opened from a custom map, store that map data.
            return_action = next_action.get("return_action", "launcher")
            if next_action.get("map_data") is not None:
                simulation.editor_map_data = next_action.get("map_data")

            # Run the simulation loop and receive the next state after it finishes.
            next_action = game(simulation, return_action=return_action)
            continue

        if action == "editor":
            # Reuse the current map if one has already been edited before.
            if next_action.get("map_data") is not None:
                editor_map = next_action.get("map_data")

            # Open the map editor and get its result.
            editor_result = run_map_editor(editor_map)
            if editor_result.map_data is not None:
                editor_map = editor_result.map_data

            # If the editor was used to start a test simulation, continue into the sim.
            if editor_result.action == "test" and editor_result.map_data is not None:
                simulation = SimulationManager(editor_result.map_data)
                simulation.editor_map_data = editor_result.map_data
                next_action = {
                    "action": "simulation",
                    "simulation": simulation,
                    "return_action": "editor",
                    "map_data": editor_result.map_data,
                }
            else:
                # Otherwise return to the launcher.
                next_action = {"action": "launcher"}
            continue

        if action == "quit":
            # Exit the main loop and close the app.
            break

        # Fallback: stop the loop if an unexpected action is encountered.
        break


if __name__ == "__main__":
    # Run the application when this file is executed directly.
    main()
