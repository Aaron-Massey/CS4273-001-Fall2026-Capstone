import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pygame

from grid_sim import sim_export
from grid_sim.entities import Movable, Wall
from grid_sim.grid import Grid
from grid_sim.input_handler import InputHandler
from grid_sim.metrics import EntityMetrics, Zone
from grid_sim.phases import PHASE_FINISHED, PHASE_MOVING, PHASE_PLANNING
from grid_sim.sim_export import export_sim_setup
from grid_sim.simulation import SimulationManager
from grid_sim.terrain import Forest, Water


def test_export_initial_setup_includes_vehicles_and_current_map(tmp_path, monkeypatch):
    vehicle = Movable((0, 0, 255), 2, 2)
    vehicle.vehicle_type = "Ambulance"
    vehicle.metrics = EntityMetrics(
        objective_cell=(5, 6),
        destination_zone=Zone("Rescue", 5, 5, 2, 2),
    )
    second_vehicle = Movable((255, 0, 0), 3, 2)

    grid = Grid()
    grid.add_entity(vehicle)
    grid.add_entity(second_vehicle)
    grid.add_entity(Wall(4, 2))
    grid.add_entity(Water(5, 2))
    grid.add_fire(6, 2)
    simulation = SimpleNamespace(
        movables=[vehicle, second_vehicle],
        grid=grid,
        source_map_data=SimpleNamespace(name="test mission"),
    )
    monkeypatch.setattr(sim_export, "_RESULTS_DIR", str(tmp_path))

    saved_path = export_sim_setup(simulation)

    payload = json.loads(Path(saved_path).read_text(encoding="utf-8"))
    assert payload["report_type"] == "initial_setup"
    assert payload["mission_name"] == "test mission"
    assert payload["entities"][0] == {
        "entity_id": 1,
        "vehicle_type": "Ambulance",
        "position": [2, 2],
        "speed": {"tier": "medium", "cells_per_tick": 1},
        "fuel": {
            "capacity": 100.0,
            "available": 100.0,
            "consumption_per_cell": 2.0,
            "max_travel_distance_cells": 50,
            "range_assumes_normal_terrain": True,
        },
        "rescue_point": [5, 6],
        "checkpoint_id": 1,
        "distance_to_rescue_point_cells": 5.0,
        "estimated_fire_arrival_seconds": 22.86,
    }
    assert payload["entities"][1]["vehicle_type"] == second_vehicle.vehicle_type
    assert payload["entities"][1]["speed"] is None
    assert payload["entities"][1]["fuel"] is None
    assert payload["obstacles"] == [
        {
            "type": "Wall",
            "position": [4, 2],
            "blocking": True,
            "terrain_type": None,
        },
        {
            "type": "Water",
            "position": [5, 2],
            "blocking": False,
            "terrain_type": "water",
        },
    ]
    assert payload["fires"] == [{"position": [6, 2]}]
    assert payload["fire_spread_estimate"]["checkpoints"] == [
        {
            "checkpoint_id": 1,
            "position": [5, 6],
            "protected_from_fire_spread": False,
            "fire_arrival_scope": "checkpoint",
            "estimated_fire_arrival_seconds": 22.86,
        }
    ]


def test_fire_arrival_uses_forest_ignition_chance_and_protected_checkpoint_boundary(
    tmp_path, monkeypatch
):
    vehicle = Movable((0, 0, 255), 0, 0)
    vehicle.metrics = EntityMetrics(
        max_fuel=9,
        fuel=9,
        speed_tier="fast",
        objective_cell=(2, 0),
    )
    grid = Grid()
    grid.add_entity(vehicle)
    grid.add_entity(Forest(1, 0))
    grid.add_fire(0, 0)
    grid.objective_cells = {(2, 0)}
    simulation = SimpleNamespace(
        movables=[vehicle],
        grid=grid,
        source_map_data=None,
        timing=SimpleNamespace(fire_tick_ms=400),
    )
    monkeypatch.setattr(sim_export, "_RESULTS_DIR", str(tmp_path))

    payload = json.loads(
        Path(export_sim_setup(simulation)).read_text(encoding="utf-8")
    )

    assert payload["entities"][0]["speed"] == {
        "tier": "fast",
        "cells_per_tick": 2,
    }
    assert payload["entities"][0]["fuel"]["max_travel_distance_cells"] == 2
    checkpoint = payload["fire_spread_estimate"]["checkpoints"][0]
    assert checkpoint["protected_from_fire_spread"] is True
    assert checkpoint["fire_arrival_scope"] == "boundary"
    assert checkpoint["estimated_fire_arrival_seconds"] == 5.71


def test_setup_must_be_exported_before_planning_or_starting():
    simulation = SimpleNamespace(
        phase=PHASE_PLANNING,
        paused=False,
        setup_exported=False,
        export_initial_setup=Mock(),
        plan_selected_step=Mock(),
        start=Mock(),
    )
    simulation.export_initial_setup.side_effect = lambda: setattr(
        simulation, "setup_exported", True
    )
    handler = InputHandler(simulation)

    handler._handle_keydown(pygame.K_UP)
    handler._handle_keydown(pygame.K_RETURN)
    simulation.plan_selected_step.assert_not_called()
    simulation.start.assert_not_called()

    handler._handle_keydown(pygame.K_j)
    simulation.export_initial_setup.assert_called_once_with()
    handler._handle_keydown(pygame.K_UP)
    handler._handle_keydown(pygame.K_RETURN)

    simulation.plan_selected_step.assert_called_once_with(0, -1)
    simulation.start.assert_called_once_with()


def test_game_exports_setup_automatically_before_input(monkeypatch):
    game_module = importlib.import_module("grid_sim.game")
    calls = []
    simulation = SimpleNamespace(
        running=True,
        phase=PHASE_PLANNING,
        setup_exported=False,
        export_initial_setup=Mock(),
        update=lambda _now: None,
        requested_action=None,
    )

    def export_initial_setup():
        simulation.setup_exported = True
        calls.append("export")

    simulation.export_initial_setup.side_effect = export_initial_setup

    class FakeInputHandler:
        def __init__(self, _simulation):
            pass

        def handle_events(self, _events):
            assert simulation.setup_exported
            calls.append("input")
            simulation.running = False

        def handle_camera_movement(self):
            pass

    class FakeRenderer:
        def __init__(self, _window):
            pass

        def render(self, _simulation):
            pass

    monkeypatch.setattr(game_module.pygame, "init", lambda: None)
    monkeypatch.setattr(game_module.pygame.display, "set_mode", lambda _size: object())
    monkeypatch.setattr(game_module.pygame.display, "set_caption", lambda _caption: None)
    monkeypatch.setattr(game_module.pygame.display, "flip", lambda: None)
    monkeypatch.setattr(game_module.pygame, "quit", lambda: None)
    monkeypatch.setattr(game_module.pygame.event, "get", lambda: [])
    monkeypatch.setattr(game_module.pygame.time, "get_ticks", lambda: 0)
    monkeypatch.setattr(
        game_module.pygame.time, "Clock", lambda: SimpleNamespace(tick=lambda _fps: None)
    )
    monkeypatch.setattr(game_module, "InputHandler", FakeInputHandler)
    monkeypatch.setattr(game_module, "SimulationRenderer", FakeRenderer)

    game_module.game(simulation)

    assert calls == ["export", "input"]


def test_finishing_simulation_does_not_generate_json(tmp_path, monkeypatch):
    monkeypatch.setattr(sim_export, "_RESULTS_DIR", str(tmp_path))
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.movables = []
    simulation.stats = Mock()
    simulation.phase = PHASE_MOVING
    simulation.paused = False

    simulation._step_simulation()

    assert simulation.phase == PHASE_FINISHED
    simulation.stats.finalize.assert_called_once_with()
    assert list(tmp_path.iterdir()) == []
