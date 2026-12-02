# Dynamic Pathing, Asset Management, and COA Plans for Multidisciplinary United States Air Force Operations 

[![Python Quality & Tests](https://github.com/Aaron-Massey/CS4273-001-Fall2026-Capstone/actions/workflows/python-app.yml/badge.svg)](https://github.com/Aaron-Massey/CS4273-001-Fall2026-Capstone/actions/workflows/python-app.yml)

## Project Description

A simulation-based research project focused on autonomous and operator-assisted multi-agent path planning in dynamic environments. Initial mission scenarios include search and rescue and disaster response.

## Technologies Used

- **Python** - primary programming language
- **Pygame-ce** - grid-based simulation rendering and interaction
- **uv** - dependency and environment management
- **Pytest, Ruff, Mypy** - unit testing, linting/formatting, and static type checking
- **Visual Studio Code** - IDE

## Project Structure

```
├── .github/workflows/       # CI workflows (pytest, ruff, mypy, PR title lint)
├── src/
│   ├── main.py              # Standalone waypoint-following demo (pygame)
│   └── grid_sim/
│       ├── __init__.py
│       ├── __main__.py      # Application entry point (launcher, simulation, editor)
│       ├── astar.py         # A* pathfinding for raw grids and simulation Grid
│       ├── camera.py        # Viewport camera and panning/zoom controls
│       ├── checks.py        # Local runner for ruff, mypy, and pytest
│       ├── config.py        # Grid dimensions, colors, FPS
│       ├── entities.py      # Entity, Wall, Fire, Movable, Helicopter
│       ├── game.py          # Main simulation loop and phase management
│       ├── generation.py    # Procedural map/terrain generation
│       ├── grid.py          # Grid state, terrain queries, fire spread
│       ├── input_handler.py # Keyboard and mouse input handling
│       ├── launcher.py      # Start menu and map selection screen
│       ├── map_data.py      # Serializable map data models
│       ├── map_editor.py    # Interactive map editor
│       ├── map_runtime.py   # Runtime world builder from MapData
│       ├── map_storage.py   # Map save/load persistence
│       ├── metrics.py       # Fuel model, speed tiers, zone tracking, path cost
│       ├── phases.py        # Simulation phase definitions
│       ├── renderer.py      # Grid, HUD, and summary rendering
│       ├── sim_export.py    # Simulation result JSON export
│       ├── simulation.py    # SimulationManager state and turn execution
│       ├── stats.py         # Per-entity stat tracking and summary screen
│       ├── terrain.py       # Water, Barrier, Forest terrain types and multipliers
│       ├── vehicle_profiles.py # Per-vehicle terrain, fire, and proximity penalties
│       └── missions/        # Saved/built-in mission maps
├── tests/
│   ├── test_astar.py        # A* and vehicle penalty unit tests
│   └── test_helicopter.py   # Helicopter and map editor unit tests
├── pyproject.toml           # Project metadata, dependencies, and tool config
├── uv.lock                  # Locked dependency versions
└── user_manual.md           # User manual
```

## Current Features

**Simulation Phases**

The sim runs in three phases: Planning, Movement, and Finished.

- **Planning** — select entities by clicking, lay out paths with arrow keys, undo steps with Backspace, or clear with C
- **Movement** — entities execute planned paths step by step with live fuel and health tracking
- **Finished** — summary screen shows per-entity stats including steps, efficiency, fuel burned, fire damage taken, and zone completion

**Entity Metrics**

Each entity has randomized attributes assigned at spawn:
- Rescue vehicle type (ambulance, fire engine, brush truck, tanker, or search and rescue truck)
- Speed tier (slow / medium / fast) — controls fuel burn rate per step
- Fuel tank — limits total movement distance
- Proximity radius — detection range for nearby entities (visualized as a translucent circle during movement)
- Health — entities take damage from fire and are destroyed if health reaches zero

**Fire and Damage**

- Fire is tracked as a tile set on the grid and spreads outward each tick during movement
- Entities standing on a fire tile take direct damage; entities adjacent to fire take reduced damage
- Damage scales with consecutive ticks of exposure (up to 2x multiplier)
- Destroyed entities stop moving and are marked as incomplete in the summary
- Helicopters can fly through obstacles, are immune to fire damage, and complete routes without a destination objective

**Environment**

- Randomly generated walls and fire clusters on each run
- Start and destination zones are rendered as colored regions with labels

**Controls**

| Key        | Action                                       |
| ---------- | -------------------------------------------- |
| Click      | Select an entity                             |
| Arrow keys | Add a step to the selected entity's plan     |
| Backspace  | Undo last planned step                       |
| C          | Clear selected entity's plan                 |
| Enter      | Start simulation (from Planning or Finished) |
| Space      | Pause / resume                               |
| R          | Reset everything                             |
| ESC        | Quit (Main.py only)                          |

## Dependencies

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) (installs `numpy`, `perlin_numpy`, `pygame-ce`, `pytest`, `ruff`, `mypy`, and `pre-commit` from `pyproject.toml` / `uv.lock`)

## Setup

```bash
# Clone the repository
git clone https://github.com/Aaron-Massey/CS4273-001-Fall2026-Capstone.git
cd CS4273-001-Fall2026-Capstone

# Install runtime dependencies only
uv sync --no-dev

# Or include dev tools (pytest, ruff, mypy, pre-commit)
uv sync --dev
```

## Running the Simulation

```bash
# Grid simulation (launcher, simulation, and map editor)
uv run grid_sim

# Standalone waypoint demo
uv run waypoint_demo
```

## Running Tests

```bash
uv run pytest -v
```

Tests cover: straight-line pathfinding, obstacle avoidance, unreachable goal handling, and dynamic replanning when new obstacles are introduced mid-run.

## Running Quality Checks

Run `ruff` (lint and format), `mypy`, and `pytest` together with:

```bash
uv run check
```

Optional flags:

- `uv run check --fix`: auto-fix `ruff` lint issues and format files
- `uv run check --fast`: skip `pytest` and run only `ruff` and `mypy`
- `uv run check -x` (or `--fail-fast`): stop after the first failing check

## Long-Term Goals

1. Integrate autonomous A* path planning into the grid simulation
2. Develop collaborative multi-agent strategies
3. Expand mission scenarios (search and rescue, disaster response)
4. Add dynamic terrain modifiers (weather, fire zones) to the movement cost model
5. Implement json database in order to allow for autonomous COAs
6. Improve readability by adding a user manual 

## Timeline

### Sprint 1 - Debugging/Workflow:

Focusing on locating bugs and organizing a constructive workflow for us to effectively work on our codebase

### Sprint 2 - Expanding Map and Game Balance

Focusing on expanding the grid simulation and balancing the different vehicles/properties of the game

### Sprint 3 - Helicopter and its features

Add a helicopter entity and add its features into the simulation

### Sprint 4 - Pathfinding, JSON Export, and Quality Tooling

Implement A* pathfinding with vehicle penalty profiles, JSON setup/result exports, camera/window improvements, and automated CI/local quality checks


## Contributors

Joshua Robinson - Product Owner  
Kade DuBois - Sprint Master 1  
Terriauna James - Sprint Master 2  
Emily Peterson - Sprint Master 3  
Aaron Massey - Quality Assurance / Sprint Master 4  
Bryan McLaughlin - Client/Mentor  
