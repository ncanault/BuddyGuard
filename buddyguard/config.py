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
            left_forward_pin=int(_env("LEFT_FORWARD_PIN", str(d.left_forward_pin))),
            left_backward_pin=int(_env("LEFT_BACKWARD_PIN", str(d.left_backward_pin))),
            right_forward_pin=int(_env("RIGHT_FORWARD_PIN", str(d.right_forward_pin))),
            right_backward_pin=int(_env("RIGHT_BACKWARD_PIN", str(d.right_backward_pin))),
            max_speed=float(_env("MAX_SPEED", str(d.max_speed))),
            deadman_seconds=float(_env("DEADMAN_SECONDS", str(d.deadman_seconds))),
            video_port=int(_env("VIDEO_PORT", str(d.video_port))),
            video_path=_env("VIDEO_PATH", d.video_path),
            session_days=float(_env("SESSION_DAYS", str(d.session_days))),
        )
