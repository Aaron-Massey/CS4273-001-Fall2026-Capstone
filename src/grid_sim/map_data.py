from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

from .config import GRID_HEIGHT, GRID_WIDTH

# A grid coordinate is represented as (x, y).
Cell = tuple[int, int]
Color = tuple[int, int, int]


@dataclass
class ZoneData:
    # Describes a rectangular region used for spawn or objective areas.
    name: str
    x: int
    y: int
    width: int
    height: int
    color: Color = (60, 60, 80)
    type: Literal["start", "destination"] = "destination"


@dataclass
class MovableSpawnData:
    # A spawn point for a movable unit on the grid.
    x: int
    y: int
    color: Color = (0, 0, 255)
    entity_type: str = "movable"


@dataclass
class MapData:
    # This stores the full custom map definition that can be saved to disk.
    name: str = "custom_map"
    width: int = GRID_WIDTH
    height: int = GRID_HEIGHT

    # Terrain and hazard sets are tracked as lists of coordinates.
    walls: list[Cell] = field(default_factory=list)
    water: list[Cell] = field(default_factory=list)
    forest: list[Cell] = field(default_factory=list)
    barriers: list[Cell] = field(default_factory=list)
    fire: list[Cell] = field(default_factory=list)
    movables: list[MovableSpawnData] = field(default_factory=list)

    # Mission-critical zones and objective cells.
    start_zone: ZoneData | None = None
    dest_zone: ZoneData | None = None
    objective_cells: list[Cell] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        # Convert to a JSON-friendly structure for saving/loading custom missions.
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> MapData:
        # Rebuild dataclass objects from dictionary data loaded from disk.
        movables = [MovableSpawnData(**item) for item in data.get("movables", [])]
        start_zone = ZoneData(**data["start_zone"]) if data.get("start_zone") else None
        dest_zone = ZoneData(**data["dest_zone"]) if data.get("dest_zone") else None
        return cls(
            name=data.get("name", "custom_map"),
            width=data.get("width", GRID_WIDTH),
            height=data.get("height", GRID_HEIGHT),
            walls=[tuple(cell) for cell in data.get("walls", [])],
            water=[tuple(cell) for cell in data.get("water", [])],
            forest=[tuple(cell) for cell in data.get("forest", [])],
            barriers=[tuple(cell) for cell in data.get("barriers", [])],
            fire=[tuple(cell) for cell in data.get("fire", [])],
            movables=movables,
            start_zone=start_zone,
            dest_zone=dest_zone,
            objective_cells=[tuple(cell) for cell in data.get("objective_cells", [])],
            metadata=dict(data.get("metadata", {})),
        )


def blank_map(name: str = "custom_map") -> MapData:
    # Make a basic map with a defined start zone, objective zone, and default spawns.
    return MapData(
        name=name,
        start_zone=ZoneData("Start", 1, 1, 4, 4, (40, 80, 120), "start"),
        dest_zone=ZoneData(
            "Objective",
            GRID_WIDTH - 6,
            GRID_HEIGHT - 6,
            4,
            4,
            (80, 120, 40),
        ),
        movables=[MovableSpawnData(2, 2), MovableSpawnData(3, 2)],
        objective_cells=[
            (GRID_WIDTH - 5, GRID_HEIGHT - 5),
            (GRID_WIDTH - 4, GRID_WIDTH - 4),
        ],
    )
