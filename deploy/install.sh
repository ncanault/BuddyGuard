#!/usr/bin/env bash
# Installe ou met à jour BuddyPiGuard sur un Raspberry Pi.
# À lancer depuis un clone du dépôt, avec l'utilisateur qui fera tourner le robot :
#   bash ~/BuddyGuard/deploy/install.sh
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> Paquets système"
sudo apt-get update
sudo apt-get install -y python3-venv python3-gpiozero python3-lgpio python3-smbus2 curl qrencode

echo "==> Bus I2C (jauge de batterie)"
# Sans effet ailleurs que sur un Raspberry Pi.
if command -v raspi-config >/dev/null; then
  sudo raspi-config nonint do_i2c 0 || true
  sudo usermod -aG i2c "$USER" || true
fi

echo "==> Logiciel de pilotage"
# Les bibliothèques GPIO viennent des paquets du système, d'où --system-site-packages.
python3 -m venv --system-site-packages "$REPO_DIR/.venv"
"$REPO_DIR/.venv/bin/pip" install -e "$REPO_DIR"

echo "==> Flux vidéo (MediaMTX)"
if ! command -v mediamtx >/dev/null; then
  tmp="$(mktemp -d)"
  url="$(curl -fsSL https://api.github.com/repos/bluenviron/mediamtx/releases/latest \
    | grep -o 'https://[^"]*linux_arm64[^"]*\.tar\.gz' | head -1)"
  curl -fsSL "$url" -o "$tmp/mediamtx.tar.gz"
  tar xzf "$tmp/mediamtx.tar.gz" -C "$tmp" mediamtx
  sudo install -m 755 "$tmp/mediamtx" /usr/local/bin/mediamtx
  rm -rf "$tmp"
fi

echo "==> Services"
# Les fichiers de service sont écrits pour l'utilisateur pi et /home/pi/BuddyGuard.
for unit in buddyguard mediamtx; do
  sed "s#/home/pi/BuddyGuard#$REPO_DIR#g; s#^User=pi#User=$USER#" \
    "$REPO_DIR/deploy/$unit.service" | sudo tee "/etc/systemd/system/$unit.service" >/dev/null
done
sudo systemctl daemon-reload
sudo systemctl enable mediamtx buddyguard
sudo systemctl restart mediamtx buddyguard

sleep 2
systemctl is-active buddyguard mediamtx || true
echo
echo "Installation terminée : http://$(hostname).local:8080"
if ! "$REPO_DIR/.venv/bin/python" -m buddyguard auth status | grep -q "active"; then
  echo "Accès non protégé. Pour exiger un mot de passe et un code :"
  echo "  $REPO_DIR/.venv/bin/python -m buddyguard auth setup"
fi
