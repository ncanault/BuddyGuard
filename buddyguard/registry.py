"""Carnet d'adresses des autres robots, enregistré dans un fichier JSON."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

_HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")
MAX_NAME_LENGTH = 40


class RegistryError(ValueError):
    """Demande refusée ; le message est affiché tel quel dans l'interface."""


class Registry:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._robots: list[dict] = []
        if path.exists():
            self._robots = json.loads(path.read_text(encoding="utf-8"))

    def list(self) -> list[dict]:
        return [dict(robot) for robot in self._robots]

    def add(self, name: object, host: object, port: object = 8080) -> dict:
        if not isinstance(name, str) or not name.strip():
            raise RegistryError("Le nom du robot est obligatoire.")
        if not isinstance(host, str) or not _HOST_RE.match(host.strip()):
            raise RegistryError("Adresse invalide : nom de machine ou adresse IP attendu.")
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise RegistryError("Port invalide.")
        name, host = name.strip()[:MAX_NAME_LENGTH], host.strip().lower()
        if any(r["host"] == host and r["port"] == port for r in self._robots):
            raise RegistryError("Ce robot est déjà référencé.")
        robot = {"id": uuid.uuid4().hex[:8], "name": name, "host": host, "port": port}
        self._robots.append(robot)
        self._save()
        return dict(robot)

    def remove(self, robot_id: str) -> bool:
        kept = [r for r in self._robots if r["id"] != robot_id]
        if len(kept) == len(self._robots):
            return False
        self._robots = kept
        self._save()
        return True

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._robots, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self._path)  # remplacement atomique : pas de fichier à moitié écrit
