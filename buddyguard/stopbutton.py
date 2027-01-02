"""Bouton STOP posé sur la coque : arrête le mouvement, pas le robot.

Le bouton est câblé entre une broche du Pi et la masse par son contact
« normalement fermé » : au repos la broche est à la masse ; bouton enfoncé,
ou fil coupé, elle remonte et le robot s'arrête. Le pilotage reste bloqué
tant que le bouton n'est pas relâché puis le robot réarmé depuis l'interface.
"""

from __future__ import annotations

import logging
from typing import Protocol

from .config import Config

log = logging.getLogger(__name__)


class StopButton(Protocol):
    def pressed(self) -> bool: ...

    def close(self) -> None: ...


class GpioStopButton:
    def __init__(self, pin: int) -> None:
        from gpiozero import Button  # import tardif : absent hors Raspberry Pi

        # Contact fermé vers la masse au repos : « appuyé » pour gpiozero.
        self._button = Button(pin, pull_up=True, bounce_time=0.02)

    def pressed(self) -> bool:
        return not self._button.is_pressed

    def close(self) -> None:
        self._button.close()


class MockStopButton:
    """Bouton simulé, pour les essais."""

    def __init__(self) -> None:
        self.down = False

    def pressed(self) -> bool:
        return self.down

    def close(self) -> None:
        pass


def make_stop_button(config: Config) -> StopButton | None:
    """Renvoie le bouton STOP, ou None s'il n'y en a pas (broche 0)."""
    if config.stop_button == "mock":
        return MockStopButton()
    if config.stop_button_pin <= 0:
        return None
    return GpioStopButton(config.stop_button_pin)
