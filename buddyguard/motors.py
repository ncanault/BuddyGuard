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
    """Carte moteur pilotée par gpiozero, selon son type (voir Config.motor_board)."""

    def __init__(self, config: Config) -> None:
        # Import tardif : gpiozero est absent hors Raspberry Pi.
        from gpiozero import Motor, PhaseEnableMotor

        left = (config.left_forward_pin, config.left_backward_pin)
        right = (config.right_forward_pin, config.right_backward_pin)
        if config.motor_board == "in_in":
            # L298N classique ou DRV8833 : deux entrées PWM par côté.
            self._left = Motor(*left, pwm=True)
            self._right = Motor(*right, pwm=True)
        elif config.motor_board == "dir_pwm":
            # DFRobot DRI0002 : M donne le sens (bas = avant), E la vitesse.
            self._left = PhaseEnableMotor(phase=left[0], enable=left[1], pwm=True)
            self._right = PhaseEnableMotor(phase=right[0], enable=right[1], pwm=True)
        else:
            raise ValueError(f"BUDDYGUARD_MOTOR_BOARD inconnu : {config.motor_board!r}")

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
    if config.motor_board not in ("in_in", "dir_pwm"):
        raise ValueError(f"BUDDYGUARD_MOTOR_BOARD inconnu : {config.motor_board!r}")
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
        self._locked = False

    @property
    def locked(self) -> bool:
        """Vrai après un appui sur le bouton STOP, jusqu'au réarmement."""
        return self._locked

    def lock(self) -> None:
        if not self._locked:
            log.warning("bouton STOP : moteurs coupés, pilotage bloqué")
        self._locked = True
        self.stop()

    def unlock(self) -> None:
        if self._locked:
            log.info("robot réarmé")
        self._locked = False

    @property
    def moving(self) -> bool:
        return self._last_command is not None

    def command(self, x: float, y: float) -> None:
        if self._locked:
            self.stop()
            return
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
