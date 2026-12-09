"""Desktop launcher for randomized simulations, saved missions and the editor."""

import sys
from pathlib import Path

import pygame

from .config import FPS, WINDOW_HEIGHT, WINDOW_WIDTH
from .display import ScaledDisplay, get_mouse_pos
from .launcher_theme import DARK, LIGHT
from .manual_view import draw_manual
from .map_data import MapData
from .map_storage import (
    delete_custom_mission,
    list_custom_missions,
    load_custom_mission,
)
from .renderer import SimulationRenderer
from .simulation import SimulationManager

TAB_H = 68
PANEL_W = 340
TOTAL_W = PANEL_W + WINDOW_WIDTH
TOTAL_H = TAB_H + WINDOW_HEIGHT
TABS = [
    ("Randomized sim", "simulation"),
    ("Custom missions", "missions"),
    ("Map editor", "editor"),
    ("Quit", "quit"),
]
_dark_mode = True


def _user_manual_path() -> Path:
    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base_dir / "user_manual.md"


class LauncherState:
    def __init__(self):
        self.selected = 0
        self.scroll_y = 0
        self.selected_mission_path = None
        self.preview_cache = {}
        self.preview_sim = _make_preview_surface(SimulationManager())
        self.preview_editor = None
        self.missions = list_custom_missions()
        self.pending_delete = None
        self.error = ""
        self.max_scroll = 0
        self.buttons = []
        self.dark = _dark_mode
        self.manual_open = False
        self.manual_scroll = 0
        self.manual_max = 0
        try:
            self.manual_text = _user_manual_path().read_text(encoding="utf-8")
        except OSError as exc:
            self.manual_text = f"Unable to open user_manual.md: {exc}"

    @property
    def theme(self):
        return DARK if self.dark else LIGHT

    def select_tab(self, index):
        self.selected = index
        self.scroll_y = 0
        self.pending_delete = None
        self.error = ""


def _make_preview_surface(simulation):
    surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
    SimulationRenderer(surface).render(simulation)
    return surface


def _get_preview_for_map(state, map_data, cache_key):
    if cache_key not in state.preview_cache:
        state.preview_cache[cache_key] = _make_preview_surface(
            SimulationManager(map_data)
        )
    return state.preview_cache[cache_key]


def _font(size, bold=False):
    return pygame.font.SysFont("segoeui,arial,dejavusans", size, bold=bold)


def _text(window, font, text, color, x, y, width=None):
    if width is not None and font.size(text)[0] > width:
        while text and font.size(text + "...")[0] > width:
            text = text[:-1]
        text += "..."
    window.blit(font.render(text, True, color), (x, y))


def _wrap_text(font, text, max_width):
    lines = []
    current = ""
    for word in text.split():
        candidate = (current + " " + word).strip()
        if current and font.size(candidate)[0] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _paragraph(window, font, text, color, x, y, width):
    for line in _wrap_text(font, text, width):
        _text(window, font, line, color, x, y, width)
        y += font.get_linesize() + 5
    return y


def _button(
    window,
    state,
    font,
    rect,
    label,
    command,
    *,
    primary=False,
    active=False,
    danger=False,
    clip=None,
):
    t = state.theme
    hover = rect.collidepoint(get_mouse_pos())
    fill = t.accent if primary else t.hover if hover or active else t.card
    color = t.background if primary else t.danger if danger else t.text
    pygame.draw.rect(window, fill, rect, border_radius=8)
    if not primary:
        pygame.draw.rect(
            window, t.accent if active else t.border, rect, 1, border_radius=8
        )
    image = font.render(label, True, color)
    window.blit(image, image.get_rect(center=rect.center))
    hit = rect.clip(clip) if clip is not None else rect
    if hit.width and hit.height:
        state.buttons.append((hit, command))


def _get_tab_rects():
    # Inputs: None. Purpose: Share navigation layout. Returns: tab hitboxes.
    return [pygame.Rect(220 + i * 164, 15, 154, 38) for i in range(len(TABS))]


def _draw_header(window, state, fonts):
    t = state.theme
    pygame.draw.rect(window, t.panel, (0, 0, TOTAL_W, TAB_H))
    pygame.draw.line(window, t.border, (0, TAB_H - 1), (TOTAL_W, TAB_H - 1))
    _text(window, fonts["title"], "SWORD", t.text, 22, 10)
    _text(window, fonts["small"], "SIMULATION PLATFORM", t.muted, 23, 40)
    for i, rect in enumerate(_get_tab_rects()):
        _button(
            window,
            state,
            fonts["body"],
            rect,
            TABS[i][0],
            ("tab", i),
            active=i == state.selected,
        )
    _button(
        window,
        state,
        fonts["body"],
        pygame.Rect(TOTAL_W - 258, 15, 120, 38),
        "User manual",
        ("manual", None),
    )
    _button(
        window,
        state,
        fonts["body"],
        pygame.Rect(TOTAL_W - 126, 15, 104, 38),
        "Light mode" if state.dark else "Dark mode",
        ("theme", None),
    )


def _selected_mission(state):
    if not state.missions:
        state.selected_mission_path = None
        return None
    if not any(m["path"] == state.selected_mission_path for m in state.missions):
        state.selected_mission_path = state.missions[0]["path"]
    return next(m for m in state.missions if m["path"] == state.selected_mission_path)


def _draw_missions(window, state, fonts):
    t = state.theme
    selected = _selected_mission(state)
    viewport = pygame.Rect(20, TAB_H + 122, PANEL_W - 40, WINDOW_HEIGHT - 248)
    if not selected:
        _paragraph(
            window,
            fonts["body"],
            "No saved missions yet. Create a map in the editor to get started.",
            t.muted,
            20,
            viewport.y,
            viewport.width,
        )
        _button(
            window,
            state,
            fonts["body"],
            pygame.Rect(20, TOTAL_H - 65, PANEL_W - 40, 44),
            "Open map editor",
            ("editor", None),
            primary=True,
        )
        return
    heights = [
        76
        + min(
            3,
            len(
                _wrap_text(
                    fonts["small"],
                    str(m.get("description") or "No description."),
                    viewport.width - 28,
                )
            ),
        )
        * 19
        for m in state.missions
    ]
    state.max_scroll = max(0, sum(h + 10 for h in heights) - viewport.height)
    state.scroll_y = max(0, min(state.max_scroll, state.scroll_y))
    old_clip = window.get_clip()
    window.set_clip(viewport)
    y = viewport.y - state.scroll_y
    for mission, height in zip(state.missions, heights):
        path = mission["path"]
        rect = pygame.Rect(viewport.x, y, viewport.width, height)
        active = path == state.selected_mission_path
        pygame.draw.rect(window, t.hover if active else t.card, rect, border_radius=10)
        pygame.draw.rect(
            window,
            t.accent if active else t.border,
            rect,
            2 if active else 1,
            border_radius=10,
        )
        _text(
            window,
            fonts["small"],
            "SELECTED" if active else "SAVED MISSION",
            t.accent if active else t.muted,
            rect.x + 13,
            y + 10,
        )
        _text(
            window,
            fonts["heading"],
            str(mission.get("title", "Untitled mission")),
            t.text,
            rect.x + 13,
            y + 29,
            rect.width - 26,
        )
        for j, line in enumerate(
            _wrap_text(
                fonts["small"],
                str(mission.get("description") or "No description."),
                rect.width - 26,
            )[:3]
        ):
            _text(
                window,
                fonts["small"],
                line,
                t.muted,
                rect.x + 13,
                y + 58 + j * 19,
                rect.width - 26,
            )
        hit = rect.clip(viewport)
        if hit.height:
            state.buttons.append((hit, ("select", path)))
        y += height + 10
    window.set_clip(old_clip)
    path = selected["path"]
    _button(
        window,
        state,
        fonts["body"],
        pygame.Rect(20, TOTAL_H - 108, 145, 36),
        "Edit mission",
        ("edit", path),
    )
    _button(
        window,
        state,
        fonts["body"],
        pygame.Rect(175, TOTAL_H - 108, 145, 36),
        "Delete mission",
        ("delete", path),
        danger=True,
    )
    _button(
        window,
        state,
        fonts["body"],
        pygame.Rect(20, TOTAL_H - 61, PANEL_W - 40, 42),
        "Launch mission",
        ("mission", path),
        primary=True,
    )


def _draw_panel(window, state, fonts):
    t = state.theme
    pygame.draw.rect(window, t.panel, (0, TAB_H, PANEL_W, WINDOW_HEIGHT))
    action = TABS[state.selected][1]
    titles = {
        "simulation": (
            "Randomized simulation",
            "Generate a new scenario with randomized terrain and hazards.",
        ),
        "missions": (
            "Custom missions",
            "Select a saved scenario to preview, edit or launch.",
        ),
        "editor": (
            "Map editor",
            "Build custom environments, configure hazards and save missions for future simulations.",
        ),
        "quit": ("Exit SWORD", "Close the application."),
    }
    title, desc = titles[action]
    _text(
        window,
        fonts["small"],
        "WORKSPACE / " + str(state.selected + 1).zfill(2),
        t.accent,
        20,
        TAB_H + 19,
    )
    _text(window, fonts["title"], title, t.text, 20, TAB_H + 43, PANEL_W - 40)
    _paragraph(window, fonts["body"], desc, t.muted, 20, TAB_H + 80, PANEL_W - 40)
    if action == "missions":
        _draw_missions(window, state, fonts)
    else:
        if action != "quit":
            card = pygame.Rect(20, TAB_H + 177, PANEL_W - 40, 120)
            pygame.draw.rect(window, t.card, card, border_radius=12)
            _text(
                window,
                fonts["heading"],
                "Scenario overview" if action == "simulation" else "Mission workspace",
                t.text,
                34,
                card.y + 15,
            )
            _paragraph(
                window,
                fonts["body"],
                "A fresh environment is created for every run."
                if action == "simulation"
                else "Design, test and reuse your own maps.",
                t.muted,
                34,
                card.y + 48,
                card.width - 28,
            )
        labels = {
            "simulation": "Start simulation",
            "editor": "Open map editor",
            "quit": "Quit application",
        }
        _button(
            window,
            state,
            fonts["body"],
            pygame.Rect(20, TOTAL_H - 65, PANEL_W - 40, 44),
            labels[action],
            (action, None),
            primary=True,
        )


def _draw_preview_area(window, state, fonts):
    t = state.theme
    action = TABS[state.selected][1]
    rect = pygame.Rect(PANEL_W + 24, TAB_H + 83, WINDOW_WIDTH - 48, WINDOW_HEIGHT - 113)
    _text(
        window, fonts["small"], "SCENARIO PREVIEW", t.accent, PANEL_W + 24, TAB_H + 22
    )
    _text(
        window,
        fonts["heading"],
        {
            "simulation": "Randomized environment",
            "missions": "Selected mission",
            "editor": "Current editor map",
            "quit": "Session complete",
        }[action],
        t.text,
        PANEL_W + 24,
        TAB_H + 44,
    )
    pygame.draw.rect(window, t.card, rect, border_radius=12)
    surface = None
    try:
        if action == "simulation":
            surface = state.preview_sim
        elif action == "editor":
            surface = state.preview_editor
        elif action == "missions":
            mission = _selected_mission(state)
            if mission:
                path = mission["path"]
                if path not in state.preview_cache:
                    _get_preview_for_map(state, load_custom_mission(path), path)
                surface = state.preview_cache[path]
    except (OSError, ValueError, KeyError, pygame.error) as exc:
        state.error = str(exc)
    if surface is not None:
        scale = min(
            (rect.width - 16) / surface.get_width(),
            (rect.height - 16) / surface.get_height(),
        )
        image = pygame.transform.smoothscale(
            surface,
            (int(surface.get_width() * scale), int(surface.get_height() * scale)),
        )
        window.blit(image, image.get_rect(center=rect.center))
    else:
        message = fonts["body"].render("No preview available", True, t.muted)
        window.blit(message, message.get_rect(center=rect.center))
    pygame.draw.rect(window, t.border, rect, 1, border_radius=12)
    if state.error:
        _text(
            window,
            fonts["small"],
            state.error,
            t.danger,
            rect.x,
            rect.bottom + 5,
            rect.width,
        )


def _draw_confirmation(window, state, fonts):
    t = state.theme
    shade = pygame.Surface(window.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 145))
    window.blit(shade, (0, 0))
    rect = pygame.Rect(0, 0, 430, 190)
    rect.center = window.get_rect().center
    pygame.draw.rect(window, t.panel, rect, border_radius=12)
    _text(
        window, fonts["title"], "Delete this mission?", t.text, rect.x + 22, rect.y + 22
    )
    _paragraph(
        window,
        fonts["body"],
        "This permanently removes the saved mission file.",
        t.muted,
        rect.x + 22,
        rect.y + 64,
        rect.width - 44,
    )
    state.buttons.clear()
    _button(
        window,
        state,
        fonts["body"],
        pygame.Rect(rect.x + 22, rect.bottom - 58, 180, 38),
        "Cancel",
        ("cancel", None),
    )
    _button(
        window,
        state,
        fonts["body"],
        pygame.Rect(rect.x + 218, rect.bottom - 58, 190, 38),
        "Delete permanently",
        ("confirm", None),
        danger=True,
    )


def _handle_command(state, command, editor_map):
    global _dark_mode
    action, value = command
    if action == "manual":
        state.manual_open = not state.manual_open
        state.manual_scroll = 0
    elif action == "tab":
        state.select_tab(value)
    elif action == "theme":
        state.dark = not state.dark
        _dark_mode = state.dark
    elif action == "select":
        state.selected_mission_path = value
        state.error = ""
    elif action == "delete":
        state.pending_delete = value
    elif action == "cancel":
        state.pending_delete = None
    elif action == "confirm":
        path = state.pending_delete
        state.pending_delete = None
        delete_custom_mission(path)
        state.preview_cache.pop(path, None)
        state.missions = list_custom_missions()
        _selected_mission(state)
    elif action == "simulation":
        return {
            "action": "simulation",
            "simulation": SimulationManager(),
            "return_action": "launcher",
        }
    elif action == "mission":
        return {
            "action": "simulation",
            "simulation": SimulationManager(load_custom_mission(value)),
            "return_action": "launcher",
        }
    elif action == "edit":
        return {"action": "editor", "map_data": load_custom_mission(value)}
    elif action == "editor":
        return {"action": "editor", "map_data": editor_map}
    elif action == "quit":
        return {"action": "quit"}
    return None


def launch(editor_map: MapData | None = None):
    pygame.init()
    display = ScaledDisplay((TOTAL_W, TOTAL_H), "SWORD | Simulation Platform")
    window = display.canvas
    fonts = {
        "title": _font(25, True),
        "heading": _font(19, True),
        "body": _font(16),
        "small": _font(13),
    }
    state = LauncherState()
    if editor_map is not None:
        state.preview_editor = _get_preview_for_map(state, editor_map, "editor_current")
    clock = pygame.time.Clock()
    while True:
        state.buttons.clear()
        window.fill(state.theme.background)
        _draw_header(window, state, fonts)
        _draw_panel(window, state, fonts)
        _draw_preview_area(window, state, fonts)
        if state.manual_open:
            draw_manual(window, state, fonts, _button)
        elif state.pending_delete is not None:
            _draw_confirmation(window, state, fonts)
        display.present()
        for event in display.translate_events(pygame.event.get()):
            command = None
            if event.type == pygame.QUIT:
                command = ("quit", None)
            elif state.manual_open:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        command = ("manual", None)
                    elif event.key in (
                        pygame.K_UP,
                        pygame.K_DOWN,
                        pygame.K_PAGEUP,
                        pygame.K_PAGEDOWN,
                    ):
                        state.manual_scroll += {
                            pygame.K_UP: -36,
                            pygame.K_DOWN: 36,
                            pygame.K_PAGEUP: -450,
                            pygame.K_PAGEDOWN: 450,
                        }[event.key]
                    elif event.key == pygame.K_HOME:
                        state.manual_scroll = 0
                    elif event.key == pygame.K_END:
                        state.manual_scroll = state.manual_max
                elif event.type == pygame.MOUSEWHEEL:
                    state.manual_scroll -= event.y * 48
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    command = next(
                        (
                            cmd
                            for rect, cmd in reversed(state.buttons)
                            if rect.collidepoint(event.pos)
                        ),
                        None,
                    )
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    command = (
                        "cancel" if state.pending_delete is not None else "quit",
                        None,
                    )
                elif state.pending_delete is None:
                    if event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                        delta = -1 if event.key == pygame.K_LEFT else 1
                        command = ("tab", (state.selected + delta) % len(TABS))
                    elif (
                        event.key in (pygame.K_UP, pygame.K_DOWN)
                        and state.selected == 1
                    ):
                        state.scroll_y += -40 if event.key == pygame.K_UP else 40
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        action = TABS[state.selected][1]
                        if action == "missions":
                            mission = _selected_mission(state)
                            if mission:
                                command = ("mission", mission["path"])
                        else:
                            command = (action, None)
            elif (
                event.type == pygame.MOUSEWHEEL
                and state.selected == 1
                and state.pending_delete is None
            ):
                state.scroll_y -= event.y * 40
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                command = next(
                    (
                        cmd
                        for rect, cmd in reversed(state.buttons)
                        if rect.collidepoint(event.pos)
                    ),
                    None,
                )
            if command is not None:
                try:
                    result = _handle_command(state, command, editor_map)
                except (OSError, ValueError, KeyError, pygame.error) as exc:
                    state.error = str(exc)
                    continue
                if result is not None:
                    pygame.quit()
                    return result
                # Redraw before accepting another click on potentially stale hitboxes.
                break
        clock.tick(FPS)
