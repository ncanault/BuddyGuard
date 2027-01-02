"""Barre de niveau de batterie : une barrette de LED WS2812 à l'arrière du robot.

La barrette reçoit ses données sur la broche 19 (GPIO10, sortie MOSI du bus
SPI). Chaque bit destiné aux LED est envoyé sous la forme de trois bits SPI à
2,4 MHz, ce qui reproduit le signal attendu sans bibliothèque spécialisée.
"""

from __future__ import annotations

import logging
import math
from typing import Protocol

from .config import Config

log = logging.getLogger(__name__)

Color = tuple[int, int, int]  # rouge, vert, bleu (0..255)

OFF: Color = (0, 0, 0)
GREEN: Color = (0, 255, 0)
ORANGE: Color = (255, 90, 0)
RED: Color = (255, 0, 0)

FULL_PERCENT = 99
BLINK_SECONDS = 1.0  # période du clignotement rouge
FILL_STEP_SECONDS = 0.3  # cadence de l'animation de charge


def frame(snapshot: dict | None, now: float, count: int = 8) -> list[Color]:
    """Couleur de chaque LED, de la première (batterie vide) à la dernière.

    - sans mesure : tout éteint ;
    - en charge : le niveau atteint reste allumé, le reste se remplit en
      boucle ; tout vert fixe quand la batterie est pleine ;
    - sinon : barre fixe verte, orange sous 20 %, rouge clignotante sous 10 %.
    """
    if snapshot is None or count <= 0:
        return [OFF] * max(count, 0)
    percent = max(0, min(100, snapshot["percent"]))
    lit = max(1, min(count, math.ceil(percent * count / 100)))

    if snapshot.get("charging"):
        if percent >= FULL_PERCENT:
            return [GREEN] * count
        base = min(lit, count - 1)
        step = int(now / FILL_STEP_SECONDS) % (count - base + 1)
        return [GREEN] * (base + step) + [OFF] * (count - base - step)

    if snapshot.get("critical"):
        on = (now % BLINK_SECONDS) < BLINK_SECONDS / 2
        return [RED if on else OFF] * lit + [OFF] * (count - lit)
    color = ORANGE if snapshot.get("low") else GREEN
    return [color] * lit + [OFF] * (count - lit)


def dim(colors: list[Color], brightness: float) -> list[Color]:
    k = max(0.0, min(1.0, brightness))
    return [(round(r * k), round(g * k), round(b * k)) for r, g, b in colors]


def encode(colors: list[Color]) -> bytes:
    """Traduit les couleurs en octets SPI (ordre vert, rouge, bleu des WS2812)."""
    out = bytearray(b"\x00")  # ligne au repos avant le premier bit
    for r, g, b in colors:
        for byte in (g, r, b):
            bits = 0
            for i in range(7, -1, -1):
                bits = (bits << 3) | (0b110 if (byte >> i) & 1 else 0b100)
            out += bits.to_bytes(3, "big")
    out += bytes(100)  # silence de plus de 300 µs : les LED prennent les couleurs
    return bytes(out)


class Strip(Protocol):
    def show(self, colors: list[Color]) -> None: ...

    def close(self) -> None: ...


class SpiStrip:
    SPEED_HZ = 2_400_000

    def __init__(self, bus: int = 0, device: int = 0) -> None:
        import spidev  # import tardif : absent hors Raspberry Pi

        self._spi = spidev.SpiDev()
        self._spi.open(bus, device)
        self._spi.max_speed_hz = self.SPEED_HZ
        self._spi.mode = 0

    def show(self, colors: list[Color]) -> None:
        self._spi.writebytes2(encode(colors))

    def close(self) -> None:
        self._spi.close()


class MockStrip:
    """Barrette simulée : garde la dernière image, pour les essais."""

    def __init__(self) -> None:
        self.colors: list[Color] = []
        self.writes = 0

    def show(self, colors: list[Color]) -> None:
        self.colors = list(colors)
        self.writes += 1

    def close(self) -> None:
        pass


def make_strip(config: Config) -> Strip | None:
    """Renvoie la barrette demandée, ou None s'il n'y en a pas."""
    if config.led_bar == "none":
        return None
    if config.led_bar == "mock":
        return MockStrip()
    if config.led_bar not in ("auto", "spi"):
        raise ValueError(f"BUDDYGUARD_LED_BAR inconnu : {config.led_bar!r}")
    try:
        return SpiStrip()
    except Exception as exc:
        if config.led_bar == "spi":
            raise
        log.info("pas de barre de LED (%s)", exc)
        return None


class LedBar:
    """Affiche l'état de la batterie ; n'écrit sur la barrette que s'il change."""

    def __init__(self, strip: Strip, count: int = 8, brightness: float = 0.2) -> None:
        self._strip = strip
        self._count = count
        self._brightness = brightness
        self._shown: list[Color] | None = None
        self._failed = False

    def update(self, snapshot: dict | None, now: float) -> None:
        colors = dim(frame(snapshot, now, self._count), self._brightness)
        if colors == self._shown:
            return
        try:
            self._strip.show(colors)
        except Exception as exc:
            if not self._failed:
                log.warning("barre de LED muette : %s", exc)
            self._failed = True
            return
        self._failed = False
        self._shown = colors

    def close(self) -> None:
        try:
            self._strip.show([OFF] * self._count)
        except Exception:
            pass
        self._strip.close()
