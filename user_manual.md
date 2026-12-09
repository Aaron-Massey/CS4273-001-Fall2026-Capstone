# SWORD User Manual

SWORD is a grid-based, Pygame simulation for planning unit routes through terrain and fire hazards. Start at the launcher to run a randomized scenario, load or edit a custom mission, or build a map of your own.

## Requirements and Setup

- Windows, macOS, or Linux with Python 3.10 through 3.14
- [uv](https://docs.astral.sh/uv/) for environment and dependency management
- A desktop session capable of opening a Pygame window

From the repository root (the folder containing `pyproject.toml`), run:

```powershell
uv sync
uv run grid_sim
```

`uv sync` creates or updates the project environment and installs the application and its dependencies. `uv run grid_sim` opens the launcher (pass `--dev` to enable dev-mode debug prints). If the environment is already active and the project is installed, `grid_sim` or `python -m grid_sim` can also launch it. Pre-built standalone executables for Windows, macOS, and Linux are also available on GitHub Releases.

To run the project tests or full quality checks:

```powershell
uv run pytest -v
uv run check
```

## Launcher

Click **User manual** in the top bar to read this guide in the launcher. Scroll with the mouse wheel, arrow keys, or Page Up/Page Down; click Close or press Escape to return. The top tabs provide four entry points:

- **Randomized Sim** creates a new randomly generated map and opens planning.
- **Custom Missions** lists saved and included mission maps. Click a mission card to preview it, then click **Launch mission** to run it. **Edit mission** opens that mission in the editor; **Delete mission** opens a confirmation before deleting its saved JSON file.
- **Map Editor** opens the map editor. The editor starts with a basic map when no map is already open.
- **Quit** closes the application.

Click a tab to select it. The Left and Right arrow keys change tabs; Up and Down, or the mouse wheel, scroll the mission list. Press Enter to activate the selected Randomized Sim or Map Editor tab. Press Escape to exit the launcher.

## Planning and Running a Simulation

When the simulation opens, it automatically saves the current setup JSON to `src/sim_results/` before accepting route-planning input. It includes each rescue vehicle's type and position, its assigned rescue point and straight-line distance, map obstacles, and current fire locations. Once saved, you can edit routes and run the simulation as usual. If the automatic save fails, the screen displays the error and **J** retries the export.

The simulation board is a 60 by 45 grid (with a scrollable camera viewport). In the **Planning** phase, each movable unit has a colored route and a marked objective. Click a unit to select it, then use the arrow keys to add one grid cell at a time to its route. Routes cannot be planned through blocking walls or barriers or beyond the edge of the board. The information panel shows the selected unit's speed tier, fuel, proximity radius, planned steps, estimated fuel cost, and objective.

| Input | Action |
| --- | --- |
| W, A, S, D | Move the camera |
| Mouse wheel over the sidebar | Scroll vehicle details |
| Left-click a planned helicopter path tile | Toggle a water drop at that tile |
| J | Retry setup JSON export if the automatic save fails |
| Left-click a unit | Select that unit for route planning |
| Arrow keys | Add one step to the selected unit's route |
| Backspace | Undo the last planned step |
| C | Clear the selected unit's route |
| Enter | Start execution after setup export |
| Space | Toggle pause |
| R | Reset the current map and simulation |
| Escape or B | Return to the previous screen |
| Click **Back to launcher/editor** | Return to the displayed destination |

While units move, the panel shows fuel, health, fire exposure, and objective progress. Space pauses or resumes execution. If all planned routes finish, units run out of fuel, units are destroyed, or a vehicle collision occurs, the simulation enters the **Finished** phase and displays a summary. Press Enter to run the same scenario again, or R to reset it. Use the Back button, Escape, or B to leave.

## Map Editor

The editor lets you paint terrain, hazards, units, objectives, and rectangular zones onto the grid. Choose a tool by clicking it in the sidebar or pressing its number. Left-click to paint; right-click erases the cell. You can drag to paint with the selected non-zone tool. For either zone tool, click two opposite corners to define the rectangle.

| Key | Tool | Purpose |
| --- | --- | --- |
| 1 | Wall | Place an impassable wall |
| 2 | Water | Place a water tile |
| 3 | Forest | Place a forest tile |
| 4 | Barrier | Place an impassable barrier |
| 5 | Fire | Place an initial fire tile |
| 6 | Movable | Place a unit spawn point |
| 7 | Objective | Mark a specific objective cell |
| 8 | Start zone | Set the unit starting region |
| 9 | Dest zone | Set the destination region |
| 0 | Erase | Remove terrain, fire, unit, or objective from a cell |
| H | Helicopter | Place a helicopter spawn point |

Editor actions:

- **Save** or S opens a dialog. Enter a required title and an optional description of up to 50 words, then submit. New missions are saved as JSON under `src/grid_sim/missions/`; saving an existing mission updates its file.
- **Blank** or N replaces the current map with a fresh default map, including default zones, units, and objectives. This does not prompt before replacing the current unsaved map.
- **Test** or T starts a simulation using the map as currently edited. Returning from the test brings you back to the editor.
- **Back to launcher**, Escape, or B leaves the editor.

The included missions, **Pine Ridge Wildfire Response** and **The Ring of Fire**, are available from Custom Missions.

## Terrain, Fire, and Unit Metrics

- **Walls and barriers** block unit movement. A route may still be blocked during execution if another unit occupies its next cell.
- **Water and forest** are passable terrain. In the current simulation, terrain-specific fuel modifiers and forest concealment are not applied to movement or detection; route cost estimates use the unit's speed tier only.
- **Fire** spreads to neighboring cells during execution. A unit standing on fire takes direct damage; a unit beside fire takes less damage. Repeated exposure increases damage, and an exposed unit is destroyed when its health reaches zero.
- **Helicopters** are always labeled “Helicopter,” use the fastest speed tier, and have a 400-unit fuel capacity. They can fly over walls, barriers, and ground vehicles (avoiding other helicopters), are immune to fire damage, and have no destination objective; completing their planned route counts as a completed path. When flying over a Water tile, a Helicopter picks up water and can drop it on marked path tiles to extinguish and fireproof a 3x3 area.
- **Speed tier and fuel** are assigned to units. The tier determines fuel consumed for each successful movement step; units that cannot pay for a step stop. The planning panel's estimated cost is based on route length and that per-step fuel rate.
- **Proximity radius** is shown as a circle while units are moving. Units detected within that radius are tracked in the metrics.
- **Objective cells** are highlighted on the board inside 3x3 objective zones and assigned to individual ground units when available. Reaching an assigned objective is reported as mission success.

The randomized scenario generates a new layout with vehicle destinations scattered around the map and validates via A* that every ground unit has a reachable, fuel-feasible, and fire-survivable route. Resetting or rerunning the current scenario restores its original layout and initial fire positions.

## Results and Saved Data

The initial-setup JSON is saved automatically before planning begins. No JSON is generated after the run. When a run finishes, the board summary reports planned and completed steps, blocked moves, route efficiency, start/end positions, remaining health, fire damage, speed, fuel use, movement cost, proximity, and objective status.

Custom mission maps are JSON files in `src/grid_sim/missions/`. Deleting a mission from the launcher removes its saved file.

## Troubleshooting

- **`grid_sim` is not recognized:** Run it through `uv run grid_sim` from the repository root after `uv sync`.
- **The window does not open:** Run the application in a desktop session with a working display; Pygame cannot show its interface in a headless terminal.
- **A unit does not reach its objective:** Check that its planned route reaches its highlighted objective cell, is not blocked by terrain or another unit, and is short enough for its available fuel.
