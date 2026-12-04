# Each grid cell is drawn as a square of this many pixels.
CELL_SIZE = 20

# Total dimensions of the simulation map.
GRID_WIDTH = 60
GRID_HEIGHT = 45

# Number of cells visible within the simulation window
VIEWPORT_WIDTH = 50
VIEWPORT_HEIGHT = 35

# Full map dimensions in pixels
MAP_WIDTH = GRID_WIDTH * CELL_SIZE
MAP_HEIGHT = GRID_HEIGHT * CELL_SIZE

# The visible play area dimensions
WINDOW_WIDTH = CELL_SIZE * VIEWPORT_WIDTH
WINDOW_HEIGHT = CELL_SIZE * VIEWPORT_HEIGHT

# The HUD panel sits beside the simulation board, so the full app window is wider.
HUD_PANEL_WIDTH = 360
APP_WINDOW_WIDTH = WINDOW_WIDTH + HUD_PANEL_WIDTH
APP_WINDOW_HEIGHT = WINDOW_HEIGHT

# Visual theme for the grid and overall background.
GRID_COLOR = (0, 0, 0)
BG_COLOR = (19, 109, 21)

# Colors used throughout the side control panel.
PANEL_BG_COLOR = (24, 28, 34)
PANEL_DIVIDER_COLOR = (60, 68, 78)
PANEL_TEXT_COLOR = (235, 235, 235)
PANEL_ACCENT_COLOR = (170, 220, 255)
PANEL_MUTED_TEXT_COLOR = (160, 168, 180)
BUTTON_BG_COLOR = (46, 55, 66)
BUTTON_HOVER_COLOR = (63, 74, 88)
BUTTON_TEXT_COLOR = (245, 245, 245)

# Layout spacing and the default back button rectangle inside the HUD panel.
PANEL_INNER_PADDING = 12
BACK_BUTTON_RECT = (
    WINDOW_WIDTH + PANEL_INNER_PADDING,
    APP_WINDOW_HEIGHT - 48,
    HUD_PANEL_WIDTH - PANEL_INNER_PADDING * 2,
    36,
)

# Target frame rate for the simulation loop.
FPS = 60

# Render Z-levels from bottom to top so overlapping tiles never flash.
RENDER_Z_LEVELS: dict[str, int] = {
    "objective_cell": 5,
    "Water": 10,
    "Forest": 10,
    "Wall": 20,
    "Barrier": 20,
    "Fire": 30,
    "fire_tile": 30,
    "zone": 35,
    "Movable": 40,
    "Helicopter": 50,
    "planning_cursor": 60,
    "proximity_overlay": 70,
    "zone_label": 80,
    "stats_overlay": 90,
}
