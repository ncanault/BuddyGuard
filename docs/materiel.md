# Matériel de la V1

Liste établie à partir du matériel déjà disponible. Les prix sont des ordres
de grandeur et varient selon le revendeur.

## Déjà disponible

| Composant | Modèle | Rôle |
|---|---|---|
| Ordinateur | Raspberry Pi 3 Model B | Cerveau du robot |
| Carte microSD | SanDisk 32 Go | Système et logiciel |
| Caméra | Module sur nappe avec deux LED infrarouges | Vidéo, y compris dans le noir |
| Contrôleur moteurs | L298N | Pilote les moteurs |
| Câblage | Plaque d'essai, adaptateur GPIO et nappe 40 broches, fils | Montage sans soudure |

Également disponibles pour la suite : un Raspberry Pi 5, un capteur à
ultrasons HC-SR04 (détection d'obstacles), un servomoteur SG90 (inclinaison
de la caméra) et un kit de capteurs (température pour la V2).

## À acheter

| # | Composant | Recommandation | Prix indicatif |
|---|---|---|---|
| 1 | Châssis | Kit 4 roues motrices : 4 moteurs à réducteur « TT » et 4 roues de 65 mm | 15 à 20 € |
| 2 | Alimentation des moteurs | Boîtier 6 piles AA avec interrupteur + 6 accus NiMH (7,2 V) | 15 € |
| 3 | Alimentation du Pi | Batterie externe USB 20 000 mAh, sortie 5 V / 2,5 A ou plus, avec câble micro-USB | 30 € |
| 4 | Fils | Lot de fils Dupont mâle-femelle, si aucun n'est disponible | 3 € |

Un châssis 2 roues motrices + roue folle (environ 15 €) suffit si le sol est
plat partout, sans barres de seuil ni tapis.

## Pourquoi ces choix

- **Pi 3 plutôt que Pi 5** : la nappe de la caméra s'y branche directement,
  il encode la vidéo en H.264 matériellement (le Pi 5 non) et il consomme
  nettement moins, ce qui compte sur batterie. Le Pi 5 reste une option si
  l'on veut plus tard du calcul embarqué (reconnaissance d'image, navigation
  autonome) ; il demande alors une nappe caméra « Standard vers Mini ».
- **4 roues motrices** : franchit les barres de seuil et les tapis, là où la
  roue folle d'un châssis 2 roues se coince. Les deux moteurs d'un même côté
  se branchent ensemble sur une sortie du L298N.
- **7,2 V pour les moteurs** : le L298N perd environ 2 V en chaleur. Avec
  6 accus, il reste environ 5 V aux moteurs, leur tension normale. Un
  DRV8833, plus efficace, se contenterait de 4 accus et se câble de la même
  façon.
- **Deux alimentations séparées** : les moteurs créent des chutes de tension
  qui feraient redémarrer le Pi s'ils partageaient sa batterie.
- **Batterie externe de 20 000 mAh** : environ une journée de vidéo en
  continu, pour 350 à 450 g, ce que le châssis porte sans peine. Au-delà, le
  poids pénalise les moteurs. Vérifier qu'elle accepte d'être chargée pendant
  qu'elle alimente (« pass-through ») sans couper sa sortie quand on branche
  ou débranche le chargeur, pour laisser le robot sur secteur pendant une
  absence.
- **Piles des moteurs à couper au repos** : le L298N consomme en permanence,
  même moteurs arrêtés, et viderait les accus en deux jours environ. Éteindre
  le boîtier par son interrupteur, ou le faire couper par le Pi avec le
  module relais disponible.

## Câblage

Numéros de broches du connecteur 40 broches du Pi ; les GPIO sont en
numérotation BCM (celle utilisée par le logiciel). Les inscriptions peuvent
varier légèrement d'une carte L298N à l'autre.

| L298N | Relié à |
|---|---|
| `IN1` | GPIO 17 (broche 11) |
| `IN2` | GPIO 27 (broche 13) |
| `IN3` | GPIO 22 (broche 15) |
| `IN4` | GPIO 23 (broche 16) |
| `ENA`, `ENB` | Laisser les cavaliers en place |
| Bornier `+12V` (ou `VS`) | Pôle + du boîtier de piles |
| Bornier `GND` | Pôle − du boîtier de piles **et** GND du Pi (broche 6) |
| Bornier `+5V` | Ne rien brancher |
| `OUT1`, `OUT2` | Moteurs du côté gauche |
| `OUT3`, `OUT4` | Moteurs du côté droit |

Points d'attention :

- La masse (`GND`) doit être commune entre le Pi, le L298N et les piles,
  sinon les moteurs ne répondent pas.
- Ne jamais relier le + des piles ni le bornier `+5V` du L298N au Pi.
- Premier essai robot surélevé, roues dans le vide.
- Si un côté tourne à l'envers, inverser ses deux fils sur le bornier (ou
  échanger les deux numéros de broche dans la configuration). Si les deux
  moteurs d'un même côté tournent en sens opposés, inverser les fils d'un
  seul des deux.
- La caméra se branche sur le port CSI du Pi (entre la prise HDMI et la
  prise jack) avec sa nappe, Pi éteint.

## Outils

Un petit tournevis suffit pour les borniers. Les moteurs TT sont souvent
livrés sans fils : il faut alors un fer à souder, ou choisir un kit dont les
moteurs sont précâblés.
