from grid_sim.metrics import (
    EntityMetrics,
    Zone,
    can_complete_path,
    cell_movement_cost,
    path_total_cost,
    random_entity_metrics,
)


def test_zone_contains_center_and_all_cells():
    zone = Zone("Test", 2, 3, 2, 2)

    assert zone.contains(2, 3)
    assert zone.contains(3, 4)
    assert not zone.contains(4, 3)
    assert zone.center() == (3, 4)
    assert set(zone.all_cells()) == {(2, 3), (2, 4), (3, 3), (3, 4)}


def test_entity_metrics_fuel_and_speed_costs():
    metrics = EntityMetrics(max_fuel=10, fuel=10, speed_tier="fast")

    assert metrics.has_fuel_for_step()
    assert metrics.burn_fuel_for_step()
    assert metrics.fuel == 6.5
    assert metrics.total_steps == 1
    assert metrics.total_movement_cost == 1.75
    assert not EntityMetrics(max_fuel=0).fuel_pct


def test_entity_metrics_insufficient_fuel_does_not_change_totals():
    metrics = EntityMetrics(max_fuel=2, fuel=1, speed_tier="medium")

    assert not metrics.has_fuel_for_step()
    assert not metrics.burn_fuel_for_step()
    assert metrics.fuel == 1
    assert metrics.total_steps == 0


def test_objective_cell_and_zone_tracking():
    metrics = EntityMetrics()
    assert not metrics.check_in_zone(1, 1)

    metrics.destination_zone = Zone("Goal", 5, 5, 3, 3)
    assert metrics.check_in_zone(6, 6)
    assert metrics.reached_destination

    metrics = EntityMetrics(objective_cell=(2, 2))
    assert not metrics.check_in_zone(1, 1)
    assert metrics.check_in_zone(2, 2)


def test_movement_cost_helpers():
    metrics = EntityMetrics(speed_tier="medium", fuel=6)

    assert cell_movement_cost(metrics) == 2
    assert cell_movement_cost(metrics, 2.0) == 4
    assert path_total_cost(metrics, 3, 1.5) == 9
    assert can_complete_path(metrics, 3)
    assert not can_complete_path(metrics, 4)


def test_random_entity_metrics_respects_speed_override():
    metrics = random_entity_metrics(
        fuel_range=(50, 50),
        proximity_range=(3, 3),
        speed_tier="slow",
    )

    assert metrics.max_fuel == 50
    assert metrics.fuel == 50
    assert metrics.proximity_radius == 3
    assert metrics.speed_tier == "slow"
