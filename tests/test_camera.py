from collections import defaultdict

import pygame

from grid_sim.camera import Camera
from grid_sim.config import MAP_HEIGHT, MAP_WIDTH, WINDOW_HEIGHT, WINDOW_WIDTH
from grid_sim.entities import Helicopter, Movable, Wall
from grid_sim.grid import Grid
from grid_sim.input_handler import InputHandler
from grid_sim.metrics import EntityMetrics
from grid_sim.phases import PHASE_PLANNING
from grid_sim.simulation import SimulationManager


# Helper function
def _create_planning_simulation():
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.grid = Grid()
    simulation.camera = Camera()

    movable = Movable((0, 0, 255), 1, 1)
    movable.metrics = EntityMetrics(objective_cell=(3, 1))
    movable.selected = True

    simulation.movables = [movable]
    simulation.grid.add_entity(movable)

    simulation.camera.move(50, 50)

    return simulation, movable


# Test that the camera starts at the correct initial position which is 0,0
def test_camera_initial_position():
    camera = Camera()
    assert camera.x == 0
    assert camera.y == 0


# Check the cameras horizontal movement
def test_camera_horizontal_movement():
    camera = Camera()
    # Move the camera 50 pixels to the right
    camera.move(50, 0)
    # Check
    assert (camera.x, camera.y) == (50, 0)
    # Move the camera 20 pixels to the left
    camera.move(-20, 0)
    # Check (50-20=30)
    assert (camera.x, camera.y) == (30, 0)


# Check the cameras vertical movement
def test_camera_vertical_movement():
    camera = Camera()
    # Move the camera 50 pixels down
    camera.move(0, 50)
    # Check
    assert (camera.x, camera.y) == (0, 50)
    # Move the camera 20 pixels up
    camera.move(0, -20)
    # Check (50-20=30)
    assert (camera.x, camera.y) == (0, 30)


# Check the cameras diagonal movement
def test_camera_diagonal_movement():
    camera = Camera()
    # Move the camera 30 pixels to the right and 40 pixels down at the same time
    camera.move(30, 40)
    # Check
    assert (camera.x, camera.y) == (30, 40)


# Check that the camera stays within bounds


def test_camera_min_bounds():
    camera = Camera()
    # minimum x bounds
    camera.move(50, 50)
    camera.move(-100, 0)
    assert (camera.x, camera.y) == (0, 50)

    # minimum y bounds
    camera.move(50, 50)
    camera.move(0, -200)
    assert (camera.x, camera.y) == (50, 0)

    # minimum x & y bounds
    camera.move(50, 50)
    camera.move(-200, -200)
    assert (camera.x, camera.y) == (0, 0)


def test_camera_max_bounds():
    camera = Camera()
    max_x = max(0, MAP_WIDTH - WINDOW_WIDTH)
    max_y = max(0, MAP_HEIGHT - WINDOW_HEIGHT)

    # check max x bound
    camera.move(MAP_WIDTH, 0)
    assert (camera.x, camera.y) == (max_x, 0)

    # check max y bound
    camera.reset()
    camera.move(0, MAP_HEIGHT)
    assert (camera.x, camera.y) == (0, max_y)

    # Check both x & y max bounds
    camera.reset()
    camera.move(MAP_WIDTH, MAP_HEIGHT)
    assert (camera.x, camera.y) == (max_x, max_y)


# Check if the camera goes back to initial position after movement
def test_camera_reset():
    camera = Camera()
    camera.move(50, 50)
    assert (camera.x, camera.y) == (50, 50)
    camera.reset()
    assert (camera.x, camera.y) == (0, 0)


def test_continuous_camera_movement(monkeypatch):
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.camera = Camera()
    input_handler = InputHandler(simulation)

    # Simulate holding down the D key
    keys = defaultdict(bool)
    keys[pygame.K_d] = True

    monkeypatch.setattr(pygame.key, "get_pressed", lambda: keys)

    # Simulate three frames of continuous movement
    input_handler.handle_camera_movement()
    assert (simulation.camera.x, simulation.camera.y) == (3, 0)
    input_handler.handle_camera_movement()
    assert (simulation.camera.x, simulation.camera.y) == (6, 0)
    input_handler.handle_camera_movement()
    assert (simulation.camera.x, simulation.camera.y) == (9, 0)


def test_camera_stops_when_keys_released(monkeypatch):
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.camera = Camera()
    input_handler = InputHandler(simulation)

    keys = defaultdict(bool)
    keys[pygame.K_d] = True

    monkeypatch.setattr(pygame.key, "get_pressed", lambda: keys)

    input_handler.handle_camera_movement()
    assert (simulation.camera.x, simulation.camera.y) == (3, 0)
    # Simulate releasing the D key.
    keys[pygame.K_d] = False
    input_handler.handle_camera_movement()
    assert (simulation.camera.x, simulation.camera.y) == (3, 0)


def test_camera_diagonal_keyboard_movement(monkeypatch):
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.camera = Camera()
    input_handler = InputHandler(simulation)

    # Simulate holding S and D simultaneously.
    keys = defaultdict(bool)
    keys[pygame.K_s] = True
    keys[pygame.K_d] = True

    monkeypatch.setattr(pygame.key, "get_pressed", lambda: keys)

    input_handler.handle_camera_movement()
    assert (simulation.camera.x, simulation.camera.y) == (3, 3)


def test_camera_opposite_keys_cancel(monkeypatch):
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.camera = Camera()
    input_handler = InputHandler(simulation)

    simulation.camera.move(50, 50)

    keys = defaultdict(bool)
    monkeypatch.setattr(pygame.key, "get_pressed", lambda: keys)

    # check that opposite horizontal directions cancel
    keys[pygame.K_a] = True
    keys[pygame.K_d] = True
    input_handler.handle_camera_movement()
    assert (simulation.camera.x, simulation.camera.y) == (50, 50)

    # release the horizontal keys
    keys[pygame.K_a] = False
    keys[pygame.K_d] = False

    # check that opposite vertical directions cancel
    keys[pygame.K_w] = True
    keys[pygame.K_s] = True
    input_handler.handle_camera_movement()
    assert (simulation.camera.x, simulation.camera.y) == (50, 50)

    # check that all four cancel
    keys[pygame.K_a] = True
    keys[pygame.K_d] = True
    input_handler.handle_camera_movement()
    assert (simulation.camera.x, simulation.camera.y) == (50, 50)


def test_camera_resets_on_plan_completion():
    simulation, movable = _create_planning_simulation()

    # Plan the first step without reaching the objective.
    simulation.plan_selected_step(1, 0)
    assert not movable.is_plan_complete()
    assert (simulation.camera.x, simulation.camera.y) == (50, 50)

    # Plan the final step to the assigned objective.
    simulation.plan_selected_step(1, 0)
    assert movable.is_plan_complete()
    assert (simulation.camera.x, simulation.camera.y) == (0, 0)


def test_invalid_plan_step_does_not_reset_camera():
    simulation, movable = _create_planning_simulation()

    # Place an obstacle in the vehicle's planned direction.
    simulation.grid.add_entity(Wall(2, 1))

    simulation.plan_selected_step(1, 0)
    assert movable.planned_cells == []
    assert (simulation.camera.x, simulation.camera.y) == (50, 50)


def test_completed_plan_does_not_reset_camera_again():
    simulation, movable = _create_planning_simulation()

    # Complete the planned route.
    simulation.plan_selected_step(1, 0)
    simulation.plan_selected_step(1, 0)
    assert movable.is_plan_complete()
    assert (simulation.camera.x, simulation.camera.y) == (0, 0)

    # Scroll away from the starting position again.
    simulation.camera.move(50, 50)

    # Attempt to extend the completed route.
    simulation.plan_selected_step(1, 0)
    assert movable.plan_cursor_x == 3
    assert movable.plan_cursor_y == 1
    assert (simulation.camera.x, simulation.camera.y) == (50, 50)


def test_helicopter_planning_does_not_reset_camera():
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.grid = Grid()
    simulation.camera = Camera()

    # Create and select a helicopter at grid position (1, 1).
    helicopter = Helicopter((0, 170, 100), 1, 1)
    helicopter.selected = True

    # Add the helicopter to the simulation and grid.
    simulation.movables = [helicopter]
    simulation.grid.add_entity(helicopter)

    simulation.camera.move(50, 50)

    simulation.plan_selected_step(1, 0)

    # Verify that the planning step was successfully added.
    assert helicopter.planned_cells == [(2, 1)]
    # Helicopters do not require an assigned destination.
    assert not helicopter.is_plan_complete()
    # Verify that the camera remains in its current position.
    assert (simulation.camera.x, simulation.camera.y) == (50, 50)


# For camera jump bug
def test_camera_does_not_jump_on_initial_keypress(monkeypatch):

    # Initialize the simulation state and camera
    simulation = SimulationManager.__new__(SimulationManager)
    simulation.camera = Camera()
    simulation.phase = PHASE_PLANNING
    simulation.paused = False
    simulation.setup_exported = True
    input_handler = InputHandler(simulation)

    # Simulate holding down the D key
    keys = defaultdict(bool)
    keys[pygame.K_d] = True

    monkeypatch.setattr(pygame.key, "get_pressed", lambda: keys)

    # Simulate the initial keypress event
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d)
    input_handler.handle_events([event])

    # Simulate continuous movement during the same frame
    input_handler.handle_camera_movement()

    # Verify that the camera only moves 3 pixels
    assert (simulation.camera.x, simulation.camera.y) == (3, 0)
