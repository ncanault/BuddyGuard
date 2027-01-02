# BuddyPiGuard

Un petit robot à base de Raspberry Pi pour faire le tour de chez soi à
distance : lumières restées allumées, fenêtres ouvertes, chauffage…

**Étape 1** : pilotage depuis un navigateur (iPad, téléphone ou ordinateur)
avec retour vidéo en direct, accès protégé par mot de passe et code à usage
unique, accessible de partout via un VPN.

Le prototype est en cours de construction : le logiciel tourne sur un
Raspberry Pi 4, le châssis et la caméra sont commandés, le carénage est à
l'état de concept (déjà prévu pour le lidar de l'étape 2).

- [Architecture](docs/architecture.md)
- [Guide de montage illustré](docs/guide.html) : une page autonome à ouvrir dans un navigateur
  (pièces et liste de courses, circuit, carénage, logiciel, sécurité)
- [Matériel et câblage du prototype](docs/materiel.md)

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

Prérequis : Raspberry Pi 3 ou plus récent (le prototype utilise un Pi 4), Raspberry Pi OS Lite 64 bits
(Bookworm ou plus récent), Wi-Fi et SSH configurés avec Raspberry Pi Imager.

> L'installation et l'interface ont été validées sur un Pi 4. La vidéo, les
> moteurs réels et la recharge ne l'ont pas encore été : la caméra et le
> châssis sont en cours de livraison.

1. **Installation** : le script installe le logiciel de pilotage, MediaMTX
   pour la vidéo et les services de démarrage automatique. Il peut être
   relancé sans risque, par exemple après une mise à jour du dépôt.

   ```bash
   sudo apt update && sudo apt install -y git
   git clone -b claude/determined-goodall-o0xhys https://github.com/ncanault/BuddyGuard.git ~/BuddyGuard
   bash ~/BuddyGuard/deploy/install.sh
   ```

2. **Vérification** : ouvrir `http://<nom-du-pi>.local:8080`. En cas de
   souci, `journalctl -u buddyguard -n 30` et `journalctl -u mediamtx -n 30`
   affichent les erreurs. Pour mettre à jour plus tard :
   `cd ~/BuddyGuard && git pull && bash deploy/install.sh`.

3. **Caméra** : `rpicam-hello --list-cameras` doit la lister.

4. **Protéger l'accès** (recommandé) : mot de passe et code à six chiffres
   d'une application d'authentification. Sans cette étape, tout le réseau
   local peut piloter le robot.

   ```bash
   ~/BuddyGuard/.venv/bin/python -m buddyguard auth setup
   ```

   Autres actions : `auth status`, `auth logout-all` (ferme toutes les
   sessions), `auth disable`. Détails dans le guide, « Protéger l'accès ».

5. **Accès distant** : installer [Tailscale](https://tailscale.com/download)
   sur le Pi et sur ton téléphone, avec le même compte.

   ```bash
   curl -fsSL https://tailscale.com/install.sh | sh
   sudo tailscale up --hostname buddyguard
   ```

   Le robot est alors accessible à `http://buddyguard:8080`.

### Changer le mot de passe du Pi

Le mot de passe du compte SSH (qui sert aussi pour `sudo`) se change depuis
le Pi, une fois connecté :

```bash
passwd
```

Il demande l'ancien mot de passe, puis le nouveau deux fois, sans rien
afficher pendant la saisie. Il est distinct du mot de passe de l'interface,
qui se règle avec `python -m buddyguard auth setup`.

## Jauge de batterie

Avec un module INA219 branché sur le bus I2C du Pi, l'interface affiche le
niveau de la batterie sur l'accueil et pendant le pilotage, avec « en charge »
sur la base et « à recharger » sous 20 %. Sans module, rien ne s'affiche et
le reste fonctionne comme avant. Le branchement est décrit dans
[`docs/materiel.md`](docs/materiel.md) ; le schéma des broches du Pi est dans
[`docs/images/broches-pi.png`](docs/images/broches-pi.png).

Le niveau part d'une estimation d'après la tension, suit ensuite le courant
mesuré, et se recale à 100 % en fin de charge. Écrit et vérifié avec une
batterie simulée (`BUDDYGUARD_BATTERY=mock`), pas encore essayé sur un vrai
module.

## Ajouter un robot

Installer le nouveau robot comme le premier, en lui donnant un nom Tailscale
différent (`--hostname buddyguard-etage1`) et un nom d'affichage
(`BUDDYGUARD_NAME`). Chaque robot a sa propre protection d'accès. Puis, dans l'interface du premier robot, bouton « Ajouter un robot » :
saisir l'adresse du nouveau (`buddyguard-etage1`). Il apparaît sur
l'écran d'accueil, et demande son mot de passe et son code au moment de le
piloter s'il est protégé.

## Réglages

Variables d'environnement, à placer dans `deploy/buddyguard.service` :

| Variable | Défaut | Rôle |
|---|---|---|
| `BUDDYGUARD_PORT` | `8080` | Port de l'interface web |
| `BUDDYGUARD_HOST` | `0.0.0.0` | Adresse d'écoute |
| `BUDDYGUARD_NAME` | nom de la machine | Nom affiché dans le sélecteur de robots |
| `BUDDYGUARD_DATA_DIR` | `~/.buddyguard` | Dossier de la liste des robots et de la protection d'accès |
| `BUDDYGUARD_SESSION_DAYS` | `30` | Durée d'une session ouverte avec mot de passe et code |
| `BUDDYGUARD_DRIVER` | `auto` | `gpio`, `mock` (simulateur) ou `auto` |
| `BUDDYGUARD_MOTOR_BOARD` | `in_in` | Type de carte moteur : `in_in` (L298N à IN1..IN4) ou `dir_pwm` (DFRobot DRI0002 à E1, M1, E2, M2 ; c'est le réglage du service installé) |
| `BUDDYGUARD_MAX_SPEED` | `0.7` | Bride de puissance des moteurs (0 à 1) |
| `BUDDYGUARD_DEADMAN_SECONDS` | `0.5` | Délai sans commande avant arrêt de sécurité |
| `BUDDYGUARD_LEFT_FORWARD_PIN` etc. | `17`, `27`, `22`, `23` | Broches BCM des moteurs |
| `BUDDYGUARD_BATTERY` | `auto` | Jauge de batterie : `ina219`, `mock` (simulée), `none` ou `auto` (affichée si le module répond) |
| `BUDDYGUARD_BATTERY_CAPACITY_AH` | `4.0` | Capacité de la batterie, en ampères-heures |
| `BUDDYGUARD_BATTERY_SHUNT_OHMS` | `0.01` | Résistance de mesure du module (0,01 pour le Gravity INA219, 0,1 pour la plupart des autres) |
| `BUDDYGUARD_BATTERY_ADDRESS` | `0` | Adresse I2C du module ; `0` essaie 0x40, 0x41, 0x44 et 0x45 |
| `BUDDYGUARD_BATTERY_INVERT` | `0` | `1` si la charge est affichée comme une décharge (module câblé dans l'autre sens) |
| `BUDDYGUARD_LED_BAR` | `auto` | Barre de niveau de batterie (barrette WS2812 sur la broche 19) : `spi`, `mock`, `none` ou `auto` (utilisée si le bus SPI est disponible et qu'une jauge répond) |
| `BUDDYGUARD_LED_BAR_COUNT` | `8` | Nombre de LED de la barrette |
| `BUDDYGUARD_LED_BAR_BRIGHTNESS` | `0.2` | Luminosité de la barre, de 0 à 1 |
| `BUDDYGUARD_STOP_BUTTON_PIN` | `0` | Broche GPIO du bouton STOP de la coque (`5` conseillé, broche 29, masse en broche 30) ; `0` : pas de bouton. Le bouton se câble par son contact normalement fermé : un fil coupé arrête aussi le robot |
| `BUDDYGUARD_STOP_BUTTON_CONTACT` | `nc` | Contact utilisé sur le bouton STOP : `nc` (normalement fermé, conseillé) ou `no` (normalement ouvert) |

## Feuille de route

- **Étape 1** *(en cours)* : pilotage à distance avec vidéo, double
  authentification, recharge sur la base, carénage imprimé avec ventilateur,
  caméra fixe intégrée au capot, capteurs de vide et de proximité.
- **Étape 2** : cartographie de la maison au lidar et déplacements autonomes
  (ROS 2), retour automatique à la base, ronde d'inspection, mode sentinelle.
- **Plus tard** : capteurs de température et de gaz, HTTPS sur le réseau
  local, image de carte microSD prête à l'emploi.

## Caméra sans filtre infrarouge

Avec une caméra NoIR ou « vision de nuit », l'image tire sur le rose. Relancer
l'installation avec `bash deploy/install.sh --noir` choisit le profil de
couleurs prévu pour le capteur détecté ; `--normal` revient au profil ordinaire.
