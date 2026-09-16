# Each grid cell is drawn as a square of this many pixels.
CELL_SIZE = 20

# The simulation board is a fixed-size grid of 30x30 tiles.
GRID_WIDTH = 30
GRID_HEIGHT = 30

# The play area dimensions are derived from the cell size and grid dimensions.
WINDOW_WIDTH = CELL_SIZE * GRID_WIDTH
WINDOW_HEIGHT = CELL_SIZE * GRID_HEIGHT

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
