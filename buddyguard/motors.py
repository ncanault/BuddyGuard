"""Pilotage des deux moteurs (entraînement différentiel) avec arrêt de sécurité."""

from __future__ import annotations

import logging
import math
import time
from typing import Callable, Protocol

from .config import Config

log = logging.getLogger(__name__)


class MotorDriver(Protocol):
    def set(self, left: float, right: float) -> None:
        """Applique une puissance dans [-1, 1] à chaque moteur."""

    def close(self) -> None: ...


class MockDriver:
    """Simulateur : permet de développer l'interface sans Raspberry Pi."""

    def __init__(self) -> None:
        self.left = 0.0
        self.right = 0.0

    def set(self, left: float, right: float) -> None:
        if (left, right) != (self.left, self.right):
            log.info("moteurs (simulés) gauche=%+.2f droite=%+.2f", left, right)
        self.left, self.right = left, right

    def close(self) -> None:
        pass


class GpioDriver:
    """L298N ou DRV8833 : deux entrées PWM par côté, pilotées par gpiozero."""

    def __init__(self, config: Config) -> None:
        from gpiozero import Motor  # import tardif : absent hors Raspberry Pi

        self._left = Motor(config.left_forward_pin, config.left_backward_pin, pwm=True)
        self._right = Motor(config.right_forward_pin, config.right_backward_pin, pwm=True)

    def set(self, left: float, right: float) -> None:
        self._left.value = left
        self._right.value = right

    def close(self) -> None:
        self._left.close()
        self._right.close()


def make_driver(config: Config) -> MotorDriver:
    if config.driver == "mock":
        return MockDriver()
    if config.driver not in ("auto", "gpio"):
        raise ValueError(f"BUDDYGUARD_DRIVER inconnu : {config.driver!r}")
    try:
        return GpioDriver(config)
    except Exception as exc:
        if config.driver == "gpio":
            raise
        log.warning("GPIO indisponible (%s) : moteurs simulés", exc)
        return MockDriver()


def mix(x: float, y: float) -> tuple[float, float]:
    """Convertit un joystick (x = rotation, y = avance) en puissances gauche/droite."""
    left, right = y + x, y - x
    scale = max(1.0, abs(left), abs(right))
    return left / scale, right / scale


def _clamp(value: float) -> float:
    return max(-1.0, min(1.0, value))


class Drive:
    """Reçoit les commandes du joystick et coupe les moteurs si elles cessent."""

    def __init__(
        self,
        driver: MotorDriver,
        max_speed: float = 1.0,
        deadman_seconds: float = 0.5,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._driver = driver
        self._max_speed = _clamp(max_speed)
        self._deadman = deadman_seconds
        self._clock = clock
        self._last_command: float | None = None

    @property
    def moving(self) -> bool:
        return self._last_command is not None

    def command(self, x: float, y: float) -> None:
        if not (math.isfinite(x) and math.isfinite(y)):
            self.stop()
            return
        left, right = mix(_clamp(x), _clamp(y))
        if left == 0 and right == 0:
            self.stop()
            return
        self._driver.set(left * self._max_speed, right * self._max_speed)
        self._last_command = self._clock()

    def stop(self) -> None:
        self._driver.set(0.0, 0.0)
        self._last_command = None

    def check_deadman(self) -> bool:
        """Arrête le robot si la dernière commande est trop ancienne. Renvoie True si arrêt."""
        if self._last_command is None:
            return False
        if self._clock() - self._last_command < self._deadman:
            return False
        log.warning("plus de commande depuis %.1fs : arrêt de sécurité", self._deadman)
        self.stop()
        return True

    def close(self) -> None:
        self.stop()
        self._driver.close()
