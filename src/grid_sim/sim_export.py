"""Export the initial simulation setup before route planning begins."""

import json
import math
import os
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .simulation import SimulationManager

_RESULTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sim_results")


def export_sim_setup(sim: "SimulationManager") -> str:
    """Write the current mission setup to a timestamped JSON file."""
    entities = []
    for index, entity in enumerate(sim.movables, start=1):
        metrics = getattr(entity, "metrics", None)
        rescue_point = None
        if metrics is not None:
            rescue_point = metrics.objective_cell
            if rescue_point is None and metrics.destination_zone is not None:
                rescue_point = metrics.destination_zone.center()

        distance = (
            math.dist((entity.x_pos, entity.y_pos), rescue_point)
            if rescue_point is not None
            else None
        )
        entities.append(
            {
                "entity_id": index,
                "vehicle_type": entity.vehicle_type,
                "position": [entity.x_pos, entity.y_pos],
                "rescue_point": list(rescue_point) if rescue_point is not None else None,
                "distance_to_rescue_point_cells": (
                    round(distance, 2) if distance is not None else None
                ),
            }
        )

    obstacles = [
        {
            "type": type(obstacle).__name__,
            "position": [x, y],
            "blocking": obstacle.blocking,
            "terrain_type": getattr(obstacle, "terrain_type", None),
        }
        for (x, y), obstacle in sorted(
            sim.grid.entities.items(), key=lambda item: (item[0][1], item[0][0])
        )
        if obstacle not in sim.movables
    ]
    fires = [
        {"position": [x, y]}
        for x, y in sorted(sim.grid.fire_tiles, key=lambda cell: (cell[1], cell[0]))
    ]
    mission_name = sim.source_map_data.name if sim.source_map_data else "unknown"
    payload = {
        "schema_version": "1.0",
        "report_type": "initial_setup",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "mission_name": mission_name,
        "entity_count": len(entities),
        "entities": entities,
        "obstacles": obstacles,
        "fires": fires,
    }

    os.makedirs(_RESULTS_DIR, exist_ok=True)
    filename = datetime.now().strftime("setup_%Y%m%d_%H%M%S_%f.json")
    filepath = os.path.join(_RESULTS_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    return filepath
