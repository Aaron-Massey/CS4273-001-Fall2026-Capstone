#!/usr/bin/env python3
import sys

import pygame

# Window, timing, and color settings for the prototype.
WIDTH = 1000
HEIGHT = 600
FPS = 60

BG_COLOR = (20, 20, 28)
PATH_COLOR = (120, 120, 160)
WAYPOINT_COLOR = (180, 180, 220)
ENDPOINT_COLOR = (90, 220, 140)

ENTITY_COLOR = (240, 120, 120)
TARGET_COLOR = (255, 220, 120)

ENTITY_RADIUS = 14
ENTITY_SPEED_PX_PER_SEC = 220.0  # Movement speed in pixels per second.


# Convert numeric coordinates into Pygame vectors used by the movement code.
def vec2(x, y) -> pygame.Vector2:
    return pygame.Vector2(float(x), float(y))


def move_toward(
    current: pygame.Vector2, target: pygame.Vector2, max_step: float
) -> pygame.Vector2:
    """
    Move current toward target by at most max_step (in pixels).
    Returns the new position.
    """
    # Move directly to the target when the remaining distance fits in this frame.
    to_target = target - current
    dist = to_target.length()

    if dist <= max_step or dist == 0:
        return target

    return current + to_target.normalize() * max_step


# Run the waypoint movement demo and its Pygame event/render loop.
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("GAME OF THE YEAR 2027")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont(None, 24)

    # The entity follows this fixed sequence of grid-independent screen coordinates.
    path = [
        vec2(120, 450),
        vec2(200, 180),
        vec2(420, 160),
        vec2(650, 260),
        vec2(820, 120),
        vec2(880, 420),  # end point
    ]

    start_pos = path[0]
    end_pos = path[-1]

    entity_pos = start_pos.copy()
    waypoint_index = 1  # Index of the next waypoint to reach.

    paused = False
    finished = False

    running = True
    while running:
        # Convert Pygame's frame duration from milliseconds to seconds for movement.
        dt = clock.tick(FPS) / 1000.0  # Seconds since last frame

        # Process window and keyboard events before updating the entity.
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            # Keyboard shortcuts control the prototype's lifecycle.
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_r:
                    # Restore the entity and all state flags to the initial waypoint.
                    entity_pos = start_pos.copy()
                    waypoint_index = 1
                    paused = False
                    finished = False

        # Advance toward the current waypoint only while the demo is active.
        if not paused and not finished:
            target = path[waypoint_index]
            step = ENTITY_SPEED_PX_PER_SEC * dt
            entity_pos = move_toward(entity_pos, target, step)

            # Advance to the next waypoint, or mark the path complete at the endpoint.
            if entity_pos == target:
                if waypoint_index < len(path) - 1:
                    waypoint_index += 1
                else:
                    finished = True

        # Redraw the entire frame from the current simulation state.
        screen.fill(BG_COLOR)

        # Draw the fixed route behind all entities and markers.
        pygame.draw.lines(screen, PATH_COLOR, False, [(p.x, p.y) for p in path], 4)

        # Draw regular waypoints and use a distinct marker for the final destination.
        for i, p in enumerate(path):
            if i == len(path) - 1:
                pygame.draw.circle(screen, ENDPOINT_COLOR, (int(p.x), int(p.y)), 10)
            else:
                pygame.draw.circle(screen, WAYPOINT_COLOR, (int(p.x), int(p.y)), 8)

        # Outline the waypoint currently being pursued until the route is complete.
        if not finished:
            t = path[waypoint_index]
            pygame.draw.circle(screen, TARGET_COLOR, (int(t.x), int(t.y)), 14, 2)

        # Draw the moving entity on top of the route and terrain markers.
        pygame.draw.circle(
            screen, ENTITY_COLOR, (int(entity_pos.x), int(entity_pos.y)), ENTITY_RADIUS
        )

        # Display status, progress, destination coordinates, and available controls.
        status = "PAUSED" if paused else ("FINISHED" if finished else "RUNNING")
        hud_lines = [
            f"Status: {status}",
            f"Waypoint: {waypoint_index}/{len(path) - 1}   (End: {int(end_pos.x)}, {int(end_pos.y)})",
            "Controls: SPACE = pause/resume, R = reset, ESC = quit",
        ]
        y = 10
        for line in hud_lines:
            surf = font.render(line, True, (230, 230, 240))
            screen.blit(surf, (10, y))
            y += 22

        pygame.display.flip()

    # Release Pygame resources before terminating the prototype process.
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
