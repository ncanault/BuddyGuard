# BuddyPiGuard

Un petit robot à base de Raspberry Pi pour faire le tour de chez soi à
distance : lumières restées allumées, fenêtres ouvertes, chauffage…

**V1** : pilotage depuis un navigateur (téléphone ou ordinateur) avec retour
vidéo en direct, accessible de partout via un VPN.

- [Architecture](docs/architecture.md)
- [Guide de montage illustré](docs/guide.html) : une page autonome à ouvrir dans un navigateur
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

Prérequis : Raspberry Pi 3 ou plus récent (le prototype utilise un Pi 4), Raspberry Pi OS Lite 64 bits
(Bookworm ou plus récent), Wi-Fi et SSH configurés avec Raspberry Pi Imager.

> Cette procédure n'a pas encore été validée de bout en bout sur un vrai robot.

1. **Installation** : le script installe le logiciel de pilotage, MediaMTX
   pour la vidéo et les services de démarrage automatique. Il peut être
   relancé sans risque, par exemple après une mise à jour du dépôt.

   ```bash
   sudo apt update && sudo apt install -y git
   git clone https://github.com/ncanault/BuddyGuard.git ~/BuddyGuard
   bash ~/BuddyGuard/deploy/install.sh
   ```

2. **Vérification** : ouvrir `http://<nom-du-pi>.local:8080`. En cas de
   souci, `journalctl -u buddyguard -n 30` et `journalctl -u mediamtx -n 30`
   affichent les erreurs.

3. **Caméra** : `rpicam-hello --list-cameras` doit la lister.

4. **Protéger l'accès** (recommandé) : mot de passe et code à six chiffres
   d'une application d'authentification. Sans cette étape, tout le réseau
   local peut piloter le robot.

   ```bash
   ~/BuddyGuard/.venv/bin/python -m buddyguard auth setup
   ```

5. **Accès distant** : installer [Tailscale](https://tailscale.com/download)
   sur le Pi et sur ton téléphone, avec le même compte.

   ```bash
   curl -fsSL https://tailscale.com/install.sh | sh
   sudo tailscale up --hostname buddyguard
   ```

   Le robot est alors accessible à `http://buddyguard:8080`.

## Ajouter un robot

Installer le nouveau robot comme le premier, en lui donnant un nom Tailscale
différent (`--hostname buddyguard-etage1`) et un nom d'affichage
(`BUDDYGUARD_NAME`). Puis, dans l'interface du premier robot, bouton « Ajouter un robot » :
saisir l'adresse du nouveau (`buddyguard-etage1`). Il apparaît sur
l'écran d'accueil.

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
