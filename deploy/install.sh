#!/usr/bin/env bash
# Installe ou met à jour BuddyPiGuard sur un Raspberry Pi.
# À lancer depuis un clone du dépôt, avec l'utilisateur qui fera tourner le robot :
#   bash ~/BuddyGuard/deploy/install.sh
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> Paquets système"
sudo apt-get update
sudo apt-get install -y python3-venv python3-gpiozero python3-lgpio python3-smbus2 python3-spidev curl qrencode

echo "==> Bus I2C (jauge de batterie) et SPI (barre de LED)"
# Sans effet ailleurs que sur un Raspberry Pi.
if command -v raspi-config >/dev/null; then
  sudo raspi-config nonint do_i2c 0 || true
  sudo usermod -aG i2c "$USER" || true
  sudo raspi-config nonint do_spi 0 || true
  sudo usermod -aG spi "$USER" || true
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

echo "==> Caméra"
# Option --noir : caméra sans filtre infrarouge (NoIR, ou caméra « vision de
# nuit » à LED infrarouges). On indique à MediaMTX le profil de couleurs prévu
# pour ce capteur, sans quoi l'image tire sur le rose.
# Option --normal : revient au profil ordinaire. Sans option, rien ne change.
sudo mkdir -p /etc/buddyguard
case "${1:-}" in
  --noir)
    # Nom du capteur tel que le Pi l'annonce, par exemple ov5647 ou imx708_wide_noir.
    sensor="$(rpicam-hello --list-cameras 2>/dev/null \
      | grep -oE '(ov5647|imx219|imx477|imx708)[a-z_]*' | head -1 || true)"
    case "$sensor" in
      *noir*)
        # Le Pi reconnaît seul ces caméras et choisit déjà le bon profil.
        sudo rm -f /etc/buddyguard/camera.env
        echo "Caméra $sensor : profil sans filtre infrarouge déjà choisi automatiquement."
        ;;
      *)
        tuning="$(ls /usr/share/libcamera/ipa/rpi/vc4/"${sensor:-aucun}"_noir.json 2>/dev/null || true)"
        if [ -n "$tuning" ]; then
          echo "MTX_PATHS_CAM_RPICAMERATUNINGFILE=$tuning" | sudo tee /etc/buddyguard/camera.env >/dev/null
          echo "Profil sans filtre infrarouge : $tuning"
        else
          echo "Capteur non reconnu ou sans profil NoIR (${sensor:-aucune caméra}) : réglage inchangé."
        fi
        ;;
    esac
    ;;
  --normal)
    sudo rm -f /etc/buddyguard/camera.env
    echo "Profil de couleurs ordinaire."
    ;;
esac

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
