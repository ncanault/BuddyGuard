import math

import pytest

from buddyguard.motors import Drive, MockDriver, mix


@pytest.mark.parametrize(
    "x, y, expected",
    [
        (0, 0, (0, 0)),
        (0, 1, (1, 1)),  # tout droit
        (0, -1, (-1, -1)),  # marche arrière
        (1, 0, (1, -1)),  # pivot à droite
        (-1, 0, (-1, 1)),  # pivot à gauche
        (1, 1, (1, 0)),  # virage à droite en avançant
    ],
)
def test_mix(x, y, expected):
    assert mix(x, y) == pytest.approx(expected)


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def make_drive(**kwargs):
    driver, clock = MockDriver(), FakeClock()
    return Drive(driver, clock=clock, **kwargs), driver, clock


def test_max_speed_scales_output():
    drive, driver, _ = make_drive(max_speed=0.5)
    drive.command(0, 1)
    assert (driver.left, driver.right) == (0.5, 0.5)


def test_inputs_are_clamped():
    drive, driver, _ = make_drive()
    drive.command(0, 50)
    assert (driver.left, driver.right) == (1, 1)


@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_non_finite_input_stops(bad):
    drive, driver, _ = make_drive()
    drive.command(0, 1)
    drive.command(bad, 1)
    assert (driver.left, driver.right) == (0, 0)


def test_deadman_stops_when_commands_cease():
    drive, driver, clock = make_drive(deadman_seconds=0.5)
    drive.command(0, 1)
    clock.now = 0.4
    assert drive.check_deadman() is False
    assert driver.left == 1
    clock.now = 0.6
    assert drive.check_deadman() is True
    assert (driver.left, driver.right) == (0, 0)
    assert drive.check_deadman() is False


def test_deadman_is_reset_by_each_command():
    drive, driver, clock = make_drive(deadman_seconds=0.5)
    drive.command(0, 1)
    clock.now = 0.4
    drive.command(0, 1)
    clock.now = 0.8
    assert drive.check_deadman() is False
    assert driver.left == 1
