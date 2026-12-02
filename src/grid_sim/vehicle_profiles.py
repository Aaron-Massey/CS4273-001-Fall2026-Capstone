from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .terrain import FOREST_COST_MULTIPLIER, WATER_COST_MULTIPLIER

if TYPE_CHECKING:
    from .entities import Movable


@dataclass(frozen=True)
class VehiclePenaltyProfile:
    """Per-vehicle traversal costs for terrain, fire, and fire proximity."""

    water_cost: float = WATER_COST_MULTIPLIER
    forest_cost: float = FOREST_COST_MULTIPLIER
    fire_cost: float = float("inf")
    fire_proximity_cost: float = 8.0
    ignore_blocking: bool = False


_GROUND_VEHICLE_PROFILE = VehiclePenaltyProfile()
_AIR_VEHICLE_PROFILE = VehiclePenaltyProfile(
    water_cost=1.0,
    forest_cost=1.0,
    fire_cost=1.0,
    fire_proximity_cost=0.0,
    ignore_blocking=True,
)

VEHICLE_PENALTIES: dict[str, VehiclePenaltyProfile] = {
    "Ambulance": _GROUND_VEHICLE_PROFILE,
    "Fire Engine": _GROUND_VEHICLE_PROFILE,
    "Brush Truck": _GROUND_VEHICLE_PROFILE,
    "Tanker": _GROUND_VEHICLE_PROFILE,
    "Search and Rescue Truck": _GROUND_VEHICLE_PROFILE,
    "Air": _AIR_VEHICLE_PROFILE,
    "Helicopter": _AIR_VEHICLE_PROFILE,
}


def get_vehicle_penalty_profile(
    vehicle: Movable | str | None = None,
) -> VehiclePenaltyProfile:
    """Resolve the penalty profile for a vehicle instance or vehicle type name."""
    if vehicle is None:
        return _GROUND_VEHICLE_PROFILE
    if isinstance(vehicle, str):
        return VEHICLE_PENALTIES.get(vehicle, _GROUND_VEHICLE_PROFILE)
    if getattr(vehicle, "entity_type", None) == "helicopter":
        return VEHICLE_PENALTIES["Helicopter"]
    vehicle_type = getattr(vehicle, "vehicle_type", "")
    return VEHICLE_PENALTIES.get(vehicle_type, _GROUND_VEHICLE_PROFILE)
