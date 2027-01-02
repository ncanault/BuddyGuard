# Architecture de la V1

Objectif de la V1 : piloter le robot depuis un téléphone ou un ordinateur, de
n'importe où, en voyant ce que voit sa caméra. Rien de plus.

## Vue d'ensemble

```mermaid
flowchart LR
    subgraph Toi["Téléphone / ordinateur"]
        UI["Interface web<br/>vidéo + joystick"]
    end

    subgraph Pi["Raspberry Pi (robot)"]
        BG["buddyguard<br/>Python / aiohttp · :8080"]
        MTX["MediaMTX<br/>WebRTC · :8889"]
        CAM["Caméra"]
        DRV["Carte moteur DRI0002"]
        M["Moteurs G / D"]
    end

    UI -- "HTTP : page web" --> BG
    UI -- "WebSocket : commandes" --> BG
    MTX -- "WebRTC : vidéo H.264" --> UI
    CAM --> MTX
    BG -- "GPIO (PWM)" --> DRV --> M

    Toi <-. "Tailscale (VPN chiffré)" .-> Pi
```

Deux services indépendants tournent sur le Pi :

| Service | Rôle | Port |
|---|---|---|
| `buddyguard` | Sert l'interface web et reçoit les commandes de pilotage | 8080 |
| `mediamtx` | Lit la caméra et diffuse la vidéo en WebRTC | 8889 |

Ils sont séparés volontairement : si l'un plante, l'autre continue, et systemd
relance celui qui est tombé.

## Choix techniques

### Vidéo : MediaMTX + WebRTC

Pour piloter à distance, la latence compte plus que la qualité. WebRTC donne
environ 200 à 400 ms, contre plusieurs secondes pour HLS et une bande passante
énorme pour du MJPEG.

[MediaMTX](https://github.com/bluenviron/mediamtx) est un binaire unique qui
lit directement la caméra du Pi (encodage H.264 matériel sur Pi 3, Pi 4 et Zero 2 W)
et l'expose en WebRTC. Cela évite d'écrire et de maintenir du code de streaming.
Le navigateur s'y connecte avec le protocole standard WHEP (une requête HTTP
pour négocier, puis la vidéo arrive en direct).

### Pilotage : WebSocket + aiohttp

Le navigateur envoie la position du joystick dix fois par seconde sur un
WebSocket. Messages JSON :

| Message | Sens | Effet |
|---|---|---|
| `{"t":"drive","x":0.2,"y":1}` | navigateur → Pi | `x` = rotation, `y` = avance, dans [-1, 1] |
| `{"t":"stop"}` | navigateur → Pi | Arrêt immédiat |
| `{"t":"ping","ts":123}` / `pong` | aller-retour | Mesure de la latence affichée à l'écran |

Le serveur convertit `(x, y)` en puissances moteur gauche et droite
(entraînement différentiel, `buddyguard/motors.py`).

### Sécurité de conduite

Un robot qui continue tout droit parce que le réseau a coupé, c'est un robot
qui finit dans un meuble. Trois protections se cumulent :

1. **Homme mort** : sans commande pendant 0,5 s, le serveur coupe les moteurs.
2. **Déconnexion** : la fermeture du WebSocket arrête le robot.
3. **Côté navigateur** : perte de focus, onglet masqué ou doigt levé = arrêt.

La puissance est aussi bridée à 70 % par défaut (`BUDDYGUARD_MAX_SPEED`).

Un panneau STOP est prévu sur le dessus de la coque (`buddyguard/stopbutton.py`,
écrit, essayé en simulation seulement, désactivé d'origine :
`BUDDYGUARD_STOP_BUTTON_PIN=5`). Il n'arrête que le mouvement : les moteurs
sont coupés aussitôt et le pilotage reste bloqué tant que le panneau n'est pas
relâché et que « Réarmer » n'a pas été touché dans l'interface. Il passe
par le logiciel : si le Pi est figé, il ne coupe rien. L'arrêt complet est
l'interrupteur général sous la queue, qui coupe la batterie.

### Accès distant : Tailscale

Le robot n'est jamais exposé sur Internet : aucun port à ouvrir sur la box.
[Tailscale](https://tailscale.com) crée un réseau privé chiffré entre le Pi et
tes appareils ; le robot est alors joignable à `http://buddyguard:8080` depuis
ton téléphone, où que tu sois. Gratuit pour un usage personnel.

### Double authentification

Par défaut l'interface est ouverte à tout le réseau local. `python -m
buddyguard auth setup` active une protection à deux facteurs : mot de passe
(haché avec scrypt) et code TOTP à six chiffres (RFC 6238), avec huit codes de
secours à usage unique. Tout est rangé dans `~/.buddyguard/auth.json`, lisible
par le seul utilisateur du service.

- Une connexion réussie délivre un jeton de session aléatoire, valable trente
  jours, dont le serveur ne garde que l'empreinte. Le navigateur l'envoie dans
  un en-tête (`Authorization: Bearer`), ou dans l'adresse pour le WebSocket et
  la vidéo, qui n'acceptent pas d'en-tête. Aucun cookie : un autre site ne
  peut pas agir à la place de la personne connectée.
- Sont protégés : la liste des robots, le WebSocket de pilotage et la vidéo.
  MediaMTX demande au serveur de pilotage, sur `/api/media-auth`, si le jeton
  joint à la demande de flux est valable.
- Restent publics : la page et ses fichiers, `/api/config` (nom du robot,
  pour l'état « en ligne ») et `/api/login`.
- Cinq échecs bloquent une adresse pendant cinq minutes, et un code déjà
  utilisé est refusé.
- Chaque robot a ses propres identifiants : l'interface d'un robot ouvre une
  session sur l'autre au moment de le piloter.

Limite connue : sur le réseau local la page est servie en HTTP, donc le mot
de passe et le jeton y circulent en clair. Tailscale chiffre le trajet ;
HTTPS sur le réseau local reste à faire.

### Plusieurs robots

Chaque robot est autonome : il sert sa propre interface et se pilote sans
dépendre des autres. Pour passer de l'un à l'autre sans changer d'adresse,
l'interface d'un robot peut en référencer d'autres (bouton « Ajouter un robot ») :

1. On saisit l'adresse du nouveau robot (par exemple `buddyguard-etage1`).
2. L'interface vérifie qu'il répond et récupère le nom qu'il s'est donné
   (`BUDDYGUARD_NAME`).
3. Il est enregistré sur le robot qui sert la page, dans
   `~/.buddyguard/robots.json`, et apparaît sur l'écran d'accueil.

Une fois un robot sélectionné, le navigateur s'y connecte directement, pour
les commandes comme pour la vidéo : rien ne transite par le premier robot.

```mermaid
flowchart LR
    UI["Navigateur"]
    A["Robot A<br/>sert la page + liste des robots"]
    B["Robot B"]
    UI -- "page, liste" --> A
    UI -- "commandes + vidéo" --> A
    UI -- "commandes + vidéo" --> B
```

La liste est enregistrée sur un robot, pas dans le navigateur : ajoutée une
fois, elle est visible depuis tous tes appareils. En contrepartie, chaque
robot a sa propre liste ; le plus simple est de toujours ouvrir le même, qui
sert de point d'entrée. Si celui-ci est en panne, les autres restent
accessibles directement par leur adresse.

### Fiabilité

Les deux services sont gérés par systemd avec `Restart=always` et démarrent au
boot. Après une coupure de courant, le robot revient seul en ligne.

## Organisation du code

```
buddyguard/
  config.py     Réglages (variables d'environnement BUDDYGUARD_*)
  motors.py     Mixage différentiel, pilote GPIO, simulateur, homme mort
  registry.py   Liste des autres robots (fichier JSON)
  auth.py       Mot de passe, codes TOTP, sessions, commande `auth`
  battery.py    Jauge de batterie : lecture du module INA219, niveau estimé
  server.py     Routes HTTP et WebSocket, contrôle d'accès
  web/          Interface : index.html, app.js, style.css
deploy/
  install.sh            Installation et mise à jour sur le Pi
  mediamtx.yml          Configuration du flux vidéo
  *.service             Unités systemd
docs/
  guide/                Sources du guide ; `build.py` produit guide.html
tests/                  Moteurs, liste des robots, authentification, serveur
```

Le pilote moteur est interchangeable : sans GPIO, un simulateur prend le
relais et affiche les commandes dans le terminal. On peut donc développer
l'interface sur un ordinateur, sans robot.

### Jauge de batterie

`buddyguard/battery.py` lit un module INA219 en I2C, une fois par seconde,
hors de la boucle principale. Le niveau part de la tension au repos (courbe
LiFePO4 à quatre cellules), suit ensuite le courant mesuré, et se recale
quand la batterie est manifestement pleine ou presque vide. Il n'est pas
conservé d'un démarrage à l'autre. L'état est servi par `/api/battery` et
joint à chaque réponse du WebSocket de commande. Sans module, ou après trois
lectures ratées de suite, l'interface n'affiche rien.

## Ce que la V1 ne fait pas (encore)

- Détecter un escalier ou une marche : quatre capteurs de distance à temps
  de vol (VL53L0X) ont leur place dans le carénage, deux à l'avant et deux
  à l'arrière, sur le bus I2C de la jauge avec un fil XSHUT chacun vers le
  Pi. Ils ne sont pas achetés et leur logiciel n'est pas écrit : tant
  qu'il n'est pas écrit et essayé sur une vraie marche, rien n'arrête le
  robot au bord d'un escalier.
- Lire le capteur de proximité prévu à l'avant, ni couper les moteurs sur
  une chenille bloquée : à écrire quand ce sera câblé.
- Piloter le ventilateur, ni les lampes infrarouges (elles s'allument seules
  dans le noir).
- Détecter que le robot est soulevé, ni plafonner la vitesse près des marches.
- Revenir seul à la base quand la batterie est basse : la jauge ne fait
  qu'afficher le niveau.
- Cartographie, déplacements autonomes, retour à la base : étape 2, avec un
  lidar et ROS 2. La V1 est le pilotage à la main, sur un seul étage. Avant
  tout déplacement autonome : les quatre capteurs de vide montés, leur
  logiciel écrit et essayé sur une vraie marche, le panneau STOP câblé et
  essayé, la détection du robot soulevé, et le lidar.
- HTTPS sur le réseau local, son, capteurs de température et de gaz.

## Plus tard : un hub commun à plusieurs robots

Aujourd'hui chaque robot sert sa propre interface, et la liste des robots est
tenue par le navigateur. Avec plusieurs robots, l'idée retenue est un hub :

- un seul point d'entrée (interface, mot de passe et code à usage unique) ;
- chaque robot ouvre lui-même une connexion sortante vers le hub et s'y
  annonce (nom, état, batterie) ;
- les commandes passent par le hub ; la vidéo reste si possible en direct
  entre le navigateur et le robot (WebRTC), le hub ne faisant que la mise en
  relation ;
- l'arrêt automatique sur perte de liaison reste dans chaque robot.

Rien de cela n'est écrit. Le hub peut tourner sur un Pi fixe à la maison ou
sur l'un des robots.
