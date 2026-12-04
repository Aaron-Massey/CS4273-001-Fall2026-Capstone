"""Scrollable, read-only view of the repository Markdown manual."""

import re

import pygame


def draw_manual(window, state, fonts, button):
    t = state.theme
    shade = pygame.Surface(window.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 150))
    window.blit(shade, (0, 0))
    rect = window.get_rect().inflate(-160, -80)
    pygame.draw.rect(window, t.panel, rect, border_radius=14)
    pygame.draw.rect(window, t.border, rect, 1, border_radius=14)
    state.buttons.clear()
    window.blit(
        fonts["title"].render("User manual", True, t.text), (rect.x + 24, rect.y + 18)
    )
    button(
        window,
        state,
        fonts["body"],
        pygame.Rect(rect.right - 116, rect.y + 12, 92, 38),
        "Close",
        ("manual", None),
    )
    viewport = pygame.Rect(rect.x + 24, rect.y + 65, rect.width - 48, rect.height - 110)
    # Format headings, bullets, code blocks and table rows without another dependency.
    lines = []
    code = False
    mono = pygame.font.SysFont("monospace", 15)
    for raw in state.manual_text.splitlines():
        if raw.startswith("```"):
            code = not code
            continue
        if raw.startswith("|") and re.fullmatch(r"[| :\-]+", raw):
            continue
        font = mono if code else fonts["body"]
        color = t.text
        gap = 6
        if raw.startswith("#"):
            font = fonts["heading"]
            color = t.accent
            raw = raw.lstrip("# ").strip()
            gap = 12
        elif raw.startswith("|"):
            raw = "   |   ".join(cell.strip() for cell in raw.strip("|").split("|"))
        elif raw.startswith("- "):
            raw = "• " + raw[2:]
        raw = (
            re.sub(r"\[([^]]+)\]\(([^)]+)\)", r"\1 (\2)", raw)
            .replace("**", "")
            .replace("`", "")
        )
        wrapped = [""]
        for word in raw.split():
            candidate = (wrapped[-1] + " " + word).strip()
            if wrapped[-1] and font.size(candidate)[0] > viewport.width - 20:
                wrapped.append(word)
            else:
                wrapped[-1] = candidate
        for line in wrapped:
            lines.append((font, color, line, font.get_linesize() + gap))
    total = sum(line[3] for line in lines)
    state.manual_max = max(0, total - viewport.height)
    state.manual_scroll = max(0, min(state.manual_scroll, state.manual_max))
    old = window.get_clip()
    window.set_clip(viewport)
    y = viewport.y - state.manual_scroll
    for font, color, line, height in lines:
        if y + height >= viewport.top and y < viewport.bottom:
            window.blit(font.render(line, True, color), (viewport.x, y))
        y += height
    window.set_clip(old)
    if state.manual_max:
        h = max(24, int(viewport.height**2 / total))
        pos = int((viewport.height - h) * state.manual_scroll / state.manual_max)
        pygame.draw.rect(
            window,
            t.border,
            (viewport.right - 5, viewport.y, 5, viewport.height),
            border_radius=3,
        )
        pygame.draw.rect(
            window,
            t.accent,
            (viewport.right - 5, viewport.y + pos, 5, h),
            border_radius=3,
        )
    window.blit(
        fonts["small"].render(
            "Scroll with mouse wheel or arrow keys  •  Esc to close", True, t.muted
        ),
        (viewport.x, rect.bottom - 30),
    )
