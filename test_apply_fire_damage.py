# test_fire_damage.py

from grid_sim.entities import Movable
from grid_sim.grid import Grid

# Test for damage when on fire
def test_apply_fire_damage_on_fire():
    # Set up grid
    grid = Grid()
    movable = Movable((0, 0, 255), 5, 5)
    # On fire
    grid.add_fire(5, 5)

    # Apply
    movable.apply_fire_damage(grid)

    # Assert
    # Damage = 10 * multiplier
        # multiplier = min(1 + 0.25 * (self.exposure_ticks - 1), 2.0)
        # self.exposure_ticks += 1
        # multiplier = min(1 + 0.25 * (1-1), 2.0) = min(1 + 0, 2.0) 
        # multiplier = min(1 ,2.0) = 1
        # Damage = 10 * 1 = 10

    # Health = 100 - damage
    assert movable.health == 90
    # Damage = 10 * multiplier
    assert movable.fire_damage_taken == 10
    # self.time_in_fire += 1
    assert movable.time_in_fire == 1
    # self.exposure_ticks += 1
    assert movable.exposure_ticks == 1

# Test for damage when near fire
def test_apply_fire_damage_near_fire():
    # Set up grid
    grid = Grid()
    movable = Movable((0, 0, 255), 5, 5)
    # By the fire
    grid.add_fire(6, 5)

    # Apply
    movable.apply_fire_damage(grid)

    # Assert
    # Damage = 3 * multiplier
        # multiplier = min(1 + 0.25 * (self.exposure_ticks - 1), 2.0)
        # self.exposure_ticks += 1
        # multiplier = min(1 + 0.25 * (1-1), 2.0) = min(1 + 0, 2.0) 
        # multiplier = min(1 ,2.0) = 1
        # Damage = 3 * 1 = 3
    # Health = 100 - damage 
    assert movable.health == 97
    # Damage = 3 * multiplier
    assert movable.fire_damage_taken == 3
    # self.time_in_fire += 1
    assert movable.time_near_fire == 1
    # self.exposure_ticks += 1
    assert movable.exposure_ticks == 1

# Test for damage when safe
def test_apply_fire_damage_safe():
    # Set up grid
    grid = Grid()
    movable = Movable((0, 0, 255), 5, 5)

    # Give previous exposure to verify reset
    movable.exposure_ticks = 3

    # Apply
    movable.apply_fire_damage(grid)

    # Assert

    # Health = 100
    assert movable.health == 100
    # Damage = 0
    assert movable.fire_damage_taken == 0
    # self.exposure_ticks = 0
    assert movable.exposure_ticks == 0

# Test damage when health is depleted
def test_apply_fire_damage_health_depleted():
    # Set up grid
    grid = Grid()
    movable = Movable((0, 0, 255), 5, 5)
    grid.add_fire(5,5)

    movable.health = 5
    movable.selected = True

    # Apply
    movable.apply_fire_damage(grid)

    # Assert
    assert movable.health == 0
    assert movable.destroyed is True
    assert movable.selected is False

# Test that it doesn't damage whats already destroyed
def test_apply_fire_damage_if_destroyed():
    # Set up grid
    grid = Grid()
    movable = Movable((0, 0, 255), 5, 5)
    grid.add_fire(5,5)

    movable.health = 0
    movable.destroyed = True

    # Apply
    movable.apply_fire_damage(grid)

    # Assert
    # Function does not execute if destroyed
    assert movable.health == 0
    assert movable.fire_damage_taken == 0
    assert movable.time_in_fire == 0