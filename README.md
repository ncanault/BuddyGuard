# BuddyPiGuard

Un petit robot à base de Raspberry Pi pour faire le tour de chez soi à
distance : lumières restées allumées, fenêtres ouvertes, chauffage…

**V1** : pilotage depuis un navigateur (téléphone ou ordinateur) avec retour
vidéo en direct, accessible de partout via un VPN.

- [Architecture](docs/architecture.md)
- [Liste de matériel et câblage](docs/materiel.md)

## Essayer sans robot

Les moteurs sont simulés quand aucun GPIO n'est disponible : l'interface se
teste sur n'importe quel ordinateur (sans vidéo).

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m buddyguard      # puis ouvrir http://localhost:8080
.venv/bin/pytest
```

Les commandes du joystick s'affichent dans le terminal.

## Installation sur le Raspberry Pi

Prérequis : Raspberry Pi 3 ou plus récent, Raspberry Pi OS Lite 64 bits
(Bookworm ou plus récent), Wi-Fi et SSH configurés avec Raspberry Pi Imager.

> Cette procédure n'a pas encore été validée de bout en bout sur un vrai robot.

1. **Logiciel de pilotage**

   ```bash
   sudo apt update
   sudo apt install -y git python3-venv python3-gpiozero python3-lgpio
   git clone https://github.com/ncanault/BuddyGuard.git ~/BuddyGuard
   cd ~/BuddyGuard
   python3 -m venv --system-site-packages .venv
   .venv/bin/pip install -e .
   ```

   Les bibliothèques GPIO viennent des paquets du système, ce qui évite de
   les compiler.

2. **Flux vidéo** : installer le binaire `linux_arm64` de
   [MediaMTX](https://github.com/bluenviron/mediamtx/releases).

   ```bash
   cd ~
   curl -s https://api.github.com/repos/bluenviron/mediamtx/releases/latest \
     | grep -o 'https://[^"]*linux_arm64[^"]*\.tar\.gz' | head -1 | xargs curl -LO
   tar xzf mediamtx_*.tar.gz mediamtx
   sudo cp mediamtx /usr/local/bin/
   ```

3. **Démarrage automatique** : les fichiers de service sont écrits pour
   l'utilisateur `pi` ; la commande `sed` les adapte à l'utilisateur courant.

   ```bash
   sudo cp ~/BuddyGuard/deploy/*.service /etc/systemd/system/
   sudo sed -i "s#/home/pi#$HOME#g; s#^User=pi#User=$USER#" \
     /etc/systemd/system/buddyguard.service /etc/systemd/system/mediamtx.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now mediamtx buddyguard
   ```

4. **Accès distant** : installer [Tailscale](https://tailscale.com/download)
   sur le Pi et sur ton téléphone, avec le même compte.

   ```bash
   curl -fsSL https://tailscale.com/install.sh | sh
   sudo tailscale up --hostname buddyguard
   ```

   Le robot est alors accessible à `http://buddyguard:8080`.

## Ajouter un robot

Installer le nouveau robot comme le premier, en lui donnant un nom Tailscale
différent (`--hostname buddyguard-etage1`) et un nom d'affichage
(`BUDDYGUARD_NAME`). Puis, dans l'interface du premier robot, bouton « ＋ » :
saisir l'adresse du nouveau (`buddyguard-etage1`). Il apparaît dans le
sélecteur en haut de l'écran.

## Réglages

Variables d'environnement, à placer dans `deploy/buddyguard.service` :

| Variable | Défaut | Rôle |
|---|---|---|
| `BUDDYGUARD_PORT` | `8080` | Port de l'interface web |
| `BUDDYGUARD_HOST` | `0.0.0.0` | Adresse d'écoute |
| `BUDDYGUARD_NAME` | nom de la machine | Nom affiché dans le sélecteur de robots |
| `BUDDYGUARD_DATA_DIR` | `~/.buddyguard` | Dossier de la liste des robots |
| `BUDDYGUARD_DRIVER` | `auto` | `gpio`, `mock` (simulateur) ou `auto` |
| `BUDDYGUARD_MAX_SPEED` | `0.7` | Bride de puissance des moteurs (0 à 1) |
| `BUDDYGUARD_DEADMAN_SECONDS` | `0.5` | Délai sans commande avant arrêt de sécurité |
| `BUDDYGUARD_LEFT_FORWARD_PIN` etc. | `17`, `27`, `22`, `23` | Broches BCM des moteurs |

## Feuille de route

- **V1** : pilotage à distance avec vidéo *(en cours)*
- **V2** : capteurs de température et de gaz, caméra orientable, éclairage
- **V3** : base de recharge, retour automatique, tournée d'inspection
