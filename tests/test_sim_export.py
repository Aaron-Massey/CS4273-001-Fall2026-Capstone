from grid_sim.entities import Movable
from grid_sim.metrics import EntityMetrics
from grid_sim.sim_export import _overall_outcome, _stop_reason


def test_stop_reason_priority_destroyed():
    entity = Movable((255, 0, 0), 1, 1)
    entity.destroyed = True
    entity.fire_damage_taken = 30

    reason = _stop_reason(
        entity,
        {"steps_planned": 4, "steps_taken": 2, "collisions": 0},
    )

    assert reason["code"] == "destroyed_by_fire"


def test_stop_reason_out_of_fuel():
    entity = Movable((255, 0, 0), 1, 1)
    entity.metrics = EntityMetrics(max_fuel=10, fuel=0, ran_out_of_fuel=True)

    reason = _stop_reason(
        entity,
        {"steps_planned": 5, "steps_taken": 2, "collisions": 0},
    )

    assert reason["code"] == "out_of_fuel"


def test_stop_reason_reached_destination():
    entity = Movable((255, 0, 0), 1, 1)
    entity.metrics = EntityMetrics(reached_destination=True)

    reason = _stop_reason(
        entity,
        {"steps_planned": 3, "steps_taken": 3, "collisions": 0},
    )

    assert reason["code"] == "reached_destination"


def test_overall_outcome_success_partial_and_failure():
    def summary(code):
        return {"stop_reason": {"code": code}}

    assert _overall_outcome([
        summary("reached_destination"),
        summary("completed_path_no_destination"),
    ])["outcome"] == "success"
    assert _overall_outcome([
        summary("reached_destination"),
        summary("destroyed_by_fire"),
    ])["outcome"] == "partial"
    assert _overall_outcome([
        summary("destroyed_by_fire"),
        summary("out_of_fuel"),
    ])["outcome"] == "failure"
