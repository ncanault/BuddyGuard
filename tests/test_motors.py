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


def test_unknown_motor_board_is_refused():
    from buddyguard.config import Config
    from buddyguard.motors import make_driver

    with pytest.raises(ValueError):
        make_driver(Config(driver="auto", motor_board="autre"))


def test_dir_pwm_board_uses_direction_and_speed_pins(monkeypatch):
    import sys
    import types

    from buddyguard.config import Config
    from buddyguard.motors import GpioDriver

    made = []

    class Phase:
        def __init__(self, phase, enable, pwm):
            made.append((phase, enable, pwm))
            self.value = 0

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "gpiozero", types.SimpleNamespace(Motor=None, PhaseEnableMotor=Phase))
    driver = GpioDriver(Config(motor_board="dir_pwm"))
    assert made == [(17, 27, True), (22, 23, True)]
    driver.set(0.5, -0.25)
    assert (driver._left.value, driver._right.value) == (0.5, -0.25)


def test_stop_button_locks_until_rearmed():
    driver = MockDriver()
    drive = Drive(driver, max_speed=1.0)
    drive.command(0, 1)
    drive.lock()
    assert drive.locked and not drive.moving and driver.left == 0 and driver.right == 0
    drive.command(0, 1)
    assert not drive.moving and driver.left == 0
    drive.unlock()
    drive.command(0, 1)
    assert drive.moving and driver.left == 1
