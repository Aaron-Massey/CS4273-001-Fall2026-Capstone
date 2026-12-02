from .config import MAP_HEIGHT, MAP_WIDTH, WINDOW_HEIGHT, WINDOW_WIDTH


class Camera:
    # Tracks which portion of the map is currently visible
    def __init__(self):
        # Start the camera at top-left corner of the map
        self.x = 0
        self.y = 0

    def move(self, dx, dy):
        # Calculate how far the camera can scroll in each direction
        max_x = max(0, MAP_WIDTH - WINDOW_WIDTH)
        max_y = max(0, MAP_HEIGHT - WINDOW_HEIGHT)

        # Update the camera position without allowing it to leave the map boundaries
        self.x = max(0, min(self.x + dx, max_x))
        self.y = max(0, min(self.y + dy, max_y))

    def reset(self):
        # Return the camera to its original position
        self.x = 0
        self.y = 0
