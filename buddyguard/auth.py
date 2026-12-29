"""Accès protégé par mot de passe et code à usage unique (TOTP, RFC 6238).

Tant que la protection n'a pas été configurée (`python -m buddyguard auth setup`),
le robot reste ouvert à tout le réseau, comme avant.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import hmac
import json
import os
import secrets
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

TOTP_STEP = 30
TOTP_DIGITS = 6
MIN_PASSWORD_LENGTH = 10
MAX_FAILURES = 5
LOCK_SECONDS = 300
RECOVERY_CODES = 8


class AuthError(Exception):
    """Identifiants refusés. Le message ne dit jamais lequel des deux était faux."""


class LockedError(AuthError):
    def __init__(self, retry_after: int):
        super().__init__(f"Trop d'essais. Réessayez dans {max(1, retry_after // 60)} min.")
        self.retry_after = retry_after


def totp(secret: str, step: int) -> str:
    key = base64.b32decode(secret)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10**TOTP_DIGITS).zfill(TOTP_DIGITS)


def _hash_password(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32).hex()


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _normalize_code(code: str) -> str:
    return "".join(ch for ch in str(code).lower() if ch.isalnum())


class Auth:
    def __init__(self, path: Path, session_days: float = 30, now=time.time):
        self._path = Path(path)
        self._session_seconds = session_days * 86400
        self._now = now
        self._mtime: float | None = None
        self._data: dict = {}
        # adresse -> (échecs consécutifs, verrouillé jusqu'à)
        self._failures: dict[str, tuple[int, float]] = {}

    # ------------------------------------------------------------ stockage

    def _load(self) -> dict:
        # Le fichier est relu s'il a changé : la configuration en ligne de
        # commande s'applique sans redémarrer le service.
        try:
            mtime = self._path.stat().st_mtime_ns
        except FileNotFoundError:
            self._mtime, self._data = None, {}
            return self._data
        if mtime != self._mtime:
            self._data = json.loads(self._path.read_text(encoding="utf-8"))
            self._mtime = mtime
        return self._data

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(self._data, handle, indent=2)
        os.replace(tmp, self._path)
        self._mtime = self._path.stat().st_mtime_ns

    @property
    def enabled(self) -> bool:
        data = self._load()
        return bool(data.get("password") and data.get("totp_secret") and data.get("confirmed"))

    # ------------------------------------------------------------ configuration

    def prepare(self, password: str) -> tuple[str, list[str]]:
        """Enregistre le mot de passe et crée le secret. Inactif jusqu'à `confirm`."""
        if len(password) < MIN_PASSWORD_LENGTH:
            raise AuthError(f"Le mot de passe doit faire au moins {MIN_PASSWORD_LENGTH} caractères.")
        salt = secrets.token_bytes(16)
        secret = base64.b32encode(secrets.token_bytes(20)).decode()
        codes = [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}" for _ in range(RECOVERY_CODES)]
        self._data = {
            "password": {"salt": salt.hex(), "hash": _hash_password(password, salt)},
            "totp_secret": secret,
            "confirmed": False,
            "last_step": 0,
            "recovery": [_digest(_normalize_code(code)) for code in codes],
            "sessions": {},
        }
        self._save()
        return secret, codes

    def confirm(self, code: str) -> bool:
        """Active la protection si le code prouve que l'application est bien réglée."""
        data = self._load()
        if not data.get("totp_secret") or not self._check_totp(data, _normalize_code(code)):
            return False
        data["confirmed"] = True
        self._save()
        return True

    def provisioning_uri(self, robot_name: str) -> str:
        secret = self._load()["totp_secret"]
        label = quote(f"BuddyPiGuard:{robot_name}")
        return f"otpauth://totp/{label}?secret={secret}&issuer=BuddyPiGuard"

    def disable(self) -> None:
        self._data = {}
        self._path.unlink(missing_ok=True)
        self._mtime = None

    # ------------------------------------------------------------ connexion

    def _check_totp(self, data: dict, code: str) -> bool:
        current = int(self._now() // TOTP_STEP)
        for step in (current - 1, current, current + 1):
            # Un code déjà utilisé est refusé, même dans sa fenêtre de validité.
            if step > data.get("last_step", 0) and hmac.compare_digest(totp(data["totp_secret"], step), code):
                data["last_step"] = step
                return True
        return False

    def _check_recovery(self, data: dict, code: str) -> bool:
        digest = _digest(code)
        for stored in data.get("recovery", []):
            if hmac.compare_digest(stored, digest):
                data["recovery"].remove(stored)
                return True
        return False

    def login(self, password: str, code: str, address: str = "") -> tuple[str, float]:
        """Vérifie les deux facteurs et ouvre une session. Renvoie (jeton, expiration)."""
        now = self._now()
        failures, locked_until = self._failures.get(address, (0, 0.0))
        if now < locked_until:
            raise LockedError(int(locked_until - now))

        data = self._load()
        if not self.enabled:
            raise AuthError("La protection n'est pas configurée sur ce robot.")
        stored = data["password"]
        password_ok = hmac.compare_digest(
            _hash_password(str(password), bytes.fromhex(stored["salt"])), stored["hash"]
        )
        code = _normalize_code(code)
        # Le second facteur n'est consommé que si le mot de passe est bon.
        code_ok = password_ok and (self._check_totp(data, code) or self._check_recovery(data, code))
        if not code_ok:
            failures += 1
            locked = now + LOCK_SECONDS if failures >= MAX_FAILURES else 0.0
            self._failures[address] = (0 if locked else failures, locked)
            raise AuthError("Mot de passe ou code incorrect.")

        self._failures.pop(address, None)
        token = secrets.token_urlsafe(32)
        expires = now + self._session_seconds
        sessions = {key: exp for key, exp in data.get("sessions", {}).items() if exp > now}
        sessions[_digest(token)] = expires
        data["sessions"] = sessions
        self._save()
        return token, expires

    def check(self, token: str | None) -> bool:
        if not token:
            return False
        expires = self._load().get("sessions", {}).get(_digest(token))
        return expires is not None and expires > self._now()

    def logout(self, token: str | None) -> None:
        data = self._load()
        if token and data.get("sessions", {}).pop(_digest(token), None) is not None:
            self._save()

    def logout_all(self) -> None:
        data = self._load()
        if data:
            data["sessions"] = {}
            self._save()

    def recovery_left(self) -> int:
        return len(self._load().get("recovery", []))


# ---------------------------------------------------------------- ligne de commande


def _print_qr(uri: str) -> None:
    if shutil.which("qrencode"):
        subprocess.run(["qrencode", "-t", "ANSIUTF8", uri], check=False)


def _setup(auth: Auth, name: str) -> int:
    if auth.enabled:
        answer = input("La protection est déjà active. Tout refaire (nouveau secret) ? [o/N] ")
        if answer.strip().lower() not in ("o", "oui"):
            return 0
    while True:
        password = getpass.getpass(f"Mot de passe ({MIN_PASSWORD_LENGTH} caractères au moins) : ")
        if len(password) < MIN_PASSWORD_LENGTH:
            print("Trop court.")
        elif password != getpass.getpass("Encore une fois : "):
            print("Les deux saisies diffèrent.")
        else:
            break
    secret, codes = auth.prepare(password)
    uri = auth.provisioning_uri(name)
    print("\nDans votre application d'authentification (Mots de passe d'Apple, Google")
    print("Authenticator, Aegis, 1Password…), ajoutez un compte de l'une de ces façons :\n")
    _print_qr(uri)
    print("- en scannant le QR code ci-dessus, s'il s'affiche ;")
    print(f"- en ouvrant ce lien sur l'appareil : {uri}")
    print(f"- en saisissant cette clé : {' '.join(secret[i:i + 4] for i in range(0, len(secret), 4))}\n")
    for _ in range(3):
        if auth.confirm(input("Code à 6 chiffres affiché par l'application : ")):
            break
        print("Code refusé. Vérifiez l'heure du Pi et de votre appareil, puis réessayez.")
    else:
        auth.disable()
        print("Abandon : la protection n'a pas été activée.")
        return 1
    print("\nProtection activée. Codes de secours, à usage unique, à noter en lieu sûr :\n")
    for code in codes:
        print(f"  {code}")
    print("\nIls remplacent le code à 6 chiffres si vous perdez votre appareil.")
    return 0


def cli(argv: list[str], data_dir: Path, name: str) -> int:
    parser = argparse.ArgumentParser(prog="buddyguard auth", description="Protection de l'accès au robot")
    parser.add_argument("action", choices=["setup", "status", "logout-all", "disable"])
    action = parser.parse_args(argv).action
    auth = Auth(data_dir / "auth.json")
    if action == "setup":
        return _setup(auth, name)
    if action == "status":
        if auth.enabled:
            print(f"Protection active. Codes de secours restants : {auth.recovery_left()}.")
        else:
            print("Protection inactive : le robot est ouvert à tout le réseau.")
    elif action == "logout-all":
        auth.logout_all()
        print("Toutes les sessions sont fermées.")
    elif action == "disable":
        auth.disable()
        print("Protection désactivée : le robot est ouvert à tout le réseau.")
    return 0


if __name__ == "__main__":
    from .config import Config

    _config = Config.from_env()
    sys.exit(cli(sys.argv[1:], _config.data_dir, _config.name))
