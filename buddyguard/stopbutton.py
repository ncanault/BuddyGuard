"""Bouton STOP posé sur la coque : arrête le mouvement, pas le robot.

Le bouton est câblé entre une broche du Pi et la masse, de préférence par son
contact « normalement fermé » : au repos la broche est à la masse ; bouton
enfoncé, ou fil coupé, elle remonte et le robot s'arrête. Un simple appui
suffit, le bouton n'a pas besoin de rester enfoncé : le pilotage reste bloqué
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
    def __init__(self, pin: int, normally_closed: bool = True) -> None:
        from gpiozero import Button  # import tardif : absent hors Raspberry Pi

        self._normally_closed = normally_closed
        self._button = Button(pin, pull_up=True, bounce_time=0.02)

    def pressed(self) -> bool:
        # gpiozero voit « appuyé » quand la broche est à la masse : c'est
        # l'état de repos d'un contact normalement fermé.
        return self._button.is_pressed != self._normally_closed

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
    if config.stop_button_contact not in ("nc", "no"):
        raise ValueError(f"BUDDYGUARD_STOP_BUTTON_CONTACT inconnu : {config.stop_button_contact!r}")
    return GpioStopButton(config.stop_button_pin, config.stop_button_contact == "nc")
