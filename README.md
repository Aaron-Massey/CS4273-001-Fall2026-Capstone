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
├── .github/workflows/       # CI & release workflows (pytest, ruff, mypy, PR lint, multi-platform builds)
├── src/
│   ├── main.py              # Standalone waypoint-following demo (pygame)
│   └── grid_sim/
│       ├── __init__.py
│       ├── __main__.py      # Application entry point (--dev flag, launcher, simulation, editor)
│       ├── astar.py         # A* pathfinding, fuel cost, and fire-survival checks
│       ├── camera.py        # Viewport camera and panning controls
│       ├── checks.py        # Local runner for ruff, mypy, and pytest
│       ├── config.py        # Grid dimensions, colors, render Z-levels, FPS
│       ├── dev_mode.py      # Dev mode debug logging, inspection, and visual overlays
│       ├── display.py       # Resizable viewport scaling and mouse coordinate mapping
│       ├── entities.py      # Entity, Wall, Fire, Movable, Helicopter
│       ├── game.py          # Main simulation loop and phase management
│       ├── generation.py    # Procedural map generation and MapValidator strategies
│       ├── grid.py          # Grid state, terrain queries, fire spread
│       ├── input_handler.py # Keyboard and mouse input handling
│       ├── launcher.py      # Start menu and map selection screen
│       ├── launcher_theme.py # Launcher light/dark theme palettes
│       ├── manual_view.py   # In-app user manual viewer
│       ├── map_data.py      # Serializable map data models
│       ├── map_editor.py    # Interactive map editor
│       ├── map_runtime.py   # Runtime world builder from MapData
│       ├── map_storage.py   # Map save/load persistence
│       ├── metrics.py       # Fuel model, speed tiers, zone tracking, path cost
│       ├── phases.py        # Simulation phase definitions
│       ├── renderer.py      # Z-level sorted grid, HUD, and summary rendering
│       ├── sim_export.py    # Simulation result JSON export
│       ├── simulation.py    # SimulationManager state and turn execution
│       ├── stats.py         # Per-entity stat tracking and summary screen
│       ├── terrain.py       # Water, Barrier, Forest terrain types and multipliers
│       ├── vehicle_profiles.py # Per-vehicle terrain, fire, and proximity penalties
│       └── missions/        # Saved/built-in mission maps
├── tests/                   # Unit test suite (A*, camera, dev mode, display, generation, entities, etc.)
├── pyproject.toml           # Project metadata, dependencies, and tool config
├── uv.lock                  # Locked dependency versions
└── user_manual.md           # User manual
```

## Current Features

**Simulation Phases**

The sim runs in three phases: Planning, Movement, and Finished.

- **Planning**: select entities by clicking, lay out paths with arrow keys, undo steps with Backspace, or clear with C (click planned Helicopter tiles to toggle water drops)
- **Movement**: entities execute planned paths step by step with live fuel, health, and collision checks
- **Finished**: summary screen shows per-entity stats including steps, efficiency, fuel burned, fire damage taken, collisions, and zone completion

**Entity Metrics**

Each entity has randomized attributes assigned at spawn:
- Rescue vehicle type (ambulance, fire engine, brush truck, tanker, or search and rescue truck)
- Speed tier (slow / medium / fast): controls fuel burn rate per step
- Fuel tank: limits total movement distance
- Proximity radius: detection range for nearby entities (visualized as a translucent circle during movement)
- Health: entities take damage from fire and are destroyed if health reaches zero

**Fire and Damage**

- Fire is tracked as a tile set on the grid and spreads outward each tick during movement
- Entities standing on a fire tile take direct damage; entities adjacent to fire take reduced damage
- Damage scales with consecutive ticks of exposure (up to 2x multiplier)
- Destroyed entities stop moving and are marked as incomplete in the summary
- Helicopters can fly over obstacles and ground vehicles, are immune to fire damage, can pick up water over Water tiles and drop it on marked path tiles to extinguish and protect a 3x3 area, and complete routes without a destination objective

**Environment**

- Randomly generated walls, water, forest, barriers, and fire clusters on each run
- Randomized maps scatter per-vehicle 3x3 objective zones across the map and validate A* reachability, fuel feasibility, and fire survival before starting
- Start and objective zones are rendered as colored regions with outlined labels

**Controls**

| Key / Input | Action |
| --- | --- |
| Click unit | Select an entity |
| Click Helicopter path tile | Toggle a water drop at that tile |
| Arrow keys | Add a step to the selected entity's plan |
| W, A, S, D | Move the camera |
| Backspace | Undo last planned step |
| C | Clear selected entity's plan |
| J | Retry setup JSON export if initial save fails |
| Enter | Start simulation (from Planning or Finished) |
| Space | Pause / resume |
| R | Reset everything |
| Esc / B | Return to launcher or map editor (Esc quits `main.py`) |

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

# Enable dev mode (debug prints and visual overlay helpers)
uv run grid_sim --dev

# Standalone waypoint demo
uv run waypoint_demo
```

Pre-built 64-bit desktop executables for Windows (`x64`, `ARM64`), macOS (`x64`, `ARM64`), and Linux (`x64`, `ARM64`) are also attached to published GitHub Releases via `.github/workflows/release.yml`.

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
