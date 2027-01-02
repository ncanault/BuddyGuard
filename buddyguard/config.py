"""Configuration lue depuis les variables d'environnement (BUDDYGUARD_*)."""

from __future__ import annotations

import os
import socket
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.environ.get(f"BUDDYGUARD_{name}", default)


@dataclass(frozen=True)
class Config:
    host: str = "0.0.0.0"
    port: int = 8080

    # Nom affiché dans l'interface (par défaut : nom de la machine).
    name: str = field(default_factory=socket.gethostname)
    # Dossier où est enregistrée la liste des autres robots.
    data_dir: Path = Path.home() / ".buddyguard"

    # "auto" : GPIO si disponible, sinon simulateur. "gpio" ou "mock" pour forcer.
    driver: str = "auto"

    # Type de carte moteur :
    # "in_in"   : deux entrées par moteur (IN1/IN2, IN3/IN4), carte L298N classique ;
    # "dir_pwm" : une entrée de sens et une de vitesse par moteur (M1/E1, M2/E2),
    #             carte DFRobot DRI0002. La broche « forward » va alors sur M,
    #             la broche « backward » sur E.
    motor_board: str = "in_in"

    # Broches BCM reliées au contrôleur de moteurs (voir docs/materiel.md).
    left_forward_pin: int = 17
    left_backward_pin: int = 27
    right_forward_pin: int = 22
    right_backward_pin: int = 23

    # Bride la puissance envoyée aux moteurs (0..1).
    max_speed: float = 0.7
    # Sans commande pendant ce délai, les moteurs sont coupés.
    deadman_seconds: float = 0.5

    # Flux vidéo WebRTC servi par MediaMTX (voir deploy/mediamtx.yml).
    video_port: int = 8889
    video_path: str = "cam"

    # Jauge de batterie (voir battery.py). "auto" : module INA219 s'il répond,
    # sinon pas de jauge. "ina219", "mock" ou "none" pour forcer.
    battery: str = "auto"
    battery_capacity_ah: float = 4.0
    # Résistance de mesure du module : 0,01 ohm sur le Gravity INA219 de
    # DFRobot, 0,1 ohm sur la plupart des petites cartes INA219.
    battery_shunt_ohms: float = 0.01
    battery_bus: int = 1
    # 0 : essaie les quatre adresses possibles d'un INA219 (0x40, 0x41, 0x44, 0x45).
    battery_address: int = 0
    # À activer si le module est câblé dans l'autre sens (charge lue en décharge).
    battery_invert: bool = False

    # Barre de niveau de batterie (voir ledbar.py) : barrette de LED WS2812 sur
    # la broche 19 (GPIO10). "auto" : utilisée si le bus SPI est disponible.
    # "spi", "mock" ou "none" pour forcer.
    led_bar: str = "auto"
    led_bar_count: int = 8
    led_bar_brightness: float = 0.2

    # Bouton STOP sur la coque (voir stopbutton.py). 0 : pas de bouton.
    # Câblé sur le contact normalement fermé, entre cette broche GPIO et la masse.
    stop_button_pin: int = 0
    stop_button: str = "gpio"  # "mock" pour les essais
    # "nc" : contact normalement fermé (conseillé : un fil coupé arrête le
    # robot). "no" : contact normalement ouvert, fermé quand on appuie.
    stop_button_contact: str = "nc"

    # Durée d'une session ouverte avec mot de passe et code (voir auth.py).
    session_days: float = 30

    @classmethod
    def from_env(cls) -> "Config":
        d = cls()
        return cls(
            host=_env("HOST", d.host),
            port=int(_env("PORT", str(d.port))),
            name=_env("NAME", d.name),
            data_dir=Path(_env("DATA_DIR", str(d.data_dir))),
            driver=_env("DRIVER", d.driver),
            motor_board=_env("MOTOR_BOARD", d.motor_board),
            left_forward_pin=int(_env("LEFT_FORWARD_PIN", str(d.left_forward_pin))),
            left_backward_pin=int(_env("LEFT_BACKWARD_PIN", str(d.left_backward_pin))),
            right_forward_pin=int(_env("RIGHT_FORWARD_PIN", str(d.right_forward_pin))),
            right_backward_pin=int(_env("RIGHT_BACKWARD_PIN", str(d.right_backward_pin))),
            max_speed=float(_env("MAX_SPEED", str(d.max_speed))),
            deadman_seconds=float(_env("DEADMAN_SECONDS", str(d.deadman_seconds))),
            video_port=int(_env("VIDEO_PORT", str(d.video_port))),
            video_path=_env("VIDEO_PATH", d.video_path),
            battery=_env("BATTERY", d.battery),
            battery_capacity_ah=float(_env("BATTERY_CAPACITY_AH", str(d.battery_capacity_ah))),
            battery_shunt_ohms=float(_env("BATTERY_SHUNT_OHMS", str(d.battery_shunt_ohms))),
            battery_bus=int(_env("BATTERY_BUS", str(d.battery_bus))),
            battery_address=int(_env("BATTERY_ADDRESS", str(d.battery_address)), 0),
            battery_invert=_env("BATTERY_INVERT", "0").lower() in ("1", "true", "yes", "oui"),
            led_bar=_env("LED_BAR", d.led_bar),
            led_bar_count=int(_env("LED_BAR_COUNT", str(d.led_bar_count))),
            led_bar_brightness=float(_env("LED_BAR_BRIGHTNESS", str(d.led_bar_brightness))),
            stop_button_pin=int(_env("STOP_BUTTON_PIN", str(d.stop_button_pin))),
            stop_button=_env("STOP_BUTTON", d.stop_button),
            stop_button_contact=_env("STOP_BUTTON_CONTACT", d.stop_button_contact).lower(),
            session_days=float(_env("SESSION_DAYS", str(d.session_days))),
        )
