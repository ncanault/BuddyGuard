"""Jauge de batterie : tension et courant lus sur un INA219, niveau estimé.

Le module de mesure se place sur le fil plus de la batterie, après le fusible
et avant toute dérivation : il voit ainsi ce qui sort de la batterie (robot en
marche) comme ce qui y entre (robot posé sur sa base).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Callable, Protocol

from .config import Config

log = logging.getLogger(__name__)

# Tension au repos d'un pack LiFePO4 de quatre cellules, en volts, et niveau
# correspondant. La courbe est presque plate entre 20 et 90 % : la tension
# seule ne donne qu'un ordre de grandeur, d'où le comptage du courant.
LIFEPO4_4S = (
    (10.0, 0.0),
    (12.0, 0.10),
    (12.8, 0.20),
    (12.9, 0.30),
    (13.0, 0.40),
    (13.05, 0.50),
    (13.1, 0.60),
    (13.2, 0.70),
    (13.3, 0.80),
    (13.4, 0.90),
    (13.6, 1.0),
)

FULL_VOLTS = 14.2  # en charge, au-delà : la batterie est pleine si le courant retombe
EMPTY_VOLTS = 11.0  # en dessous : presque vide, quoi que dise le compteur
CHARGING_AMPS = 0.05  # courant entrant au-delà duquel on considère le robot en charge
LOW_LEVEL = 0.20
CRITICAL_LEVEL = 0.10
MAX_FAILURES = 3  # lectures ratées de suite avant de ne plus rien afficher
MAX_GAP_SECONDS = 10.0  # au-delà, l'intervalle n'est pas compté (veille, blocage)


def level_from_voltage(volts: float) -> float:
    """Niveau (0..1) estimé d'après la tension au repos."""
    points = LIFEPO4_4S
    if volts <= points[0][0]:
        return 0.0
    for (v0, l0), (v1, l1) in zip(points, points[1:]):
        if volts <= v1:
            return l0 + (l1 - l0) * (volts - v0) / (v1 - v0)
    return 1.0


@dataclass(frozen=True)
class Reading:
    volts: float
    amps: float  # positif : la batterie se décharge ; négatif : elle se charge


class Sensor(Protocol):
    def read(self) -> Reading: ...

    def close(self) -> None: ...


class Ina219Sensor:
    """INA219 sur le bus I2C, lu registre par registre (réglages d'origine)."""

    CONFIG, SHUNT, BUS = 0x00, 0x01, 0x02
    ADDRESSES = (0x40, 0x41, 0x44, 0x45)  # selon les cavaliers ou interrupteurs du module
    # Plage 32 V, ±320 mV sur la résistance de mesure, conversion continue.
    DEFAULT_CONFIG = 0x399F

    def __init__(self, bus, address: int, shunt_ohms: float, invert: bool = False) -> None:
        self._bus = bus
        self._address = address
        self._shunt_ohms = shunt_ohms
        self._sign = -1.0 if invert else 1.0
        self._write(self.CONFIG, self.DEFAULT_CONFIG)

    @classmethod
    def open(cls, config: Config) -> "Ina219Sensor":
        from smbus2 import SMBus  # import tardif : absent hors Raspberry Pi

        bus = SMBus(config.battery_bus)
        candidates = (config.battery_address,) if config.battery_address else cls.ADDRESSES
        error: Exception | None = None
        for address in candidates:
            try:
                sensor = cls(bus, address, config.battery_shunt_ohms, config.battery_invert)
                sensor.read()
            except OSError as exc:
                error = exc
                continue
            log.info("module de mesure de batterie trouvé à l'adresse 0x%02x", address)
            return sensor
        bus.close()
        raise error or OSError("aucun INA219 sur le bus")

    def _write(self, register: int, value: int) -> None:
        self._bus.write_i2c_block_data(self._address, register, [value >> 8, value & 0xFF])

    def _read(self, register: int) -> int:
        high, low = self._bus.read_i2c_block_data(self._address, register, 2)
        return (high << 8) | low

    def read(self) -> Reading:
        volts = (self._read(self.BUS) >> 3) * 0.004
        raw = self._read(self.SHUNT)
        if raw & 0x8000:
            raw -= 0x10000
        amps = raw * 10e-6 / self._shunt_ohms
        return Reading(volts, self._sign * amps)

    def close(self) -> None:
        self._bus.close()


class MockSensor:
    """Batterie simulée, pour développer l'interface sans matériel."""

    def __init__(self, volts: float = 13.1, amps: float = 0.6) -> None:
        self.volts = volts
        self.amps = amps

    def read(self) -> Reading:
        return Reading(self.volts, self.amps)

    def close(self) -> None:
        pass


def make_sensor(config: Config) -> Sensor | None:
    """Renvoie le capteur demandé, ou None : l'interface n'affiche alors rien."""
    if config.battery == "none":
        return None
    if config.battery == "mock":
        return MockSensor()
    if config.battery not in ("auto", "ina219"):
        raise ValueError(f"BUDDYGUARD_BATTERY inconnu : {config.battery!r}")
    try:
        return Ina219Sensor.open(config)
    except Exception as exc:
        if config.battery == "ina219":
            raise
        log.info("pas de module de mesure de batterie (%s) : jauge masquée", exc)
        return None


class Battery:
    """Suit le niveau de la batterie à partir des lectures du capteur.

    Le niveau part de la tension, puis suit le courant mesuré. Il est recalé
    quand la batterie est manifestement pleine ou presque vide. Il n'est pas
    conservé d'un démarrage à l'autre.
    """

    def __init__(
        self,
        sensor: Sensor,
        capacity_ah: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._sensor = sensor
        self._capacity_ah = capacity_ah
        self._clock = clock
        self._level: float | None = None
        self._last: Reading | None = None
        self._last_time: float | None = None
        self._failures = 0

    def poll(self) -> None:
        """Lit le capteur et met l'estimation à jour. À appeler régulièrement."""
        try:
            reading = self._sensor.read()
        except Exception as exc:
            self._failures += 1
            if self._failures == MAX_FAILURES:
                log.warning("module de mesure de batterie muet : %s", exc)
            return
        if self._failures >= MAX_FAILURES:
            log.info("module de mesure de batterie de nouveau lisible")
        self._failures = 0

        now = self._clock()
        if self._level is None:
            self._level = level_from_voltage(reading.volts)
        elif self._last is not None and self._last_time is not None:
            elapsed = now - self._last_time
            if 0 < elapsed <= MAX_GAP_SECONDS:
                mean_amps = (reading.amps + self._last.amps) / 2
                self._level -= mean_amps * elapsed / 3600 / self._capacity_ah

        charging = reading.amps < -CHARGING_AMPS
        if charging and reading.volts >= FULL_VOLTS and -reading.amps < 0.05 * self._capacity_ah:
            self._level = 1.0
        if reading.volts < EMPTY_VOLTS:
            self._level = min(self._level, 0.05)
        self._level = max(0.0, min(1.0, self._level))
        self._last, self._last_time = reading, now

    def snapshot(self) -> dict | None:
        """État à afficher, ou None si aucune mesure fiable n'est disponible."""
        if self._last is None or self._level is None or self._failures >= MAX_FAILURES:
            return None
        reading = self._last
        charging = reading.amps < -CHARGING_AMPS
        minutes = None
        if reading.amps > 0.1:
            minutes = round(self._level * self._capacity_ah / reading.amps * 60)
        return {
            "percent": round(self._level * 100),
            "volts": round(reading.volts, 2),
            "amps": round(reading.amps, 2),
            "charging": charging,
            "low": not charging and self._level < LOW_LEVEL,
            "critical": not charging and self._level < CRITICAL_LEVEL,
            "minutesLeft": minutes,
        }

    def close(self) -> None:
        self._sensor.close()
